"""Bounded Mugen timed reference from the independently replayed 400 arrival.
Never activates a native time gate or counts a reference as a birth arrival.
"""
from hashlib import sha256
from tools.stoneage_map_world_chatroom_approach import (
    require,position,match_timed_block,timed_reference_allowed,timed_reference_step,
)
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets
from tools.stoneage_singleplayer_domain import MapPosition

HASHES={
    "genout/mugendungeon.create":"61015d6f853bb39afc38d4462f62eeb2f78631e7d7246fcacfebbdb4d41d9bff",
    "genout/mugendungeon2.create":"f6df1a0e768d5a925e9165b6390a92c5435d49db25e20e7b6d97eb0d4e652ceb",
}
PINS=(
    ((400,97,119),(41,11,8),"A","genout/mugendungeon.create",0,(400,97,120)),
    ((400,98,119),(41,11,8),"M","genout/mugendungeon.create",2,(400,97,120)),
    ((400,97,120),(41,11,8),"M","genout/mugendungeon.create",3,(400,97,120)),
    ((400,96,119),(41,11,8),"M","genout/mugendungeon.create",5,(400,97,120)),
    ((400,87,101),(42,11,8),"N","genout/mugendungeon2.create",0,(400,87,101)),
)
HOURS={"A":100,"M":800,"N":500}
FLAGS=("independent_replay_verified","independent_disk_reopen_verified","payload_verified")

def qualified_400_receipt(report):
    require(report.get("reference_seed") is True and report.get("native_transport_execution") is False
            and report.get("desktop_enabled") is False,"400 reference provenance drift")
    rows=[r for r in report["attempts"] if r["target_floor"]==400 and r["status"]=="REACHED"]
    require(len(rows)<=1 and bool(rows)==(400 in report["newly_verified_floor_ids"]),"400 receipt count drift")
    if not rows:return None
    row=rows[0]
    require(all(row.get(k) is True for k in FLAGS) and row["actual_commands"]>0
            and row["origin_save"] in ("airplane-reference-2000-6000","airplane-reference-4000-6000")
            and row["origin"][0]==6000 and row["destination"][0]==400
            and row["destination_save"].startswith("priority-frontier-")
            and row["destination_save"].endswith("-400"),"400 receipt unqualified")
    return row

def source_rows(npc_dir):
    functions=_template_functionsets(npc_dir)
    blocks={}
    for path,digest in HASHES.items():
        p=npc_dir/path
        require(sha256(p.read_bytes()).hexdigest()==digest,"Mugen original CREATE SHA drift")
        blocks[path]=list(iter_blocks(p))
    rows=[]
    for s,t,token,path,ordinal,back in PINS:
        matched=[i for i,b in enumerate(blocks[path]) if match_timed_block(b,s,t,token,functions)]
        require(matched==[ordinal],"Mugen source ordinal drift")
        rows.append(dict(source=list(s),target=list(t),token=token,create_path=path,
                         create_sha256=HASHES[path],create_ordinal=ordinal,return_target=list(back)))
    return rows

def adjacent_goals(topology,source):
    timed={MapPosition(*s) for s,*_ in PINS}
    return [p for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))
            if (p:=MapPosition(source.floor_id,source.x+dx,source.y+dy)) not in timed
            and topology.is_valid_position(p) and topology.active_warp_at(p) is None]

def ordinary_return_reentry(facade,state,back):
    """When standing on the original exit, use two real moves, never a new edge.

    A blocked candidate is evidence of that attempted direction only. Keep the
    original session unchanged, and try other non-warp adjacent cells.
    """
    topology=facade.coordinator.topology
    source=state.player_position
    edge=topology.active_warp_at(source)
    if edge is None or not edge.active or edge.time_token is not None or edge.destination!=back:
        return None,(),0,"NO_EXACT_ACTIVE_RETURN",[]
    attempts=[]
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
        q=MapPosition(source.floor_id,source.x+dx,source.y+dy)
        if not topology.is_valid_position(q) or topology.active_warp_at(q) is not None:continue
        out=facade.move_one_cell(state,destination=q)
        attempt=dict(adjacent=position(q),leave_moved=out.resolution.moved,return_moved=False)
        attempts.append(attempt)
        if not out.resolution.moved:
            require(out.session==state,"blocked return departure changed session")
            continue
        require(out.session.player_position==q and not out.resolution.warp_triggered
                and out.session.player_state==state.player_state
                and out.session.world_flags==state.world_flags,"return departure state drift")
        entered=facade.move_one_cell(out.session,destination=source)
        attempt["return_moved"]=entered.resolution.moved
        if not entered.resolution.moved:
            require(entered.session==out.session,"blocked return reentry changed session")
            continue
        require(entered.resolution.warp_triggered and entered.resolution.encounter_suppressed
                and entered.session.player_position==back and entered.session.player_state==state.player_state
                and entered.session.world_flags==state.world_flags,"exact return reentry differs")
        return entered.session,(q,source),len(attempts),"REACHED",attempts
    return None,(),len(attempts),"REENTRY_NOT_REACHED",attempts


