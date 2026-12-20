"""Real recovered25 map-stage session smoke; no raw payloads are published.

Public CI verifies canonical movement/collision/save and joins the exact DAT
identity to the public MAP09 receipt, not private pixels. Optional owner-local
--map09 verifies actual viewport pixels as well. No original executable run.
"""
from __future__ import annotations
import argparse
from heapq import heappop, heappush
from itertools import count
from hashlib import sha256
import json
import struct
from pathlib import Path
import tempfile
from time import monotonic
from tools.stoneage_map_world_start import make_facade,ROOT
from tools.stoneage_map_world_initial_stone import load_initial_stone
from dataclasses import replace
from types import MappingProxyType
from tools.stoneage_singleplayer_domain import PlayerState
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_map_world_server_visual import ServerVillageViewportSource, canonical_server_pins
from tools.stoneage_recovered25_region_payload import (
    CLIENT_DAT_THREE_PLANE, SERVER_LS2MAP_TWO_PLANE, EVENT_PLANE_PRESENT, EVENT_PLANE_SEPARATE,
)
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_npc_joint_smoke import verify_village_npcs
from tools.stoneage_map_world_shop_entry_smoke import verify_shop_entry

REPORT=ROOT/"research/recovered/STONEAGE-MAP09-691-SOURCE-READY-SCENES-R1.json"
REPORT_SHA="bff796baed613c0308162602038b4f3a23db55f689ac97b9d8f62547550ea193"
STEPS=((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))

def require(ok,reason):
    if not ok:raise ValueError(reason)

def directed_floor_coverage(topology, origins):
    """Directed unconditional floor graph only; not a walkability certificate."""
    floors=set(topology.maps)
    require(bool(origins) and set(origins)<=floors,"graph origin outside topology")
    adjacency={floor:set() for floor in floors}
    active_count=0
    for edge in topology.legacy_warps:
        if not edge.active or edge.time_token is not None:
            continue
        src,dst=edge.source.floor_id,edge.destination.floor_id
        require(src in floors and dst in floors,"graph edge outside topology")
        adjacency[src].add(dst)
        active_count+=1
    def reachable(start):
        seen={start}
        queue=[start]
        while queue:
            for dest in adjacency[queue.pop()]-seen:
                seen.add(dest)
                queue.append(dest)
        return seen
    by_origin={str(floor):reachable(floor) for floor in sorted(set(origins))}
    union=set().union(*by_origin.values())
    return dict(active_unconditional_edges=active_count,
                unique_directed_floor_pairs=sum(map(len,adjacency.values())),
                reachable_counts_by_origin={k:len(v) for k,v in by_origin.items()},
                reachable_floor_ids=sorted(union),unreachable_floor_ids=sorted(floors-union),
                movement_verified=False)


def audit_world_coverage(stack, maps, image_keys, server_pins):
    """Read every canonical payload; assess full-floor image-key admission.

    This does not walk each floor or decode private pixels, and does not
    turn graph reachability into actual movement certification.
    """
    provider=stack.region_provider
    router=stack.collision_router
    topology=stack.world_adapter.topology
    floors=set(topology.maps)
    require(set(provider.plan.floor_ids)==floors,"coverage topology drift")
    require(set(server_pins)==set(provider.plan.supplemental_ls2map_floor_ids),
            "server visual source plan drift")
    require(router is not None and set(router.floor_ids)==floors,
            "coverage collision route drift")
    counts={"client_dat":0,"server_ls2map":0,"full_client_crosswalk":0,
            "full_server_image_keys":0,"server_missing_image_keys":0,
            "client_missing_crosswalk":0}
    ready=[];gaps=[];gap_details=[]
    from collections import Counter
    missing_by_floor=Counter()
    missing_occurrences=Counter()
    for floor in sorted(floors):
        w,h,tile,obj,event,digest,kind,event_status=provider._full_payload(floor)
        definition=topology.maps[floor]
        require((w,h)==(definition.width,definition.height) and
                definition.provenance is not None and digest==definition.provenance.payload_sha256,
                "coverage payload identity drift")
        needed={v for plane in (tile,obj) for v in plane if v>99}
        absent=needed-image_keys
        missing_by_floor.update(absent)
        missing_occurrences.update(v for plane in (tile,obj) for v in plane if v in absent)
        if kind==CLIENT_DAT_THREE_PLANE:
            counts["client_dat"]+=1
            row=maps.get(str(floor))
            admitted=(row is not None and row["source_sha256"]==digest
                      and row["geometry"]==[w,h] and not absent)
            counts["full_client_crosswalk" if admitted else "client_missing_crosswalk"]+=1
        else:
            require(kind==SERVER_LS2MAP_TWO_PLANE and event is None and
                    event_status==EVENT_PLANE_SEPARATE,"coverage server plane boundary")
            require(server_pins[floor][1:]==((w,h),digest),"coverage server pin drift")
            counts["server_ls2map"]+=1
            admitted=not absent
            counts["full_server_image_keys" if admitted else "server_missing_image_keys"]+=1
        if admitted:
            ready.append(floor)
        else:
            gaps.append(floor)
            gap_details.append(dict(floor_id=floor,source_kind=kind,
                                    missing_image_aliases=sorted(absent),
                                    client_crosswalk_required=kind==CLIENT_DAT_THREE_PLANE and not absent))
    require(len(ready)+len(gaps)==len(floors),"coverage partition")
    return dict(canonical_floors=len(floors),**counts,
                collision_server_routes=len(router.server_floor_ids),
                collision_client_routes=len(router.client_floor_ids),
                image_key_ready_floor_ids=ready,visual_gap_floor_ids=gaps,
                visual_gap_details=gap_details,
                missing_distinct_aliases=len(missing_by_floor),
                most_widespread_missing_aliases=[
                    [key,n,missing_occurrences[key]] for key,n in
                    sorted(missing_by_floor.items(),key=lambda r:(-r[1],r[0]))[:30]],
                all_floor_movement_verified=False,all_floor_private_pixels_verified=False,
                original_same_deployment_verified=False)

def expanded_image_coverage(stack, base_coverage, gap_decode, dat_pins):
    """Join actual canonical payload identities to all preserved DAT pins and strict pixels.

    The MAP09 historical 691-scene catalogue is unchanged; this is a separate
    source qualification, not full-map rendering or native palette verification.
    """
    provider=stack.region_provider
    topology=stack.world_adapter.topology
    strict={row["alias"] for row in gap_decode["records"] if row["status"]=="strict"}
    gaps=base_coverage["visual_gap_details"]
    ready=set(base_coverage["image_key_ready_floor_ids"])
    rows=[]
    for gap in gaps:
        floor=gap["floor_id"]
        w,h,tile,obj,event,digest,kind,event_status=provider._full_payload(floor)
        definition=topology.maps[floor]
        require(definition.provenance is not None and
                (w,h,digest)==(definition.width,definition.height,definition.provenance.payload_sha256)
                and kind==gap["source_kind"],"expanded coverage canonical identity drift")
        remaining=sorted(set(gap["missing_image_aliases"])-strict)
        dat_match=None
        if kind==CLIENT_DAT_THREE_PLANE:
            dat_match=dat_pins.get(f"{floor}.dat")== (8+6*w*h,digest)
            require(event is not None and event_status==EVENT_PLANE_PRESENT,"expanded DAT event drift")
        else:
            require(kind==SERVER_LS2MAP_TWO_PLANE and event is None and
                    event_status==EVENT_PLANE_SEPARATE,"expanded LS2MAP plane drift")
        eligible=not remaining and dat_match is not False
        if eligible:
            ready.add(floor)
        rows.append(dict(floor_id=floor,exact_full_DAT_pin_match=dat_match,
                         canonical_payload_sha256=digest,geometry=[w,h],
                         old_crosswalk_only=gap["client_crosswalk_required"],
                         remaining_aliases=remaining,source_candidate_complete=eligible))
    require(ready<=set(topology.maps),"expanded coverage escaped topology")
    return dict(source_candidate_complete_floor_ids=sorted(ready),
                remaining_floor_ids=sorted(set(topology.maps)-ready),
                gap_rows=rows,strict_candidate_aliases=len(strict),
                crosswalk_only_exact_matches=sum(r["old_crosswalk_only"] and r["exact_full_DAT_pin_match"] is True for r in rows),
                actual_full_floor_pixels_verified=False,private_runtime_joint_verified=False)


