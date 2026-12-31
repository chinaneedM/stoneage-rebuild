"""Four source-bound outside ticket counters, with atomic modern purchases.

Original callback observations distinguish price, inventory capacity and
creation/insertion failures. The modern session must never retain a fee
without the corresponding ticket. This candidate is isolated acceptance,
not a production handler or a natural progression claim.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_quiz_admission_ticket as original
from tools import stoneage_quest_quiz_corridor_gates as corridor
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_live_bindings as cells
from tools import stoneage_quest_quiz_world_transaction as world
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_audit import Site, require, frozen_catalogue
from tools.stoneage_quest_exchange_inputs import checked, EXPECTED
from tools.stoneage_singleplayer_domain import MapPosition, InventorySlot, InventoryItem, ItemTemplateId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, encode_local_runtime_session, decode_local_runtime_session
from tools.stoneage_runtime_occupancy_registry import CHARACTER

TICKETS=frozenset(original.ITEM_SHA)
WALLET_MAX=0x7fffffff


def actor_ok(state):
    if not tx._actor_ok(state):return False
    f=state.player_state.character.fields
    return (type(f.get("level")) is int and 1<=f["level"]<=99
            and type(f.get("gold")) is int and 0<=f["gold"]<=WALLET_MAX
            and type(f.get("transmigrations")) is int and f["transmigrations"]==0)


def _wallet(state, gold):
    require(type(gold) is int and 0<=gold<=WALLET_MAX,"invalid local wallet")
    p=exchange.clone_transaction_state(state.player_state)
    require(p.character is not None,"missing local character")
    return replace(state,player_state=replace(p,character=replace(p.character,
                        fields=dict(p.character.fields,gold=gold))))


def purchase(state,item,fee,slot,view):
    """Build and round-trip the entire detached result before returning it."""
    require(actor_ok(state) and type(item) is int and item in TICKETS
            and type(fee) is int and fee>0 and type(slot) is int and 0<=slot<15
            and InventorySlot(slot) not in state.player_state.inventory
            and set(view)==set(tx.VIEW_KEYS) and view["source_row_sha256"]==original.ITEM_SHA[item]
            and view["image_alias"]==24314 and view["raw_type"]==16 and view["raw_level"]==0,
            "unqualified ticket purchase")
    gold=state.player_state.character.fields["gold"]
    require(gold>=fee,"insufficient local wallet")
    prior=encode_local_runtime_session(state)
    credited=tx._changed_bag(state,credit=(slot,item),view=view)
    result=_wallet(credited,gold-fee)
    expected=dict(state.player_state.inventory)
    key=InventorySlot(slot)
    expected[key]=InventoryItem(key,ItemTemplateId(item),dict(view,**{tx.TAG:True}))
    restored=decode_local_runtime_session(encode_local_runtime_session(result),
        expected_contract_id=state.contract_id,expected_world_profile=state.world_profile)
    require(restored==result and result.player_state.inventory==expected
            and result.player_state.character.fields==dict(state.player_state.character.fields,gold=gold-fee)
            and replace(result.player_state,inventory=state.player_state.inventory,
                        character=state.player_state.character)==state.player_state
            and replace(result,player_state=state.player_state)==state
            and encode_local_runtime_session(state)==prior,"different atomic purchase")
    return result


def private_views(root):
    root=Path(root).resolve()
    exchange.check_setup(checked(root,"setup.cf",EXPECTED["setup.cf"]))
    items,count=exchange.parse_items(checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"]))
    require(len(items)==count==13252,"different configured item table")
    views={}
    for item in sorted(TICKETS|{2479}):
        _,_,body,parts=items[item]
        ix=exchange.INDEX
        h=sha256(body).hexdigest()
        numbers={k:int(parts[ix[k]]) for k in ("id","imagenumber","type","level")
                 if parts[ix[k]].isdigit()}
        require(numbers["id"]==item,"different item identity")
        if item in TICKETS:
            require(h==original.ITEM_SHA[item] and numbers==dict(id=item,imagenumber=24314,type=16,level=0)
                    and parts[ix["cost"]]==b"500" and not any(parts[ix[k]] for k in ("initfunc","upinums","campile")),
                    "different original ticket unit")
        name=parts[ix["name"]].decode("cp950","strict").strip()
        require(name,"missing original unit name")
        views[item]=dict(name=name,image_alias=numbers["imagenumber"],raw_type=numbers["type"],
                        raw_level=numbers["level"],source_row_sha256=h)
    return views


def source_bindings(root, scope):
    """Re-read exact original owners and compare the accepted source scope."""
    _,_,actual=original.sources(root)
    require(actual==scope,"different original issuer scope")
    catalogue=frozen_catalogue()
    indexed={(r["script_path"],r["script_block_ordinal"]):r for r in catalogue["source_event_blocks"]}
    out={}
    for row in actual["owners"]:
        f,x,y=row["position"]
        key=tuple(row["key"])
        script=row["script"]
        site=Site(key,original.PINS[original.CREATE][1],row["create_sha256"],f,x,y,row["graphic"])
        sections=tuple((i+1,typ,indexed[script,i]["source_type_line"])
                       for i,(typ,_,_,_) in enumerate(original.SECTIONS[script]))
        # The original CREATE direction is 6 (west) for each of these
        # four specific counters; the old map stage measured both front rays.
        from tools.stoneage_quest_exchange_sites import _load
        index=_load(original.NPC_INDEX,original.NPC_BLOB)
        source,=[r for r in index["create_rows"] if tuple(r[:2])==key]
        require(source[9:12]==[1,6,"changeevent"],"different original issuer facing")
        out[key]=(site,script,sections)
    require(len(out)==4,"different issuer owner population")
    return MappingProxyType(out)


@dataclass(frozen=True,eq=False)
class Prompt:
    key:tuple
    revision:str
    ordinal:int
    item:int
    fee:int
    phase:int


class Controller:
    """Only current exact source owner, current state and one-use prompts."""
    def __init__(self,facade,pack,bindings,views):
        require(len(bindings)==4 and set(views)==TICKETS,"different issuer runtime scope")
        self.facade,self.pack=facade,pack
        self.bindings=MappingProxyType(dict(bindings))
        self.views=MappingProxyType({k:MappingProxyType(dict(v)) for k,v in views.items()})
        self.pending=None

    def _world(self):
        coord=self.facade.coordinator
        require(self.pack.live_gate.registry_provider() is coord.occupancy_registry,
                "different current registry provider")
        return coord.topology,coord.occupancy_registry

    def _cell(self,p):
        top,registry=self._world()
        return cells.cell(top,registry,p,lambda a,b:cells.collision(self.facade.coordinator,a,b).allowed)

    def _owner(self,key):
        if key not in self.bindings:return None
        site,script,sections=self.bindings[key]
        gate=self.pack.live_gate
        row=self.pack.exchanges.get(key)
        if row is None:return None
        try:
            if exchange._row_signature(row,site)[-1]!=sections:return None
        except (KeyError,TypeError,ValueError):return None
        obj=exchange._live_object(gate,site)
        if obj is None or not self.pack.source_present(key):return None
        _,registry=self._world()
        chars=tuple(o for o in registry.query(obj.position).objects if o.kind==CHARACTER)
        return obj if chars==(obj,) else None

    def stands(self,key):
        obj=self._owner(key)
        if obj is None:return ()
        site,_,_=self.bindings[key]
        rays=(MapPosition(site.floor,site.x-1,site.y),MapPosition(site.floor,site.x-2,site.y))
        return tuple(p for p in rays if self._cell(p)["status"]=="local_cell_verified")

    def _contact(self,key,state,visible):
        return actor_ok(state) and key in visible and state.player_position in self.stands(key)

    def _valid(self,key,state,visible,prompt,phase):
        if (self.pending is None or self.pending[0] is not state or self.pending[1] is not prompt
                or type(prompt) is not Prompt or prompt.phase!=phase or prompt.key!=key
                or exchange.revision(state)!=prompt.revision or not self._contact(key,state,visible)):
            return False
        script=self.bindings[key][1]
        level=state.player_state.character.fields["level"]
        return original.branch(script,level)==(prompt.ordinal,prompt.item,prompt.fee)

    def open(self,key,state,visible):
        self.pending=None
        if not self._contact(key,state,visible):return None
        script=self.bindings[key][1]
        ordinal,item,fee=original.branch(script,state.player_state.character.fields["level"])
        if item is None:return None
        token=Prompt(key,exchange.revision(state),ordinal,item,fee,1)
        self.pending=(state,token)
        return token

    def confirm(self,key,state,visible,prompt,approved):
        valid=self._valid(key,state,visible,prompt,1)
        self.pending=None
        if not valid:return state,"stale_or_held"
        if approved is not True:return state,"cancelled"
        token=replace(prompt,phase=2)
        self.pending=(state,token)
        return state,token

    def commit(self,key,state,visible,prompt):
        valid=self._valid(key,state,visible,prompt,2)
        self.pending=None
        if not valid:return state,"stale_or_held"
        slot=next((i for i in range(15) if InventorySlot(i) not in state.player_state.inventory),None)
        if slot is None:return state,"capacity_held"
        if state.player_state.character.fields["gold"]<prompt.fee:return state,"funds_held"
        before=encode_local_runtime_session(state)
        try:
            result=purchase(state,prompt.item,prompt.fee,slot,self.views[prompt.item])
        except (ValueError,KeyError,TypeError,IndexError,OSError):
            require(encode_local_runtime_session(state)==before,"failed purchase mutated predecessor")
            return state,"transaction_held"
        return result,"purchased"


def fixture(point,level,gold,ids,views):
    inventory={}
    for i,item in enumerate(ids):
        k=InventorySlot(i)
        inventory[k]=InventoryItem(k,ItemTemplateId(item),dict(views[item],ordinary_reference_only=True))
    p=tx.PersistentPlayerState(character=tx.PlayerState(dict(level=level,gold=gold,transmigrations=0)),
                               inventory=inventory)
    return LocalRuntimeSessionState(exchange.CONTRACT,"recovered25",1,point,p)


def numeric_bag(state):
    return [[k.value+5,v.template_id.value] for k,v in sorted(state.player_state.inventory.items())]


FREE_ARCHIVE="STONEAGE-QUEST-QUIZ-CORRIDOR-FREE-20261231.json"
FREE_BLOB="0cce3a956dc884dc1567b38b6365340d21e7407a"


def accepted_free():
    from tools.stoneage_quest_exchange_sites import _load
    r=_load(FREE_ARCHIVE,FREE_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7
            and o["verified"] and o["controls"]==73
            and o["counts"]==dict(cleanup=3,entrance=5,event_held=3,exit=3)
            and len(o["configurations"])==14 and len(o["observations"])==11
            and all(x["verified"] for x in o["observations"])
            and sum(len(x["rows"]) for x in o["observations"])==73
            and sum(y["result"]==1 for x in o["observations"] for y in x["rows"])==43
            and not any(o[k] for k in ("confirmation_callback_executed",
                "actual_ticket_consumed","actual_transfer_executed","actual_currency_debited",
                "event_gate_executed","production_handler_enabled","player_save_modified",
                "private_text_exported")),"different accepted FREE receipt")
    by={tuple(c["key"]):c for c in o["configurations"]}
    require(all(corridor.verify_cases(by[tuple(x["key"])],x["rows"]) for x in o["observations"]),
            "different accepted selector controls")
    return o


def verify(app,facade,pack,workspace,root,issuer_receipt,free_receipt):
    require(free_receipt==accepted_free(),"different accepted FREE replay")
    """102 real isolated source-bound controls; no production desk attached."""
    from unittest.mock import patch
    from tools import stoneage_quest_exchange_joint_smoke as joint
    from tools.stoneage_quest_first_counter_walk import readback
    from tools.stoneage_map_world_desktop import SAVE_KEY
    joint._disposable_only(app,facade,workspace)
    old=corridor.accepted_issuer()
    require(issuer_receipt==old,"different accepted original issuer replay")
    bindings=source_bindings(root,old["scope"])
    views=private_views(root)
    a=Controller(facade,pack,bindings,{k:views[k] for k in TICKETS})
    _,registry=a._world()
    occupancy=dict(registry.objects)
    original_save=facade.save_revision(SAVE_KEY)
    sites=[];rows=[]
    cases=list(original.cases())
    for key,(site,script,_) in sorted(bindings.items()):
        stands=a.stands(key)
        sites.append(dict(key=list(key),position=[site.floor,site.x,site.y],
                          script=script,standing=[cells.xyz(p) for p in stands],
                          qualified=bool(stands)))
        if not stands:continue
        stand=stands[0]
        for i,(case,expected) in enumerate(zip(cases,old["rows"],strict=True)):
            if case.path!=script:continue
            state=fixture(stand,case.level,case.gold,case.ids,views)
            visible=world._visible(facade,pack,state,app.size)
            require(key in visible,"different visible issuer contact")
            require(a.open(key,state,set()) is None,"invisible owner permitted")
            before=encode_local_runtime_session(state)
            ordinal,item,fee=original.branch(script,case.level)
            quote=a.open(key,state,visible)
            result=state;native=expected["observation"]
            if item is None:
                require(quote is None and native["after"]==numeric_bag(state)
                        and native["gold"]==case.gold,"different non-sale path")
                status="non_sale"
            else:
                require(type(quote) is Prompt and (quote.ordinal,quote.item,quote.fee)==(ordinal,item,fee),
                        "different source-bound quote")
                # Test identity, not only equality, before the real confirmation.
                require(a.confirm(key,replace(state),visible,quote,True)==(replace(state),"stale_or_held"),
                        "copied session accepted")
                quote=a.open(key,state,visible)
                if case.drift_at==1:
                    changed=_wallet(state,case.drift)
                    require(a.confirm(key,changed,visible,quote,True)==(changed,"stale_or_held"),
                            "wallet change at first confirm accepted")
                    result=changed;status="stale_or_held"
                else:
                    same,second=a.confirm(key,state,visible,quote,not case.decline)
                    require(same is state,"confirmation changed original session")
                    if case.decline:
                        require(second=="cancelled","different cancelled issuer")
                        status=second
                    else:
                        require(type(second) is Prompt and second.phase==2,"missing final purchase")
                        if case.drift_at==2:
                            changed=_wallet(state,case.drift)
                            result,status=a.commit(key,changed,visible,second)
                            require(result is changed and status=="stale_or_held","wallet change at final accepted")
                        elif case.fault is not None:
                            # Modern credit/second-stage faults are deliberately
                            # not claimed to be native factory/insert calls.
                            import sys
                            target=tx if case.fault=="factory" else sys.modules[__name__]
                            name="_changed_bag" if case.fault=="factory" else "_wallet"
                            with patch.object(target,name,side_effect=ValueError("fixture transaction fault")):
                                result,status=a.commit(key,state,visible,second)
                            require(result is state and status=="transaction_held","failed modern debit retained")
                        else:
                            result,status=a.commit(key,state,visible,second)
                        require(a.commit(key,state,visible,second)==(state,"stale_or_held"),
                                "replayed final purchase accepted")
            actual_gold=result.player_state.character.fields["gold"]
            actual_bag=numeric_bag(result)
            if case.fault is None:
                require(actual_gold==native["gold"] and actual_bag==native["after"],
                        "different modern ordinary purchase result")
            else:
                require(actual_gold==case.gold and actual_bag==numeric_bag(state)
                        and native["gold"]==case.gold-fee,"different protected failed issuance")
            read=False
            if status=="purchased":
                reopened=readback(facade,f"quiz-issuer-world-{key[1]}-{i}",result)
                require(reopened==result,"different issuer save readback")
                read=True
            require(encode_local_runtime_session(state)==before and result.player_position==stand
                    and facade.save_revision(SAVE_KEY)==original_save and dict(registry.objects)==occupancy
                    and a.pending is None,"issuer changed prior world or left active quote")
            rows.append(dict(key=list(key),case_index=i,status=status,level=case.level,item=item,fee=fee,
                        before_gold=case.gold,after_gold=actual_gold,after=actual_bag,
                        protected_original_fault=case.fault is not None,readback=read,prior_save_unchanged=True))
    counts={k:sum(r["status"]==k for r in rows) for k in
            ("purchased","funds_held","capacity_held","cancelled","non_sale","transaction_held","stale_or_held")}
    verified=(len(sites)==4 and all(x["qualified"] for x in sites) and len(rows)==102
                and counts==dict(purchased=30,funds_held=12,capacity_held=6,cancelled=6,non_sale=24,
                                 transaction_held=12,stale_or_held=12)
                and sum(r["readback"] for r in rows)==30)
    return dict(verified=verified,sites=sites,rows=rows,counts=counts,controls=len(rows),
                temporary_save_readbacks=sum(r["readback"] for r in rows),
                protected_failed_issuance=sum(r["protected_original_fault"] for r in rows),
                position_fixture=True,production_handler_enabled=False,natural_ticket_obtained=False,
                natural_route_verified=False,actual_wallet_debited=False,actual_ticket_issued=False,
                player_save_modified=False,registry_modified=False,private_text_exported=False)
