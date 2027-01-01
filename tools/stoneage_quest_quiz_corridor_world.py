"""Source-bound modern corridor transfers, never original unsafe fallthrough.

Eleven ordinary source gates, existing world/collision and immutable
session/R2 codec. Revalidate current owner, level, ticket provenance and
landing before publishing a detached position/inventory transaction.
The three event-dependent gates, floor population, combat, natural
acquisition and production handler remain held. Only scratch acceptance.
"""
from dataclasses import dataclass,replace
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_quiz_corridor_callbacks as native
from tools import stoneage_quest_quiz_corridor_gates as free
from tools import stoneage_quest_quiz_issuer_world as issuer
from tools import stoneage_quest_janken_world as janken
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_world_transaction as world
from tools import stoneage_quest_quiz_live_bindings as cells
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_audit import Site,require,ROOT,REC,git_blob
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_map_world_chatroom_approach import front_cell
from tools.stoneage_singleplayer_domain import MapPosition,InventorySlot,InventoryItem,ItemTemplateId
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState,encode_local_runtime_session,decode_local_runtime_session
from tools.stoneage_runtime_occupancy_registry import CHARACTER

WARP_ARCHIVE="STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json"
WARP_BLOB="006f47a7aed7a565a643d6bf0d1f477a584d63db"
CLEAN_IDS=frozenset((2751,2752,2754))
EXTERNAL=frozenset((2755,2756,2757))
ALL_IDS=CLEAN_IDS|EXTERNAL

# The only active-overlap arrival targets qualified here.  These are
# source-pinned reciprocal legacy edges, NOT newly created transitions.
PORTAL_GEOMETRY="STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt"
PORTAL_BLOB="41d900714e2b302e4563ed7399fa7b20d7ad9a7b"
ARRIVAL_PAIRS={
    (800,14,26):((811,29,13),3099,3098),
    (820,14,26):((831,29,13),3157,3156),
    (840,14,26):((851,29,13),3225,3224),
}
ENTRY_KEYS={12:(800,14,26),13:(820,14,26),73:(800,14,26),
            74:(820,14,26),134:(840,14,26)}
LANDING_OK=("local_cell_verified","exact_portal_arrival_verified")
DIAGNOSTIC_ARCHIVE="STONEAGE-QUEST-QUIZ-CORRIDOR-WORLD-DIAGNOSTIC-20261231.json"
DIAGNOSTIC_BLOB="87fcbd02c4edabc0ab3f7100d9b38c484702a60a"


def diagnostic():
    r=_load(DIAGNOSTIC_ARCHIVE,DIAGNOSTIC_BLOB);o=r["observation"]
    require(r["workflow_conclusion"]=="failure" and o["verified"] is False
            and len(o["contacts"])==11 and all(x["owner_verified"] for x in o["contacts"])
            and {tuple(x) for x in o["held_keys"]}=={(free.CREATE,i) for i in ENTRY_KEYS}
            and all(x["landing"]["status"]=="active_portal_held" and not x["qualified"]
                    for x in o["contacts"] if x["key"][1] in ENTRY_KEYS)
            and all(x["qualified"] and x["landing"]["status"]=="local_cell_verified"
                    for x in o["contacts"] if x["key"][1] not in ENTRY_KEYS)
            and o["controls"]==len(o["rows"])==o["temporary_save_readbacks"]==18
            and o["blocked_landing_protections"]==o["failed_viewport_protections"]==18
            and all(x["readback"] and x["prior_save_unchanged"] and x["status"]=="transferred"
                    for x in o["rows"])
            and not any(o[k] for k in ("production_handler_enabled","natural_route_verified",
                "natural_ticket_obtained","actual_ticket_consumed","actual_transfer_executed",
                "player_save_modified","registry_modified","private_text_exported")),
            "different first modern corridor diagnostic")
    return o


def portal_source_pin():
    raw=(ROOT/REC/PORTAL_GEOMETRY).read_bytes()
    require(git_blob(raw)==PORTAL_BLOB,"different frozen geometry receipt")
    lines=raw.decode("utf-8").splitlines()
    for point,(back,a,b) in ARRIVAL_PAIRS.items():
        for p,q,n in ((point,back,a),(back,point,b)):
            source=",".join(map(str,p));target=",".join(map(str,q))
            literal=f"MATERIALIZABLE_WARP|source={source}|placement={n}|destination={target}|conditional_time=0"
            require(lines.count(literal)==1,"different exact reciprocal portal source")
    return True


