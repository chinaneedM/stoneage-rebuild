"""Detached event 6 trial from actual event 1 returned saves.

Use real directed modern movement and existing read-only station windows.
Only the original-confirmed request and two-item issue are projected.
No service result, pet, final completion, battle or production handler.
"""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_request_six_roundtrip as route
from tools import stoneage_quest_request_first_approaches as approach
from tools import stoneage_quest_request_first_followup_boundaries as evidence
from tools import stoneage_quest_two_station_walk as shared
from tools import stoneage_quest_one_runtime as one
from tools import stoneage_quest_one_station_walk as birth
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_initialization import SHARD,read
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_local_runtime_core import decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventoryItem,InventorySlot,ItemTemplateId,MapPosition

FLAG="quest:six-trial:active"
REPLIES=(4,1)
ITEM=2414
PROFILES={3:(1822,(1823,1087),(1089,1822)),
          4:(1824,(1825,1087),(1089,1824))}
GUARD=(200,479,507)
STANDS={i:(pos,"q") for i,pos in enumerate(route.STANDS)}


def item_view(root):
    raw=checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"])
    exchange.check_setup(checked(root,"setup.cf",EXPECTED["setup.cf"]))
    rows,count=exchange.parse_items(raw)
    shared.require(len(rows)==count==13252,"different configured item count")
    line,_,body,cells=rows[ITEM]
    shard=json.loads(read(SHARD))
    shared.require(shard["source_itemset_rows_sha256_provenance"]==EXPECTED["data/itemset.txt"][1],
                   "unrelated item index")
    pair,=[r for r in shard["rows"] if r[0]==ITEM]
    pin=sha256(body).hexdigest()
    ix=exchange.INDEX
    nums={k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level")
          if cells[ix[k]].isdigit()}
    name=cells[ix["name"]].decode("cp950","strict").strip()
    shared.require(len(cells)==94 and nums.get("id")==ITEM
                   and set(nums)=={"id","imagenumber","type","level"}
                   and pin==pair[1] and nums["imagenumber"]==pair[3]
                   and not any(cells[ix[k]] for k in ("initfunc","upinums","campile"))
                   and name and name.isprintable(),"unqualified event 6 item row")
    return line,dict(name=name,image_alias=nums["imagenumber"],raw_type=nums["type"],
                     raw_level=nums["level"],source_row_sha256=pin,quest_six_trial=True)


def stage(binding,view,state):
    if one.stage(binding,state)=="completed":
        return "ready"
    if type(state) is not exchange.LocalRuntimeSessionState or FLAG not in state.world_flags:
        return None
    bag=state.player_state.inventory
    zero=InventorySlot(0)
    if zero not in bag:
        return None
    reduced=replace(state,world_flags=state.world_flags-{FLAG},
                    player_state=replace(state.player_state,inventory={zero:bag[zero]}))
    if one.stage(binding,reduced)!="completed":
        return None
    if set(bag)=={zero}:
        return "active"
    if set(bag)!={InventorySlot(i) for i in range(3)}:
        return None
    for i in (1,2):
        slot=InventorySlot(i)
        unit=bag[slot]
        if (unit.slot!=slot or type(unit.template_id.value) is not int or
                unit.template_id.value!=ITEM or dict(unit.view)!=dict(view)):
            return None
    return "carrying"


def transition(binding,view,state,number,replies):
    if (type(number) is not int or number not in STANDS or type(replies) is not tuple
            or any(type(v) is not int for v in replies) or replies!=REPLIES
            or stage(binding,view,state)!=("ready" if number==0 else "active")
            or state.player_position!=MapPosition(*STANDS[number][0])):
        return None
    before=shared.encode(state)
    player=clone_transaction_state(state.player_state)
    flags=state.world_flags|{FLAG}
    if number==1:
        shared.require(set(player.inventory)=={InventorySlot(0)},"unexpected issue inventory")
        for n in (1,2):
            slot=InventorySlot(n)
            player.inventory[slot]=InventoryItem(slot,ItemTemplateId(ITEM),dict(view))
    result=replace(state,player_state=player,world_flags=flags)
    shared.require(stage(binding,view,result)==("active" if number==0 else "carrying")
                   and decode_local_runtime_session(shared.encode(result))==result
                   and shared.encode(state)==before
                   and replace(result,world_flags=state.world_flags,
                               player_state=replace(player,inventory=state.player_state.inventory))==state,
                   "unexpected trial state change")
    return result


def offer_ready(binding,view,state):
    # No successor is produced by the final service boundary.
    return stage(binding,view,state)=="carrying" and state.player_position==MapPosition(*route.STANDS[0])