def decode_missing_rows(wanted, adrn, real, real_size, palette, emit_png=None):
    """Exact unique alias only; never choose a duplicate or invent a pixel."""
    from tools.stoneage_item06_mixed25_item_pixels import resolve_aliases, render_bitmap
    matches=resolve_aliases(adrn,wanted)
    records=[]
    for key in sorted(wanted):
        rows=matches.get(key,[])
        row=dict(alias=key,match_count=len(rows))
        records.append(row)
        if len(rows)!=1:
            row["status"]="ABSENT" if not rows else "AMBIGUOUS"
            continue
        index,record=rows[0]
        bitmap,start,size,xoff,yoff,width,height=struct.unpack_from("<IIIiiii",record)
        row.update(index=index,bitmap=bitmap,xoff=xoff,yoff=yoff,width=width,height=height,
                   record_sha256=sha256(record).hexdigest())
        if not (16<=size<=1_000_000 and start+size<=real_size and
                0<width<=1024 and 0<height<=1024):
            row["status"]="OUTSIDE_BOUNDED_RD_EXTENT"
            continue
        real.seek(start)
        block=real.read(size)
        require(len(block)==size,"short exact REAL block")
        row["rd_sha256"]=sha256(block).hexdigest()
        status,error,indices,png=render_bitmap(block,width,height,palette)
        row["status"]=status
        if error is not None:
            row["decode_error"]=error
        if indices is not None and png is not None:
            row.update(indices_sha256=sha256(indices).hexdigest(),candidate_png_sha256=sha256(png).hexdigest())
            if status=="strict" and emit_png is not None:
                emit_png(key,png)
    return records


def verify_missing_images(coverage, adrn_path, real_path, palette_path, emit_png=None):
    """Actual original recovered25 resources; only derived receipts leave this run."""
    from collections import Counter
    from tools.stoneage_item06_mixed25_item_pixels import ASSETS, source_pin
    from tools.stoneage_tw10_palette import initial_rgb
    for path,name in ((adrn_path,"adrn_15.bin"),(real_path,"real_15.bin"),(palette_path,"Palet_1.sap")):
        source_pin(path,ASSETS[name])
    gaps=coverage["visual_gap_details"]
    wanted={key for row in gaps for key in row["missing_image_aliases"]}
    require(len(wanted)==coverage["missing_distinct_aliases"],"missing alias inventory drift")
    with real_path.open("rb") as real:
        rows=decode_missing_rows(wanted,adrn_path.read_bytes(),real,ASSETS["real_15.bin"][0],
                                 initial_rgb(palette_path.read_bytes()),emit_png=emit_png)
    decoded={r["alias"] for r in rows if "indices_sha256" in r and "candidate_png_sha256" in r}
    fully_covered=[g["floor_id"] for g in gaps if not g["client_crosswalk_required"]
                   and set(g["missing_image_aliases"])<=decoded]
    return dict(source_pins=ASSETS,source_scope="EXACT_RECOVERED25_ADRN_REAL_AND_PINNED_PALETTE",
                attempted=len(wanted),status_counts=dict(Counter(r["status"] for r in rows)),
                decoded_alias_count=len(decoded),records=rows,
                candidate_complete_gap_floor_ids=fully_covered,
                native_palette_or_renderer_verified=False,private_runtime_admission_verified=False,
                raw_assets_published=False)


def position_row(p):
    return [p.floor_id,p.x,p.y]


def search_outbound(facade, start, target_floor, limit=768, *, exact_source=None, diagnostic=None):
    """Bounded same-floor search through actual one-cell commands only.

    No synthetic relocation, no NPC/conditional transition activation.
    Returns a replayable path or explicit unresolved status.
    """
    topology=facade.coordinator.topology
    origin=start.player_position
    sources={e.source for e in topology.legacy_warps if
             e.active and e.time_token is None and e.source.floor_id==origin.floor_id
             and e.destination.floor_id==target_floor}
    if exact_source is not None:
        sources.intersection_update({exact_source})
    if diagnostic is not None:
        diagnostic.update(origin=position_row(origin),
                          target_sources=sorted(position_row(q) for q in sources),
                          skipped_unrelated_warp=0,blocked_reason_counts={},
                          blocked_samples=[],expanded_positions=[])
    if not sources:
        return None,(),0,"NO_ACTIVE_EDGE"
    def distance(p):
        return min(max(abs(p.x-q.x),abs(p.y-q.y)) for q in sources)
    queue=[];serial=count()
    heappush(queue,(distance(origin),next(serial),start,()))
    # Landing on a warp does not activate it. For an explicit return via
    # that cell, allow a real step off followed by a real step back onto it.
    seen=set() if exact_source==origin else {origin}
    expanded=0
    while queue and expanded<limit:
        _,_,current,path=heappop(queue)
        expanded+=1
        p=current.player_position
        if diagnostic is not None and len(diagnostic["expanded_positions"])<48:
            diagnostic["expanded_positions"].append(position_row(p))
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if not topology.is_valid_position(q):
                continue
            # Avoid unrelated transfer cells and loops before issuing commands.
            if q in seen:
                continue
            edge=topology.active_warp_at(q)
            if edge is not None and q not in sources:
                if diagnostic is not None:
                    diagnostic["skipped_unrelated_warp"]+=1
                continue
            result=facade.move_one_cell(current,destination=q)
            res=result.resolution
            if not res.moved:
                require(result.session.player_position==p,"outbound blocked position drift")
                if diagnostic is not None:
                    static=result.static_collision
                    dynamic=result.dynamic_collision
                    reason=(static.reason if static is not None and not static.allowed else
                            dynamic.reason if dynamic is not None and not dynamic.allowed else
                            res.blocked_reason)
                    reason=reason or "UNKNOWN_REJECTION"
                    counts=diagnostic["blocked_reason_counts"]
                    counts[reason]=counts.get(reason,0)+1
                    if len(diagnostic["blocked_samples"])<48:
                        diagnostic["blocked_samples"].append(dict(
                            origin=position_row(p),destination=position_row(q),reason=reason,
                            static_allowed=static.allowed if static is not None else None,
                            dynamic_allowed=dynamic.allowed if dynamic is not None else None,
                            occupancy_count=len(result.live_occupancy_object_ids),
                            provider=result.collision_provider_kind))
                continue
            end=result.session.player_position
            if res.warp_triggered:
                require(q in sources and edge is not None and end==edge.destination and
                        end.floor_id==target_floor and res.encounter_suppressed,
                        "outbound warp differs from exact edge")
                return result.session,path+(q,),expanded,"REACHED"
            require(end==q and end.floor_id==origin.floor_id,"outbound ordinary step drift")
            seen.add(q)
            heappush(queue,(len(path)+1+distance(q),next(serial),result.session,path+(q,)))
    return None,(),expanded,"SEARCH_BOUND_REACHED" if queue else "SEARCH_EXHAUSTED"

def fourth_village_exit_witnesses(facade, independent, birth_key):
    """Try every active ordinary exit of the actual fourth birth room separately.

    No artificial relocation or relaxation of static/dynamic collision. Even
    alternate arrival points must be reached by exact commands from disk.
    """
    birth=facade.continue_game(birth_key)
    topology=facade.coordinator.topology
    sources=sorted({e.source for e in topology.legacy_warps
                    if e.active and e.time_token is None and
                    e.source.floor_id==birth.player_position.floor_id and
                    e.destination.floor_id==4000},key=lambda p:(p.x,p.y))
    rows=[]
    def replay(start,path,expected):
        for q in path:
            step=independent.move_one_cell(start,destination=q)
            require(step.resolution.moved,"fourth village independent replay blocked")
            start=step.session
        require(start==expected,"fourth village independent replay differs")
    for i,source in enumerate(sources):
        diagnostic={}
        arrival,path,expanded,status=search_outbound(facade,birth,4000,limit=512,
                                                       exact_source=source,diagnostic=diagnostic)
        row=dict(birth_exit=position_row(source),status=status,expanded=expanded,
                 actual_commands=len(path),diagnostic=diagnostic,routes=[])
        rows.append(row)
        if arrival is None:
            continue
        replay(independent.continue_game(birth_key),path,arrival)
        key=f"map-world-fourth-arrival-{i}"
        facade.save_game(key,arrival)
        require(independent.continue_game(key)==arrival,"fourth village arrival disk mismatch")
        row.update(arrival=position_row(arrival.player_position),independent_replay_verified=True,
                   independent_disk_reopen_verified=True)
        for target in (4002,200):
            trace={}
            reached,steps,expanded,status=search_outbound(facade,arrival,target,limit=4096,diagnostic=trace)
            route=dict(target_floor=target,status=status,expanded=expanded,
                       actual_commands=len(steps),diagnostic=trace)
            row["routes"].append(route)
            if reached is None:
                continue
            replay(independent.continue_game(key),steps,reached)
            slot=f"map-world-fourth-arrival-{i}-to-{target}"
            facade.save_game(slot,reached)
            require(independent.continue_game(slot)==reached,"fourth village outbound disk mismatch")
            route.update(destination=position_row(reached.player_position),
                         independent_replay_verified=True,independent_disk_reopen_verified=True)
    return rows