def portal_pair(c,topology):
    """Only the five confirmed gate owners and three fixed arrival pairs."""
    point=tuple(c["target"]);key=tuple(c["key"])
    if (c["kind"]!="entrance" or len(key)!=2 or key[0]!=free.CREATE
            or ENTRY_KEYS.get(key[1])!=point or point not in ARRIVAL_PAIRS):
        return None
    p=MapPosition(*point);back,_,_=ARRIVAL_PAIRS[point];q=MapPosition(*back)
    if not all(topology.is_valid_position(x) for x in (p,q)):return None
    for x,y in ((p,q),(q,p)):
        e=topology.active_warp_at(x)
        if e is None or not e.active or e.time_token is not None or e.source!=x or e.destination!=y:
            return None
    return p,q


def portal_landing(c,topology,registry,edge):
    """Arrival on a portal is not a step onto one.

    This special proof is restricted to the exact source-bound gate
    destination. Preserve ordinary stand/landing restrictions elsewhere.
    """
    p=MapPosition(*c["target"])
    result=dict(position=cells.xyz(p),status="portal_identity_held",
                incoming=[],outgoing=[],bidirectional=[])
    pair=portal_pair(c,topology)
    if pair is None:return result
    _,back=pair
    if registry.query(p).objects or registry.query(back).objects:
        return dict(result,status="occupied_held")
    incoming=[];outgoing=[]
    for q in cells.neighbors(p):
        if cells.clear_point(topology,registry,q)!="clear":continue
        if edge(q,p):incoming.append(cells.xyz(q))
        if edge(p,q):outgoing.append(cells.xyz(q))
    both=[x for x in incoming if x in outgoing]
    return dict(result,status="exact_portal_arrival_verified" if both else "no_bidirectional_edge",
                incoming=incoming,outgoing=outgoing,bidirectional=both,
                reciprocal=cells.xyz(back),source_placements=list(ARRIVAL_PAIRS[tuple(c["target"])][1:]))


CALLBACK_ARCHIVE="STONEAGE-QUEST-QUIZ-CORRIDOR-CALLBACKS-20261231.json"
CALLBACK_BLOB="16711dfde739785654d3b14b64462817d99248f6"


def accepted_callbacks():
    r=_load(CALLBACK_ARCHIVE,CALLBACK_BLOB)
    o=r["observation"]
    prior=native.complete_diagnostic()
    expected=dict(prior,verified=True,
        observations=[dict(x,verified=True,prior_prefix_verified=True) for x in prior["observations"]])
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7
            and o==expected and o["verified"]
            and len(o["observations"])==11 and o["selector_controls"]==o["confirm_controls"]==73
            and o["cancel_controls"]==11 and o["invalid_coordinate_controls"]==43
            and o["additional_cleanup_controls"]==12
            and not any(o[k] for k in ("actual_ticket_consumed","actual_transfer_executed",
                "actual_currency_debited","event_gate_executed","production_handler_enabled",
                "player_save_modified","private_text_exported")),
            "different accepted original corridor callbacks")
    return o


def bindings(root,configs):
    """Whole original CREATE/parameter validation; exact frozen WarpMan reference."""
    portal_source_pin()
    originals=[c for c,_ in free.sources(root)]
    require(originals==configs,"different gate source scope")
    out=_bound_sources(originals)
    require(len(out)==11,"different ordinary gate population")
    return out


