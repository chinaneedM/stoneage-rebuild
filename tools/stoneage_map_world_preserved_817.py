"""Private R3 regression for the five preserved 200 -> 817 records.

Test only. No executable or art is loaded. No reverse edge or interaction,
launcher hook, stock save path, original loader or full 1067-stack claim.
"""
import argparse
from collections import deque
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_world_eden_race_local_layout import diff_window
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_map_world_1067_stack_candidate import COLLISION, VISUAL, load_client_candidates
from tools.stoneage_map_world_bundle import REQUIRED_DIRS, REQUIRED_FILES
from tools.stoneage_map_world_exact_pair_extension import ROOT, extend_adapter
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_mapwarp_frontier import PLAIN, preserved, reachable, receipt
from tools.stoneage_map_world_priority_ingress_walk import floor_route, planned_walk
from tools.stoneage_map_world_real_start_smoke import STEPS, position_row
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_start import facade_from_stack, load_initial_stone, make_facade, player_state
from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
from tools.stoneage_recovered25_world_profile_adapter import Recovered25WorldProfileAdapter
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology, LegacyWarpEdge
from tools.stoneage_versioned_world_manifest import VersionedWorldFloor, VersionedWorldSemanticCoverage
from tools.stoneage_world_content_coverage_probe import _npc_floor_counts

INPUT_DIGEST = "9f2d8fe99cddf7c6b1906c01b38ec1882076ffb0ed3ca9ef97ed324ba8140dec"
REPORT = ROOT / "research/recovered/STONEAGE-MAP-WORLD-PRESERVED-817-WALK-20261221.json"


def digest(data):
    return sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def arguments(runtime, saves):
    require(runtime.name == "runtime" and runtime.is_dir() and not runtime.is_symlink(), "private runtime folder")
    files = []
    for p in sorted(runtime.rglob("*"), key=lambda path: path.parts):
        require(not p.is_symlink(), "unexpected link in runtime inputs")
        if p.is_file():
            files.append((p.relative_to(runtime).as_posix(), p.stat().st_size, sha256(p.read_bytes()).hexdigest()))
    require(len(files) == 4972 and digest(files) == INPUT_DIGEST, "R3 runtime inputs changed")
    return argparse.Namespace(saves=saves, **{
        k: runtime / Path(v).relative_to("runtime")
        for k, v in (REQUIRED_DIRS | REQUIRED_FILES).items() if v.startswith("runtime/")
    })


def select(rows):
    """An additional source definition anywhere or an 817 departure invalidates this case."""
    gates = [r for r in rows if r["destination"][0] == 817]
    origins = {r["origin"] for r in gates}
    require([r["line"] for r in gates] == list(range(2930, 2935))
            and len(origins) == 5 and len({r["destination"] for r in gates}) == 1
            and all(r["origin"][0] == 200 and r["flags"] == PLAIN for r in gates)
            and sum(r["origin"] in origins for r in rows) == 5
            and not any(r["origin"][0] == 817 for r in rows), "unexpected 817 source or exit")
    return gates


