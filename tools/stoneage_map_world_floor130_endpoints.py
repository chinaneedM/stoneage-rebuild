"""Compare floor130's preserved client DAT and two original LS2MAP layouts.

All endpoints come from original CREATE/WarpMan evidence. Static point
connectivity is a diagnostic, not a native walk or variant-selection rule.
The client event plane must never be copied into either server layout.
"""
import argparse
from collections import defaultdict,Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_1067_warp_census import inspect as classic_census
from tools.stoneage_map_world_1067_warpman_census import inspect as dialogue_census
from tools.stoneage_map_world_inventory_audit import require,server_hashes
from tools.stoneage_floor130_arbitration import load_floor130_arbitration
from tools.stoneage_server_static_map import parse_ls2map,parse_mapset_collision_profile,static_point_walkable
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_local_runtime_core import WorldRegionRequest

FLOOR=130
DAT_SHA="85d710a270c6b945de21de53c9257ebaf38647cb54e77071db194cf5c5e203f3"
STEPS=((1,0),(-1,0),(0,1),(0,-1))


def endpoints(classic,dialogue):
    points=defaultdict(set)
    counts=Counter()
    for family,rows in (("classic",classic),("dialogue",dialogue)):
        for r in rows:
            source=r["source"] if family=="classic" else [r["source_floor"],*r["source_rect"]]
            target=r["destination"] if family=="classic" else r["target"]
            if FLOOR not in (source[0],target[0]):
                continue
            counts[family]+=1
            if source[0]==FLOOR:
                require(source[1:3]==source[3:5],"non-point source")
                points[tuple(source[1:3])].add(family+"_source")
            if target[0]==FLOOR:
                points[tuple(target[1:3])].add(family+"_landing")
    require(counts=={"classic":4,"dialogue":10},"130 held record scope")
    return dict(points),dict(counts)


def components(w,h,walkable):
    """Cardinal point-mask components only, not directed runtime movement."""
    left={(x,y) for y in range(h) for x in range(w) if walkable(x,y)}
    groups={}
    sizes=[]
    while left:
        start=min(left);left.remove(start)
        group=len(sizes);stack=[start];count=0
        while stack:
            x,y=stack.pop();groups[x,y]=group;count+=1
            for dx,dy in STEPS:
                p=x+dx,y+dy
                if p in left:
                    left.remove(p);stack.append(p)
        sizes.append(count)
    return groups,sizes


def layout_summary(w,h,walkable,points,event=None):
    groups,sizes=components(w,h,walkable)
    rows=[]
    for (x,y),roles in sorted(points.items()):
        require(0<=x<w and 0<=y<h,"130 endpoint outside layout")
        adjacent={(x+dx,y+dy) for dx,dy in STEPS if (x+dx,y+dy) in groups}
        rows.append(dict(xy=[x,y],roles=sorted(roles),point_walkable=(x,y) in groups,
                    adjacent_walkable=len(adjacent),
                    point_component_size=sizes[groups[x,y]] if (x,y) in groups else 0,
                    adjacent_component_ids=sorted({groups[p] for p in adjacent}),
                    event_low=None if event is None else event[y*w+x]&0xfff))
    return dict(walkable_points=len(groups),components=len(sizes),
                component_sizes=sorted(sizes,reverse=True),endpoint_rows=rows,
                event_plane_present=event is not None)



def held_distances(w, h, start, allowed, stops):
    """Cardinal directed search; never continue through another held source."""
    from collections import deque
    require(0 <= start[0] < w and 0 <= start[1] < h, "origin outside layout")
    dist = {start: 0}
    queue = deque([start])
    while queue:
        x, y = p = queue.popleft()
        if p != start and p in stops:
            continue
        for dx, dy in STEPS:
            q = x + dx, y + dy
            if 0 <= q[0] < w and 0 <= q[1] < h and q not in dist and allowed(p, q):
                dist[q] = dist[p] + 1
                queue.append(q)
    return dist


