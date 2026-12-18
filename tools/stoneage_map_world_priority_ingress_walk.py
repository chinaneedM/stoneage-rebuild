"""Actual movement toward two verified priority dialogue ingresses.

Does not install or dispatch new interactions. No state/position injection.
A failed bounded search is not an impossibility certificate.
"""
from __future__ import annotations
import argparse
from collections import deque
from heapq import heappop,heappush
from itertools import count
import json
from pathlib import Path
import tempfile
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_map_world_real_start_smoke import search_outbound,STEPS,position_row,rank_outdoor_targets
from tools.stoneage_map_world_priority_warpman import audit
from tools.stoneage_singleplayer_domain import MapPosition

def require(ok,why):
    if not ok:raise ValueError(why)

def floor_route(topology,start,target):
    adjacency={}
    for e in topology.legacy_warps:
        if e.active and e.time_token is None:
            adjacency.setdefault(e.source.floor_id,set()).add(e.destination.floor_id)
    queue=deque([(start,())]);seen={start}
    while queue:
        floor,path=queue.popleft()
        if floor==target:return path
        for dest in sorted(adjacency.get(floor,())):
            if dest not in seen:
                seen.add(dest);queue.append((dest,path+(dest,)))
    return None

def search_local(facade,start,limit,*,rect=None,target_floor=None,weight=4):
    """Weighted best-first search over real movement, not a shortest-path proof.

    Prioritize decreasing distance to overcome huge equal-f plateaus on
    outdoor maps; retain best discovered path length and reopen improvements.
    Candidate states are produced exclusively by canonical movement commands.
    """
    require((rect is None)!=(target_floor is None),"one search goal required")
    require(type(weight) is int and 1<=weight<=8 and limit>0,"bounded search controls")
    topology=facade.coordinator.topology
    origin=start.player_position
    sources=set()
    if target_floor is not None:
        sources={e.source for e in topology.legacy_warps
                 if e.active and e.time_token is None and e.source.floor_id==origin.floor_id
                 and e.destination.floor_id==target_floor}
        if not sources:return None,(),0,"NO_ACTIVE_EDGE"
        def distance(p):
            return min(max(abs(p.x-q.x),abs(p.y-q.y)) for q in sources)
    else:
        x1,y1,x2,y2=rect
        def distance(p):
            return max(x1-p.x,p.x-x2,y1-p.y,p.y-y2,0)
    serial=count();queue=[];best={origin:0}
    def enqueue(state,path):
        d=distance(state.player_position)
        heappush(queue,(len(path)+weight*d,d,next(serial),state,path))
    enqueue(start,())
    expanded=0
    while queue and expanded<limit:
        _,_,_,current,path=heappop(queue)
        p=current.player_position
        if len(path)!=best[p]:continue
        expanded+=1
        if rect is not None and distance(p)==0:
            return current,path,expanded,"REACHED_SOURCE_RECT"
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            cost=len(path)+1
            if cost>=best.get(q,float("inf")) or not topology.is_valid_position(q):continue
            edge=topology.active_warp_at(q)
            if edge is not None and q not in sources:continue
            step=facade.move_one_cell(current,destination=q)
            if not step.resolution.moved:
                require(step.session.player_position==p,"blocked search changed position")
                continue
            if step.resolution.warp_triggered:
                require(q in sources and edge is not None and
                        step.session.player_position==edge.destination and
                        edge.destination.floor_id==target_floor and step.resolution.encounter_suppressed,
                        "weighted search warp identity drift")
                return step.session,path+(q,),expanded,"REACHED"
            require(step.session.player_position==q,"weighted search unexpected movement")
            best[q]=cost
            enqueue(step.session,path+(q,))
    return None,(),expanded,"SEARCH_BOUND_REACHED" if queue else "SEARCH_EXHAUSTED"

def search_approach(facade,start,rect,limit,*,weight=4):
    return search_local(facade,start,limit,rect=rect,weight=weight)