def verify_mugen_reference(facade,independent,expansion,npc_dir):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    receipt=qualified_400_receipt(expansion)
    topology=facade.coordinator.topology
    rows=source_rows(npc_dir);reached=set()
    timed={MapPosition(*s) for s,*_ in PINS}
    for row in rows:
        source=MapPosition(*row["source"]);target=MapPosition(*row["target"])
        token=row["token"];back=MapPosition(*row["return_target"])
        row.update(status="NO_VERIFIED_SOURCE",attempts=[],denied_hours=[],return_leg=None)
        require(topology.is_valid_position(source) and topology.is_valid_position(target)
                and topology.active_warp_at(source) is None,"Mugen timed source topology drift")
        row["ordinary_return_candidate_active"]=any(e.active and e.time_token is None
            and e.source==target and e.destination==back for e in topology.legacy_warps)
        if receipt is None:continue
        key=receipt["destination_save"];initial=facade.continue_game(key)
        require(initial.player_position==MapPosition(*receipt["destination"])
                and independent.continue_game(key)==initial,"Mugen reopened origin drift")
        tag=f"mugen-reference-{source.x}-{source.y}"
        for goal in sorted(adjacent_goals(topology,source),key=lambda p:(
                max(abs(p.x-initial.player_position.x),abs(p.y-initial.player_position.y)),p.x,p.y)):
            got,commands,expanded,status,_=planned_walk(facade,initial,rect=(goal.x,goal.y,goal.x,goal.y))
            attempt=dict(goal=position(goal),actual_commands=len(commands),expanded=expanded,status=status)
            row["attempts"].append(attempt)
            if got is None:continue
            if any(p in timed for p in commands):
                attempt["status"]="PLAN_CROSSES_UNQUALIFIED_TIMED_CELL"
                continue
            require(got.player_position==goal and got.player_state==initial.player_state
                    and got.world_flags==initial.world_flags,"Mugen approach state drift")
            approach=tag+"-approach"
            replay_save(facade,independent,key,commands,got,approach)
            row.update(status="ADJACENT_REACHED",approach_save=approach,approach=position(goal))
            for h in (100,250,500,800):
                if timed_reference_allowed(token,h):continue
                a,why=timed_reference_step(facade,got,source,target,token,h)
                require(a is None and why=="TIME_DENIED","Mugen wrong phase admitted")
                row["denied_hours"].append(h)
            require(len(row["denied_hours"])==3,"Mugen denial scope drift")
            a,why=timed_reference_step(facade,got,source,target,token,HOURS[token])
            b,other=timed_reference_step(independent,independent.continue_game(approach),source,target,token,HOURS[token])
            require(a==b and why==other,"Mugen independent reference drift")
            row["status"]=why
            if a is None:break
            require(a.player_position==target and a.player_state==initial.player_state
                    and a.world_flags==initial.world_flags
                    and facade.read_viewport(a,radius=1)==independent.read_viewport(b,radius=1),
                    "Mugen arrival state/payload drift")
            facade.save_game(tag,a)
            require(independent.continue_game(tag)==a,"Mugen arrival reopen drift")
            row.update(arrival=position(target),arrival_save=tag,actual_entry_commands=1,
                       independent_replay_verified=True,payload_verified=True,independent_disk_reopen_verified=True)
            reached.add(target.floor_id)
            ret,moves,count,status,_=planned_walk(facade,a,target_floor=400)
            reentry=[]
            if ret is None and status=="NO_ACTIVE_EDGE" and row["ordinary_return_candidate_active"]:
                ret,moves,count,status,reentry=ordinary_return_reentry(facade,a,back)
            leg=dict(status=status,actual_commands=len(moves),expanded=count,reentry_attempts=reentry)
            row["return_leg"]=leg
            if ret is not None:
                require(ret.player_position==back and ret.player_state==a.player_state
                        and ret.world_flags==a.world_flags,"Mugen ordinary return source drift")
                replay_save(facade,independent,tag,moves,ret,tag+"-return")
                leg.update(arrival=position(back),independent_replay_verified=True,
                           independent_disk_reopen_verified=True,payload_verified=True)
            break
        if row["status"]=="NO_VERIFIED_SOURCE":row["status"]="ADJACENT_NOT_REACHED"
    return dict(schema="stoneage.map-world.mugen-timed-reference.r1",rows=rows,
                reference_arrival_floor_ids=sorted(reached),reference_seed=True,
                phase_fixture_only=True,native_transport_execution=False,original_overlap_admission_verified=False,
                desktop_enabled=False,new_active_edges=0,newly_verified_floor_ids=[])