def route_reference(points, classic, dialogue, allowed):
    """Diagnostic local paths from original landings, without arrival or dialogue."""
    sources = {p for p, roles in points.items() if any(r.endswith("_source") for r in roles)}
    origins = [(r["source"][0], tuple(r["destination"][1:3]), "classic")
               for r in classic if r["destination"][0] == FLOOR]
    origins += [(r["source_floor"], tuple(r["target"][1:3]), "dialogue")
                for r in dialogue if r["target"][0] == FLOOR]
    returns = [(r["target"][0], tuple(r["source_rect"][:2]))
               for r in dialogue if r["source_floor"] == FLOOR]
    require(len(origins) == 7 and len(returns) == 5, "held endpoint scope")
    require({f for f, _, kind in origins if kind == "dialogue"} == {1000, 2000, 3000, 4000, 110},
            "four village and chatroom source identity")
    require({f for f, _ in returns} == {1000, 2000, 3000, 4000, 110}, "return destinations")
    rows = []
    for source_floor, origin, kind in sorted(origins):
        dist = held_distances(60, 60, origin, allowed, sources)
        approaches = []
        for f, (x, y) in sorted(returns):
            neighbors = [(x+dx, y+dy) for dx,dy in STEPS]
            # Stop coordinates are not legitimate NPC approach positions.
            candidates = [dist[q] for q in neighbors if q in dist and q not in sources]
            approaches.append(dict(destination_floor=f, npc_xy=[x,y],
                                   cardinal_approach_steps=min(candidates) if candidates else None,
                                   matching_origin=f == source_floor))
        classic_goals = [dict(xy=list(p), cardinal_steps=dist.get(p)) for p in sorted(sources)
                         if "classic_source" in points[p]]
        rows.append(dict(origin_floor=source_floor, origin_xy=list(origin), origin_kind=kind,
                         origin_is_held_source=origin in sources, searched_cells=len(dist),
                         dialogue_adjacent_approaches=approaches, classic_source_approaches=classic_goals))
    return dict(rows=rows, cardinal_only=True, hypothetical_anchor=True,
                held_sources_are_search_terminals=True, native_retrigger_verified=False,
                interaction_verified=False, conditions_evaluated=False,
                actual_arrivals=[], new_active_edges=0)


def inspect(stack,npc,server,mapset_path):
    classic=classic_census(stack,npc)
    dialogue=dialogue_census(stack,npc)
    points,counts=endpoints(classic["rows"],dialogue["rows"])
    route=stack.collision_router.route_for_floor(FLOOR)
    p=stack.region_provider.materialize_region(WorldRegionRequest(
        floor_id=FLOOR,x1=0,y1=0,x2=59,y2=59,world_profile="recovered25")).payload
    require(p.payload_sha256==DAT_SHA and p.source_kind=="CLIENT_DAT_THREE_PLANE"
            and len(p.event_ids)==3600,"130 original client identity")
    hit=stack.client_collision_provider._hit_map(FLOOR)
    require((hit.width,hit.height)==(60,60),"client hit map geometry")
    client=layout_summary(60,60,lambda x,y:not hit.blocked_at(x,y),points,p.event_ids)
    client.update(source_sha256=DAT_SHA,evidence_class=route.evidence_class,
                  source_kind=p.source_kind,hit_sha256=sha256(bytes(hit.cells)).hexdigest())
    for row in client["endpoint_rows"]:
        x,y=row["xy"];q=MapPosition(FLOOR,x,y)
        row["directed_static_inbound_count"]=sum(
            stack.collision_router.routed_step_verdict(origin=MapPosition(FLOOR,x+dx,y+dy),
                                                        destination=q).decision.allowed
            for dx,dy in STEPS if 0<=x+dx<60 and 0<=y+dy<60)
    def allowed(a, b):
        return stack.collision_router.routed_step_verdict(
            origin=MapPosition(FLOOR,*a), destination=MapPosition(FLOOR,*b)).decision.allowed
    local_reference = route_reference(points, classic["rows"], dialogue["rows"], allowed)
    raw=Path(mapset_path).read_bytes()
    hashes=server_hashes()
    require(sha256(raw).hexdigest()==hashes["mapset.txt"],"mapset identity")
    mapset=parse_mapset_collision_profile(raw)
    arbitration=load_floor130_arbitration()
    layouts={}
    for name,e in sorted(arbitration.by_path.items()):
        m=parse_ls2map((server/name).read_bytes())
        require(m.payload_sha256==e.sha256==hashes[name] and m.floor_id==FLOOR and
                (m.width,m.height)==(60,60) and m.used_image_ids<=mapset.images.keys(),
                "130 server original identity")
        def walkable(x,y):
            i=y*60+x
            return static_point_walkable(tile=mapset.images[m.tile_ids[i]],
                                         object_part=mapset.images[m.object_ids[i]]).allowed
        result=layout_summary(60,60,walkable,points)
        result.update(source_sha256=e.sha256,temporal_alignment=e.temporal_alignment,
                      prior_warp_consistency=e.warp_consistency,
                      tile_diff_cells=sum(a!=b for a,b in zip(m.tile_ids,p.tile_ids)),
                      parts_diff_cells=sum(a!=b for a,b in zip(m.object_ids,p.object_ids)),
                      source_kind="SERVER_LS2MAP_TWO_PLANE")
        require(not result["event_plane_present"],"server event fabricated")
        layouts[name]=result
    require(arbitration.selected_path is None and len(layouts)==2,"variant default forbidden")
    return dict(schema="stoneage.map-world.floor130-three-layout-endpoints.r1",
                source_record_counts=counts,distinct_endpoints=len(points),
                client_DAT=client,server_layouts=layouts,selected_server_path=None,
                client_local_reference=local_reference,
                native_collision_verified=False,cardinal_point_mask_diagnostic_only=True,
                conditions_evaluated=False,new_active_edges=0,actual_arrivals=[],
                production_topology_changed=False)


def run(bundle,client,npc,server,setup,mapset,adrn):
    result=stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=lambda stack:inspect(stack,npc,server,mapset))
    return result["runtime_viewport"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