def search_long_outbound(facade,start,target_floor,limit,*,weight=4):
    return search_local(facade,start,limit,target_floor=target_floor,weight=weight)

def plan_directed_collision(topology,origin,goals,verdict,limit):
    """Coordinate-only directed planning; never construct or change a session.

    Reverse expansion tests the original forward direction q -> p.
    Warp cells may only be terminals (or the actual initial position).
    A planned path is never counted as a movement witness.
    """
    goals=tuple(sorted(set(goals),key=lambda p:(p.x,p.y)))
    stats=dict(forward_expanded=0,reverse_expanded=0,blocked_reason_counts={},
               goal_entry_checks=[],planned_commands=0)
    if not goals:return None,"NO_ACTIVE_EDGE",stats
    goal_set=set(goals)
    if origin in goal_set:return (),"PLANNED",stats
    def dist(a,b):return max(abs(a.x-b.x),abs(a.y-b.y))
    serial=count()
    parents=[{origin:None},{p:None for p in goals}]
    depths=[{origin:0},{p:0 for p in goals}]
    queues=[[],[]]
    def push(side,p):
        h=min(dist(p,g) for g in goals) if side==0 else dist(p,origin)
        heappush(queues[side],(depths[side][p]+4*h,h,next(serial),p))
    push(0,origin)
    for p in goals:push(1,p)
    def allowed(a,b):
        decision=verdict(a,b)
        if not decision.allowed:
            reason=decision.reason or "UNKNOWN_REJECTION"
            counts=stats["blocked_reason_counts"];counts[reason]=counts.get(reason,0)+1
        return decision.allowed
    def path_at(meet):
        first=[];p=meet
        while parents[0][p] is not None:
            first.append(p);p=parents[0][p]
        first.reverse()
        p=meet
        while parents[1][p] is not None:
            p=parents[1][p];first.append(p)
        stats["planned_commands"]=len(first)
        return tuple(first)
    # Record all valid immediate entries into the actual destination(s).
    for g in goals:
        for dx,dy in STEPS:
            q=MapPosition(g.floor_id,g.x+dx,g.y+dy)
            if not topology.is_valid_position(q):continue
            if q!=origin and topology.active_warp_at(q) is not None:continue
            decision=verdict(q,g)
            stats["goal_entry_checks"].append(dict(goal=position_row(g),from_position=position_row(q),
                   allowed=bool(decision.allowed),reason=decision.reason))
    side=0
    while all(queues) and stats["forward_expanded"]+stats["reverse_expanded"]<limit:
        _,_,_,p=heappop(queues[side])
        stats["forward_expanded" if side==0 else "reverse_expanded"]+=1
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if q in parents[side] or not topology.is_valid_position(q):continue
            if q!=origin and topology.active_warp_at(q) is not None:
                if side==1 or q not in goal_set:continue
            if not (allowed(p,q) if side==0 else allowed(q,p)):continue
            parents[side][q]=p;depths[side][q]=depths[side][p]+1
            if q in parents[1-side]:return path_at(q),"PLANNED",stats
            push(side,q)
        side=1-side
    return None,("PLANNING_BOUND_REACHED" if all(queues) else "DIRECTED_FRONTIER_EXHAUSTED"),stats