def _bound_sources(originals):
    index=_load(free.INDEX,free.INDEX_BLOB)
    src={tuple(r[:2]):r for r in index["create_rows"]}
    catalogue=_load(WARP_ARCHIVE,WARP_BLOB)
    links={(r["source_create_path"],r["source_create_brace_ordinal"]):r
           for r in catalogue["source_create_references"]}
    out={}
    for c in originals:
        if c["kind"]=="event_held":continue
        key=tuple(c["key"]);f,x,y=c["position"]
        r=src[key];link=links[key]
        direction=0 if key==(free.CREATE,0) else (4 if c["kind"]=="entrance" else 6)
        require(r[9:12]==[1,direction,"npcgen_warpman"]
                and link["original_source_script_path"]==c["path"]
                and link["original_source_script_sha256"]==c["source_sha256"]
                and link["source_create_sha256"]==free.CREATE_PIN[1]
                and link["floor_id"]==f and link["graphic_alias_numeric"]==c["graphic"],
                "different gate source facing or argument")
        seg,=[p for p in catalogue["source_control_segments"] if p["script_path"]==c["path"]]
        require(seg["source_segment_ordinal"]==0 and seg["source_header_marker"]=="PLAIN"
                and seg["source_warp_coordinate_triples"]==[c["target"]]
                and not seg["source_unparsed_numeric_fields"],"different original single target")
        branch=dict(number=1,marker="PLAIN",conditions=tuple(sorted(seg["source_condition_keywords"])),
                    fields=tuple(sorted(seg["source_key_occurrences"])),
                    targets=[(tuple(c["target"]),"COORDINATE_IN_BOUNDS_ONLY")],
                    source_has_money=True,unknown_fields=())
        expected_fields={"DelItem","FREE","MONEY","WARP"}|({"Floor"} if c["kind"]=="entrance" else set())
        require(set(branch["fields"])==expected_fields
                and set(branch["conditions"])==({"LV","ITEM"} if c["kind"]=="entrance" else {"LV"}),
                "different gate numeric operand set")
        site=Site(key,free.CREATE_PIN[1],c["create_sha256"],f,x,y,c["graphic"])
        out[key]=dict(site=site,config=c,direction=direction,sections=[branch])
    return MappingProxyType(out)


def views(root):
    out=issuer.private_views(root)
    old=tx.private_views(root)
    out.update({k:old[k] for k in (2752,2754)})
    out[2751]=janken.ticket_view(root)
    require(ALL_IDS<=set(out),"different exact ticket sources")
    return out


def reference_ok(row,b):
    if not isinstance(row,dict):return False
    site=b["site"]
    return (tuple(row.get("key",()))==site.key and row.get("role")=="WarpMan"
            and all(type(row.get(k)) is int for k in ("floor","x","y","graphic"))
            and tuple(row[k] for k in ("floor","x","y","graphic"))==(site.floor,site.x,site.y,site.graphic)
            and row.get("indexed") is True and row.get("sections")==b["sections"]
            and all(row.get(k) is None for k in ("paid_return_site","level_route","multiplier_route"))
            and not row.get("wallet117_reference"))


def native_bag(session):
    return {k.value+5:v.template_id.value for k,v in session.player_state.inventory.items()}


def debit_plan(c,session,qualified_views):
    """Reject level/actor/identity drift. Never choose an alternative bad ticket."""
    if c["kind"]=="event_held" or not issuer.actor_ok(session):return None
    level=session.player_state.character.fields["level"]
    bag=native_bag(session)
    if not free.expected(c,level,bag):return None
    slots=native.expected_deletion(c,bag)
    for slot in slots:
        item=session.player_state.inventory[InventorySlot(slot-5)]
        view=qualified_views.get(item.template_id.value)
        if view is None or not tx._view_ok(dict(item.view),view):return None
    return tuple((slot-5,bag[slot]) for slot in slots)


def detached_move(session,c,debits,qualified_views):
    """One complete session result, no published intermediate debit."""
    require(debit_plan(c,session,qualified_views)==debits,"different qualified gate debit")
    prior=encode_local_runtime_session(session)
    p=exchange.clone_transaction_state(session.player_state)
    expected=dict(session.player_state.inventory)
    for slot,item in debits:
        k=InventorySlot(slot)
        require(k in p.inventory and p.inventory[k].template_id.value==item,
                "different gate inventory")
        del p.inventory[k];del expected[k]
    updated=replace(session,player_state=p,player_position=MapPosition(*c["target"]))
    restored=decode_local_runtime_session(encode_local_runtime_session(updated),
        expected_contract_id=session.contract_id,expected_world_profile=session.world_profile)
    require(restored==updated and p.inventory==expected
            and replace(p,inventory=session.player_state.inventory)==session.player_state
            and replace(updated,player_state=session.player_state,player_position=session.player_position)==session
            and encode_local_runtime_session(session)==prior,"different atomic gate result")
    return updated


@dataclass(frozen=True,eq=False)
class Quote:
    key:tuple
    revision:str
    debits:tuple
    target:tuple


