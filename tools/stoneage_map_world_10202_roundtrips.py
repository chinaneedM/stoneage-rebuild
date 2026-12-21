"""Read-only walks from all four births via the two 2422 shops to cave 10202.

Use the exact standing cells from #1169. No dialogue, item, fee, transfer
fixture or direct relocation. The placement mask is a route sensitivity test,
not a reconstruction of native actor occupancy.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_10202_access import inspect as sources
from tools.stoneage_map_world_10202_access_walk import REPORT, WALK_REPORT, plan, sites_from_source
from tools.stoneage_map_world_chatroom_approach import front_cell, require
from tools.stoneage_map_world_gate_facing_replay import ROOT, TALK, pinned
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST, arguments, digest
from tools.stoneage_map_world_preserved_corridors import save, walk
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_priority_ingress_walk import floor_route
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_region300_birth_walk import Journey
from tools.stoneage_map_world_regional_overlap import placement_rectangle
from tools.stoneage_map_world_start import load_initial_stone, make_facade
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_transport_usage_probe import iter_blocks

FLOORS = {1006, 1000, 2006, 2000, 3006, 3000, 4006, 4000,
          100, 200, 1100, 10201, 10202, 10203}


LOCAL = ROOT / "STONEAGE-MAP-WORLD-10202-ROUNDTRIPS-R3-20261222.json"
LANDING = ROOT / "STONEAGE-MAP-WORLD-10202-LANDING-CI-20261222.json"


def exclusion_mask(npc):
    """Exclude non-Warp placements, including one area and literal two-field centres."""
    index = char_index()
    hashes = {r[0]: r[2] for r in index["source_files"]}
    files, cells, directions = {}, set(), {}
    singles = centres = areas = 0
    for row in index["create_rows"]:
        key, ordinal, floor = row[0], row[1], row[5]
        if floor not in FLOORS or row[11] == "npcgen_warp":
            continue
        if key not in files:
            require(sha256((npc / key).read_bytes()).hexdigest() == hashes[key], "CREATE file drift")
            files[key] = list(iter_blocks(npc / key))
        block = files[key][ordinal]
        fields = dict(block)
        require(fields[b"floorid"] == str(floor).encode(), "CREATE floor mismatch")
        rect = placement_rectangle(block)
        if rect is None:
            fields_xy = [v for k, v in block if k in (b"borncenter", b"borncorner")]
            require(fields_xy == [fields.get(b"borncenter")] and
                    len(fields_xy[0].split(b",")) == 2, "unclassified placement")
            x, y = map(int, fields_xy[0].split(b","))
            rect = x, y, x, y
            centres += 1
        elif rect[:2] == rect[2:]:
            singles += 1
        else:
            require(floor == 100 and rect == (230, 180, 525, 200), "unexpected area")
            areas += 1
        x, y, right, bottom = rect
        cells.update(MapPosition(floor, i, j)
                     for i in range(x, right + 1) for j in range(y, bottom + 1))
        if row[11] == "npcgen_warpman" and floor == 10202:
            site = MapPosition(floor, x, y)
            require(site not in directions and rect[:2] == rect[2:] and row[10] in range(8)
                    and int(fields[b"dir"]) == row[10], "gate direction drift")
            directions[site] = row[10]
    require((singles, centres, areas, len(cells)) == (278, 18, 1, 6510), "placement scope drift")
    return frozenset(cells), directions, dict(files=len(files), single_rows=singles,
            centre_only_rows=centres, area_rows=areas, excluded_cells=len(cells))


def go(journey, target, held):
    """Route through active ordinary portals only. Never walk through a held cell."""
    graph = journey.graph
    start = journey.current.player_position
    hops = floor_route(graph, start.floor_id, target.floor_id)
    require(hops is not None and set(hops) <= FLOORS and start not in held
            and target not in held and graph.active_warp_at(target) is None, "route scope")
    for hop in (*hops, None):
        here = journey.current.player_position
        goals = [target] if hop is None else [
            e.source for e in graph.legacy_warps
            if e.active and e.time_token is None and e.source.floor_id == here.floor_id
            and e.destination.floor_id == hop and e.source != here
            and e.source not in held and e.destination not in held]
        path, status, _ = plan(journey.first, journey.current, goals, held)
        require(path and path[-1] in goals, f"route failed {here} -> {hop or target}: {status}")
        journey.move(path, held)
        end = journey.current.player_position
        require(end == (target if hop is None else graph.active_warp_at(path[-1]).destination),
                "unexpected endpoint")


def facing_options(trip, site, direction, held):
    """Test straight final steps from the actual checkpoint, never set character facing.

    #1094 supports a one-cell player-facing check or a two-cell mutual ray.
    The final movement vector is only a candidate facing, not a persisted state.
    """
    origin = trip.current.player_position
    require(site.floor_id == origin.floor_id and site in held and origin not in held
            and type(direction) is int and direction in range(8), "wrong approach")
    results = []
    onward = None
    for distance, bearing in [(1, d) for d in range(8)] + [(2, direction)]:
        dx, dy = front_cell(dict(xy=(0, 0), direction=bearing), 1)
        stand = MapPosition(site.floor_id, site.x + dx*distance, site.y + dy*distance)
        behind = MapPosition(site.floor_id, stand.x + dx, stand.y + dy)
        row = dict(distance=distance, bearing=bearing)
        results.append(row)
        if any(q in held or not trip.graph.is_valid_position(q) or trip.graph.active_warp_at(q)
               for q in (behind, stand)):
            row["status"] = "HELD_OR_INVALID"
            continue
        if not collision(trip.first.coordinator, behind, stand).allowed:
            row["status"] = "FINAL_STEP_BLOCKED"
            continue
        path, status, _ = plan(trip.first, trip.current, (behind,), held)
        if path is None:
            require(status == "DIRECTED_FRONTIER_EXHAUSTED", "search incomplete")
            row["status"] = status
            continue
        moves = (*path, stand)
        require(not held.intersection(moves) and not any(trip.graph.active_warp_at(q) for q in moves),
                "approach left the local floor")
        require((path[-1] if path else origin) == behind, "invalid approach step")
        if distance == 1 and direction == bearing:
            # Take this branch on the continuous homeward journey after probing alternatives.
            onward = moves
        else:
            end = walk(trip.first, trip.current, moves)
            require(end == walk(trip.second, trip.replay, moves) and end.player_position == stand,
                    "approach replay drift")
            key = f"ray-{trip.current.hometown_ordinal}-{site.x}-{site.y}-{distance}-{bearing}"
            save(trip.first, trip.second, key, end)
        row.update(status="WALKED", standing=position_row(stand), last_direction=(bearing+4)%8,
                   ray="mutual" if direction == bearing else "single", commands=len(moves),
                   command_sha256=digest([position_row(p) for p in moves]))
    require(onward, "no one-cell mutual approach from the saved standing cell")
    trip.move(onward, held)
    require(trip.current.player_position == onward[-1], "mutual approach endpoint")
    return results


def verify_rays():
    probe = pinned(ROOT / "STONEAGE-MAP-WORLD-FACING-PROBE-CI-20261220.json",
                   "59249b01090f45d8de661a33378c5ff5d1734002")["result"]
    grid = probe["grid"][TALK]
    require(probe["emulator_only"] and not probe["dialogue_dispatched"]
            and [r["distance"] for r in grid] == [1, 2, 3]
            and all(r["cases"] == 512 and r["disagreement_count"] == 0 for r in grid),
            "facing reference changed")


def run(args, first, second):
    verify_rays()
    source = sources(args.npc_dir)
    require(source == pinned(REPORT, "7ef94a96b83d3f6ab0643e570f3ca5ad652c7ad9")["result"],
            "source receipt mismatch")
    walk = pinned(WALK_REPORT, "80ebd2b278f4d3c5a382ea567f56adb605a19bdf")["result"]
    stops = {MapPosition(*r["site"]): MapPosition(*r["end"]) for r in walk["rows"]
             if r["status"] == "ADJACENT_REACHED"}
    held, directions, mask = exclusion_mask(args.npc_dir)
    sites = sites_from_source(source)
    require(set(sites) == stops.keys() and set(sites) <= held and set(sites[:3]) == directions.keys(),
            "approach identity")
    graph, other = first.coordinator.topology, second.coordinator.topology
    require(graph.maps == other.maps and graph.legacy_warps == other.legacy_warps
            and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
            "independent stacks")
    initial = load_initial_stone(args.setup)
    rows, by_gate = [], {}
    for birth in range(1, 5):
        trip = Journey((first, None), (second, None), birth, initial)
        require(trip.start.player_state.character.fields["level"] == 1
                and not trip.start.player_state.inventory, "fresh character changed")
        visits = []
        for index in ((3, 0, 2) if birth <= 2 else (4, 1)):
            site = sites[index]
            go(trip, stops[site], held)
            visit = dict(step=len(trip.steps), site=position_row(site), standing=position_row(stops[site]))
            if site in directions:
                options = facing_options(trip, site, directions[site], held)
                require(by_gate.setdefault(site, options) == options, "birth-dependent approach drift")
                visit["mutual_step"] = len(trip.steps)
                visit["mutual_standing"] = position_row(trip.current.player_position)
            visits.append(visit)
        go(trip, trip.start.player_position, held)
        require(trip.current == trip.replay == trip.start and not trip.charges, "return state drift")
        rows.append(dict(birth=birth, home=position_row(trip.current.player_position), visits=visits,
                         commands=len(trip.steps), checkpoints=trip.checkpoints,
                         command_sha256=digest([position_row(p) for p in trip.steps]),
                         floors=[trip.start.player_position.floor_id]+[c[2][0] for c in trip.crossings]))
    return dict(schema="stoneage.map-world.10202-roundtrips.r1", mask=mask, rows=rows,
                gates=[dict(site=position_row(s), direction=directions[s], options=by_gate[s])
                       for s in sites[:3]],
                initial_level=1, initial_inventory_empty=True, initial_stone=initial,
                exact_home_state_restored=True, auxiliary_walks_from_saved_stops=True,
                native_facing_verified=False, predicate_execution_verified=False,
                money_semantics_verified=False, shop_purchase_verified=False,
                synthetic_placement=False, new_active_edges=0)


def compare_desktop(args, first, second, landing):
    graph = first.coordinator.topology
    require((len(graph.maps), len(graph.legacy_warps)) == (1067, 2814), "desktop drift")
    require(landing == pinned(LANDING, "f320798fb2378fc2cb1b5fd2b6be0127814e8758")["result"],
            "isolated landing regression")
    prior = pinned(LOCAL, "e1f3b20851ea8777e414b7bfb36a367892178cb4")
    result = run(args, first, second)
    require(prior == dict(runtime_sha256=INPUT_DIGEST, maps=826, warps=2724, result=result),
            "desktop expansion diverged from local R3")
    print("10202 landing replay and four shop/gate/home traces match, including all facing options")


def local(runtime):
    with TemporaryDirectory(prefix="10202-walk-") as tmp:
        args = arguments(runtime, Path(tmp))
        first, second = make_facade(args), make_facade(args)
        graph = first.coordinator.topology
        require((len(graph.maps), len(graph.legacy_warps)) == (826, 2724), "baseline drift")
        return dict(runtime_sha256=INPUT_DIGEST, maps=826, warps=2724, result=run(args, first, second))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    report = local(options.runtime)
    if options.check:
        require(report == json.loads(LOCAL.read_bytes()), "local R3 roundtrip drift")
        print("Verified all four private R3 round trips")
    else:
        print(json.dumps(report, indent=2, sort_keys=True))
