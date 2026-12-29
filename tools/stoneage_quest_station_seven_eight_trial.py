"""Carry the actual event-6 pre-reward items through event 7/8.

Original callbacks first; detached modern transactions only on exact measured
states. No pet reward, no supplied 2414, no new warp or production handler.
"""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_first_followup_boundaries as prior
from tools import stoneage_quest_request_transfer as transfer
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_walk as source_walk
from tools import stoneage_quest_station_six_trial as six
from tools import stoneage_quest_two_station_walk as shared
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_request_probe import talk,compact
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_local_runtime_core import decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot,ItemTemplateId,InventoryItem,MapPosition

BASE_IDS=(2427,2414,2414)
SUFFIXES=((),(2425,),(2425,2424),(),(2426,),(1206,))
NOW=((),(7,),(7,),(),(8,),())
END=((),(),(),(7,),(7,),(7,8))
FLAGS=frozenset(f"quest:seven-eight-trial:{kind}:{n}" for kind in ("now","end") for n in (7,8))
REPLIES=(4,1)
POSES=("q","Up","e","Right","c","Down","z","Left")
NEW_IDS=(2424,2425,2426,1206)


def expected(index):
    shared.require(type(index) is int and 0<=index<6,"invalid transfer phase")
    return [[list(v) for v in enumerate((*BASE_IDS,*SUFFIXES[index]),5)],
            [6,*NOW[index]],[1,*END[index]],1,20]


def flags(index):
    return frozenset(f"quest:seven-eight-trial:{kind}:{n}"
                     for kind,ids in (("now",NOW[index]),("end",END[index])) for n in ids)


def compare_original(rows,plan):
    shared.require(len(rows)==len(plan)==5,"incomplete carried transfer")
    for i,(row,step) in enumerate(zip(rows,plan,strict=True)):
        shared.require(row["post"]==expected(i+1) and row["stop"]=="return"
                       and row["selected"][0]==[step["ordinal"],1]
                       and row["replies"]==list(REPLIES) and row["decline"]
                       and row["cleared"]==([8,9] if i==2 else [8] if i==4 else [])
                       and row["requested"]==([2425],[2424],[],[2426],[1206])[i]
                       and row["inserted"]==([8],[9],[],[8],[8])[i],
                       "original carried transfer differs: "+str(i))
    return True


def original(root):
    plan=routes.replay_steps("transfer")
    transfer._originals(root)
    paths=[prior.PATHS[61],prior.PATHS[62],*(step["path"] for step in plan)]
    batches={}
    for fresh in (False,True):
        p,scripts,bag,work=prior.prior._finish(root,paths,prior.prior.first.load_report(),
                                            prior._IssueProbe,{1,6,7,8})
        p.roster=()
        take,bag,work=talk(p,scripts[prior.PATHS[61]],bag,work,decline=True)
        issue,bag,work=talk(p,scripts[prior.PATHS[62]],bag,work,decline=True)
        reference=prior.report()["observations"]
        shared.require(compact(take)==reference["6"] and compact(issue)==reference["grant"]
                       and p.state(bag)==expected(0),"different event6 carried origin")
        rows=[]
        for step in plan:
            trace,bag,work=talk(p,scripts[step["path"]],bag,{} if fresh else work,decline=True)
            rows.append(compact(trace))
        # Do not turn a changed callback result into a projected state.
        compare_original(rows,plan)
        batches["fresh" if fresh else "carried"]=rows
    shared.require(batches["fresh"]==batches["carried"],"carried work dependency")
    return dict(predecessor=expected(0),rows=batches["carried"],fresh_equal=True,
                original_callback_chain=True,source_table_verified=True,
                pet_service_executed=False,actual_pet_created=False,
                original_live_session=False,receipt_sha256=digest(batches))