class Controller:
    def __init__(self,facade,pack,source,qualified_views):
        require(len(source)==11 and set(qualified_views)==ALL_IDS,"different modern corridor scope")
        self._bind(facade,pack,source,qualified_views)

    def _bind(self,facade,pack,source,qualified_views):
        self.facade,self.pack=facade,pack
        self.source=MappingProxyType(dict(source))
        self.views=MappingProxyType({k:MappingProxyType(dict(v)) for k,v in qualified_views.items()})
        self.pending=None

    def _world(self):
        coord=self.facade.coordinator
        require(self.pack.live_gate.registry_provider() is coord.occupancy_registry,
                "different live registry provider")
        return coord.topology,coord.occupancy_registry

    def _cell(self,p):
        top,registry=self._world()
        return cells.cell(top,registry,p,lambda a,b:cells.collision(self.facade.coordinator,a,b).allowed)

    def _landing(self,c):
        # Keep the generic non-portal cell gate intact, including any
        # occupied/invalid result. Specialise ONLY its explicit portal hold.
        p=MapPosition(*c["target"])
        result=self._cell(p)
        if result["status"]!="active_portal_held":return result
        top,reg=self._world()
        return portal_landing(c,top,reg,lambda a,b:cells.collision(self.facade.coordinator,a,b).allowed)

    def _owner(self,key):
        b=self.source.get(key)
        if b is None:return None
        if not reference_ok(self.pack.warps.get(key),b):return None
        site=b["site"];gate=self.pack.live_gate
        matches=[r for r in self.pack.rows if tuple(r["key"])==key]
        if (len(matches)!=1 or matches[0].get("role")!="WarpMan"
                or tuple(matches[0].get(k) for k in ("floor","x","y","graphic"))!=
                    (site.floor,site.x,site.y,site.graphic)):
            return None
        obj=exchange._live_object(gate,site)
        if obj is None or not self.pack.source_present(key):return None
        _,reg=self._world()
        return obj if tuple(o for o in reg.query(obj.position).objects if o.kind==CHARACTER)==(obj,) else None

    def stands(self,key):
        if self._owner(key) is None:return ()
        b=self.source[key];s=b["site"]
        rays=tuple(MapPosition(s.floor,*front_cell(dict(direction=b["direction"],xy=(s.x,s.y)),i))
                   for i in (1,2))
        return tuple(p for p in rays if self._cell(p)["status"]=="local_cell_verified")

    def _contact(self,key,state,visible):
        return issuer.actor_ok(state) and key in visible and state.player_position in self.stands(key)

    def open(self,key,state,visible):
        self.pending=None
        if not self._contact(key,state,visible):return None
        c=self.source[key]["config"]
        debits=debit_plan(c,state,self.views)
        if debits is None or self._landing(c)["status"] not in LANDING_OK:
            return None
        q=Quote(key,exchange.revision(state),debits,tuple(c["target"]))
        self.pending=(state,q)
        return q

    def confirm(self,key,state,visible,quote,approved):
        pending=self.pending;self.pending=None
        if (pending is None or pending[0] is not state or pending[1] is not quote
                or type(quote) is not Quote or key!=quote.key
                or exchange.revision(state)!=quote.revision or not self._contact(key,state,visible)):
            return state,"stale_or_held"
        if approved is not True:return state,"cancelled"
        c=self.source[key]["config"]
        if debit_plan(c,state,self.views)!=quote.debits or tuple(c["target"])!=quote.target:
            return state,"stale_or_held"
        target=MapPosition(*quote.target)
        if self._landing(c)["status"] not in LANDING_OK:return state,"warp_held"
        before=encode_local_runtime_session(state);_,reg=self._world();occupancy=dict(reg.objects)
        try:
            updated=detached_move(state,c,quote.debits,self.views)
            region=self.facade.read_viewport(updated,radius=1)
            require(region.request.floor_id==target.floor_id and
                    encode_local_runtime_session(state)==before and dict(reg.objects)==occupancy,
                    "different gate viewport or source world")
        except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError):
            require(encode_local_runtime_session(state)==before and dict(reg.objects)==occupancy,
                    "failed gate settlement changed predecessor")
            return state,"transaction_held"
        return updated,"transferred"


class TerminalExit(Controller):
    """Only for isolated readbacks from the accepted 812 outcome trials."""
    def __init__(self,facade,pack,root):
        portal_source_pin()
        config,_=free.terminal_source(root)
        source=_bound_sources([config])
        require(set(source)=={(free.CREATE,0)},"different isolated 812 exit")
        items=views(root)
        self._bind(facade,pack,source,{k:items[k] for k in ALL_IDS})


def fixture(point,level,bag,qualified_views):
    require(all(5<=k<=19 for k in bag),"modern fixture only carried slots")
    inventory={}
    for slot,item in bag.items():
        k=InventorySlot(slot-5)
        inventory[k]=InventoryItem(k,ItemTemplateId(item),
                                   dict(qualified_views[item],ordinary_reference_only=True))
    player=tx.PersistentPlayerState(character=tx.PlayerState(dict(level=level,gold=99,transmigrations=0)),
                                   inventory=inventory)
    return LocalRuntimeSessionState(exchange.CONTRACT,"recovered25",1,point,player)