def rank_outdoor_targets(topology, starts, excluded, limit_per_floor=4, excluded_attempts=frozenset()):
    """One closest saved origin per destination, with deterministic ties.
    
    Distance is a search heuristic, never a proof of coordinate reachability.
    """
    ranked=[]
    for floor in sorted({p.floor_id for p in starts.values()}):
        by_target={}
        for e in topology.legacy_warps:
            if not e.active or e.time_token is not None or e.source.floor_id!=floor:
                continue
            target=e.destination.floor_id
            if target==floor or target in excluded:
                continue
            for key,p in starts.items():
                if p.floor_id!=floor or (p.floor_id,p.x,p.y,target) in excluded_attempts:
                    continue
                distance=max(abs(p.x-e.source.x),abs(p.y-e.source.y))
                candidate=(distance,target,key)
                if target not in by_target or candidate<by_target[target]:
                    by_target[target]=candidate
        ranked.extend((floor,distance,target,key) for distance,target,key in
                      sorted(by_target.values())[:limit_per_floor])
    return ranked


def verify_outdoor_expansion(facade, independent, source_keys, excluded, inspect_payload, report_stage, *, required_floors=(100,200), limit_per_floor=4, max_targets=None, search_limit=4096, excluded_attempts=frozenset()):
    starts={key:facade.continue_game(key) for key in source_keys}
    if required_floors is not None:
        require({s.player_position.floor_id for s in starts.values()}==set(required_floors),
                "outdoor expansion must start from required actual floors")
    plan=rank_outdoor_targets(facade.coordinator.topology,
          {k:s.player_position for k,s in starts.items()},excluded,limit_per_floor=limit_per_floor,
          excluded_attempts=excluded_attempts)
    # Global nearest first in multi-hop mode. Preserve the original first-batch order.
    if max_targets is not None:
        plan=sorted(plan,key=lambda row:(row[1],row[0],row[2],row[3]))
    rows=[]
    reached=set()
    for floor,distance,target,key in plan:
        if max_targets is not None and len(rows)>=max_targets:
            break
        if target in reached:
            continue
        report_stage("outdoor_expansion_search",target)
        limit=search_limit
        got,path,expanded,status=search_outbound(facade,starts[key],target,limit=limit)
        row=dict(origin_floor=floor,origin_save=key,target_floor=target,
                 origin=position_row(starts[key].player_position),
                 heuristic_distance=distance,search_limit=limit,expanded=expanded,
                 status=status,actual_commands=len(path))
        rows.append(row)
        if got is None:
            continue
        replay=independent.continue_game(key)
        for command in path:
            step=independent.move_one_cell(replay,destination=command)
            require(step.resolution.moved,"outdoor expansion independent movement blocked")
            replay=step.session
        require(replay==got and got.player_position.floor_id==target,
                "outdoor expansion independent route differs")
        payload=inspect_payload(facade,got)
        save_key=f"map-world-expanded-{floor}-{target}"
        facade.save_game(save_key,got)
        require(independent.continue_game(save_key)==got,"outdoor expansion disk reopen differs")
        reached.add(target)
        row.update(destination=position_row(got.player_position),payload_verified=True,
                   destination_absent_base_image_count=len(payload["absent_from_base_MAP09"]),
                   independent_replay_verified=True,independent_disk_reopen_verified=True)
    return rows


def verify_multihop_frontier(facade, independent, initial_rows, excluded, inspect_payload, report_stage,
                             *, rounds=3, max_targets=24):
    """Only disk-reopened successful destinations seed subsequent waves."""
    known=set(excluded)
    frontier=[]
    for row in initial_rows:
        if row["status"]=="REACHED":
            require(row["independent_disk_reopen_verified"] and row["independent_replay_verified"],
                    "frontier seed not independently verified")
            known.add(row["target_floor"])
            frontier.append(f"map-world-expanded-{row['origin_floor']}-{row['target_floor']}")
    rows=[]
    for wave in range(1,rounds+1):
        if not frontier or len(rows)>=max_targets:
            break
        report_stage("multihop_frontier_wave",wave)
        batch=verify_outdoor_expansion(facade,independent,frontier,known,
                    inspect_payload,report_stage,required_floors=None,limit_per_floor=2,
                    max_targets=max_targets-len(rows))
        frontier=[]
        for row in batch:
            row["wave"]=wave
            if row["status"]=="REACHED":
                require(row["target_floor"] not in known,"frontier repeated verified target")
                known.add(row["target_floor"])
                frontier.append(f"map-world-expanded-{row['origin_floor']}-{row['target_floor']}")
        rows.extend(batch)
    return dict(attempts=rows,newly_verified_floor_ids=sorted(known-set(excluded)-
                {r["target_floor"] for r in initial_rows if r["status"]=="REACHED"}),
                max_rounds=rounds,max_targets=max_targets,remaining_frontier_keys=frontier,
                complete_world_verified=False)


def verify_persistent_frontier(facade, independent, origin_keys, prior_rows, excluded,
                               inspect_payload, report_stage, *, rounds=3, max_targets=24):
    """Keep all independently reopened origins; failed origin/target pairs are not retried."""
    keys=set(origin_keys)
    known=set(excluded)
    attempted=set()
    def consume(row):
        attempted.add((*row["origin"],row["target_floor"]))
        if row["status"]=="REACHED":
            require(row["independent_disk_reopen_verified"] and row["independent_replay_verified"],
                    "persistent frontier seed not verified")
            keys.add(f"map-world-expanded-{row['origin_floor']}-{row['target_floor']}")
            known.add(row["target_floor"])
    for row in prior_rows:
        consume(row)
    initial=set(known)
    rows=[]
    for wave in range(1,rounds+1):
        if not keys or len(rows)>=max_targets:
            break
        report_stage("persistent_frontier_wave",wave)
        batch=verify_outdoor_expansion(facade,independent,sorted(keys),known,
                    inspect_payload,report_stage,required_floors=None,limit_per_floor=4,
                    max_targets=max_targets-len(rows),excluded_attempts=frozenset(attempted))
        if not batch:
            break
        for row in batch:
            row["wave"]=wave
            consume(row)
        rows.extend(batch)
    return dict(attempts=rows,newly_verified_floor_ids=sorted(known-initial),
                retained_origin_count=len(keys),unique_attempted_position_target_pairs=len(attempted),
                max_rounds=rounds,max_targets=max_targets,complete_world_verified=False)


def verify_arrival_views(facade,independent,starts,viewport):
    """Check actual reopened positions with the owner's images, in memory only."""
    frames=[]
    for key,pos in sorted(starts.items()):
        state=independent.continue_game(key)
        require(state.player_position==pos and facade.continue_game(key)==state,
                "arrival frame save drift")
        region=independent.read_viewport(state)
        image,receipt=viewport.frame(region,pos)
        server=region.payload.source_kind==SERVER_LS2MAP_TWO_PLANE
        require(region.payload.source_kind in (CLIENT_DAT_THREE_PLANE,SERVER_LS2MAP_TWO_PLANE) and
                image.size==(960,640) and receipt["floor"]==pos.floor_id and
                receipt["payload_sha256"]==region.payload.payload_sha256 and
                receipt["exact_runtime_LS2MAP_planes_verified"] is server and
                receipt["exact_runtime_DAT_planes_verified"] is (not server) and
                receipt["player_marker_only"] is False and receipt.get("actor_source_preview_verified") is True,
                "arrival frame identity or actor missing")
        frames.append((key,position_row(pos),sha256(image.tobytes()).hexdigest()))
    return dict(reopened_frames=len(frames),distinct_positions=len(set(starts.values())),
                distinct_floors=len({p.floor_id for p in starts.values()}),
                frame_list_sha256=sha256(json.dumps(frames,separators=(",",":")).encode()).hexdigest(),
                original_renderer_verified=False)


def alternate_entry(topology,starts,known,tried):
    """Work back through missing landings, never through a fabricated route.

    A route may have to descend a series of floors and return on another
    side of each. Use the graph only to rank which exact warp to walk to.
    """
    edges=[e for e in topology.legacy_warps if e.active and e.time_token is None]
    boundary={e.source.floor_id for e in edges
              if e.source.floor_id in known and e.destination.floor_id not in known}
    landed=set(starts.values())
    visited=set()
    while boundary:
        visited.update(boundary)
        upstream=set()
        choices=[]
        for edge in edges:
            q=edge.source
            if (edge.destination.floor_id not in boundary or edge.destination in landed
                    or q.floor_id not in known):
                continue
            upstream.add(q.floor_id)
            for key,p in starts.items():
                if p.floor_id==q.floor_id and (p,q) not in tried:
                    distance=max(abs(p.x-q.x),abs(p.y-q.y))
                    choices.append((distance,q.floor_id,q.x,q.y,key,edge))
        if choices:
            *_,key,edge=min(choices,key=lambda row:row[:-1])
            return key,edge
        boundary=upstream-visited


