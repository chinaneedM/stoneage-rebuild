"""Source-bound modern Janken transactions using the existing quiz world.

Nine original owners. Require actual ticket debit, unlike the accepted
original failed-check fallthrough. A tie creates a new one-use hand token,
never another admission. Only detached canonical game sessions change.
Use original target coordinates and record the original action intent, but
do not pretend to animate it or change the frozen map/NPC/actor modules.
No production binding, natural acquisition or private text publication.
"""
from dataclasses import dataclass,replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_janken_callbacks as cb
from tools import stoneage_quest_janken_native as native
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_live_bindings as gates
from tools import stoneage_quest_quiz_world_transaction as world
from tools import stoneage_quest_quiz_ticket_origin as origin
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject,CHARACTER
from tools.stoneage_singleplayer_domain import MapPosition,InventorySlot,InventoryItem,ItemTemplateId,PersistentPlayerState,PlayerState
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session

ARCHIVE="STONEAGE-QUEST-JANKEN-CALLBACKS-20261231.json"
ARCHIVE_BLOB="f1c7949edb946d0e47963c8f4f055255353c6532"
ITEM=2751
ITEM_SHA="dffc1f531f6aa366e8b9df5e0fd010092ab7f73c0e03611632e8c8f7c35532e3"


def accepted():
    r=_load(ARCHIVE,ARCHIVE_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7 and o["verified"]
            and o["carrier_sha256"]==cb.EXE_EXPECTED_SHA
            and o["configurations"]==9 and o["original_public_callbacks_executed"]
            and cb.verify(o["admissions"],o["rounds"],cb.accepted())
            and not any(o[k] for k in ("actual_ticket_consumed","actual_random_draw","actual_network",
                "actual_warp","production_handler_enabled","save_modified","private_text_exported")),
            "different accepted original Janken callbacks")
    return o