def controls(c):
    rows=[r for r in free.cases(c) if 1<=r[1]<=99 and all(5<=i<=19 for i in r[2])]
    if c["kind"]!="entrance":
        rows.append(("external_and_repeated",99,{5:2755,6:2756,7:2752,8:2752,
                                                 12:2757,13:2754,19:2754},1))
    return rows


def arrival_replay(facade,session,c,proof):
    """Actual existing facade walks on a detached, already saved arrival.

    Read/load kept the precise portal position; stepping away cannot
    trigger it, and stepping back must trigger the unchanged reciprocal
    classic edge. Neither step is part of the committed gate transaction.
    """
    p=MapPosition(*c["target"]);back=MapPosition(*proof["reciprocal"])
    q=MapPosition(*proof["bidirectional"][0])
    require(proof["status"]=="exact_portal_arrival_verified"
            and session.player_position==p,"different exact portal arrival")
    before=encode_local_runtime_session(session)
    leave=facade.move_one_cell(session,destination=q)
    require(leave.resolution.moved and not leave.resolution.warp_triggered
            and leave.session.player_position==q
            and replace(leave.session,player_position=p)==session,
            "portal arrival cannot leave normally")
    step=facade.move_one_cell(leave.session,destination=p)
    require(step.resolution.moved and step.resolution.warp_triggered
            and step.resolution.encounter_suppressed and step.session.player_position==back
            and replace(step.session,player_position=p)==session
            and encode_local_runtime_session(session)==before,
            "portal reentry or detached arrival changed original session")
    return dict(arrival=cells.xyz(p),ordinary_leave=cells.xyz(q),walk_reentry=cells.xyz(back),
                no_immediate_return=True,walk_return_verified=True)


