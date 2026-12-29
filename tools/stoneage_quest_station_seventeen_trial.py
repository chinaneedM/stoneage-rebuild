"""Actual modern path to event 17 material gate, with a detached request.

Start from the real prior event 1 return saves. Use ordinary directed
movement, source-bound 2505 display metadata and a single observed request.
Do not create the three absent materials, run encounters, execute WarpMan
or claim completion.
"""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_request_seventeen_approach as route
from tools import stoneage_quest_request_seventeen_sources as materials
from tools import stoneage_quest_request_first_approaches as approach
from tools import stoneage_quest_request_first_followup_boundaries as evidence
from tools import stoneage_quest_two_station_walk as shared
from tools import stoneage_quest_one_runtime as one
from tools import stoneage_quest_one_station_walk as birth
from tools import stoneage_quest_exchange_runtime as exchange
from tools import stoneage_character_npc_warp_reference as warp
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_local_runtime_core import decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventoryItem,InventorySlot,ItemTemplateId,MapPosition

ITEM=2505
MISSING=(2457,2458,2459)
FLAG="quest:seventeen-trial:active"
REPLIES=(4,1)
GUARD=(200,479,507)
STANDS={0:(route.START,"e")}


def item_view(root):
    raw=checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"])
    exchange.check_setup(checked(root,"setup.cf",EXPECTED["setup.cf"]))
    rows,count=exchange.parse_items(raw)
    shared.require(len(rows)==count==13252,"changed configured item count")
    line,_,body,cells=rows[ITEM]
    pin=dict(materials._definitions())[ITEM]
    ix=exchange.INDEX
    nums={k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level")
          if cells[ix[k]].isdigit()}
    name=cells[ix["name"]].decode("cp950","strict").strip()
    shared.require(len(cells)==94 and nums.get("id")==ITEM and
                   set(nums)=={"id","imagenumber","type","level"} and
                   pin==sha256(body).hexdigest() and
                   not any(cells[ix[k]] for k in ("initfunc","upinums","campile")) and
                   name and name.isprintable(),"unqualified event17 item metadata")
    return line,dict(name=name,image_alias=nums["imagenumber"],raw_type=nums["type"],
                     raw_level=nums["level"],source_row_sha256=pin,quest_seventeen_trial=True)


def stage(binding,view,state):
    if one.stage(binding,state)=="completed":
        return "ready"
    if type(state) is not exchange.LocalRuntimeSessionState or FLAG not in state.world_flags:
        return None
    bag=state.player_state.inventory
    zero,one_slot=InventorySlot(0),InventorySlot(1)
    if set(bag)!={zero,one_slot}:
        return None
    unit=bag[one_slot]
    if (unit.slot!=one_slot or type(unit.template_id.value) is not int
            or unit.template_id.value!=ITEM or dict(unit.view)!=dict(view)):
        return None
    reduced=replace(state,world_flags=state.world_flags-{FLAG},
                    player_state=replace(state.player_state,inventory={zero:bag[zero]}))
    return "active" if one.stage(binding,reduced)=="completed" else None


def request(binding,view,state,replies):
    if (type(replies) is not tuple or any(type(v) is not int for v in replies)
            or replies!=REPLIES or stage(binding,view,state)!="ready"
            or state.player_position!=MapPosition(*route.START)):
        return None
    before=shared.encode(state)
    player=clone_transaction_state(state.player_state)
    slot=InventorySlot(1)
    shared.require(slot not in player.inventory,"occupied request reward slot")
    player.inventory[slot]=InventoryItem(slot,ItemTemplateId(ITEM),dict(view))
    successor=replace(state,world_flags=state.world_flags|{FLAG},player_state=player)
    shared.require(stage(binding,view,successor)=="active"
                   and shared.encode(state)==before
                   and decode_local_runtime_session(shared.encode(successor))==successor
                   and replace(successor,world_flags=state.world_flags,
                               player_state=replace(player,inventory=state.player_state.inventory))==state,
                   "request altered unrelated state")
    return successor


def gate_missing(binding,view,state):
    if stage(binding,view,state)!="active" or state.player_position!=MapPosition(*route.STAND):
        return None
    held={u.template_id.value for u in state.player_state.inventory.values()}
    return tuple(n for n in MISSING if n not in held)


def source_check(root):
    rows,actors,edges,gate=route._sources()
    route._check_files(root,(rows,actors,edges,gate))
    refs={p:(size,sha) for p,size,sha,*_ in materials.read(materials.NPC)["source_files"]}
    raw=checked(root,"data/npc/"+materials.GATE,refs[materials.GATE])
    shared.require(raw.splitlines()[:3]==[b"WARP:20807,13,35",
                b"FREE:ITEM=2457&ITEM=2458&ITEM=2459",b"MONEY:-1"],
                "different original material gate")
    cat=shared.reference.frozen_catalogue()
    key,script=approach.SITES[17][:2]
    row=rows[key]
    link,=[r for r in cat["source_creation_references"] if
           (r["create_source_path"],r["create_brace_ordinal"])==key]
    shared.require(link["original_script_path"]==script and
                   [row[5],*row[7][:2]]==list((route.START[0],route.START[1]+1,route.START[2])),
                   "different original request actor")
    person=exchange.Site(key,link["create_source_sha"],row[4],row[5],*row[7][:2],row[6])
    sections=tuple((b["script_block_ordinal"]+1,b["raw_type"],b["source_type_line"])
                   for b in cat["source_event_blocks"] if b["script_path"]==script)
    g=rows[route.GATE]
    gate_site=exchange.Site(route.GATE,refs[route.GATE[0]][1],g[4],g[5],*g[7][:2],g[6])
    obs=evidence.report()["observations"]["17"]
    shared.require(obs["replies"]==list(REPLIES) and obs["post"]==[[[5,2427],[6,2505]],[17],[1],1,20],
                   "different original request receipt")
    report=route.report()
    shared.require(report["route"]["complete"] and report["route"]["placements"]==list(route.REFS)
                   and report["gate"]==list(gate["source"]),"different original route")
    return person,sections,gate_site,gate,approach.report()["routes"],report["route"]