def isolate(args, gates):
    """Use the existing provider, adapter and collision evidence for this one DAT."""
    data, attrs, hits = load_client_candidates()
    row = data[817]
    prior, = [r for r in receipt("1067-STACK-CI-20261219")["result"]["rows"] if r["floor"] == 817]
    profile = load_runtime_bootstrap_file(ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    base = Recovered25WorldProfileAdapter.from_repository(profile)
    creates, warps = _npc_floor_counts(args.npc_dir, {817})
    require(not creates and not warps, "unmodeled 817 placement")
    # This test loads zero encounter rows. R3 lacks the encounter table, so
    # this fixture does not measure historical encounters or assume their absence.
    semantics = VersionedWorldSemanticCoverage("recovered25", False, 0, 0, 0, 0)
    floor = VersionedWorldFloor(817, "817.dat", *row["geometry"], row["source_sha256"], semantics)
    trial = extend_adapter(base, [floor], expected_ids={817}, evidence_ref={817: (VISUAL, COLLISION)},
                           evidence_kind="RECOVERED25_ORIGINAL_DAT_EXPLICIT_COLLISION_SOURCE_CANDIDATE")
    edges = []
    for gate in gates:
        a, b = MapPosition(*gate["origin"]), MapPosition(*gate["destination"])
        require(trial.topology.is_valid_position(a) and trial.topology.is_valid_position(b)
                and trial.topology.active_warp_at(a) is None, "bounds or source conflict")
        edges.append(LegacyWarpEdge(source=a, destination=b, active=True, time_token=None))
    graph = HistoricalWorldTopology.from_provenance_maps(
        trial.topology.maps, legacy_warps=trial.topology.legacy_warps + tuple(edges))
    raw = dict(trial.profile.raw)
    raw["world"] = dict(raw["world"], active_classic_warp_count=len(graph.legacy_warps))
    trial = replace(trial, profile=replace(trial.profile, raw=raw),
                    runtime=replace(trial.runtime, topology=graph))
    trial._validate()
    stone = load_initial_stone(args.setup)
    stack = Recovered25LocalRuntimeStack.from_verified_bundle(
        profile=trial.profile, world_adapter=trial,
        player_state_factory=lambda n: player_state(n, initial_stone=stone),
        client_dat_dir=args.client_dat_dir, npc_dir=args.npc_dir, setup=args.setup,
        server_map_root=args.server_map_root, mapset_path=args.mapset,
        client_adrn_path=args.client_adrn, supplemental_floor_attrs={817: attrs[817]})
    grid = stack.client_collision_provider._hit_map(817)
    require(sha256(bytes(grid.cells)).hexdigest() == prior["hit_sha256"] == hits[817]["hit_sha256"]
            and stack.collision_router.route_for_floor(817).evidence_class == prior["evidence_class"]
            and stack.encounter_runtime is None, "individual collision or encounter scope")
    require(len(graph.maps) == 827 and graph.legacy_warps[:-5] == base.topology.legacy_warps
            and 817 not in base.topology.maps and len(base.topology.legacy_warps) == 2724,
            "baseline topology changed")
    return facade_from_stack(stack, args)


def travel(facade, birth, target):
    session = facade.new_game(birth)
    commands = []
    floors = [session.player_position.floor_id]
    route = floor_route(facade.coordinator.topology, floors[0], target)
    require(route is not None, "missing floor route")
    for hop in route:
        session, steps, _, status, _ = planned_walk(facade, session, target_floor=hop)
        require(status == "REACHED" and steps, "ordinary approach failed")
        commands.extend(steps)
        floors.append(hop)
    return session, commands, floors


def replay(facade, birth, commands, expected):
    current = facade.new_game(birth)
    for i, p in enumerate(commands):
        step = facade.move_one_cell(current, destination=p)
        require(step.resolution.moved, "independent replay refused")
        current = step.session
        if i == len(commands)-1:
            require(step.resolution.warp_triggered and step.resolution.encounter_suppressed, "last transition")
    require(current == expected, "session drift after complete replay")


def source_planes(args, base, gates):
    """The runtime selects LS2MAP on 200. Its two planes must stay separate from 200.dat."""
    server = base.coordinator.stack.collision_provider.floors[200].selected_source.path.read_bytes()
    s = parse_ls2map(server)
    dat = args.client_dat_dir / "200.dat"
    w, h, tiles, objects, events = parse_dat(dat)
    require((s.floor_id, s.width, s.height) == (200, w, h)
            and sha256(server).hexdigest() == base.coordinator.topology.maps[200].provenance.payload_sha256,
            "floor 200 selection")
    points = []
    for r in gates:
        _, x, y = r["origin"]
        idx = y*w+x
        points.append(dict(line=r["line"], client_event=events[idx],
                           tile_equal=tiles[idx] == s.tile_ids[idx], object_equal=objects[idx] == s.object_ids[idx],
                           radius8=diff_window(w, h, (tiles, objects), (s.tile_ids, s.object_ids), x, y, 8)))
    return dict(server_sha256=sha256(server).hexdigest(), client_sha256=sha256(dat.read_bytes()).hexdigest(),
                runtime_source="LS2MAP", runtime_event_plane=False, points=points)


def inspect_cut(base, trial):
    """Confirm the break in the ordinary graph with live arrivals and a directed flood."""
    reports = []
    topology = base.coordinator.topology
    arcs = [(e.source.floor_id, e.destination.floor_id) for e in topology.legacy_warps
            if e.active and e.time_token is None and (e.source.floor_id, e.destination.floor_id) != (10202, 10203)]
    for birth in (1, 2):
        s, commands, floors = travel(base, birth, 10202)
        other, prefix, sequence = travel(trial, birth, 10202)
        require((s, commands, floors) == (other, prefix, sequence), "arrival changed before cut")
        require(200 not in reachable({floors[0]}, arcs, set(topology.maps)), "alternate ordinary route")
        _, _, _, status, _ = planned_walk(base, s, target_floor=10203)
        require(status == "DIRECTED_FRONTIER_EXHAUSTED", "unexpected frontier result")
        # Independent exhaustive directed search. A transfer cell terminates a walk.
        start = s.player_position
        queue, seen, exits = deque([start]), {start}, set()
        while queue:
            p = queue.popleft()
            for dx, dy in STEPS:
                q = MapPosition(p.floor_id, p.x+dx, p.y+dy)
                if q in seen or not topology.is_valid_position(q):
                    continue
                if not collision(base.coordinator, p, q).allowed:
                    continue
                edge = topology.active_warp_at(q)
                if edge is not None:
                    exits.add(edge.destination.floor_id)
                else:
                    seen.add(q)
                    queue.append(q)
        require(10203 not in exits, "forward search found a crossing")
        reports.append(dict(birth_path=floors, landing=position_row(start), commands=len(commands),
                            ordinary_component_cells=len(seen), next_floor=10203, status=status))
    return reports


def inspect_departures(facade, reopened):
    landing = reopened.player_position
    departures = []
    for dx, dy in STEPS:
        q = MapPosition(817, landing.x+dx, landing.y+dy)
        off = facade.move_one_cell(reopened, destination=q)
        if not off.resolution.moved:
            require(off.session.player_position == landing, "blocked departure moved")
            continue
        require(not off.resolution.warp_triggered and off.session.player_position == q,
                "unexpected departure transfer")
        back = facade.move_one_cell(off.session, destination=landing)
        require(not back.resolution.warp_triggered
                and back.session.player_position == (landing if back.resolution.moved else q),
                "invented reverse transfer")
        departures.append([dx, dy, back.resolution.moved])
    return departures


def inspect_gates(base, trial, independent, gates, birth, comparison):
    origin, trunk, floors = travel(base, birth, 200)
    other, prefix, sequence = travel(trial, birth, 200)
    require(origin == other and trunk == prefix and floors == sequence == [1000*birth + 6, 1000*birth, 200],
            "baseline approach changed")
    sources = {MapPosition(*r["origin"]) for r in gates}
    reports = []
    for gate in gates:
        source, landing = MapPosition(*gate["origin"]), MapPosition(*gate["destination"])
        x, y = source.x, source.y
        end, tail, expanded, status, _ = planned_walk(base, origin, rect=(x, y, x, y), limit=160000)
        require(status == "REACHED_SOURCE_RECT" and end.player_position == source and tail
                and not set(tail[:-1]) & sources, "baseline missed source or crossed a sibling")
        require(base.coordinator.topology.active_warp_at(source) is None, "baseline already routes")
        payload = base.read_viewport(end, radius=0).payload
        require(payload.event_ids is None and payload.payload_sha256 == comparison["server_sha256"],
                "floor 200 must use the selected LS2MAP")
        commands = trunk + list(tail)
        current = other
        for i, q in enumerate(tail):
            step = trial.move_one_cell(current, destination=q)
            final = i == len(tail)-1
            require(step.resolution.moved and step.resolution.warp_triggered is final
                    and step.session.player_position == (landing if final else q), "trial path drift")
            current = step.session
        require(current.player_state == end.player_state and current.world_flags == end.world_flags
                and step.resolution.encounter_suppressed, "unrelated state or transition drift")
        replay(independent, birth, commands, current)
        slot = f"trial-{birth}-{gate['line']}"
        trial.save_game(slot, current)
        reopened = independent.continue_game(slot)
        scene = trial.read_viewport(current, radius=0)
        require(reopened == current and scene == independent.read_viewport(reopened, radius=0)
                and scene.payload.payload_sha256 == trial.coordinator.topology.maps[817].provenance.payload_sha256,
                "landing payload or persistence mismatch")
        departures = inspect_departures(independent, reopened)
        reports.append(dict(line=gate["line"], command_count=len(commands), expanded_on_200=expanded,
                            command_sha256=digest([position_row(p) for p in commands]),
                            landing_event=scene.payload.event_ids[0], departures=departures,
                            independent_birth_replay=True, disk_reopened=True))
    return dict(birth_path=floors, rows=reports)


def walk(runtime):
    with TemporaryDirectory(prefix="preserved-817-") as tmp:
        args = arguments(runtime, Path(tmp) / "base")
        gates = select(preserved(args.server_map_root / "mapwarp.txt"))
        base = make_facade(args)
        trial_args = argparse.Namespace(**(vars(args) | {"saves": Path(tmp) / "trial"}))
        trial = isolate(trial_args, gates)
        independent = isolate(trial_args, gates)
        require(trial.coordinator.stack is not independent.coordinator.stack, "shared trial stack")
        comparison = source_planes(args, base, gates)
        blocked = inspect_cut(base, trial)
        runs = [inspect_gates(base, trial, independent, gates, birth, comparison) for birth in (3, 4)]
        sources = {MapPosition(*r["origin"]) for r in gates}
        require(817 not in base.coordinator.topology.maps
                and all(base.coordinator.topology.active_warp_at(p) is None for p in sources), "base changed")
        return dict(schema="stoneage.map-world.preserved-817-walk.r1", runtime_sha256=INPUT_DIGEST,
                    source_comparison=comparison, test_floor_count=827, test_only_edges=5,
                    verified_runs=runs, blocked_births=blocked, isolated_arrivals=[817],
                    arrival_scope="ISOLATED_ONE_WAY_FROM_FRESH_BIRTH", landing_floor=817,
                    actual_arrivals=[], production_topology_changed=False, new_active_edges=0,
                    temporary_saves_only=True, synthetic_test_origins=False,
                    official_deployment_verified=False, native_collision_verified=False,
                    return_route_verified=False, historical_encounters_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True, help="private R3 runtime folder")
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    data = walk(options.runtime)
    if options.check:
        require(data == json.loads(REPORT.read_bytes()), "private acceptance drift")
    else:
        print(json.dumps(data, indent=2, sort_keys=True))