def planned_walk(facade,start,*,rect=None,target_floor=None,limit=32768,exact_source=None):
    from tools.stoneage_runtime_dynamic_occupancy import resolve_runtime_collision_with_occupancy
    coordinator=facade.coordinator;topology=coordinator.topology;origin=start.player_position
    require((rect is None)!=(target_floor is None),"one goal required")
    require(exact_source is None or target_floor is not None, "exact source requires a warp target")
    if rect is not None:
        x1,y1,x2,y2=rect
        goals=[MapPosition(origin.floor_id,x,y) for x in range(x1,x2+1) for y in range(y1,y2+1)
               if topology.is_valid_position(MapPosition(origin.floor_id,x,y))
               and topology.active_warp_at(MapPosition(origin.floor_id,x,y)) is None]
    else:
        goals=[e.source for e in topology.legacy_warps if e.active and e.time_token is None and
               e.source.floor_id==origin.floor_id and e.destination.floor_id==target_floor and e.source!=origin
               and (exact_source is None or e.source==exact_source)]
    def verdict(p,q):
        return resolve_runtime_collision_with_occupancy(router=coordinator.stack.collision_router,
            origin=p,destination=q,destination_occupants=coordinator.occupancy_registry.query(q).occupants).decision
    commands,status,stats=plan_directed_collision(topology,origin,goals,verdict,limit)
    expanded=stats["forward_expanded"]+stats["reverse_expanded"]
    if commands is None:return None,(),expanded,status,stats
    current=start
    for i,q in enumerate(commands):
        step=facade.move_one_cell(current,destination=q)
        if not step.resolution.moved:
            stats["replay_refused_at"]=position_row(q)
            return None,(),expanded,"CANONICAL_REPLAY_REFUSED",stats
        current=step.session
        if target_floor is not None and i==len(commands)-1:
            edge=topology.active_warp_at(q)
            require(edge is not None and step.resolution.warp_triggered and
                    current.player_position==edge.destination and edge.destination.floor_id==target_floor
                    and step.resolution.encounter_suppressed,"planned replay warp differs")
        else:
            require(not step.resolution.warp_triggered and current.player_position==q,"planned replay step differs")
    require(current.player_position.floor_id==(target_floor if target_floor is not None else origin.floor_id),
            "planned replay final floor differs")
    return current,commands,expanded,"REACHED" if target_floor is not None else "REACHED_SOURCE_RECT",stats

def replay_save(facade,independent,key,commands,expected,next_key):
    session=independent.continue_game(key)
    for q in commands:
        step=independent.move_one_cell(session,destination=q)
        require(step.resolution.moved,"independent ingress route blocked")
        session=step.session
    require(session==expected,"independent ingress route differs")
    region=facade.read_viewport(expected,radius=1)
    other=independent.read_viewport(session,radius=1)
    require(region==other,"independent ingress payload differs")
    facade.save_game(next_key,expected)
    require(independent.continue_game(next_key)==expected,"independent ingress reopen differs")

def ordinary_reachable(topology,origins):
    """Graph-only closure through active untimed ordinary warps."""
    adjacency={}
    for e in topology.legacy_warps:
        if e.active and e.time_token is None:
            adjacency.setdefault(e.source.floor_id,set()).add(e.destination.floor_id)
    seen=set(origins);queue=deque(sorted(seen))
    while queue:
        for target in sorted(adjacency.get(queue.popleft(),())):
            if target not in seen:
                seen.add(target);queue.append(target)
    return seen