def item_views(root):
    raw=checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"])
    exchange.check_setup(checked(root,"setup.cf",EXPECTED["setup.cf"]))
    rows,count=exchange.parse_items(raw)
    shared.require(len(rows)==count==13252,"different configured item count")
    report=_report("13")
    refs={r["item_id"]:next(v for v in r["original_rows"] if v["source_table"]=="itemset.txt")
          for r in report["item_source_evidence"]}
    result={}
    numeric=[]
    for n in NEW_IDS:
        line,_,body,cells=rows[n]
        pin=sha256(body).hexdigest()
        ix=exchange.INDEX
        nums={k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level")
              if cells[ix[k]].isdigit()}
        name=cells[ix["name"]].decode("cp950","strict").strip()
        shared.require(refs[n]["source_row_1based"]==line and
                       refs[n]["original_line_without_newline_sha256"]==pin
                       and len(cells)==94 and nums.get("id")==n and
                       set(nums)=={"id","imagenumber","type","level"} and
                       not any(cells[ix[k]] for k in ("initfunc","upinums","campile"))
                       and name and name.isprintable(),"unqualified transfer item")
        result[n]=dict(name=name,image_alias=nums["imagenumber"],raw_type=nums["type"],
                      raw_level=nums["level"],source_row_sha256=pin,quest_seven_eight_trial=True)
        numeric.append(dict(id=n,line=line,**{k:v for k,v in result[n].items() if k!="name"}))
    return result,numeric


def stage(binding,pass_view,views,state):
    if type(state) is not exchange.LocalRuntimeSessionState:
        return None
    bag=state.player_state.inventory
    base={InventorySlot(i):bag[InventorySlot(i)] for i in range(3) if InventorySlot(i) in bag}
    reduced=replace(state,world_flags=state.world_flags-FLAGS,
                    player_state=replace(state.player_state,inventory=base))
    if six.stage(binding,pass_view,reduced)!="carrying":
        return None
    for index,suffix in enumerate(SUFFIXES):
        if state.world_flags&FLAGS!=flags(index) or set(bag)!={InventorySlot(i) for i in range(3+len(suffix))}:
            continue
        if all((u:=bag[InventorySlot(i)]).slot==InventorySlot(i)
                and type(u.template_id.value) is int and u.template_id.value==n
                and dict(u.view)==dict(views[n]) for i,n in enumerate(suffix,3)):
            return index
    return None


def transition(binding,pass_view,views,state,index,stand,replies):
    if (type(index) is not int or index not in range(5) or type(replies) is not tuple
            or any(type(v) is not int for v in replies) or replies!=REPLIES
            or state.player_position!=MapPosition(*stand)
            or stage(binding,pass_view,views,state)!=index):
        return None
    before=shared.encode(state)
    player=clone_transaction_state(state.player_state)
    # Preserve all actual upstream item instances. Only the exact carried
    # original slots at positions >=3 are changed by the projected action.
    if index in (2,4):
        for i in range(3,3+len(SUFFIXES[index])):
            del player.inventory[InventorySlot(i)]
    if index in (0,1,3,4):
        slot=InventorySlot(4 if index==1 else 3)
        n=SUFFIXES[index+1][-1]
        shared.require(slot not in player.inventory,"occupied exact reward slot")
        player.inventory[slot]=InventoryItem(slot,ItemTemplateId(n),dict(views[n]))
    result=replace(state,player_state=player,world_flags=(state.world_flags-FLAGS)|flags(index+1))
    shared.require(stage(binding,pass_view,views,result)==index+1
                   and decode_local_runtime_session(shared.encode(result))==result
                   and shared.encode(state)==before
                   and all(player.inventory[InventorySlot(i)]==state.player_state.inventory[InventorySlot(i)]
                           for i in range(3))
                   and replace(result,world_flags=state.world_flags,
                               player_state=replace(player,inventory=state.player_state.inventory))==state,
                   "unexpected transfer mutation")
    return result


def geometry(root):
    plan=routes.replay_steps("transfer")
    scope=transfer.source_scope()
    maps,warps=source_walk._maps(root),source_walk._geometry()
    occupied=source_walk._avoid(warps)
    source_walk._facing()
    cat=shared.reference.frozen_catalogue()
    data=prior.read(prior.NPC)
    create_sha,=[row[2] for row in data["source_files"] if row[0]==transfer.CREATE]
    actors={(row[0],row[1]):row for row in data["create_rows"]}
    sites,sections={},{}
    for step in plan:
        key=step["key"]
        row=actors[key]
        point=tuple(step["site"])
        shared.require(row[5]==point[0] and row[7]==list(point[1:])*2
                       and point in occupied and step["path"] in transfer.PATHS.values(),
                       "different transfer station")
        sites[key]=exchange.Site(key,create_sha,row[4],row[5],*row[7][:2],row[6])
        sections[key]=tuple((b["script_block_ordinal"]+1,b["raw_type"],b["source_type_line"])
                            for b in cat["source_event_blocks"] if b["script_path"]==step["path"])
    start=six.route.STANDS[0]
    legs=[]
    for i,step in enumerate(plan):
        site=tuple(step["site"])
        if i==3:
            shared.require(site==tuple(plan[i-1]["site"]),"unexpected same-site request")
            stand,facing,moves=tuple(legs[-1]["stand"]),legs[-1]["facing"],[]
        else:
            stand,facing,moves=source_walk._search(maps,warps,occupied,start,site,diagonal=True)
            source_walk._replay(maps,warps,occupied,start,site,stand,facing,moves,True)
        refs=[v[3] for v in moves if v[3] is not None]
        legs.append(dict(start=list(start),stand=list(stand),facing=facing,placements=refs,
                         source_steps=len(moves),source_sha256=digest(moves)))
        start=stand
    return plan,sites,sections,legs,occupied


