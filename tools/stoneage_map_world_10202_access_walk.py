"""Real fresh-save geometry for the five source-verified 10202 access dependencies.

Use the active desktop topology; no NPC invocation, purchase, gate, paid bridge,
or synthetic placement. A bounded floor route is not an exhaustive search.
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_10202_access import inspect as sources
from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_preserved_817 import digest
from tools.stoneage_map_world_preserved_corridors import save, walk
from tools.stoneage_map_world_priority_ingress_walk import floor_route, plan_directed_collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_regional_access import collision, neighbors
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_singleplayer_domain import MapPosition

REPORT = ROOT / "STONEAGE-MAP-WORLD-10202-ACCESS-SOURCE-CI-20261221.json"

def sites_from_source(data):
    return tuple(MapPosition(*p) for p in
        [r["point"] for r in data["gates"]] +
        [[r["floor"], *r["rect"][:2]] for r in data["shop_candidates"]])

def plan(first, state, goals, forbidden):
    coord = first.coordinator
    def verdict(p,q):
        if q in forbidden:
            return CollisionDecision(False, "held_source_cell")
        edge = coord.topology.active_warp_at(q)
        if edge is not None and edge.destination in forbidden:
            return CollisionDecision(False, "held_landing_cell")
        return collision(coord, p, q)
    return plan_directed_collision(coord.topology, state.player_position,
                                   goals, verdict, 160000)

def attempt(first, second, birth, target, forbidden, key):
    graph = first.coordinator.topology
    state = first.new_game(birth)
    other = second.new_game(birth)
    require(state == other, "independent birth mismatch")
    start = state
    commands, crossings, attempts = [], [], []
    state = save(first, second, key+"-birth", state)
    checkpoints = 1
    def advance(path):
        nonlocal state, other, checkpoints
        state, other = walk(first,state,path), walk(second,other,path)
        require(state == other and state.player_state == start.player_state
                and state.world_flags == start.world_flags, "independent state mismatch")
        commands.extend(path)
        checkpoints += 1
        state = save(first,second,key+"-"+str(checkpoints),state)
    route = floor_route(graph,state.player_position.floor_id,target.floor_id)
    status = "NO_GRAPH_ROUTE" if route is None else "ROUTE_STARTED"
    if route is not None:
        for hop in route:
            goals = [e.source for e in graph.legacy_warps if e.active and e.time_token is None
                     and e.source.floor_id == state.player_position.floor_id
                     and e.destination.floor_id == hop and e.source != state.player_position
                     and e.source not in forbidden and e.destination not in forbidden]
            path, status, stats = plan(first,state,goals,forbidden)
            attempts.append(dict(hop=hop,status=status,expanded=stats["forward_expanded"]+stats["reverse_expanded"]))
            if not path:
                break
            require(path[-1] in goals,"incorrect hop")
            edge = graph.active_warp_at(path[-1])
            advance(path)
            require(state.player_position == edge.destination,"incorrect landing")
            crossings.append([position_row(edge.source),position_row(edge.destination)])
        else:
            require(state.player_position.floor_id == target.floor_id,"route termination")
            goals = neighbors(graph,target,forbidden)
            path,status,stats = plan(first,state,goals,forbidden)
            attempts.append(dict(hop="adjacent",status=status,expanded=stats["forward_expanded"]+stats["reverse_expanded"]))
            if path is not None:
                if path: advance(path)
                require(state.player_position in goals,"not cardinally adjacent")
                status = "ADJACENT_REACHED"
    require(not forbidden.intersection(commands) and state.player_position not in forbidden,
            "held source touched")
    return dict(birth=birth,site=position_row(target),status=status,start=position_row(start.player_position),
                end=position_row(state.player_position),commands=len(commands),
                command_sha256=digest([position_row(p) for p in commands]),crossings=crossings,
                checkpoints=checkpoints,attempts=attempts,player_state_preserved=True)

def inspect(args, first, second):
    actual = sources(args.npc_dir)
    prior = json.loads(REPORT.read_bytes())["result"]
    require(actual == prior, "accepted source receipt drift")
    graph = first.coordinator.topology
    other = second.coordinator.topology
    require(graph.maps == other.maps and graph.legacy_warps == other.legacy_warps
            and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router
            and len(graph.maps) == 1067 and len(graph.legacy_warps) == 2814,"active graph drift")
    sites = sites_from_source(actual)
    require(len(set(sites)) == 5 and all(graph.is_valid_position(p) for p in sites),"source site identity")
    forbidden = frozenset(sites)
    # Two ordinary cave entrances and each shop's local-side new character.
    pairs = [(birth,site) for site in sites[:3] for birth in (1,3)] + [(1,sites[3]),(4,sites[4])]
    rows = [attempt(first,second,birth,site,forbidden,"access-"+str(n))
            for n,(birth,site) in enumerate(pairs)]
    return dict(schema="stoneage.map-world.10202-access-walk.r1",rows=rows,
                maps=len(graph.maps),expansion_edges=len(graph.legacy_warps),
                excluded_control_cells=len(forbidden),all_other_control_cells_reviewed=False,
                temporary_saves_only=True,synthetic_placement=False,player_purchase_verified=False,
                predicate_execution_verified=False,native_execution_verified=False,new_active_edges=0)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a = p.parse_args()
    with TemporaryDirectory(prefix="map-access-walk-") as tmp:
        args = argparse.Namespace(saves=Path(tmp),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        print(json.dumps(inspect(args,make_facade(args),make_facade(args)),sort_keys=True))