def expand_priority_arrivals(facade,independent,seeds,birth_floors,*,max_attempts=12,limit=32768,planner=None,
                             save_prefix="priority-frontier",excluded_attempts=frozenset()):
    """Actual post-dialogue exploration, starting only at independently reopened saves.

    Ordinary graph complement is a search scope, not an impossibility proof.
    No new interaction contracts, coordinate injection, or predicate relaxation.
    """
    planner=planned_walk if planner is None else planner
    require(type(max_attempts) is int and max_attempts>=0 and type(limit) is int and limit>0,
            "priority frontier limits")
    topology=facade.coordinator.topology
    ordinary=ordinary_reachable(topology,birth_floors)
    keys={};seed_rows=[]
    for key,expected in sorted(seeds.items()):
        state=facade.continue_game(key)
        require(state.player_position==expected and independent.continue_game(key)==state,
                "priority frontier seed save drift")
        require(expected.floor_id not in ordinary,"priority frontier seed inside ordinary closure")
        keys[key]=expected
        seed_rows.append(dict(save_key=key,position=position_row(expected),independent_reopen_verified=True))
    initial={p.floor_id for p in keys.values()}
    potential=ordinary_reachable(topology,initial)-ordinary-initial
    known=ordinary|initial
    # An exclusion is specific to the full saved position and target.
    # A new entrance on a known floor must remain eligible.
    attempted=set(excluded_attempts);rows=[]
    while keys and len(rows)<max_attempts:
        ranked=rank_outdoor_targets(topology,keys,known,limit_per_floor=3,excluded_attempts=frozenset(attempted))
        if not ranked:break
        # Rank globally by proximity but keep verified arrival origins for all waves.
        floor,distance,target,key=min(ranked,key=lambda r:(r[1],r[0],r[2],r[3]))
        origin=keys[key]
        require(target in potential,"priority frontier outside graph scope")
        attempted.add((floor,origin.x,origin.y,target))
        state=facade.continue_game(key)
        require(state.player_position==origin and independent.continue_game(key)==state,
                "priority frontier retained origin drift")
        reached,commands,expanded,status,diagnostic=planner(facade,state,target_floor=target,limit=limit)
        row=dict(origin=position_row(origin),origin_save=key,target_floor=target,
                 heuristic_distance=distance,status=status,expanded=expanded,actual_commands=len(commands),
                 collision_planning=diagnostic)
        rows.append(row)
        if reached is None:
            require(status!="REACHED" and not commands,"unsuccessful priority frontier replay")
            continue
        require(status=="REACHED" and reached.player_position.floor_id==target and bool(commands),
                "priority frontier wrong arrival")
        next_key=f"{save_prefix}-{len(rows)}-{target}"
        replay_save(facade,independent,key,commands,reached,next_key)
        pos=reached.player_position
        row.update(destination=position_row(pos),destination_save=next_key,payload_verified=True,
                   independent_replay_verified=True,independent_disk_reopen_verified=True)
        keys[next_key]=pos;known.add(target)
    return dict(seed_arrivals=seed_rows,ordinary_graph_floor_count=len(ordinary),
                graph_additional_candidate_floor_ids=sorted(potential),
                newly_verified_floor_ids=sorted(known-ordinary-initial),
                attempts=rows,search_limit=limit,max_attempts=max_attempts,
                synthetic_relocation=False,complete_world_verified=False)


def verified_20606_seeds(frontier):
    """Admit only a successful, independently reopened ordinary arrival receipt."""
    rows=[r for r in frontier["attempts"] if r["target_floor"]==20606 and r["status"]=="REACHED"]
    require(len(rows)<=1,"ambiguous 20606 arrival receipt")
    require(bool(rows)==(20606 in frontier["newly_verified_floor_ids"]),"20606 receipt inventory drift")
    for row in rows:
        require(all(row.get(k) is True for k in ("payload_verified","independent_replay_verified",
                    "independent_disk_reopen_verified")),"20606 arrival receipt unverified")
        position=row["destination"]
        key=row["destination_save"]
        require(len(position)==3 and position[0]==20606 and all(type(v) is int for v in position)
                and isinstance(key,str) and key.startswith("priority-frontier-") and key.endswith("-20606"),
                "20606 arrival identity drift")
    return rows