def verify(app,facade,pack,workspace,root,free_receipt,callback_receipt):
    from unittest.mock import patch
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
    from tools.stoneage_quest_first_counter_walk import readback
    from tools.stoneage_map_world_desktop import SAVE_KEY
    _disposable_only(app,facade,workspace)
    require(free_receipt==issuer.accepted_free() and callback_receipt["verified"],
            "unaccepted original gate predecessor")
    require(callback_receipt==accepted_callbacks(),"different accepted original callback replay")
    source=bindings(root,free_receipt["configurations"]);all_views=views(root)
    a=Controller(facade,pack,source,{k:all_views[k] for k in ALL_IDS})
    _,registry=a._world();occupancy=dict(registry.objects);saved=facade.save_revision(SAVE_KEY)
    old={tuple(x["key"]):x for x in callback_receipt["observations"]}
    prior_world=diagnostic()
    contacts=[];rows=[];held=[];arrival_replays=[]
    for key,b in source.items():
        c=b["config"];s=b["site"];stand=a.stands(key)
        landing=a._landing(c)
        owner=a._owner(key) is not None
        good=owner and bool(stand) and landing["status"] in LANDING_OK
        contacts.append(dict(key=list(key),position=c["position"],target=c["target"],
            owner_verified=owner,stands=[cells.xyz(p) for p in stand],landing=landing,qualified=good))
        if not good:
            held.append(list(key));continue
        prior_rows={x["case"]:x for x in old[key]["confirmations"]}
        mixed=old[key]["extra_cleanup"]
        tested=False
        for label,lv,bag,want in controls(c):
            initial=fixture(stand[0],lv,bag,all_views)
            visible=world._visible(facade,pack,initial,app.size)
            require(key in visible,"different source gate visibility")
            before=encode_local_runtime_session(initial)
            require(a.open(key,initial,set()) is None,"invisible gate authorized")
            q=a.open(key,initial,visible)
            if not want:
                require(q is None and encode_local_runtime_session(initial)==before
                        and a.pending is None,"original stale-level/missing-ticket bypass copied")
                rows.append(dict(key=list(key),case=label,status="condition_held",
                    before=sorted([k,v] for k,v in bag.items()),after=sorted([k,v] for k,v in bag.items()),
                    removed=[],destination=None,readback=False,prior_save_unchanged=True))
                continue
            expected=native.expected_deletion(c,bag)
            require(type(q) is Quote and q.debits==tuple((i-5,bag[i]) for i in expected)
                    and q.target==tuple(c["target"]),"different modern debit selection")
            if not tested:
                require(a.confirm(key,initial,visible,q,False)==(initial,"cancelled")
                        and a.confirm(key,initial,visible,q,True)==(initial,"stale_or_held"),
                        "cancelled gate replay accepted")
                q=a.open(key,initial,visible)
                changed=replace(initial)
                require(a.confirm(key,changed,visible,q,True)==(changed,"stale_or_held"),
                        "stale session identity accepted")
                tested=True
            q=a.open(key,initial,visible);orig_cell=a._cell
            with patch.object(a,"_cell",side_effect=lambda p:dict(status="occupied_held")
                              if p==MapPosition(*c["target"]) else orig_cell(p)):
                require(a.confirm(key,initial,visible,q,True)==(initial,"warp_held"),
                        "invalid target charged ticket")
            q=a.open(key,initial,visible)
            with patch.object(facade,"read_viewport",side_effect=ValueError("isolated viewport fault")):
                require(a.confirm(key,initial,visible,q,True)==(initial,"transaction_held"),
                        "failed viewport charged ticket")
            q=a.open(key,initial,visible)
            updated,status=a.confirm(key,initial,visible,q,True)
            want_after=sorted([i,v] for i,v in bag.items() if i not in expected)
            require(status=="transferred" and sorted([k,v] for k,v in native_bag(updated).items())==want_after
                    and updated.player_position==MapPosition(*c["target"])
                    and encode_local_runtime_session(initial)==before and a.pending is None
                    and a.confirm(key,initial,visible,q,True)==(initial,"stale_or_held"),
                    "different complete modern gate result")
            if label=="external_and_repeated":
                witness=next(x for x in mixed if x["valid"])
                require([[i,v] for i,v in witness["after"] if i>=5]==want_after,
                        "different original carried cleanup")
            else:
                witness=prior_rows[label]
                require(witness["after"]==want_after and witness["requested"]==c["target"],
                        "different accepted original ordinary success")
            reopened=readback(facade,f"quiz-corridor-{key[1]}-{label}",updated)
            require(reopened==updated and facade.save_revision(SAVE_KEY)==saved
                    and dict(registry.objects)==occupancy,"different temporary gate save")
            if c["kind"]=="entrance":
                proof=a._landing(c)
                arrival_replays.append(dict(key=list(key),case=label,
                                           **arrival_replay(facade,reopened,c,proof)))
                require(facade.save_revision(SAVE_KEY)==saved and dict(registry.objects)==occupancy
                        and facade.continue_game(f"quiz-corridor-{key[1]}-{label}")==updated,
                        "walk reentry changed committed arrival or prior save")
            rows.append(dict(key=list(key),case=label,status=status,
                before=sorted([k,v] for k,v in bag.items()),after=want_after,
                removed=[[i,bag[i]] for i in expected],destination=c["target"],readback=True,
                prior_save_unchanged=True))
    success=sum(r["readback"] for r in rows)
    rejected=sum(r["status"]=="condition_held" for r in rows)
    stable_contacts=[x for x in contacts if x["key"][1] not in ENTRY_KEYS]
    stable_rows=[x for x in rows if x["key"][1] not in ENTRY_KEYS]
    require(stable_contacts==[x for x in prior_world["contacts"] if x["qualified"]]
            and stable_rows==prior_world["rows"],"different six accepted diagnostic settlements")
    for old_contact,new_contact in zip(prior_world["contacts"],contacts,strict=True):
        require(all(old_contact[k]==new_contact[k] for k in
                    ("key","position","target","owner_verified","stands")),
                "different first-run owner/contact identity")
    return dict(verified=len(contacts)==11 and not held and len(rows)==67 and success==48 and rejected==19
                and len(arrival_replays)==30 and dict(registry.objects)==occupancy
                and facade.save_revision(SAVE_KEY)==saved,
        contacts=contacts,held_keys=held,rows=rows,controls=len(rows),
        portal_arrival_replays=arrival_replays,prior_diagnostic_preserved=True,
        temporary_save_readbacks=success,condition_refusals=rejected,
        blocked_landing_protections=success,failed_viewport_protections=success,
        original_unsafe_condition_bypass_copied=False,position_fixture=True,
        production_handler_enabled=False,natural_ticket_obtained=False,natural_route_verified=False,
        event_gate_executed=False,actual_ticket_consumed=False,actual_transfer_executed=False,
        player_save_modified=False,registry_modified=False,private_text_exported=False)
