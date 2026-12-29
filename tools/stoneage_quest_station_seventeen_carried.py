"""Continue the accepted 1/6/7/8 carried state into request17.

The same original callback history is recreated with synthetic slot/factory
services. Compare fresh and carried work. Separate actual modern movement
and detached transaction from original execution; no missing material, warp
service, battle, pet grant, or production task handler.
"""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_station_seven_eight_trial as carried
from tools import stoneage_quest_station_seventeen_trial as seventeen
from tools import stoneage_quest_request_first_followup_boundaries as prior
from tools import stoneage_quest_request_first_approaches as approach
from tools import stoneage_quest_two_station_walk as shared
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_audit import read,NPC,indexed
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_probe import talk,compact
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_local_runtime_core import decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,ItemTemplateId,MapPosition

ORIGIN=(20401,14,11)
ITEM=2505
FLAG="quest:seventeen-carried-trial:active"
REFS={3:(1823,1784,1789,1179),4:(1825,1784,1789,1179)}
REQUEST=approach.SITES[17][1]
BASE=carried.expected(5)
AFTER=[[*BASE[0],[9,2505]],[6,17],[1,7,8],1,20]


def original(root,receipt):
    plan=carried.routes.replay_steps("transfer")
    results=[]
    for fresh in (False,True):
        p,scripts,bag,work=prior.prior._finish(root,[prior.PATHS[61],prior.PATHS[62],
            *(s["path"] for s in plan),REQUEST],prior.prior.first.load_report(),
            prior._IssueProbe,{1,6,7,8,17})
        p.roster=()
        for name in (prior.PATHS[61],prior.PATHS[62]):
            _,bag,work=talk(p,scripts[name],bag,work,decline=True)
        shared.require(p.state(bag)==carried.expected(0),"changed carried input")
        rows=[]
        for step in plan:
            trace,bag,work=talk(p,scripts[step["path"]],bag,work,decline=True)
            rows.append(compact(trace))
        shared.require(carried.compare_original(rows,plan) and rows==receipt["rows"] and p.state(bag)==BASE,
                       "different accepted original chain")
        trace,bag,work=talk(p,scripts[REQUEST],bag,{} if fresh else work,decline=True)
        row=compact(trace)
        shared.require(row["selected"][0]==[1,1] and row["replies"]==[4,1] and row["decline"]
                       and row["stop"]=="return" and row["post"]==AFTER
                       and row["requested"]==[2505] and row["inserted"]==[9] and row["cleared"]==[],
                       "changed carried event17 request")
        results.append(row)
    shared.require(results[0]==results[1],"event17 work dependency")
    return dict(before=BASE,after=AFTER,original_request=results[0],fresh_equal=True,
                prior_chain_sha256=receipt["receipt_sha256"],receipt_sha256=digest(results),
                original_live_session=False,pet_created=False)


def legs(edges,refs):
    point=ORIGIN
    result=[]
    for ref in refs:
        e=edges[ref]
        shared.require(type(ref) is int and e.ref==ref and not e.condition
                       and e.source[0]==point[0] and e.source!=point,
                       "different ordinary route")
        result.append((point,e.source,ref,e.destination))
        point=e.destination
    stop=seventeen.route.START
    shared.require(point[0]==stop[0] and point!=stop,"wrong final arrival")
    return [*result,(point,stop,None,None)]


def source(root):
    actors,edges,sites=approach._sources()
    pins={r[0]:tuple(r[1:3]) for r in read(NPC)["source_files"]}
    rows=indexed(read(NPC)["create_rows"])
    cache={}
    for ref in sorted({r for rr in REFS.values() for r in rr}):
        e=edges[ref]
        matches=[]
        for key in actors[e.source]:
            row=rows[key]
            if row[11]!="npcgen_warp":
                continue
            name=key[0]
            if name not in cache:
                raw=checked(root,"data/npc/"+name,pins[name])
                cache[name]=(raw,list(iter_blocks(root/"data/npc"/name)))
            raw,blocks=cache[name]
            fields=dict(blocks[key[1]])
            shared.require(sha256(raw[row[2]:row[3]]).hexdigest()==row[4]
                           and fields[b"time"]==b"0" and fields[b"createnum"]==b"1",
                           "changed original source placement")
            if fields[b"enemy"]==("npcgen_warp|"+"|".join(map(str,e.destination))).encode():
                matches.append(key)
        shared.require(len(matches)==1,"ambiguous source edge")
    plan={home:legs(edges,rr) for home,rr in REFS.items()}
    unique=list(dict.fromkeys(leg for rr in plan.values() for leg in rr))
    samples=approach._measure(root,actors,edges,unique)
    measured=dict(zip(unique,samples,strict=True))
    return {home:[dict(start=list(s),stop=list(t),placement=ref,landing=list(dst) if dst else None,
                      diagonal_steps=measured[s,t,ref,dst][0][0],cardinal_steps=measured[s,t,ref,dst][1][0],
                      source_sha256=digest(measured[s,t,ref,dst]))
                  for s,t,ref,dst in rr] for home,rr in plan.items()}