def verify_legacy_level_reference(facade,independent,seeds,npc_dir,setup,*,source,target_floor,slot):
    """One source-pinned legacy LV-only continuation; never install a global edge."""
    from dataclasses import replace
    from hashlib import sha256
    from tools.stoneage_transport_usage_probe import assigned_file,iter_blocks,merge_file
    from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields
    from tools.stoneage_map_world_priority_warpman import screen_plain
    from tools.stoneage_shadowed_branch_warpman_satisfiability_probe import _configured_maxlevel
    from tools.stoneage_shadowed_branch_fresh_start_dialogue_warp_bridge_probe import WARPMAN,_collect_dialogue_warps
    script_path,digest,target,expected_ordinal=LEGACY_CHAIN_PINS[(source,target_floor)]
    create_path="genout/20600npc.create"
    script=npc_dir/script_path
    create=npc_dir/create_path
    require(sha256(script.read_bytes()).hexdigest()==digest
            and sha256(create.read_bytes()).hexdigest()=="245ab7ab71d299710b7828edfe6ee10219e6350f598b9cf9d579426e495e20b7",
            "20607 original source identity drift")
    matches=[]
    for ordinal,block in enumerate(iter_blocks(create)):
        fields={k:v for k,v in block if k!=b"enemy"}
        refs=[v for k,v in block if k==b"enemy" and b"|" in v and
              assigned_file(v.partition(b"|")[2])==script_path]
        if fields.get(b"floorid")==str(source).encode() and refs:
            require(len(refs)==1,"20607 duplicate create reference")
            matches.append((ordinal,fields))
    require(len(matches)==1,"20607 unique create binding missing")
    ordinal,fields=matches[0]
    require(ordinal==expected_ordinal,"legacy chain CREATE ordinal drift")
    rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
    require(rect is not None,"20607 original source rectangle missing")
    merged=merge_file(script)
    qualification=screen_plain(merged,target,_configured_maxlevel(setup))
    require(qualification["ready_for_level_only_gate_replay"] and qualification["level_one_predicate_only"],
            "20607 source is not a pure level-one-compatible legacy gate")
    edges,_,_,_=_collect_dialogue_warps(npc_dir)
    matches=[e for e in edges if e.kind==WARPMAN and e.source_floor==source and e.source_rect==rect
             and (e.destination_floor,e.destination_x,e.destination_y)==target and e.argument_data==merged]
    require(len(matches)==1,"20607 collector binding drift")
    x1,y1,x2,y2=rect
    topology=facade.coordinator.topology
    require(all(topology.is_valid_position(MapPosition(*p)) for p in
                ((source,x1,y1),(source,x2,y2),target)),"20607 source/target outside canonical map")
    result=dict(schema=f"stoneage.map-world.legacy-level-chain-{target_floor}.r1",
                source_floor=source,target=list(target),source_rect=list(rect),create_ordinal=ordinal,
                source_hashes_verified=True,qualification=qualification,status="NO_VERIFIED_SOURCE",
                newly_verified_floor_ids=[],native_execution=False,desktop_enabled=False,
                synthetic_walk=False,new_active_edges=0)
    def dispatch(f,state,confirmed):
        p=state.player_position
        ch=state.player_state.character
        if (confirmed is not True or state.world_profile!="recovered25" or p.floor_id!=source
                or not (x1<=p.x<=x2 and y1<=p.y<=y2)
                or ch is None or type(ch.fields.get("level")) is not int or ch.fields["level"]!=1):
            return None
        f.read_viewport(state,radius=1)
        candidate=replace(state,player_position=MapPosition(*target))
        f.read_viewport(candidate,radius=1)
        return candidate
    for row in seeds:
        key=row["destination_save"]
        state=facade.continue_game(key)
        require(state.player_position==MapPosition(*row["destination"]) and independent.continue_game(key)==state,
                "20607 source save drift")
        reached,commands,expanded,status,diagnostic=planned_walk(facade,state,rect=rect)
        result.update(status=status,origin_save=key,actual_commands=len(commands),expanded=expanded,
                      collision_planning=diagnostic)
        if reached is None:
            require(not commands,"20607 failed walk produced commands")
            continue
        approach=slot+"-approach"
        replay_save(facade,independent,key,commands,reached,approach)
        require(reached.player_state==state.player_state and reached.world_flags==state.world_flags,
                "20607 approach changed persistent state")
        require(dispatch(facade,reached,False) is None,"20607 unconfirmed reference admitted")
        left=dispatch(facade,reached,True)
        right=dispatch(independent,independent.continue_game(approach),True)
        require(left is not None and left==right and left.player_position==MapPosition(*target)
                and left.player_state==reached.player_state and left.world_flags==reached.world_flags,
                "20607 reference dispatch drift")
        require(facade.read_viewport(left,radius=1)==independent.read_viewport(right,radius=1),
                "20607 payload drift")
        dest=slot+"-arrival"
        facade.save_game(dest,left)
        require(independent.continue_game(dest)==left,"20607 independent reopen drift")
        result.update(status="REACHED_REFERENCE",arrival=list(target),arrival_save=dest,
                      newly_verified_floor_ids=[target_floor],independent_replay_verified=True,
                      payload_verified=True,independent_disk_reopen_verified=True,
                      player_state_preserved=True)
        break
    return result