def gate_reference(app,facade,pack,state,site,gate):
    pos=MapPosition(site.floor,site.x,site.y)
    reg=facade.coordinator.occupancy_registry
    actor=exchange._live_object(pack.live_gate,site)
    present=actor is not None and actor in reg.query(pos).objects
    shared.require(facade.coordinator.topology.active_warp_at(pos) is None,
                   "unqualified ordinary warp on material gate")
    row=pack.warps.get(site.key)
    if row is None or not present:
        return dict(source_actor_present=present,readonly_window=False,service_dispatched=False)
    shared.require((row["floor"],row["x"],row["y"])==tuple(gate["source"])
                   and all(row.get(k) is None for k in ("paid_return_site","level_route","multiplier_route"))
                   and not row.get("wallet117_reference"),"unexpected material gate executable route")
    before=shared.encode(state)
    shared._frame(app,pack,state,site.key,warp=True)
    win,text=warp.show_warp(app.root,row)
    try:
        shared.require(str(text.cget("state"))=="disabled" and
                       text.get("1.0","end-1c")==warp.warp_text(row),
                       "material gate reference changed")
    finally:
        win.destroy()
    shared.require(app.session is state and shared.encode(state)==before and not app.dirty,
                   "material gate reference mutated state")
    return dict(source_actor_present=True,readonly_window=True,service_dispatched=False)


def verify(app,facade,pack,workspace,npc):
    shared._disposable_only(app,facade,workspace)
    root=Path(npc).resolve().parent.parent
    binding=getattr(pack.quest_exchange_transactions,"one",None)
    shared.require(binding is not None and len(facade.coordinator.topology.maps)==1067,
                   "missing accepted event1 runtime")
    site,sections,gate_site,gate,approaches,inside=source_check(root)
    line,raw_view=item_view(root)
    view=MappingProxyType(raw_view)
    exclusions=((site.floor,site.x,site.y),tuple(gate["source"]),GUARD)
    parent_slots={home:f"quest-one-journey-return-{home}" for home in (3,4)}
    protected={shared.SAVE_KEY:facade.save_revision(shared.SAVE_KEY),
               **{k:facade.save_revision(k) for k in parent_slots.values()}}
    shared.require(all(protected[k] is not None for k in parent_slots.values()),
                   "missing returned event1 saves")
    rows=[]
    for home in (3,4):
        origin=facade.continue_game(parent_slots[home])
        before=shared.encode(origin)
        shared.require(origin.player_position==MapPosition(*birth.STARTS[home])
                       and stage(binding,view,origin)=="ready","invalid returned actor")
        plan,=[p for p in approaches if p["birth"]==home and p["number"]==17]
        shared.require(plan["complete"] and plan["start"]==list(birth.STARTS[home])
                       and plan["stand"]==list(route.START),"changed request route")
        at,lengths=shared.walk_route(facade,origin,plan["placements"],route.START,exclusions)
        shared._visit(app,facade,pack,at,0,site,stands=STANDS,sections=sections)
        before_request=shared.encode(at)
        for replies in ((),(4,),(1,),(8,),(1,4),(4,True)):
            shared.require(request(binding,view,at,replies) is None,"wrong reply accepted")
        wrong=replace(at,player_position=MapPosition(site.floor,site.x,site.y))
        shared.require(request(binding,view,wrong,REPLIES) is None,"wrong stand accepted")
        active=request(binding,view,at,REPLIES)
        shared.require(active is not None and shared.encode(at)==before_request
                       and request(binding,view,active,REPLIES) is None,"changed detached request")
        issue_slot=f"quest-seventeen-trial-{home}-request"
        active=shared.readback(facade,issue_slot,active)
        issue_revision=facade.save_revision(issue_slot)
        shared.require(stage(binding,view,active)=="active" and gate_missing(binding,view,active) is None,
                       "request save mismatch")
        end,inner=shared.walk_route(facade,active,inside["placements"],route.STAND,exclusions)
        stop_slot=f"quest-seventeen-trial-{home}-gate"
        end=shared.readback(facade,stop_slot,end)
        shared.require(gate_missing(binding,view,end)==MISSING and
                       request(binding,view,end,REPLIES) is None and
                       shared.encode(facade.continue_game(parent_slots[home]))==before and
                       facade.save_revision(issue_slot)==issue_revision and
                       all(facade.save_revision(k)==v for k,v in protected.items()),
                       "missing material or changed prior save")
        gate_observation=gate_reference(app,facade,pack,end,gate_site,gate)
        rows.append(dict(birth=home,approach_steps=sum(lengths),inside_steps=sum(inner),
                         total_steps=sum(lengths)+sum(inner),placements=[*plan["placements"],*inside["placements"]],
                         stand=list(route.STAND),items=[2427,2505],missing=list(MISSING),
                         request_readonly_contacts=1,readbacks=2,refusals=9,**gate_observation))
    return dict(rows=rows,item_source=dict(id=ITEM,line=line,**{k:v for k,v in raw_view.items() if k!="name"}),
                modern_projection=True,position_substitutions=0,actual_drop=False,
                material_obtained=False,battle_run=False,gate_passed=False,service_executed=False,
                production_handler_enabled=False,quest_seventeen_completed=False,user_save_modified=False)