def verify_directed_frontier(facade,independent,prior_rows,excluded,inspect_payload,report_stage,
                             *,max_retries=8,max_followups=8,search_limit=32768,planner=None,
                             previous_directed=(),reuse_expanded_arrivals=False,entry_saves=None,
                             max_alternates=0,arrival_viewport=None,chatroom_npc_dir=None,chatroom_roundtrips=False):
    """Retry only real failed origin/target pairs; expand successful new arrivals.

    The historical bounded search receipts are retained. Every newly planned
    route must pass the canonical executor and independent disk replay.
    """
    if planner is None:
        from tools.stoneage_map_world_priority_ingress_walk import planned_walk
        planner=planned_walk
    require(max_retries>=0 and max_followups>=0 and max_alternates>=0 and search_limit>0,
            "invalid directed frontier limits")
    known=set(excluded)
    # Retain every distinct start, including different landings on the same
    # floor. Rank by position only and reopen the selected save before walking.
    starts={}
    for row in prior_rows:
        if row["status"]=="REACHED":
            require(row["independent_replay_verified"] and row["independent_disk_reopen_verified"],
                    "directed frontier historical seed not verified")
            known.add(row["target_floor"])
    attempted=set()
    for row in previous_directed:
        attempted.add((*row["origin"],row["target_floor"]))
        if row["status"]!="REACHED":continue
        require(row["independent_replay_verified"] and row["independent_disk_reopen_verified"] and
                row["payload_verified"],"directed continuation seed not verified")
        key=row["destination_save"]
        state=facade.continue_game(key)
        require(position_row(state.player_position)==row["destination"] and
                state.player_position.floor_id==row["target_floor"] and independent.continue_game(key)==state,
                "directed continuation save drift")
        starts[key]=state.player_position
        known.add(row["target_floor"])
    expanded_seed_rows=[]
    if reuse_expanded_arrivals:
        for row in prior_rows:
            if row["status"]!="REACHED":continue
            require(row["payload_verified"],"expanded arrival payload not verified")
            key=f"map-world-expanded-{row['origin_floor']}-{row['target_floor']}"
            state=facade.continue_game(key)
            other=independent.continue_game(key)
            require(position_row(state.player_position)==row["destination"] and
                    state.player_position.floor_id==row["target_floor"] and other==state,
                    "expanded arrival save drift")
            require(inspect_payload(facade,state)==inspect_payload(independent,other),
                    "expanded arrival independent payload differs")
            if key not in starts:
                expanded_seed_rows.append(dict(save_key=key,position=row["destination"],
                    payload_verified=True,independent_disk_reopen_verified=True))
                starts[key]=state.player_position
    if entry_saves is not None:
        for key,expected in sorted(entry_saves.items()):
            state=facade.continue_game(key)
            other=independent.continue_game(key)
            require(key not in starts and position_row(state.player_position)==expected and
                    state.player_position.floor_id in excluded and state==other,
                    "entry origin save drift")
            require(inspect_payload(facade,state)==inspect_payload(independent,other),
                    "entry origin independent payload differs")
            starts[key]=state.player_position
        require({p.floor_id for p in starts.values()}==known,
                "known floor lacks verified origin save")
    initial=set(known)
    rows=[]
    alternate_rows=[]
    tried_entries=set()
    def attempt(key,floor,target,phase,expected_origin=None,edge=None):
        start=facade.continue_game(key)
        origin=position_row(start.player_position)
        require(origin[0]==floor and (expected_origin is None or origin==expected_origin),
                "directed frontier original save drift")
        require(independent.continue_game(key)==start,"directed frontier seed reopen drift")
        if edge is None:
            identity=(*origin,target)
            if target in known or identity in attempted:return
            attempted.add(identity)
            report_stage("directed_frontier_"+phase,target)
            got,path,expanded,status,diagnostic=planner(facade,start,target_floor=target,limit=search_limit)
        else:
            tried_entries.add((start.player_position,edge.source))
            report_stage("directed_frontier_alternate",target)
            got,path,expanded,status=search_outbound(facade,start,target,limit=search_limit,
                                                     exact_source=edge.source)
            diagnostic=dict(exact_source=position_row(edge.source),
                            expected_landing=position_row(edge.destination))
        row=dict(phase=phase,origin_floor=floor,origin=origin,origin_save=key,target_floor=target,
                 status=status,expanded=expanded,search_limit=search_limit,actual_commands=len(path),
                 collision_planning=diagnostic)
        (rows if edge is None else alternate_rows).append(row)
        if got is None:
            require(status!="REACHED" and not path,"invalid unsuccessful route")
            return
        require(status=="REACHED" and got.player_position.floor_id==target and bool(path),
                "directed frontier wrong arrival")
        if edge is not None:
            require(path[-1]==edge.source and got.player_position==edge.destination,
                    "alternate landing differs from selected warp")
        replay=independent.continue_game(key)
        for q in path:
            step=independent.move_one_cell(replay,destination=q)
            require(step.resolution.moved,"directed frontier replay refused")
            replay=step.session
        require(replay==got,"directed frontier independent route differs")
        payload=inspect_payload(facade,got)
        require(inspect_payload(independent,replay)==payload,"directed frontier independent payload differs")
        dest_key=f"map-world-directed-{floor}-{target}"
        if edge is not None:
            dest_key=f"map-world-alt-{target}-{edge.destination.x}-{edge.destination.y}"
        facade.save_game(dest_key,got)
        require(independent.continue_game(dest_key)==got,"directed frontier disk reopen differs")
        row.update(destination=position_row(got.player_position),destination_save=dest_key,
                   payload_verified=True,independent_replay_verified=True,independent_disk_reopen_verified=True)
        known.add(target);starts[dest_key]=got.player_position
    failures=sorted((r for r in prior_rows if r["status"]=="SEARCH_BOUND_REACHED"),
                    key=lambda r:(r.get("heuristic_distance",0),r["origin_floor"],r["target_floor"],r["origin_save"]))
    for old in failures:
        if len(rows)>=max_retries:break
        attempt(old["origin_save"],old["origin_floor"],old["target_floor"],"retry",old["origin"])
    retry_count=len(rows)
    for wave in range(max_followups+max_alternates):
        if not starts or len(rows)-retry_count>=max_followups:break
        plan=rank_outdoor_targets(facade.coordinator.topology,starts,known,limit_per_floor=2,
                                 excluded_attempts=frozenset(attempted))
        if not plan:
            if len(alternate_rows)>=max_alternates:break
            candidate=alternate_entry(facade.coordinator.topology,starts,known,tried_entries)
            if candidate is None:break
            key,edge=candidate
            attempt(key,edge.source.floor_id,edge.destination.floor_id,"alternate",
                    position_row(starts[key]),edge)
            continue
        before=len(rows)
        for floor,distance,target,key in sorted(plan,key=lambda r:(r[1],r[0],r[2],r[3])):
            if len(rows)-retry_count>=max_followups:break
            attempt(key,floor,target,"followup",position_row(starts[key]))
        if len(rows)==before:break
    result=dict(attempts=rows,newly_verified_floor_ids=sorted(known-initial),
                retry_attempt_count=retry_count,followup_attempt_count=len(rows)-retry_count,
                search_limit=search_limit,complete_world_verified=False)
    if reuse_expanded_arrivals:
        result["reused_expanded_arrivals"]=expanded_seed_rows
    if max_alternates:
        result.update(alternate_attempts=alternate_rows,alternate_limit=max_alternates)
    if entry_saves is not None:
        result.update(verified_entry_saves=entry_saves,
                      verified_floor_ids=sorted({p.floor_id for p in starts.values()}),
                      followup_limit=max_followups)
    if arrival_viewport is not None:
        result["private_arrival_views"]=verify_arrival_views(facade,independent,starts,arrival_viewport)
    if chatroom_npc_dir is not None:
        from tools.stoneage_map_world_chatroom_approach import verify_chatroom_approaches
        result["chatroom_approaches"]=verify_chatroom_approaches(facade,independent,starts,chatroom_npc_dir)
        if chatroom_roundtrips:
            from tools.stoneage_map_world_chatroom_reference import verify_chatroom_roundtrips, expand_chatroom_arrivals
            result["chatroom_reference_roundtrips"]=verify_chatroom_roundtrips(facade,independent,result["chatroom_approaches"],chatroom_npc_dir)
            result["chatroom_reference_expansion"]=expand_chatroom_arrivals(facade,independent,
                result["chatroom_reference_roundtrips"],sorted({p.floor_id for p in starts.values()}))
            from tools.stoneage_map_world_free_level_reference import verify_free_level_routes, expand_free_level_arrivals
            result["free_level_reference_routes"]=verify_free_level_routes(facade,independent,starts,chatroom_npc_dir)
            result["free_level_reference_expansion"]=expand_free_level_arrivals(facade,independent,
                result["free_level_reference_routes"],sorted({p.floor_id for p in starts.values()}))
            from tools.stoneage_map_world_dojo_paid_reference import verify_dojo_paid_routes, verify_dojo_infirmary_roundtrips
            result["dojo_paid_reference_routes"]=verify_dojo_paid_routes(facade,independent,starts,chatroom_npc_dir)
            result["dojo_infirmary_roundtrips"]=verify_dojo_infirmary_roundtrips(facade,independent,result["dojo_paid_reference_routes"])
            from tools.stoneage_map_world_chatroom_approach import verify_timed_village_approaches
            result["timed_village_approaches"]=verify_timed_village_approaches(facade,independent,starts,chatroom_npc_dir)
            from tools.stoneage_map_world_chatroom_approach import verify_timed_village_reference_roundtrips
            result["timed_village_reference_roundtrips"]=verify_timed_village_reference_roundtrips(facade,independent,result["timed_village_approaches"])
            from tools.stoneage_map_world_airplane_approach import verify_airplane_approaches
            result["airplane_6000_approaches"]=verify_airplane_approaches(facade,independent,starts,chatroom_npc_dir)
            from tools.stoneage_map_world_airplane_reference import verify_airplane_endpoints,expand_airplane_endpoints
            result["airplane_6000_reference"],airplane_seeds=verify_airplane_endpoints(facade,independent,result["airplane_6000_approaches"],chatroom_npc_dir)
            result["airplane_6000_expansion"]=expand_airplane_endpoints(facade,independent,airplane_seeds,sorted({p.floor_id for p in starts.values()}))
            from tools.stoneage_map_world_airplane_return_screen import verify_return_approach
            result["airplane_5100_return_approach"]=verify_return_approach(facade,independent,result["airplane_6000_reference"],airplane_seeds,chatroom_npc_dir)
            from tools.stoneage_map_world_airplane_return_reference import verify_reverse_endpoint,expand_reverse_region
            result["airplane_5100_reverse_reference"],reverse_seeds=verify_reverse_endpoint(facade,independent,result["airplane_5100_return_approach"],chatroom_npc_dir)
            result["airplane_5100_expansion"]=expand_reverse_region(facade,independent,reverse_seeds,sorted({p.floor_id for p in starts.values()}))
            from tools.stoneage_map_world_regional_replay import continue_region
            result["airplane_5100_continuation"]=continue_region(
                facade,independent,result["airplane_5100_reverse_reference"],result["airplane_5100_expansion"],
                sorted({p.floor_id for p in starts.values()}))
            if result["airplane_5100_continuation"]["status"] == "AUDITED":
                from tools.stoneage_map_world_regional_overlap import screen_region
                result["regional_gate_overlaps"]=screen_region(
                    chatroom_npc_dir,facade.coordinator.topology,
                    set(result["airplane_5100_continuation"]["reference_region_floor_ids"]))
                from tools.stoneage_map_world_regional_access import verify_access
                result["regional_access"]=verify_access(
                    facade,independent,result["airplane_5100_continuation"],result["regional_gate_overlaps"],
                    starts,chatroom_npc_dir)
            from tools.stoneage_map_world_mugen_reference import verify_mugen_reference
            result["mugen_timed_reference"]=verify_mugen_reference(facade,independent,result["airplane_6000_expansion"],chatroom_npc_dir)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for option in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn"):
        parser.add_argument("--"+option,type=Path,required=True)
    parser.add_argument("--client-real",type=Path)
    parser.add_argument("--client-palette",type=Path)
    parser.add_argument("--map09",type=Path)
    parser.add_argument("--actor-preview",type=Path)
    parser.add_argument("--npc-preview",type=Path)
    parser.add_argument("--classic-ui",type=Path)
    parser.add_argument("--village-exit-preview",type=Path)
    parser.add_argument("--village1000-preview",type=Path)
    parser.add_argument("--village3000-preview",type=Path)
    parser.add_argument("--village-all-preview",type=Path)
    parser.add_argument("--world-gap-preview",type=Path,
                        help="owner-local world supplement, also check actual arrival frames with actor")
    parser.add_argument("--chatroom-approaches",action="store_true",help="movement-only ticket issuer and gate approaches from retained saves")
    parser.add_argument("--chatroom-roundtrips",action="store_true",help="explicit bounded reconstruction reference, not native execution")
    parser.add_argument("--shop-entry",action="store_true",help="actual first-shop round trip and private source stock")
    parser.add_argument("--shop-preview", type=Path, help="optional owner-local SCENE14 archive")
    parser.add_argument("--shop-allow-index", action="store_true", help="allow old bundle numeric-only check")
    parser.add_argument("--shop-tk", action="store_true", help="exercise a real Tk click on the counter")
    parser.add_argument("--floor40-carrier",type=Path,help="isolated CI-only first ingress from freshly reached ordinary origins")
    parser.add_argument("--gate-prerequisites", action="store_true", help="verify original issuer sites and held map anchors")
    parser.add_argument("--blocked-gate-walk", action="store_true", help="replay blocked approaches and the ordinary 20301 return")
    parser.add_argument("--floor6000-ordinary-continuations",action="store_true",help="replay ordinary exits from real 6000 arrival")
    parser.add_argument("--floor40-pair-reference",action="store_true",help="isolated reciprocal landing reference; not default game")
    parser.add_argument("--floor40-regional-ingress",action="store_true",help="explicit third regional source in isolated ingress test")
    parser.add_argument("--floor40-paid-returns",action="store_true",help="test original paid return reference after actual ingress")
    parser.add_argument("--air-passenger-carrier",type=Path,help="isolated passenger route reference")
    a=parser.parse_args()
    require(a.air_passenger_carrier is None or a.chatroom_roundtrips,"passenger reference requires actual approaches")
    require(not a.gate_prerequisites or a.chatroom_roundtrips, "gate origins require the existing reference saves")
    require(not a.floor6000_ordinary_continuations or a.floor40_pair_reference,"continuations require real reciprocal landing")
    require(not a.floor40_pair_reference or a.floor40_carrier is not None,"pair reference requires carrier")
    require(not a.floor40_regional_ingress or a.floor40_carrier is not None,"regional ingress requires isolated carrier")
    require(not a.floor40_paid_returns or a.floor40_carrier is not None,"paid returns require actual ingress")
    require(not a.chatroom_roundtrips or a.chatroom_approaches,"chatroom roundtrips require verified approaches")
    require((a.client_real is None)==(a.client_palette is None),"REAL and palette must be paired")
    require(a.shop_entry or not (a.shop_preview or a.shop_allow_index or a.shop_tk),
            "shop verification flags require --shop-entry")
    require(a.village_exit_preview is None or a.map09 is not None,
            "village supplement requires MAP09")
    require(a.npc_preview is None or a.map09 is not None,"private NPC Tk requires MAP09")
    raw=REPORT.read_bytes()
    require(sha256(raw).hexdigest()==REPORT_SHA,"public MAP09 receipt identity")
    report=json.loads(raw)
    maps=report["maps"]
    public_keys={int(v) for v in report["qualified_image_aliases"]}
    require(a.map09 is not None or (a.village1000_preview is None and a.village3000_preview is None and a.village_all_preview is None),"village supplements require MAP09")
    server_visual=ServerVillageViewportSource(a.server_map_root,pins=canonical_server_pins())
    require(a.world_gap_preview is None or (a.map09 is not None and a.actor_preview is not None),
            "arrival frames require MAP09 and actor")
    viewport=SourceMapViewport(map09=a.map09,actor_preview=a.actor_preview,village_exit=a.village_exit_preview,village1000=a.village1000_preview,village3000=a.village3000_preview,village_all=a.village_all_preview,server_map_root=a.server_map_root,client_dat_dir=a.client_dat_dir,world_gap=a.world_gap_preview) if a.map09 else None
    counts=dict(birth_views=0,ordinary_moves=0,blocked_moves=0,disk_reopens=0,
                canonical_warps=0,admitted_warps=0,private_warp_views=0,private_pixel_views=0,
                destination_payload_views=0,destination_LS2MAP_views=0,destination_moves=0,destination_disk_reopens=0,
                private_destination_move_views=0,independent_server_views=0)
    warp_witnesses=[]
    outbound_witnesses=[]
    npc_witnesses=[]
    shop_witness=None
    def check_view(facade,session):
        region=facade.read_viewport(session)
        p=region.payload
        row=maps.get(str(p.floor_id))
        if p.source_kind==SERVER_LS2MAP_TWO_PLANE:
            require(viewport is not None,"private server viewport requires image source")
            image,receipt=viewport.frame(region,session.player_position)
            require(receipt["exact_runtime_LS2MAP_planes_verified"] and image.size==(960,640),"private server viewport verification")
            counts["private_pixel_views"]+=1
            return
        require(p.source_kind==CLIENT_DAT_THREE_PLANE,"actual runtime viewport lacks client DAT")
        partial=viewport is not None and viewport.map09.supports_partial_floor(p.floor_id)
        if row is not None:
            require(row["source_sha256"]==p.payload_sha256 and
                    row["geometry"]==[p.map_width,p.map_height],
                    "actual runtime viewport lacks exact MAP09 crosswalk")
        else:
            require(partial,"actual runtime viewport lacks exact MAP09 crosswalk")
        if viewport is not None:
            image,receipt=viewport.frame(region,session.player_position)
            require(receipt["exact_runtime_DAT_planes_verified"] and image.size==(960,640),
                    "private viewport verification")
            counts["private_pixel_views"]+=1
    def destination_payload(facade,session):
        # Canonical villages use exact supplemental server LS2MAP bytes, not
        # stable client DAT. Never synthesize an event plane or substitute DAT.
        p0=session.player_position
        region=facade.read_viewport(session)
        p=region.payload
        definition=facade.coordinator.topology.maps[p0.floor_id]
        provenance=definition.provenance
        require(((p.source_kind==CLIENT_DAT_THREE_PLANE and p.event_ids is not None and
                  p.event_plane_status==EVENT_PLANE_PRESENT) or
                 (p.source_kind==SERVER_LS2MAP_TWO_PLANE and p.event_ids is None and
                  p.event_plane_status==EVENT_PLANE_SEPARATE)) and
                p.floor_id==p0.floor_id and
                (p.map_width,p.map_height)==(definition.width,definition.height) and
                provenance is not None and p.payload_sha256==provenance.payload_sha256 and
                region.provenance.get("payload_sha256")==p.payload_sha256 and
                p.x1<=p0.x<=p.x2 and p.y1<=p0.y<=p.y2,
                "destination canonical payload/provenance drift")
        if p.source_kind==SERVER_LS2MAP_TWO_PLANE:
            require(server_visual.verify_region(p),"independent server rectangle verification failed")
            counts["independent_server_views"]+=1
        keys={v for plane in (p.tile_ids,p.object_ids) for v in plane if v>99}
        # Compare against the actual client DAT from the same verified carrier.
        # This is diagnostic only; never replace the canonical server planes.
        candidates=sorted(x for x in a.client_dat_dir.rglob("*")
                          if x.is_file() and x.name.lower()==f"{p.floor_id}.dat")
        comparison={"status":"CLIENT_DAT_NOT_UNIQUE","candidate_count":len(candidates)}
        if len(candidates)==1:
            data=candidates[0].read_bytes()
            require(len(data)>=8,"client comparison DAT truncated")
            w,h=struct.unpack_from("<II",data)
            require(w>0 and h>0 and len(data)==8+6*w*h,"client comparison DAT dimensions")
            comparison=dict(status="DIMENSIONS_DIFFER",DAT_sha256=sha256(data).hexdigest(),
                            geometry=[w,h])
            if (w,h)==(p.map_width,p.map_height):
                planes=[struct.unpack_from(f"<{w*h}H",data,8+2*w*h*i) for i in range(2)]
                diffs=[]
                for full,canonical in zip(planes,(p.tile_ids,p.object_ids)):
                    visible=tuple(full[y*w+x] for y in range(p.y1,p.y2+1) for x in range(p.x1,p.x2+1))
                    require(len(visible)==len(canonical),"comparison rectangle length")
                    diffs.append(sum(x!=y for x,y in zip(visible,canonical)))
                comparison.update(status="MATCH" if not any(diffs) else "DIFFER",
                                  tile_differences=diffs[0],object_differences=diffs[1])
        return dict(floor=p.floor_id,geometry=[p.map_width,p.map_height],
                    payload_sha256=p.payload_sha256,source_kind=p.source_kind,
                    event_plane_status=p.event_plane_status,distinct_image_keys=len(keys),
                    absent_from_base_MAP09=sorted(keys-public_keys),client_DAT_comparison=comparison)
    def attempts(facade,session):
        p=session.player_position
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if not facade.coordinator.topology.is_valid_position(q):
                continue
            yield facade.move_one_cell(session,destination=q)
    started=monotonic()
    def stage(name,ordinal=None):
        print(json.dumps(dict(stage=name,ordinal=ordinal,elapsed_s=round(monotonic()-started,2)),sort_keys=True),flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix="stoneage-world-smoke-") as d:
            a.saves=Path(d)
            stage("build_verified_stack")
            facade=make_facade(a)
            stage("verified_stack_ready")
            coverage=audit_world_coverage(facade.coordinator.stack,maps,
                viewport.map09.qualified_image_keys() if viewport is not None else public_keys,
                server_visual.pins)
            coverage["image_key_scope"]="OWNER_LOCAL_ADMITTED_PACKS" if viewport is not None else "PUBLIC_MAP09_INDEX_ONLY"
            stage("whole_world_payload_coverage_complete")
            gap_images=None
            expanded_images=None
            if a.client_real is not None:
                stage("gap_image_source_decode")
                gap_images=verify_missing_images(coverage,a.client_adrn,a.client_real,a.client_palette)
                stage("gap_image_source_decode_complete")
                from tools.stoneage_map08_private_dat_batch import pinned
                expanded_images=expanded_image_coverage(facade.coordinator.stack,coverage,gap_images,pinned())
                from tools.stoneage_map09_runtime_source import LineageDATSupplement
                old_pins=pinned()
                supplement=LineageDATSupplement(a.client_dat_dir,old_pins)
                checked=[]
                for floor in sorted(supplement.rows):
                    w,h,digest,planes=supplement.read(floor)
                    cw,ch,tile,obj,event,cdigest,kind,event_status=facade.coordinator.stack.region_provider._full_payload(floor)
                    require((w,h,digest)==(cw,ch,cdigest) and kind==CLIENT_DAT_THREE_PLANE and
                            event_status==EVENT_PLANE_PRESENT and event is not None,
                            "lineage DAT canonical source identity")
                    require(all(a==tuple(b) for a,b in zip(planes,(tile,obj,event))),
                            "lineage DAT independent full planes differ")
                    checked.append(dict(floor_id=floor,bytes=8+6*w*h,sha256=digest,geometry=[w,h],
                                        all_three_planes_verified=True))
                extended=expanded_image_coverage(facade.coordinator.stack,coverage,gap_images,
                                                 {**old_pins,**supplement.pins})
                expanded_images["lineage_DAT_supplement"] = dict(
                    checked=checked,source_candidate_complete_floor_ids=extended["source_candidate_complete_floor_ids"],
                    remaining_floor_ids=extended["remaining_floor_ids"],private_runtime_joint_verified=False,
                    actual_full_floor_pixels_verified=False)
                from tools.stoneage_map_world_gap_assets import verify_equivalent
                equivalent=verify_equivalent(a.client_adrn,a.client_real,a.client_palette)
                combined=dict(records=[*gap_images["records"],*equivalent.values()])
                duplicate_coverage=expanded_image_coverage(facade.coordinator.stack,coverage,combined,
                                                            {**old_pins,**supplement.pins})
                expanded_images["same_source_duplicate_equivalence"]=dict(
                    admitted_source_candidate_aliases=sorted(equivalent),
                    source_candidate_complete_floor_ids=duplicate_coverage["source_candidate_complete_floor_ids"],
                    remaining_floor_ids=duplicate_coverage["remaining_floor_ids"],
                    private_runtime_joint_verified=False,actual_full_floor_pixels_verified=False)
                from tools.stoneage_map_world_gap_assets import LATE_REPORT,late_visual_records
                late=late_visual_records(json.loads(LATE_REPORT.read_bytes()))
                all_candidates=dict(records=[*combined["records"],*late.values()])
                late_coverage=expanded_image_coverage(facade.coordinator.stack,coverage,all_candidates,
                                                      {**old_pins,**supplement.pins})
                require(duplicate_coverage["remaining_floor_ids"]==[100,200] and
                        not late_coverage["remaining_floor_ids"] and
                        len(late_coverage["source_candidate_complete_floor_ids"])==826,
                        "late visual fallback coverage drift")
                expanded_images["later_PC_visual_fallback"]=dict(
                    fallback_aliases=sorted(late),source_candidate_complete_floor_ids=late_coverage["source_candidate_complete_floor_ids"],
                    remaining_floor_ids=late_coverage["remaining_floor_ids"],
                    cross_version_equivalence_verified=False,original_collision_changed=False,
                    private_runtime_joint_verified=False,actual_full_floor_pixels_verified=False)
                stage("expanded_image_coverage_complete")
            saved={}
            birth_floors=[]
            initial_stone=load_initial_stone(a.setup)
            gold_verified=0
            old_unknown_preserved=False
            for ordinal in range(1,5):
                stage("birth_start",ordinal)
                start=facade.new_game(ordinal)
                birth_floors.append(start.player_position.floor_id)
                require(start.player_state.character.fields.get('gold')==initial_stone,
                        'new reference character Stone source drift')
                gold_verified+=1
                check_view(facade,start);counts["birth_views"]+=1
                moved=None
                for result in attempts(facade,start):
                    if not result.resolution.moved:
                        require(result.session.player_position==start.player_position,
                                "blocked position drift")
                        counts["blocked_moves"]+=1
                    elif not result.resolution.warp_triggered and moved is None:
                        moved=result.session
                require(moved is not None,"no adjacent ordinary movement witness")
                check_view(facade,moved);counts["ordinary_moves"]+=1
                key=f"map-world-smoke-{ordinal}"
                facade.save_game(key,moved)
                saved[ordinal]=(key,moved)
                stage("birth_move_save_complete",ordinal)
            graph=directed_floor_coverage(facade.coordinator.topology,birth_floors)
            # Rebuild the verified runtime once, independently of the first.
            # Four saved sessions each reload from disk through a fresh coordinator.
            stage("independent_verified_stack_rebuild")
            reopened=make_facade(a)
            stage("independent_verified_stack_ready")
            entry_saves={}
            for ordinal,(key,moved) in saved.items():
                restored=reopened.continue_game(key)
                require(restored==moved,"actual disk restart state drift")
                entry_saves[key]=position_row(restored.player_position)
                check_view(reopened,restored);counts["disk_reopens"]+=1
                stage("disk_reopen_complete",ordinal)
            # Keep optional bounded warp discovery separate from required checks.
            require(counts["birth_views"]==counts["ordinary_moves"]==counts["disk_reopens"]==4,
                    "four-origin canonical smoke incomplete")
            require(counts["blocked_moves"]>0,"no actual collision refusal witness")
            # Controlled compatibility fixture: remove only gold from a copy;
            # a legacy/unknown balance must remain unknown after independent load.
            _,sample=saved[1]
            old_fields=dict(sample.player_state.character.fields)
            old_fields.pop("gold")
            old=replace(sample,player_state=replace(sample.player_state,
                character=PlayerState(MappingProxyType(old_fields))))
            facade.save_game("unknown-gold-compatibility-fixture",old)
            old_rev=facade.save_revision("unknown-gold-compatibility-fixture")
            old_loaded=reopened.continue_game("unknown-gold-compatibility-fixture")
            require(old_loaded==old and "gold" not in old_loaded.player_state.character.fields
                    and reopened.save_revision("unknown-gold-compatibility-fixture")==old_rev,
                    "old unknown Stone was changed during load")
            old_unknown_preserved=True
            require(gold_verified==4,"four new balances not verified")
            stage("required_checks_passed")
            for ordinal,(key,_moved) in saved.items():
                restored=reopened.continue_game(key)
                stage("bounded_warp_search",ordinal)
                # Prioritize known active source cells, but reach them only by actual
                # one-cell commands. A bounded search is not a completeness proof.
                topology=reopened.coordinator.topology
                sources=tuple(edge.source for edge in topology.legacy_warps
                              if edge.active and edge.time_token is None and
                              edge.source.floor_id==restored.player_position.floor_id)
                serial=count()
                queue=[]
                seen={restored.player_position}
                def enqueue(session):
                    p=session.player_position
                    if sources:
                        distance=min(max(abs(p.x-q.x),abs(p.y-q.y)) for q in sources)
                        heappush(queue,(distance,next(serial),session))
                enqueue(restored)
                expanded=0
                witness=None
                while queue and expanded<256 and witness is None:
                    _,_,current=heappop(queue)
                    expanded+=1
                    for result in attempts(reopened,current):
                        res=result.resolution
                        if not res.moved:
                            require(result.session.player_position==current.player_position,
                                    "blocked position drift")
                            counts["blocked_moves"]+=1
                            continue
                        target=result.session.player_position
                        if res.warp_triggered:
                            edge=topology.active_warp_at(res.entered_position)
                            require(edge is not None and edge.destination==target and
                                    res.final_position==target and res.encounter_suppressed,
                                    "canonical warp witness differs from topology")
                            require(target.floor_id==ordinal*1000,"birth warp did not reach expected village")
                            counts["canonical_warps"]+=1
                            arrival_DAT=destination_payload(reopened,result.session)
                            counts["destination_payload_views"]+=1
                            arrival_session=result.session
                            if ordinal==1:
                                npc_witnesses=verify_village_npcs(reopened,facade,arrival_session,a.npc_dir,
                                    viewport=viewport,npc_preview=a.npc_preview,classic_ui=a.classic_ui)
                                if a.shop_entry:
                                    reopened.save_game("shop-village-arrival-smoke",arrival_session)
                            admission="NOT_SOURCE_READY"
                            if arrival_DAT["source_kind"]==SERVER_LS2MAP_TWO_PLANE:
                                counts["destination_LS2MAP_views"]+=1
                                admission="PUBLIC_SERVER_PLANE_VERIFIED"
                                if viewport is not None:
                                    check_view(reopened,result.session)
                                    admission="PRIVATE_SERVER_VIEW"
                            elif str(target.floor_id) in maps:
                                check_view(reopened,result.session)
                                admission="PRIVATE_FULL_VIEW" if viewport is not None else "PUBLIC_FULL_CROSSWALK"
                            elif viewport is not None and viewport.map09.supports_partial_floor(target.floor_id):
                                try:
                                    check_view(reopened,result.session)
                                except ValueError as exc:
                                    if str(exc)!="village exit viewport has an unqualified image":
                                        raise
                                    admission="PARTIAL_VIEW_MISSING_IMAGE"
                                else:
                                    admission="PRIVATE_PARTIAL_VIEW"
                            if admission in ("PUBLIC_FULL_CROSSWALK","PRIVATE_FULL_VIEW","PRIVATE_PARTIAL_VIEW","PRIVATE_SERVER_VIEW"):
                                counts["admitted_warps"]+=1
                                if admission.startswith("PRIVATE"):
                                    counts["private_warp_views"]+=1
                            next_session=None
                            for step in attempts(reopened,arrival_session):
                                if not step.resolution.moved:
                                    require(step.session.player_position==target,"village collision drift")
                                    counts["blocked_moves"]+=1
                                elif not step.resolution.warp_triggered:
                                    require(step.session.player_position.floor_id==target.floor_id,
                                            "ordinary village movement changed floor")
                                    next_session=step.session
                                    break
                            require(next_session is not None,"no adjacent ordinary village movement")
                            moved_DAT=destination_payload(reopened,next_session)
                            counts["destination_moves"]+=1
                            if admission.startswith("PRIVATE"):
                                check_view(reopened,next_session)
                                counts["private_destination_move_views"]+=1
                            village_key=f"map-world-village-{ordinal}"
                            reopened.save_game(village_key,next_session)
                            # Read the new slot through the distinct first coordinator.
                            village_restored=facade.continue_game(village_key)
                            require(village_restored==next_session and
                                    destination_payload(facade,village_restored)==moved_DAT,
                                    "post-warp village disk restart drift")
                            counts["destination_disk_reopens"]+=1
                            np=next_session.player_position
                            entry_saves[village_key]=position_row(np)
                            witness=dict(source=[res.entered_position.floor_id,res.entered_position.x,res.entered_position.y],
                                         destination=[target.floor_id,target.x,target.y],visual_admission=admission,
                                         arrival_DAT=arrival_DAT,ordinary_village_position=[np.floor_id,np.x,np.y],
                                         moved_DAT=moved_DAT,post_warp_disk_reopen=True)
                            break
                        if target not in seen:
                            seen.add(target);enqueue(result.session)
                warp_witnesses.append(dict(origin_ordinal=ordinal,active_source_count=len(sources),
                                           expanded=expanded,witness=witness))
                stage("bounded_warp_search_complete",ordinal)
            require(counts["canonical_warps"]==counts["destination_payload_views"]==
                    counts["destination_moves"]==counts["destination_disk_reopens"]==4,
                    "four-village canonical arrival/move/reopen incomplete")
            require(len(npc_witnesses)==2 and all(row["occupancy_consulted"] and row["save_reopened"] for row in npc_witnesses),
                    "real village NPC witnesses incomplete")
            require(counts["independent_server_views"]==12,"four village arrival/move/reopen independent server rectangles incomplete")
            if viewport is not None:
                require(counts["private_warp_views"]==counts["private_destination_move_views"]==4,"four private village views incomplete")
            if a.shop_entry:
                stage("shop_entry_round_trip")
                arrival=reopened.continue_game("shop-village-arrival-smoke")
                shop_witness=verify_shop_entry(reopened,facade,arrival,a.npc_dir,a.client_dat_dir,
                    maps,server_visual,viewport=viewport, private_pack=a.shop_preview,
                    allow_index=a.shop_allow_index, check_tk=a.shop_tk)
                stage("shop_entry_round_trip_complete")
            # Existing real village saves, not synthetic coordinates. Four
            # interiors and two outdoor regions are first traversal targets.
            for ordinal,targets in ((1,(1002,100)),(2,(2002,100)),
                                    (3,(3003,200)),(4,(4002,200))):
                for target_floor in targets:
                    stage("outbound_route_search",ordinal)
                    key=f"map-world-village-{ordinal}"
                    start=reopened.continue_game(key)
                    search_limit=4096 if ordinal==1 and target_floor==1002 else 768
                    trace={} if ordinal==4 else None
                    arrived,path,expanded,status=search_outbound(reopened,start,target_floor,limit=search_limit,
                                                                  diagnostic=trace)
                    row=dict(origin_ordinal=ordinal,target_floor=target_floor,
                             expanded=expanded,search_limit=search_limit,status=status,actual_commands=len(path),
                             private_destination_view_verified=False)
                    if arrived is not None:
                        # Replay every selected command through independent coordinator.
                        replay=facade.continue_game(key)
                        for q in path:
                            step=facade.move_one_cell(replay,destination=q)
                            require(step.resolution.moved,"outbound replay blocked")
                            replay=step.session
                        require(replay==arrived,"outbound independent replay differs")
                        dest=destination_payload(reopened,arrived)
                        save_key=f"map-world-outbound-{ordinal}-{target_floor}"
                        reopened.save_game(save_key,arrived)
                        require(facade.continue_game(save_key)==arrived,
                                "outbound independent disk reopen mismatch")
                        entry_saves[save_key]=position_row(arrived.player_position)
                        row.update(payload_verified=True,independent_replay_verified=True,
                                   independent_disk_reopen_verified=True,
                                   visual_index_ready=target_floor in coverage["image_key_ready_floor_ids"],
                                   destination_absent_base_image_count=len(dest["absent_from_base_MAP09"]))
                        if viewport is not None:
                            try:
                                check_view(reopened,arrived)
                            except ValueError as exc:
                                # Only image admission gaps are nonfatal; identity drift is fatal.
                                if str(exc) not in ("server layout viewport has an unqualified image",
                                        "village exit viewport has an unqualified image","MAP09 image not admitted"):
                                    raise
                                row["private_visual_gap"]=True
                            else:
                                row["private_destination_view_verified"]=True
                    if trace is not None:
                        row["collision_diagnostic"]=trace
                    outbound_witnesses.append(row)
                    stage("outbound_route_search_complete",ordinal)
            stage("fourth_village_all_birth_exits")
            fourth_exits=fourth_village_exit_witnesses(reopened,facade,saved[4][0])
            stage("fourth_village_all_birth_exits_complete")
            outdoor_keys=[f"map-world-outbound-{r['origin_ordinal']}-{r['target_floor']}"
                          for r in outbound_witnesses if r["status"]=="REACHED" and r["target_floor"] in (100,200)]
            for i,row in enumerate(fourth_exits):
                if row["status"]!="REACHED":continue
                key=f"map-world-fourth-arrival-{i}"
                entry_saves[key]=row["arrival"]
                for route in row["routes"]:
                    if route["status"]!="REACHED":continue
                    slot=f"{key}-to-{route['target_floor']}"
                    entry_saves[slot]=route["destination"]
                    if route["target_floor"]==200:outdoor_keys.append(slot)
            excluded=set(birth_floors)|{1000,2000,3000,4000}|{
                r["target_floor"] for r in outbound_witnesses if r["status"]=="REACHED"}|{
                r["target_floor"] for row in fourth_exits for r in row["routes"] if r["status"]=="REACHED"}
            stage("outdoor_expansion")
            outdoor_expansion=verify_outdoor_expansion(reopened,facade,outdoor_keys,excluded,destination_payload,stage)
            stage("outdoor_expansion_complete")
            stage("multihop_frontier")
            multihop=verify_multihop_frontier(reopened,facade,outdoor_expansion,excluded,destination_payload,stage)
            stage("multihop_frontier_complete")
            persistent=verify_persistent_frontier(reopened,facade,outdoor_keys,
                      outdoor_expansion+multihop["attempts"],excluded,destination_payload,stage)
            stage("persistent_frontier_complete")
            # Replay the four historical batches unchanged. Then use all verified
            # birth/village/outdoor/interior saves in one bounded traversal.
            prior=outdoor_expansion+multihop["attempts"]+persistent["attempts"]
            history=[]
            waves={}
            for name,retries,followups,reuse in (
                ("directed_frontier",8,8,False),
                ("directed_continuation",4,12,False),
                ("directed_third_wave",4,12,False),
                ("directed_fourth_wave",0,12,True),
            ):
                wave=verify_directed_frontier(reopened,facade,prior,excluded,destination_payload,stage,
                        max_retries=retries,max_followups=followups,previous_directed=history,
                        reuse_expanded_arrivals=reuse)
                waves[name]=wave
                history.extend(wave["attempts"])
                stage(name+"_complete")
            ordinary=set(graph["reachable_floor_ids"])
            retained=verify_directed_frontier(reopened,facade,prior,excluded,destination_payload,stage,
                    max_retries=0,max_followups=len(ordinary),previous_directed=history,
                    reuse_expanded_arrivals=True,entry_saves=entry_saves,max_alternates=64,
                    arrival_viewport=viewport if a.world_gap_preview is not None else None,
                    chatroom_npc_dir=a.npc_dir if a.chatroom_approaches else None,
                    chatroom_roundtrips=a.chatroom_roundtrips)
            verified=set(retained["verified_floor_ids"])
            require(verified<=ordinary,"ordinary arrival outside graph")
            retained["unverified_ordinary_floor_ids"]=sorted(ordinary-verified)
            stage("directed_retained_origins_complete")
            if a.gate_prerequisites:
                from tools.stoneage_map_world_gate_prerequisites import verify as verify_prerequisites
                retained["gate_prerequisites"] = verify_prerequisites(reopened, facade, a.npc_dir, retained)
                stage("gate_prerequisites_complete")
            if a.blocked_gate_walk:
                from tools.stoneage_map_world_blocked_gate_walk import verify as verify_gates
                retained["blocked_gate_walk"] = verify_gates(
                    reopened, facade, a.npc_dir, history + retained["attempts"])
                stage("blocked_gate_walk_complete")
            if a.floor40_carrier is not None:
                from tools.stoneage_map_world_floor40_first_ingress import verify
                retained["floor40_actual_ingress"]=verify(a,reopened,facade,a.floor40_carrier,paid_returns=a.floor40_paid_returns,include_regional=a.floor40_regional_ingress,include_pair=a.floor40_pair_reference,continue_6000=a.floor6000_ordinary_continuations)
                stage("floor40_actual_ingress_complete")
            if a.air_passenger_carrier is not None:
                from tools.stoneage_map_world_air_passenger_reference import verify
                retained["air_passenger_transit_reference"]=verify(a,reopened,a.air_passenger_carrier,retained["airplane_6000_approaches"])
                stage("air_passenger_transit_reference_complete")
        print(json.dumps(dict(schema="stoneage.map-world-real-start.r13",**counts,
              warp_witnesses=warp_witnesses,npc_witnesses=npc_witnesses,shop_witness=shop_witness,
              whole_world_coverage=coverage,directed_floor_graph=graph,outbound_route_witnesses=outbound_witnesses,
              gap_image_source_decode=gap_images,fourth_village_birth_exit_witnesses=fourth_exits,
              outdoor_expansion_witnesses=outdoor_expansion,multihop_frontier=multihop,
              persistent_frontier=persistent,**waves,directed_retained_origins=retained,
              expanded_image_coverage=expanded_images,
              new_character_stone_source_verified=gold_verified,old_unknown_stone_preserved=old_unknown_preserved,
              actual_recovered25_input=True,private_pixels_loaded=viewport is not None,
              actual_tk_window_verified=all(row["actual_private_tk_click"] for row in npc_witnesses),original_renderer_verified=False,
              original_executable_executed=False),sort_keys=True))
    finally:
        if viewport is not None:viewport.close()

if __name__=="__main__":main()