LEGACY_CHAIN_PINS={
    (20605,20606):("genout/wpm_20605_51_4",
        "866519632592048da9f21c5497795f8783bff5eaaee4259520a94f41f12e07c5",(20606,64,3),4),
    (20606,20607):("genout/wpm_20606_9_23",
        "6936519676f71b1478d4208241cd20b3437d61af7ac1c0d7ad4780e60b2e51de",(20607,7,5),5),
}


def verify_20607_reference(facade,independent,frontier,npc_dir,setup):
    return verify_legacy_level_reference(facade,independent,verified_20606_seeds(frontier),
        npc_dir,setup,source=20606,target_floor=20607,slot="legacy-level-20607")


def verified_legacy_20605_seeds(frontier):
    rows=[r for r in frontier["seed_arrivals"] if r["position"][0]==20605]
    require(len(rows)<=1,"ambiguous 20605 reference origin")
    for r in rows:
        require(r["independent_reopen_verified"] is True and r["position"]==[20605,4,71]
                and r["save_key"].startswith("priority-20605-") and r["save_key"].endswith("-arrival"),
                "20605 reference origin drift")
    return [dict(destination=r["position"],destination_save=r["save_key"]) for r in rows]


def verified_legacy_reference_seed(report,source,target,slot):
    if report["status"]!="REACHED_REFERENCE":
        require(not report["newly_verified_floor_ids"],"failed legacy reference counted")
        return []
    require(report["source_floor"]==source and report["target"]==list(target)
            and report["arrival"]==list(target) and report["arrival_save"]==slot+"-arrival"
            and report["newly_verified_floor_ids"]==[target[0]]
            and all(report.get(k) is True for k in ("independent_replay_verified","payload_verified",
                     "independent_disk_reopen_verified","player_state_preserved")),
            "legacy reference arrival receipt drift")
    return [dict(destination=list(target),destination_save=report["arrival_save"])]