def ticket_view(root):
    root=Path(root).resolve()
    doc=_load(origin.ITEM_SHARD,origin.ITEM_SHARD_BLOB)
    row,=[r for r in doc["rows"] if r[0]==ITEM]
    require(row[1:8]==[ITEM_SHA,ITEM_SHA,24314,24314,"0","16","0"] and not row[-1],
            "different original Janken ticket row")
    exchange.check_setup(checked(root,"setup.cf",EXPECTED["setup.cf"]))
    items,count=exchange.parse_items(checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"]))
    require(len(items)==count==13252,"different configured item count")
    _,_,body,cells=items[ITEM]
    ix=exchange.INDEX
    require(sha256(body).hexdigest()==ITEM_SHA
            and not any(cells[ix[k]] for k in ("initfunc","upinums","campile"))
            and {k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level") if cells[ix[k]].isdigit()}
                 ==dict(id=ITEM,imagenumber=24314,type=16,level=0),
            "different original ticket unit")
    name=cells[ix["name"]].decode("cp950","strict").strip()
    require(bool(name),"missing original item name")
    return dict(name=name,image_alias=24314,raw_type=16,raw_level=0,source_row_sha256=ITEM_SHA)


FIXED_ROLE_ARCHIVE="STONEAGE-CHARACTER-NPC-FIXED-ROLE-CANDIDATE-CI-20261223.json"
FIXED_ROLE_BLOB="a5488108993c13a2ab3a804248b2d490e603230e"
DIAGNOSTIC_ARCHIVE="STONEAGE-QUEST-JANKEN-WORLD-DIAGNOSTIC-20261231.json"
DIAGNOSTIC_BLOB="20e529314be40eddfb366e3746a8fdf09e10f522"


def diagnostic():
    r=_load(DIAGNOSTIC_ARCHIVE,DIAGNOSTIC_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="failure" and o["verified"] is False
            and o["qualified_sites"]==o["modern_admissions"]==0
            and len(o["rows"])==81 and all(x["status"]=="site_held" for x in o["rows"])
            and len(o["live"]["contacts"])==9
            and all(x["owner_status"]=="visual_service_identity_held" for x in o["live"]["contacts"])
            and o["live"]["qualified_targets"]==len(o["live"]["landings"])==18
            and not any(o[k] for k in ("map_modified","registry_modified","player_save_modified")),
            "different original fixed-role diagnostic")
    return o


def fixed_roles():
    r=_load(FIXED_ROLE_ARCHIVE,FIXED_ROLE_BLOB)
    o=r["result"]
    rows=[x for x in o["rows"] if x["role"]=="Janken"]
    require(r["run_id"]==51283952690 and r["job_id"]==158418167506
            and len(rows)==len({x["floor"] for x in rows})==9
            and {x["floor"] for x in rows}==set(native.FLOORS)
            and all(x["status"]=="QUALIFIED_TEMPORARY_ADDITION" for x in rows)
            and o["candidate_visuals"]==25 and o["held"]==0
            and o["production_admissions"]==0 and not o["native_callbacks_enabled"],
            "different frozen fixed role receipt")
    return {x["floor"]:x for x in rows}


def sources(root):
    from tools.stoneage_character_npc_service_reference import parameter_summary
    root=Path(root).resolve()
    rows=native.sources(root)
    require([c for c,_,_ in rows]==cb.accepted()["configurations"],"different original owner scope")
    proof=fixed_roles()
    out={}
    for c,_,_ in rows:
        f=c["floor"];key=(native.CREATE,c["ordinal"])
        require(proof[f]["key"]==list(key) and proof[f]["point"]==c["position"][1:],
                "different frozen fixed role placement")
        raw=(root/"data/npc"/c["path"]).read_bytes()
        require(sha256(raw).hexdigest()==c["source_sha256"],"different source service bytes")
        fields,opaque,status=parameter_summary(raw)
        require(status=="CP950_STRICT","different source service parse")
        out[f]=dict(key=key,position=MapPosition(*c["position"]),
            source_sha256=c["source_sha256"],create_sha256=c["create_sha256"],graphic=c["graphic"],
            warps=(tuple(c["win"]),tuple(c["lose"])),service_fields=fields,opaque_tokens=opaque)
    return MappingProxyType(out)


def visual_service_identity(row,service,source):
    key=source["key"];p=source["position"]
    geometry=(p.floor_id,p.x,p.y,source["graphic"])
    return (isinstance(row,dict) and isinstance(service,dict)
            and tuple(row.get("key",()))==tuple(service.get("key",()))==key
            and row.get("role")==service.get("role")=="Janken"
            and all(tuple(r.get(k) for k in ("floor","x","y","graphic"))==geometry
                    and all(type(r.get(k)) is int for k in ("floor","x","y","graphic"))
                    for r in (row,service))
            # Janken belongs to the fixed-role additions, not the later
            # template-visual service schema. Do not accept either schema.
            and "template_readonly" not in service and "record_disposition" not in service
            and "model" in service and service["model"] is None
            and service.get("argument_status")=="EXACT_FILE"
            and service.get("parse_status")=="CP950_STRICT"
            and service.get("fields")==source["service_fields"]
            and type(service.get("opaque_tokens")) is int
            and service["opaque_tokens"]==source["opaque_tokens"])


def live_owner(pack,registry,source):
    key=source["key"];gate=pack.live_gate
    if key in gate.shared_appearances:return None,"shared_owner_held"
    matches=[r for r in pack.rows if tuple(r["key"])==key]
    if len(matches)!=1:return None,"missing_or_ambiguous_visual"
    if not visual_service_identity(matches[0],pack.services.get(key),source):
        return None,"visual_service_identity_held"
    provenance=[r[-1] for r in gate.source_rows if tuple(r[:2])==key]
    if (key in gate.seeds or key not in gate.additions
            or provenance!=["no_existing_key_unresolved_role"]):
        return None,"fixed_role_addition_held"
    obj=gate.additions[key]
    if (not isinstance(obj,LiveRuntimeObject) or obj.kind!=CHARACTER or obj.position!=source["position"]
            or not obj.overable
            or not pack.source_present(key) or obj not in registry.query(obj.position).objects):
        return None,"live_identity_held"
    return obj,"exact_live_owner"


@dataclass(frozen=True,eq=False)
class Quote:
    key:tuple
    slot:int
    revision:str


@dataclass(frozen=True,eq=False)
class Hand:
    ties:int


@dataclass(frozen=True,eq=False)
class Finish:
    verdict:str
    selected:int
    opponent:int
    target:tuple
    action:int
    ties:int


class Controller:
    def __init__(self,facade,pack,site_sources,view):
        require(set(site_sources)==set(native.FLOORS) and set(view)==set(tx.VIEW_KEYS)
                and view["source_row_sha256"]==ITEM_SHA and view["raw_type"]==16
                and view["raw_level"]==0 and view["image_alias"]==24314,
                "unqualified Janken world binding")
        self.facade,self.pack=facade,pack
        self.sources=MappingProxyType(dict(site_sources))
        self.view=MappingProxyType(dict(view))
        self.pending,self.active=None,None

    def _world(self):
        coord=self.facade.coordinator
        require(self.pack.live_gate.registry_provider() is coord.occupancy_registry,
                "different live registry provider")
        return coord.topology,coord.occupancy_registry

    def _cell(self,p):
        top,registry=self._world()
        return gates.cell(top,registry,p,lambda a,b:gates.collision(self.facade.coordinator,a,b).allowed)

    def _contact(self,key,session,visible,*,all_targets=False):
        if not tx._actor_ok(session):return False
        pos=session.player_position
        source=self.sources.get(pos.floor_id)
        if source is None or key!=source["key"] or key not in visible:return False
        if pos not in gates.neighbors(source["position"]):return False
        _,registry=self._world()
        obj,status=live_owner(self.pack,registry,source)
        if obj is None or self._cell(pos)["status"]!="local_cell_verified":return False
        if all_targets and any(self._cell(MapPosition(*p))["status"]!="local_cell_verified"
                               for p in source["warps"]):return False
        return True

    def _ticket(self,session):
        for slot,item in sorted(session.player_state.inventory.items()):
            if item.template_id.value==ITEM:
                return slot.value if tx._view_ok(dict(item.view),self.view) else None
        return None

    def save_allowed(self):
        return self.active is None

    def open(self,key,session,visible):
        if not self.save_allowed():return None
        self.pending=None
        if not self._contact(key,session,visible,all_targets=True):return None
        slot=self._ticket(session)
        if slot is None:return None
        quote=Quote(key,slot,exchange.revision(session))
        self.pending=(session,quote)
        return quote

    def confirm(self,key,session,visible,quote,approved):
        pending=self.pending;self.pending=None
        if (pending is None or session is not pending[0] or quote is not pending[1]
                or self.active is not None or key!=quote.key or exchange.revision(session)!=quote.revision
                or not self._contact(key,session,visible,all_targets=True)
                or self._ticket(session)!=quote.slot):return session,"stale_or_held"
        if approved is not True:return session,"cancelled"
        updated=tx._changed_bag(session,debit=(quote.slot,ITEM))
        require(InventorySlot(quote.slot) not in updated.player_state.inventory,"failed actual local debit")
        token=Hand(0)
        self.active=(key,updated,exchange.revision(updated),token)
        return updated,token

    def _live(self,key,session,token):
        a=self.active
        return (a is not None and key==a[0] and session is a[1] and token is a[3]
                and exchange.revision(session)==a[2] and tx._actor_ok(session))

    def play(self,key,session,visible,token,selection,source):
        if not self._live(key,session,token) or type(token) is not Hand:return session,"stale"
        if not self._contact(key,session,visible):return session,"contact_held"
        require(type(selection) is int and selection in cb.HANDS,"invalid modern hand")
        value=source()
        require(type(value) is int and 0<=value<=0x7fffffff,"invalid modern random input")
        opponent=value%3
        result=cb.outcome(selection,opponent)
        if result=="tie":
            new=Hand(token.ties+1)
        else:
            dest=self.sources[session.player_position.floor_id]["warps"][int(result=="lose")]
            new=Finish(result,selection,opponent,dest,13 if result=="win" else 15,token.ties)
        self.active=(key,session,self.active[2],new)
        return session,new

    def cancel(self,key,session,token):
        if not self._live(key,session,token) or type(token) is not Hand:return session,"stale"
        self.active=None
        return session,"cancelled"

    def settle(self,key,session,visible,token):
        if not self._live(key,session,token) or type(token) is not Finish:return session,"stale"
        if not self._contact(key,session,visible):return session,"contact_held"
        source=self.sources[session.player_position.floor_id]
        require(token.verdict==cb.outcome(token.selected,token.opponent)
                and token.verdict in ("win","lose")
                and token.target==source["warps"][int(token.verdict=="lose")]
                and token.action==(13 if token.verdict=="win" else 15),"different original result intent")
        target=MapPosition(*token.target)
        if self._cell(target)["status"]!="local_cell_verified":return session,"warp_held"
        before=encode_local_runtime_session(session)
        _,registry=self._world();occupancy=dict(registry.objects)
        updated=replace(session,player_position=target)
        try:
            region=self.facade.read_viewport(updated,radius=1)
            restored=decode_local_runtime_session(encode_local_runtime_session(updated),
                expected_contract_id=session.contract_id,expected_world_profile=session.world_profile)
            require(region.request.floor_id==target.floor_id and restored==updated
                    and replace(updated,player_position=session.player_position)==session
                    and encode_local_runtime_session(session)==before
                    and occupancy==dict(self._world()[1].objects),"different Janken settlement")
        except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError):
            require(encode_local_runtime_session(session)==before and occupancy==dict(self._world()[1].objects),
                    "failed Janken settlement changed world")
            return session,"viewport_held"
        self.active=None
        return updated,"settled"


def inspect(controller):
    _,registry=controller._world()
    before=dict(registry.objects)
    contacts=[];landings=[]
    for floor,source in sorted(controller.sources.items()):
        obj,status=live_owner(controller.pack,registry,source)
        stands=[controller._cell(p) for p in gates.neighbors(source["position"])] if obj is not None else []
        qualified=[r["position"] for r in stands if r["status"]=="local_cell_verified"]
        contacts.append(dict(floor=floor,key=list(source["key"]),position=gates.xyz(source["position"]),
            source_sha256=source["source_sha256"],owner_status=status,stand_controls=stands,
            qualified_stands=qualified,contact_verified=bool(obj and qualified)))
        for target in source["warps"]:
            landings.append(dict(floor=floor,**controller._cell(MapPosition(*target))))
    require(len(contacts)==9 and len(landings)==18 and dict(registry.objects)==before,
            "different Janken live scope or registry changed")
    return dict(contacts=contacts,landings=landings,
                qualified_contacts=sum(r["contact_verified"] for r in contacts),
                qualified_targets=sum(r["status"]=="local_cell_verified" for r in landings))


def fixture(position,view,other,*,tickets=True):
    values={7:InventoryItem(InventorySlot(7),ItemTemplateId(2752),dict(other,ordinary_reference_only=True))}
    if tickets:
        for i in (1,13):
            values[i]=InventoryItem(InventorySlot(i),ItemTemplateId(ITEM),dict(view,ordinary_reference_only=True))
    player=PersistentPlayerState(character=PlayerState(dict(level=1,gold=99,transmigrations=0)),
                    inventory={InventorySlot(i):v for i,v in values.items()})
    return LocalRuntimeSessionState(exchange.CONTRACT,"recovered25",1,position,player)


def verify(app,facade,pack,workspace,root,callbacks):
    from unittest.mock import patch
    from tools import stoneage_quest_exchange_joint_smoke as joint
    from tools.stoneage_quest_first_counter_walk import readback
    from tools.stoneage_map_world_desktop import SAVE_KEY
    joint._disposable_only(app,facade,workspace)
    previous=accepted()
    require(callbacks==previous,"different accepted original Janken replay")
    site_sources=sources(root);view=ticket_view(root);other=tx.private_views(root)[2752]
    a=Controller(facade,pack,site_sources,view)
    live=inspect(a)
    held=diagnostic()["live"]
    require(live["landings"]==held["landings"] and live["qualified_targets"]==18,
            "different previously observed exact landings")
    require([{k:r[k] for k in ("floor","key","position","source_sha256")} for r in live["contacts"]]
            ==[{k:r[k] for k in ("floor","key","position","source_sha256")} for r in held["contacts"]],
            "different previously observed owner identities")
    contacts={r["floor"]:r for r in live["contacts"]}
    good={r["floor"] for r in live["contacts"] if r["contact_verified"] and
          all(x["status"]=="local_cell_verified" for x in live["landings"] if x["floor"]==r["floor"])}
    registry=dict(facade.coordinator.occupancy_registry.objects)
    saved=facade.save_revision(SAVE_KEY)
    rows=[];tested=set()
    for i,old in enumerate(previous["rounds"]):
        floor,selection,draw=(old[k] for k in ("floor","selection","draw"))
        key=site_sources[floor]["key"]
        if floor not in good:
            rows.append(dict(floor=floor,selection=selection,draw=draw,status="site_held",readback=False))
            continue
        start=fixture(MapPosition(*contacts[floor]["qualified_stands"][0]),view,other)
        before=encode_local_runtime_session(start)
        visible=world._visible(facade,pack,start,app.size)
        require(key in visible,"different original visible Janken owner")
        no_ticket=fixture(start.player_position,view,other,tickets=False)
        require(a.open(key,no_ticket,visible) is None and a.open(key,start,set()) is None,
                "modern missing ticket or invisible owner bypass")
        if floor not in tested:
            quote=a.open(key,start,visible)
            require(quote is not None and a.confirm(key,start,visible,quote,False)==(start,"cancelled"),
                    "modern declined admission changed state")
            require(a.confirm(key,start,visible,quote,True)==(start,"stale_or_held"),
                    "modern retired admission repeated")
            # First matching ticket has invalid provenance, even though a
            # second authentic ticket is present. No later-ticket fallback.
            from tools.stoneage_quest_courier_runtime import clone_transaction_state
            p=clone_transaction_state(start.player_state)
            k=InventorySlot(1);item=p.inventory[k]
            p.inventory[k]=InventoryItem(k,item.template_id,dict(item.view,unqualified=True))
            bad=replace(start,player_state=p)
            require(a.open(key,bad,visible) is None,"modern invalid ticket provenance bypass")
            tested.add(floor)
        quote=a.open(key,start,visible)
        require(quote is not None and quote.slot==1,"different modern first matching ticket")
        admitted,token=a.confirm(key,start,visible,quote,True)
        require(type(token) is Hand and token.ties==0 and not a.save_allowed()
                and a.confirm(key,start,visible,quote,True)==(start,"stale_or_held")
                and admitted.player_state.inventory=={k:v for k,v in start.player_state.inventory.items() if k.value!=1}
                and encode_local_runtime_session(start)==before,"different modern one-ticket debit")
        saved_admitted=encode_local_runtime_session(admitted)
        old_bag=[[slot+5,item.template_id.value] for slot,item in
                 ((k.value,v) for k,v in sorted(admitted.player_state.inventory.items())) if item.template_id.value==ITEM]
        require(old_bag==old["admission"]["after"],"different source slot translation")
        draws=iter([cb.HANDS.index(selection),draw])
        source=lambda:next(draws)
        same,tie=a.play(key,admitted,visible,token,selection,source)
        require(same is admitted and type(tie) is Hand and tie.ties==1
                and a.play(key,admitted,visible,token,selection,source)==(admitted,"stale")
                and encode_local_runtime_session(admitted)==saved_admitted,
                "modern tie charged another ticket")
        same,finish=a.play(key,admitted,visible,tie,selection,source)
        require(same is admitted and next(draws,None) is None
                and a.play(key,admitted,visible,tie,selection,source)==(admitted,"stale")
                and encode_local_runtime_session(admitted)==saved_admitted,"different modern continued hand")
        verdict=cb.outcome(selection,draw)
        if verdict=="tie":
            require(type(finish) is Hand and finish.ties==2 and not a.save_allowed()
                    and a.cancel(key,admitted,finish)==(admitted,"cancelled")
                    and a.save_allowed() and a.cancel(key,admitted,finish)==(admitted,"stale"),
                    "different modern tie/cancel behavior")
            rows.append(dict(floor=floor,selection=selection,draw=draw,status="tie_cancelled",
                verdict=verdict,hands=2,ticket_slot=1,remaining_tickets=1,readback=False,
                action=None,destination=None,prior_save_unchanged=True))
            continue
        require(type(finish) is Finish and finish.verdict==verdict and finish.ties==1
                and list(finish.target)==old["second_hand"]["warps"][0]
                and finish.action==old["second_hand"]["action_writes"][0][2]
                and not a.save_allowed() and a.cancel(key,admitted,finish)==(admitted,"stale"),
                "different original result intent")
        # Test late occupancy/viewport denial without mutating frozen world.
        orig_cell=a._cell
        with patch.object(a,"_cell",side_effect=lambda p:dict(status="occupied_held")
                          if p==MapPosition(*finish.target) else orig_cell(p)):
            require(a.settle(key,admitted,visible,finish)==(admitted,"warp_held")
                    and not a.save_allowed(),"late blocked landing published")
        with patch.object(facade,"read_viewport",side_effect=ValueError("isolated viewport fault")):
            require(a.settle(key,admitted,visible,finish)==(admitted,"viewport_held")
                    and not a.save_allowed(),"failed viewport published")
        updated,status=a.settle(key,admitted,visible,finish)
        require(status=="settled" and a.save_allowed()
                and a.settle(key,admitted,visible,finish)==(admitted,"stale")
                and updated.player_position==MapPosition(*finish.target)
                and updated.player_state==admitted.player_state
                and encode_local_runtime_session(admitted)==saved_admitted
                and encode_local_runtime_session(start)==before,"different isolated settlement")
        reopened=readback(facade,f"janken-world-{i}",updated)
        require(reopened==updated and facade.save_revision(SAVE_KEY)==saved
                and dict(facade.coordinator.occupancy_registry.objects)==registry,
                "Janken temporary save changed prior world")
        rows.append(dict(floor=floor,selection=selection,draw=draw,status=status,verdict=verdict,
            hands=2,ticket_slot=1,remaining_tickets=1,readback=True,action=finish.action,
            destination=list(finish.target),prior_save_unchanged=True))
    complete=(len(rows)==81 and len(good)==len(tested)==9
              and live["qualified_contacts"]==9 and live["qualified_targets"]==18
              and sum(r.get("hands",0) for r in rows)==162 and sum(r["readback"] for r in rows)==54
              and sum(r.get("verdict")=="win" for r in rows)==27
              and sum(r.get("verdict")=="lose" for r in rows)==27
              and sum(r["status"]=="tie_cancelled" for r in rows)==27
              and facade.save_revision(SAVE_KEY)==saved
              and dict(facade.coordinator.occupancy_registry.objects)==registry)
    return dict(verified=complete,live=live,rows=rows,qualified_sites=len(good),
                modern_admissions=sum(r.get("hands",0)>0 for r in rows),
                controlled_hands=sum(r.get("hands",0) for r in rows),
                temporary_save_readbacks=sum(r["readback"] for r in rows),
                modern_missing_ticket_bypass=False,position_fixture=True,action_intent_only=True,
                actual_ticket_consumed=False,actual_random_draw=False,actual_action=False,
                natural_ticket_obtained=False,natural_route_verified=False,production_handler_enabled=False,
                map_modified=False,registry_modified=False,player_save_modified=False,private_text_exported=False)