def verify(app,facade,pack,workspace,npc):
    shared._disposable_only(app,facade,workspace)
    root=Path(npc).resolve().parent.parent
    evidence=original(root)
    views,numeric=item_views(root)
    _,pass_view=six.item_view(root)
    plan,sites,sections,legs,occupied=geometry(root)
    binding=getattr(pack.quest_exchange_transactions,"one",None)
    shared.require(binding is not None and len(facade.coordinator.topology.maps)==1067,
                   "missing combined event1/6 predecessor")
    parents={home:f"quest-six-trial-{home}-3" for home in (3,4)}
    protected={shared.SAVE_KEY:facade.save_revision(shared.SAVE_KEY),
               **{k:facade.save_revision(k) for k in parents.values()}}
    shared.require(all(protected[k] is not None for k in parents.values()),"missing actual event6 readback")
    receipts=[]
    for home,slot in parents.items():
        state=facade.continue_game(slot)
        origin=shared.encode(state)
        shared.require(six.offer_ready(binding,pass_view,state) and stage(binding,pass_view,views,state)==0,
                       "incorrect real prior event6 boundary")
        legs_here,save_revisions,refusals=[],{},0
        for index,(step,leg) in enumerate(zip(plan,legs,strict=True)):
            stand=tuple(leg["stand"])
            key=step["key"]
            shared.require(shared.point(state.player_position)==leg["start"],"broken actual leg seam")
            if leg["source_steps"]:
                state,lengths=shared.walk_route(facade,state,leg["placements"],stand,occupied)
                count=sum(lengths)
            else:
                shared.require(index==3 and state.player_position==MapPosition(*stand),"unexpected stationary transition")
                count=0
            shared._visit(app,facade,pack,state,index,sites[key],
                          stands={index:(stand,POSES[leg["facing"]])},sections=sections[key])
            before=shared.encode(state)
            for replies in ((),(4,),(1,),(8,),(1,4),(4,True)):
                shared.require(transition(binding,pass_view,views,state,index,stand,replies) is None,
                               "unqualified transfer reply")
                refusals+=1
            wrong=replace(state,player_position=MapPosition(*step["site"]))
            shared.require(transition(binding,pass_view,views,wrong,index,stand,REPLIES) is None,
                           "wrong transfer stand accepted")
            refusals+=1
            successor=transition(binding,pass_view,views,state,index,stand,REPLIES)
            shared.require(successor is not None and shared.encode(state)==before
                           and transition(binding,pass_view,views,successor,index,stand,REPLIES) is None,
                           "incomplete or repeated transfer")
            refusals+=1
            key_save=f"quest-seven-eight-trial-{home}-{index}"
            state=shared.readback(facade,key_save,successor)
            save_revisions[key_save]=facade.save_revision(key_save)
            legs_here.append(dict(placements=leg["placements"],steps=count,stand=list(stand),
                                  source_steps=leg["source_steps"]))
        shared.require(stage(binding,pass_view,views,state)==5 and len(save_revisions)==5
                       and shared.encode(facade.continue_game(slot))==origin
                       and all(facade.save_revision(k)==v for k,v in {**protected,**save_revisions}.items()),
                       "transfer save or predecessor drift")
        receipts.append(dict(birth=home,legs=legs_here,steps=sum(x["steps"] for x in legs_here),
                             transactions=5,readonly_contacts=5,readbacks=5,refusals=refusals,
                             items=[state.player_state.inventory[InventorySlot(i)].template_id.value for i in range(4)],
                             active=[6],completed=[1,7,8]))
    return dict(rows=receipts,source_callback=evidence,source_items=numeric,
                position_substitutions=0,upstream_item_supplied=False,
                actual_pet_created=False,quest_six_completed=False,battle_run=False,
                original_ui_verified=False,native_item_insertion_verified=False,
                production_handler_enabled=False,user_save_modified=False)