def source_check(root):
    rows,actors,edges,sites=route._sources()
    route._check_files(root,rows,actors,edges)
    cat=shared.reference.frozen_catalogue()
    people,sections={},{}
    for i,path in enumerate(route.PATHS):
        key=route.EVENT,i
        row=rows[key]
        link,=[r for r in cat["source_creation_references"] if
               (r["create_source_path"],r["create_brace_ordinal"])==key]
        shared.require(link["original_script_path"]==path and
                       list(sites[i]["site"])==[row[5],*row[7][:2]],"station binding changed")
        people[i]=exchange.Site(key,link["create_source_sha"],row[4],row[5],*row[7][:2],row[6])
        sections[i]=tuple((b["script_block_ordinal"]+1,b["raw_type"],b["source_type_line"])
                          for b in cat["source_event_blocks"] if b["script_path"]==path)
    obs=evidence.report()
    take,issue=obs["observations"]["6"],obs["observations"]["grant"]
    shared.require(take["replies"]==list(REPLIES) and take["post"]==[[[5,2427]],[6],[1],1,20]
                   and issue["replies"]==list(REPLIES) and issue["post"]==evidence.FULL
                   and obs["offer"][-1][3]==evidence.service.PET,
                   "unmatched source transition or service boundary")
    approaches=approach.report()["routes"]
    rounds=route.report()["routes"]
    return people,sections,approaches,rounds


def verify(app,facade,pack,workspace,npc):
    shared._disposable_only(app,facade,workspace)
    root=Path(npc).resolve().parent.parent
    binding=getattr(pack.quest_exchange_transactions,"one",None)
    shared.require(binding is not None and len(facade.coordinator.topology.maps)==1067,
                   "missing event 1 combined binding")
    people,sections,approaches,rounds=source_check(root)
    line,raw_view=item_view(root)
    view=MappingProxyType(raw_view)
    exclusions=tuple((s.floor,s.x,s.y) for s in people.values())+(GUARD,)
    parent_slots={home:f"quest-one-journey-return-{home}" for home in PROFILES}
    protected={shared.SAVE_KEY:facade.save_revision(shared.SAVE_KEY),
               **{k:facade.save_revision(k) for k in parent_slots.values()}}
    shared.require(all(protected[k] is not None for k in parent_slots.values()),
                   "missing accepted event 1 return save")
    receipts=[]
    for home,(entry,out,back) in PROFILES.items():
        state=facade.continue_game(parent_slots[home])
        parent=shared.encode(state)
        shared.require(state.player_position==MapPosition(*birth.STARTS[home])
                       and state.hometown_ordinal==home and stage(binding,view,state)=="ready",
                       "unqualified event 1 returned actor")
        plan,=[r for r in approaches if r["birth"]==home and r["number"]==6 and r["entry"]==entry]
        shared.require(plan["complete"] and plan["start"]==list(birth.STARTS[home])
                       and plan["stand"]==list(route.STANDS[0]),"changed event 6 approach")
        legs,slots,refusals=[],{},0
        for number,refs in ((0,tuple(plan["placements"])),(1,out),(0,back)):
            if refs in (out,back):
                row,=[r for r in rounds if r["placements"]==list(refs)]
                shared.require(row["complete"] and row["stand"]==list(route.STANDS[number])
                               and row["start"]==shared.point(state.player_position),
                               "changed event 6 ordinary leg")
            state,lengths=shared.walk_route(facade,state,refs,route.STANDS[number],exclusions)
            legs.append(dict(placements=list(refs),steps=sum(lengths)))
            shared._visit(app,facade,pack,state,number,people[number],
                          stands=STANDS,sections=sections[number])
            if refs!=back:
                before=shared.encode(state)
                for replies in ((),(4,),(1,),(8,),(1,4),(4,True)):
                    shared.require(transition(binding,view,state,number,replies) is None,
                                   "invalid reply accepted")
                    refusals+=1
                wrong=replace(state,player_position=MapPosition(people[number].floor,people[number].x,people[number].y))
                shared.require(transition(binding,view,wrong,number,REPLIES) is None,
                               "wrong station accepted")
                refusals+=1
                successor=transition(binding,view,state,number,REPLIES)
                shared.require(successor is not None and shared.encode(state)==before,
                               "missing detached successor")
                state=successor
                shared.require(transition(binding,view,state,number,REPLIES) is None,"repeat accepted")
                refusals+=1
            else:
                shared.require(offer_ready(binding,view,state),"service offer missing")
                shared.require(all(transition(binding,view,state,i,REPLIES) is None for i in STANDS),
                               "terminal trial accepted")
                refusals+=2
            slot=f"quest-six-trial-{home}-{len(legs)}"
            shared._disposable_only(app,facade,workspace)
            state=shared.readback(facade,slot,state)
            slots[slot]=facade.save_revision(slot)
        shared.require(offer_ready(binding,view,state) and len(slots)==3
                       and shared.encode(facade.continue_game(parent_slots[home]))==parent
                       and all(facade.save_revision(k)==v for k,v in {**slots,**protected}.items()),
                       "event 6 saved predecessor or boundary changed")
        shared._visit(app,facade,pack,state,0,people[0],stands=STANDS,sections=sections[0])
        receipts.append(dict(birth=home,legs=legs,steps=sum(r["steps"] for r in legs),
                             saved=3,readonly_contacts=4,requests=1,item_issues=1,
                             items=[state.player_state.inventory[InventorySlot(i)].template_id.value for i in range(3)],
                             prior_completed=True,six_active=True,refusals=refusals))
    return dict(rows=receipts,item_source=dict(id=ITEM,line=line,**{k:v for k,v in raw_view.items() if k!="name"}),
                modern_projection=True,production_handler_enabled=False,actual_original_ui=False,
                original_service_return=False,service_boundary_only=True,position_substitutions=0,
                native_pet_created=False,quest_six_completed=False,battle_run=False,user_save_modified=False)