def stage(binding,pass_view,views,view,state):
    if carried.stage(binding,pass_view,views,state)==5:
        return "ready"
    if FLAG not in state.world_flags or set(state.player_state.inventory)!={InventorySlot(i) for i in range(5)}:
        return None
    bag=state.player_state.inventory
    slot=InventorySlot(4)
    unit=bag[slot]
    if (type(unit) is not InventoryItem or unit.slot!=slot or type(unit.template_id.value) is not int
            or unit.template_id.value!=ITEM or dict(unit.view)!=dict(view)):
        return None
    reduced=replace(state,world_flags=state.world_flags-{FLAG},
                    player_state=replace(state.player_state,inventory={k:v for k,v in bag.items() if k!=slot}))
    return "active" if carried.stage(binding,pass_view,views,reduced)==5 else None


def request(binding,pass_view,views,view,state,replies):
    if (type(replies) is not tuple or any(type(n) is not int for n in replies) or replies!=(4,1)
            or stage(binding,pass_view,views,view,state)!="ready"
            or state.player_position!=MapPosition(*seventeen.route.START)):
        return None
    before=shared.encode(state)
    player=clone_transaction_state(state.player_state)
    slot=InventorySlot(4)
    shared.require(slot not in player.inventory,"occupied exact credit slot")
    player.inventory[slot]=InventoryItem(slot,ItemTemplateId(ITEM),dict(view))
    result=replace(state,world_flags=state.world_flags|{FLAG},player_state=player)
    shared.require(stage(binding,pass_view,views,view,result)=="active"
                   and shared.encode(state)==before
                   and decode_local_runtime_session(shared.encode(result))==result
                   and replace(result,world_flags=state.world_flags,
                               player_state=replace(player,inventory=state.player_state.inventory))==state,
                   "changed carried request")
    return result


def verify(app,facade,pack,workspace,npc,receipt):
    shared._disposable_only(app,facade,workspace)
    root=Path(npc).resolve().parent.parent
    observed=original(root,receipt)
    route_evidence=source(root)
    binding=pack.quest_exchange_transactions.one
    views,_=carried.item_views(root)
    _,pass_view=carried.six.item_view(root)
    _,view=seventeen.item_view(root)
    person,sections,gate_site,gate,_,inside=seventeen.source_check(root)
    exclusions=tuple(carried.source_walk._avoid(carried.source_walk._geometry()))+(
        (person.floor,person.x,person.y),tuple(gate["source"]),seventeen.GUARD)
    parents={home:f"quest-seven-eight-trial-{home}-4" for home in (3,4)}
    protected={shared.SAVE_KEY:facade.save_revision(shared.SAVE_KEY),
               **{k:facade.save_revision(k) for k in parents.values()}}
    shared.require(all(protected[k] is not None for k in parents.values()),"missing actual prior readback")
    rows=[]
    for home,slot in parents.items():
        state=facade.continue_game(slot)
        origin=shared.encode(state)
        shared.require(state.player_position==MapPosition(*ORIGIN)
                       and stage(binding,pass_view,views,view,state)=="ready","different actual prior route")
        at,lengths=shared.walk_route(facade,state,REFS[home],seventeen.route.START,exclusions)
        shared._visit(app,facade,pack,at,0,person,stands=seventeen.STANDS,sections=sections)
        before=shared.encode(at)
        for replies in ((),(4,),(1,),(8,),(1,4),(4,True)):
            shared.require(request(binding,pass_view,views,view,at,replies) is None,"unqualified request")
        wrong=replace(at,player_position=MapPosition(person.floor,person.x,person.y))
        shared.require(request(binding,pass_view,views,view,wrong,(4,1)) is None,"wrong request stand")
        result=request(binding,pass_view,views,view,at,(4,1))
        shared.require(result is not None and shared.encode(at)==before
                       and request(binding,pass_view,views,view,result,(4,1)) is None,"repeat request")
        key=f"quest-seventeen-carried-{home}-request"
        result=shared.readback(facade,key,result)
        revision=facade.save_revision(key)
        at,inner=shared.walk_route(facade,result,inside["placements"],seventeen.route.STAND,exclusions)
        at=shared.readback(facade,f"quest-seventeen-carried-{home}-gate",at)
        held={u.template_id.value for u in at.player_state.inventory.values()}
        observation=seventeen.gate_reference(app,facade,pack,at,gate_site,gate)
        shared.require(stage(binding,pass_view,views,view,at)=="active"
                       and held.isdisjoint(seventeen.MISSING)
                       and request(binding,pass_view,views,view,at,(4,1)) is None
                       and all(observation[k] for k in ("source_actor_present","readonly_window"))
                       and not observation["service_dispatched"]
                       and shared.encode(facade.continue_game(slot))==origin
                       and facade.save_revision(key)==revision
                       and all(facade.save_revision(k)==v for k,v in protected.items()),
                       "material gate or prior save changed")
        rows.append(dict(birth=home,approach_steps=sum(lengths),inside_steps=sum(inner),
                         total_steps=sum(lengths)+sum(inner),placements=[*REFS[home],*inside["placements"]],
                         items=[at.player_state.inventory[InventorySlot(i)].template_id.value for i in range(5)],
                         active=[6,17],completed=[1,7,8],refusals=9,readbacks=2,**observation))
    return dict(rows=rows,source_callback=observed,source_route=route_evidence,
                position_substitutions=0,actual_drop=False,material_obtained=False,
                actual_pet_created=False,battle_run=False,gate_passed=False,
                production_handler_enabled=False,user_save_modified=False)
