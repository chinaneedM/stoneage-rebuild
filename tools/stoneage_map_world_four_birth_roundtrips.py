"""Verify the new 3038 and 4036 entrances in the existing PC reference stack.

Only temporary fresh games, including the existing optional paid transfer on 40.
The local R3 test reads just the owner's runtime directory. No slot import,
synthetic placement, new route, historical deployment or launcher claim.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_mapwarp_frontier import reachable
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST, arguments, digest, travel
from tools.stoneage_map_world_preserved_corridors import ordinary_neighbor, ordinary_routes, walk
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_region300_birth_walk import (
    FEE, Journey, PaidReturnReference, configuration, load_initial_stone, money,
)
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_regional_overlap import placement_rectangle
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_map_world_six_table_admission import qualified
from tools.stoneage_map_world_start import apply_expansion_admissions, facade_from_stack
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_transport_usage_probe import iter_blocks

REPORT = ROOT / "STONEAGE-MAP-WORLD-FOUR-BIRTH-ROUNDTRIPS-20261221.json"
STOPS = ((3030, 3038, (2940, 2941)), (4030, 4036, (537, 538)))
ROUTE_FLOORS = {1006, 1000, 2006, 2000, 3006, 3000, 4006, 4000, 100, 200,
                31401, 40, 31501, 3030, 3038, 4030, 4036}


def excluded_cells(npc):
    """Exclude known control positions even when their script targets are ambiguous."""
    cells = set()
    for row in pinned_json(WARP)["source_create_references"]:
        floor = row["floor_id"]
        if floor not in ROUTE_FLOORS:
            continue
        path = npc / row["source_create_path"]
        require(sha256(path.read_bytes()).hexdigest() == row["source_create_sha256"], "CREATE drift")
        block = list(iter_blocks(path))[row["source_create_brace_ordinal"]]
        fields = dict(block)
        require(fields[b"floorid"] == str(floor).encode(), "placement floor changed")
        rect = placement_rectangle(block)
        if rect is None:
            # Exclude the two literal centres defensively without inferring a radius.
            require(row["original_source_script_path"] == "sa60/newbie/m_tiger" and
                    floor in (3030, 4030), "unresolved placement")
            x, y = map(int, fields[b"borncenter"].split(b","))
        else:
            x, y, right, bottom = rect
            require((x, y) == (right, bottom), "expected a single control cell")
        cells.add(MapPosition(floor, x, y))
    require(len(cells) == 27, "control position count")
    return cells


def check_cut(first, second):
    """Distinguish a disconnected walk at 10202 from a planner search limit."""
    graph = first.coordinator.topology
    arcs = [(e.source.floor_id, e.destination.floor_id) for e in graph.legacy_warps
            if e.active and e.time_token is None and
            (e.source.floor_id, e.destination.floor_id) not in ((10202,10203), (10202,10201))]
    results = []
    for birth in range(1, 5):
        source = 10201 if birth < 3 else 10203
        goal = 10203 if birth < 3 else 10201
        state, path, floors = travel(first, birth, 10202)
        require(floors[-2] == source and walk(second, second.new_game(birth), path) == state,
                "independent cave approach")
        _, _, _, status, _ = planned_walk(first, state, target_floor=goal, limit=160000)
        m = graph.maps[10202]
        portals = ordinary_routes(graph, state.player_position,
                                  lambda p,q: collision(first.coordinator, p, q).allowed,
                                  limit=m.width*m.height+1)
        exits = {graph.active_warp_at(p).destination.floor_id for p in portals}
        require(status == "DIRECTED_FRONTIER_EXHAUSTED" and exits == {source},
                "ordinary cave transfer changed")
        other = 200 if birth < 3 else 100
        require(other not in reachable({floors[0]}, arcs, graph.maps.keys()), "review alternate route")
        results.append(dict(birth=birth, entry=source, landing=position_row(state.player_position),
                            attempted=goal, ordinary_exits=sorted(exits), status=status))
    return results


def visit(journey, row):
    """Walk onto the exact source, reopen at the destination, step off and return."""
    src, dest = MapPosition(*row["origin"]), MapPosition(*row["destination"])
    graph = journey.graph
    edge, reverse = graph.active_warp_at(src), graph.active_warp_at(dest)
    require(edge and reverse and edge.destination == dest and reverse.destination == src
            and edge.time_token is reverse.time_token is None, "reciprocal endpoint drift")
    expected, path, _, status, _ = planned_walk(journey.first, journey.current,
        target_floor=dest.floor_id, exact_source=src)
    require(status == "REACHED" and path and path[-1] == src, "exact entrance unavailable")
    journey.move(path)
    require(journey.current == expected and journey.replay.player_position == dest, "arrival drift")
    step = len(journey.steps)
    off = ordinary_neighbor(journey.first.coordinator, dest)
    journey.move((off,))
    require(journey.replay.player_position == off, "departure drift")
    journey.move((dest,))
    require(journey.replay.player_position == src, "inverse trigger drift")
    return dict(line=row["line"], arrival_step=step, off=position_row(off))


def trip(first, second, birth, initial, rows, excluded, reverse_order):
    j = Journey(first, second, birth, initial)
    home = j.start.player_position
    village = birth*1000
    paid = birth < 3
    for floor in ((village, 100, 31401, 40) if paid else (village, 200)):
        j.to_floor(floor)
    if paid:
        j.pay(2)
        j.to_floor(200)
    visits = []
    for approach, target, lines in (reversed(STOPS) if reverse_order else STOPS):
        j.to_floor(approach)
        for n in (reversed(lines) if reverse_order else lines):
            require(rows[n]["origin"][0] == approach and rows[n]["destination"][0] == target,
                    "wrong source group")
            visits.append(visit(j, rows[n]))
        j.to_floor(200)
    if paid:
        j.to_floor(31501)
        j.to_floor(40)
        j.pay(0)
        j.to_floor(100)
    j.to_floor(village)
    j.to_floor(home.floor_id)
    end, path, _, status, _ = planned_walk(j.first, j.current, rect=(home.x,home.y,home.x,home.y))
    require(status == "REACHED_SOURCE_RECT", "birth cell unreachable")
    if path:
        j.move(path)
    require(j.current == j.replay == end and end.player_position == home
            and end.hometown_ordinal == birth and end.world_flags == j.start.world_flags,
            "birth return or disk reopen drift")
    require(len(j.charges) == (2 if paid else 0) and money(end) == initial - FEE*len(j.charges),
            "unexpected payment")
    touched = set(j.steps) | {MapPosition(*p) for _, _, p in j.crossings} | {home}
    touched.update(MapPosition(*r["target"]) for r in j.charges)
    require(not touched & excluded and {p.floor_id for p in touched} <= ROUTE_FLOORS,
            "unreviewed control contact: " + str(touched & excluded))
    return dict(birth=birth, reverse_order=reverse_order, start=position_row(home),
                end=position_row(end.player_position), commands=len(j.steps),
                command_sha256=digest([position_row(p) for p in j.steps]),
                checkpoints=j.checkpoints, crossings=j.crossings, visits=visits,
                charges=j.charges, balance=money(end))


def inspect(args, first, second):
    one, two = first.coordinator, second.coordinator
    graph = one.topology
    require(one.stack.collision_router is not two.stack.collision_router
            and graph.maps == two.topology.maps and graph.legacy_warps == two.topology.legacy_warps
            and len(graph.maps) == 1067 and len(graph.legacy_warps) == 2814, "independent active stacks")
    rows = {r["line"]:r for r in qualified(args.server_map_root / "mapwarp.txt")[0]}
    excluded = excluded_cells(args.npc_dir)
    cut = check_cut(first, second)
    pair1 = (first, PaidReturnReference.from_original(args.npc_dir))
    pair2 = (second, PaidReturnReference.from_original(args.npc_dir))
    initial = load_initial_stone(args.setup)
    trips = [trip(pair1, pair2, birth, initial, rows, excluded, order)
             for birth in range(1,5) for order in (False, True)]
    return dict(schema="stoneage.map-world.four-birth-roundtrips.r1", maps=len(graph.maps),
                expansion_edges=len(graph.legacy_warps), control_cells_excluded=len(excluded),
                cave_checks=cut, initial_stone=initial, trips=trips, new_active_edges=0,
                temporary_saves_only=True, synthetic_placement=False, native_execution_verified=False)


def verify_desktop(args, first, second):
    """Compare the active desktop sessions against the entire local R3 record."""
    prior = json.loads(REPORT.read_bytes())
    require(prior["runtime_sha256"] == INPUT_DIGEST, "wrong R3 report")
    actual = inspect(args, first, second)
    require(json.loads(json.dumps(actual)) == prior["result"], "desktop and R3 round trips differ")
    trips = actual["trips"]
    return dict(complete_report_equal=True, report_sha256=sha256(REPORT.read_bytes()).hexdigest(),
                round_trips=len(trips), entrances=sum(len(t["visits"]) for t in trips),
                commands=sum(t["commands"] for t in trips), checkpoints=sum(t["checkpoints"] for t in trips),
                paid_transfers=sum(len(t["charges"]) for t in trips), synthetic_placement=False,
                native_execution_verified=False, private_r3_bytes_loaded=False)


def local(runtime):
    with TemporaryDirectory(prefix="map-roundtrips-") as tmp:
        args = arguments(runtime, Path(tmp))
        def build():
            base, _ = configuration(args)
            stack = apply_expansion_admissions(base.coordinator.stack, args.server_map_root / "mapwarp.txt")
            return facade_from_stack(stack, args)
        return dict(runtime_sha256=INPUT_DIGEST, result=inspect(args, build(), build()))


def desktop(a):
    """Run with a second source from the existing desktop CI job. No R3 files needed."""
    from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
    from tools.stoneage_map_world_start import make_facade
    require(a.bundle.stat().st_size == 361255180 and hash_file(a.bundle) == CARRIER_SHA,
            "desktop carrier identity")
    with TemporaryDirectory(prefix="map-roundtrips-desktop-") as tmp:
        args = argparse.Namespace(saves=Path(tmp), client_dat_dir=a.client, npc_dir=a.npc,
            server_map_root=a.server, setup=a.setup, mapset=a.mapset, client_adrn=a.adrn,
            expansion_1067=True, expansion_carrier=a.bundle)
        return verify_desktop(args, make_facade(args), make_facade(args))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--runtime", type=Path, help="private R3 runtime directory")
    sources.add_argument("--bundle", type=Path, help="verify a reference desktop carrier")
    parts = ("client", "npc", "server", "setup", "mapset", "adrn")
    for key in parts:
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--check", action="store_true", help="check the complete private R3 result")
    options = parser.parse_args()
    if options.bundle:
        if options.check or not all(getattr(options, key) for key in parts):
            parser.error("desktop replay requires all six source paths and no --check")
        print(json.dumps(desktop(options), sort_keys=True))
    else:
        if any(getattr(options, key) for key in parts):
            parser.error("do not mix R3 and carrier inputs")
        report = local(options.runtime)
        if options.check:
            require(json.loads(json.dumps(report)) == json.loads(REPORT.read_bytes()), "roundtrip report drift")
            print("Four-birth round trips match the recorded R3 test")
        else:
            print(json.dumps(report, indent=2, sort_keys=True))