def verify_alternate_20606_chain(facade,independent,frontier,npc_dir,setup,original):
    # Keep the ordinary-arrival failure independent from the alternate source.
    # No synthetic seeds; alternate reference arrival is a distinct position.
    alternate=verify_legacy_level_reference(facade,independent,verified_legacy_20605_seeds(frontier),
        npc_dir,setup,source=20605,target_floor=20606,slot="legacy-level-20606-alternate")
    seeds=verified_legacy_reference_seed(alternate,20605,(20606,64,3),"legacy-level-20606-alternate")
    continuation=verify_legacy_level_reference(facade,independent,seeds,npc_dir,setup,
        source=20606,target_floor=20607,slot="legacy-level-20607-alternate")
    seeds=verified_legacy_reference_seed(original,20606,(20607,7,5),"legacy-level-20607")
    seeds+=verified_legacy_reference_seed(continuation,20606,(20607,7,5),"legacy-level-20607-alternate")
    result=dict(schema="stoneage.map-world.alternate-20606-chain.r1",alternate=alternate,
                continuation=continuation,ordinary_20608_attempts=[],newly_verified_floor_ids=[],
                native_execution=False,desktop_enabled=False,synthetic_walk=False,new_active_edges=0)
    if not seeds:return result
    result["newly_verified_floor_ids"]=[20607]
    for seed in seeds:
        key=seed["destination_save"]
        state=facade.continue_game(key)
        require(state.player_position==MapPosition(20607,7,5) and independent.continue_game(key)==state,
                "20608 origin save drift")
        reached,commands,expanded,status,diagnostic=planned_walk(facade,state,target_floor=20608)
        row=dict(origin_save=key,status=status,actual_commands=len(commands),expanded=expanded,
                 collision_planning=diagnostic)
        result["ordinary_20608_attempts"].append(row)
        if reached is None:continue
        require(reached.player_position in (MapPosition(20608,0,7),MapPosition(20608,0,8))
                and reached.player_state==state.player_state and reached.world_flags==state.world_flags,
                "20608 ordinary arrival/state drift")
        next_key="legacy-level-20608-ordinary-arrival"
        replay_save(facade,independent,key,commands,reached,next_key)
        row.update(arrival=position_row(reached.player_position),arrival_save=next_key,
                   independent_replay_verified=True,payload_verified=True,independent_disk_reopen_verified=True)
        result["newly_verified_floor_ids"].append(20608)
        break
    return result


def run(a):
    preflight=audit(a.npc_dir,a.setup)
    candidates=[r for r in preflight["rows"] if r.get("ready_for_level_only_gate_replay")]
    require({(r["source_floor"],r["target"][0]) for r in candidates}=={(100,11101),(20604,20605)},
            "priority gate source qualification drift")
    with tempfile.TemporaryDirectory(prefix="stoneage-priority-walk-") as d:
        a.saves=Path(d)
        a.priority_ingress=True
        facade=make_facade(a);independent=make_facade(a)
        topology=facade.coordinator.topology
        starts={}
        for ordinal in range(1,5):
            key=f"priority-birth-{ordinal}"
            state=facade.new_game(ordinal)
            facade.save_game(key,state)
            require(independent.continue_game(key)==state,"birth reopen differs")
            starts[ordinal]=(key,state.player_position.floor_id)
        results=[];arrival_seeds={}
        for candidate in candidates:
            floor=candidate["source_floor"];target=candidate["target"][0]
            routes=[]
            for ordinal,(key,origin) in starts.items():
                path=floor_route(topology,origin,floor)
                if path is not None:routes.append((len(path),ordinal,key,path))
            attempts=[]
            dispatch_verified=False
            # Two shortest graph plans, each bounded; graph is not physical proof.
            for _,ordinal,key,path in sorted(routes)[:2]:
                if len(path)>12:
                    attempts.append(dict(ordinal=ordinal,graph_plan=list(path),status="FLOOR_HOP_BOUND"))
                    continue
                from tools.stoneage_map_world_priority_gate import IDS
                tid=IDS[(floor,target)]
                birth=facade.continue_game(key)
                denied=facade.dispatch_interaction(birth,tid)
                require(not denied.decision.allowed and denied.session==birth,"remote interaction not refused")
                require(tid not in {i.transition_id for i in facade.discover_interactions(birth)},
                        "remote interaction exposed")
                attempt=dict(ordinal=ordinal,graph_plan=list(path),hops=[],status="NOT_REACHED",
                             remote_dispatch_refused=True)
                attempts.append(attempt)
                for i,dest in enumerate(path):
                    state=facade.continue_game(key)
                    long_range=state.player_position.floor_id in (100,200)
                    planning=None
                    if long_range:
                        reached,commands,expanded,status,planning=planned_walk(facade,state,target_floor=dest)
                    else:
                        reached,commands,expanded,status=search_outbound(facade,state,dest,limit=4096)
                    hop=dict(origin=position_row(state.player_position),target_floor=dest,status=status,
                             expanded=expanded,actual_commands=len(commands),collision_planning=planning)
                    attempt["hops"].append(hop)
                    if reached is None:
                        attempt["status"]=status;break
                    next_key=f"priority-{target}-{ordinal}-hop-{i}"
                    replay_save(facade,independent,key,commands,reached,next_key)
                    key=next_key
                    hop.update(independent_replay_verified=True,independent_disk_reopen_verified=True,
                               payload_verified=True,destination=position_row(reached.player_position))
                else:
                    state=facade.continue_game(key)
                    require(state.player_position.floor_id==floor,"wrong ingress source floor")
                    reached,commands,expanded,status,planning=planned_walk(facade,state,rect=candidate["source_rect"])
                    attempt.update(status=status,source_floor_reached=True,approach_expanded=expanded,
                                   approach_actual_commands=len(commands),approach_collision_planning=planning)
                    if reached is not None:
                        next_key=f"priority-{target}-{ordinal}-approach"
                        replay_save(facade,independent,key,commands,reached,next_key)
                        attempt.update(source_position=position_row(reached.player_position),
                                       approach_independent_replay_verified=True,
                                       approach_independent_disk_reopen_verified=True)
                        require(reached.player_state.character.fields["level"]==1,"fresh level drift")
                        visible=[i for i in facade.discover_interactions(reached) if i.transition_id==tid]
                        require(len(visible)==1 and visible[0].allowed and visible[0].execution_supported,
                                "qualified priority interaction not discoverable")
                        dispatched=facade.dispatch_interaction(reached,tid)
                        other=independent.dispatch_interaction(independent.continue_game(next_key),tid)
                        require(dispatched.decision.allowed and not dispatched.decision.consumed_state and
                                dispatched==other and position_row(dispatched.session.player_position)==candidate["target"],
                                "priority dispatch differs")
                        require(dispatched.session.player_state==reached.player_state and
                                dispatched.session.world_flags==reached.world_flags,"priority gate mutated player or flags")
                        arrived=dispatched.session
                        require(facade.read_viewport(arrived,radius=1)==independent.read_viewport(other.session,radius=1),
                                "priority arrival payload differs")
                        arrival_key=f"priority-{target}-{ordinal}-arrival"
                        facade.save_game(arrival_key,arrived)
                        require(independent.continue_game(arrival_key)==arrived,"priority arrival disk reopen differs")
                        attempt.update(dialogue_dispatched=True,arrival=position_row(arrived.player_position),
                                       independent_dispatch_verified=True,arrival_payload_verified=True,
                                       arrival_disk_reopen_verified=True,player_state_preserved=True)
                        arrival_seeds[arrival_key]=arrived.player_position
                        dispatch_verified=True
                        break
            results.append(dict(source_floor=floor,target_floor=target,source_rect=candidate["source_rect"],
                                level_one_source_predicate=candidate["level_one_predicate_only"],attempts=attempts,
                                dialogue_dispatched=dispatch_verified))
        frontier=expand_priority_arrivals(facade,independent,arrival_seeds,
                                          [floor for _,floor in starts.values()])
        legacy=verify_20607_reference(facade,independent,frontier,a.npc_dir,a.setup)
        alternate=verify_alternate_20606_chain(facade,independent,frontier,a.npc_dir,a.setup,legacy)
        return dict(schema="stoneage.map-world.priority-ingress-walk.r5",rows=results,
                    post_dialogue_frontier=frontier,
                    legacy_level_chain_20607=legacy,
                    alternate_20606_chain=alternate,
                    raw_assets_published=False,new_active_edges=0,
                    opt_in_dialogue_contracts=2,verified_dialogue_dispatches=sum(r["dialogue_dispatched"] for r in results),
                    synthetic_relocation=False,
                    actual_recovered25_input=True,full_world_verified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn"):
        p.add_argument("--"+name,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
if __name__=="__main__":main()
