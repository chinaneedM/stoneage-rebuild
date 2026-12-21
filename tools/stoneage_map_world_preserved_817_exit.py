"""Check for an ordinary exit from the preserved 817 landing, in isolation."""
import argparse
from collections import Counter, deque
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools.stoneage_client_hitmap_core import build_client_hit_map
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_preserved_817 import (
    INPUT_DIGEST, REPORT as PRIOR, inspect_gates, select, source_planes,
)
from tools.stoneage_map_world_r3_probe_stack import probes
from tools.stoneage_map_world_real_start_smoke import STEPS, position_row
from tools.stoneage_singleplayer_domain import MapPosition

PRIOR_BLOB = "5b14d150115dbd0bccdf02c3cf44d103589be175"
REPORT = ROOT / "STONEAGE-MAP-WORLD-PRESERVED-817-EXIT-20261221.json"


def scan(args):
    token = re.compile(rb"(?<![0-9])817(?![0-9])")
    files = [p for p in args.npc_dir.rglob("*") if p.is_file()]
    require(len(files) == 2205 and not any(token.search(p.read_bytes()) for p in files), "NPC literal")
    headers, other = [], {}
    for path in sorted(args.server_map_root.rglob("*")):
        if not path.is_file():
            continue
        with path.open("rb") as stream:
            head = stream.read(8)
        if head.startswith(b"LS2MAP"):
            headers.append(int.from_bytes(head[6:8], "big"))
        else:
            other[path.relative_to(args.server_map_root).as_posix()] = [
                i for i, row in enumerate(path.read_bytes().splitlines(), 1) if token.search(row)]
    require(len(headers) == 716 and 817 not in headers and len(other) == 7
            and {k: v for k, v in other.items() if v} == {
                "mapset.txt": [773], "mapset1.txt": [769], "mapwarp.txt": list(range(2930, 2935))}
            and not token.search(args.setup.read_bytes()), "817 reference scope")
    return dict(npc_files=len(files), npc_ascii_numeric_hits=0, server_headers=len(headers),
                server_floor_matches=0, setup_numeric_hits=0, nonmap_numeric_lines=other)


def corner_control(grid, a, b):
    """Only change the side-cell rule. No change to either production provider."""
    require(a.floor_id == b.floor_id and max(abs(a.x-b.x), abs(a.y-b.y)) == 1, "adjacent step")
    if grid.blocked_at(b.x, b.y):
        return False
    return (a.x == b.x or a.y == b.y
            or not (grid.blocked_at(a.x, b.y) or grid.blocked_at(b.x, a.y)))


def compare_approaches(args, stack, gates):
    w, h, tile, parts, event = parse_dat(args.client_dat_dir / "200.dat")
    grid = build_client_hit_map(width=w, height=h, tile=tile, parts=parts, event=event,
                                profile=stack.client_collision_provider.collision_profile)
    out = []
    for gate in gates:
        p = MapPosition(*gate["origin"])
        for direction in ("in", "out"):
            counts = Counter()
            diff = 0
            for dx, dy in STEPS:
                q = MapPosition(200, p.x+dx, p.y+dy)
                a, b = (q, p) if direction == "in" else (p, q)
                server = stack.collision_router.ordinary_step_verdict(origin=a, destination=b).allowed
                client = not grid.blocked_at(b.x, b.y)
                counts[("both_block", "client_only", "server_only", "both_allow")[2*server+client]] += 1
                diff += server != corner_control(grid, a, b)
            out.append(dict(line=gate["line"], direction=direction, outcomes=dict(counts),
                            differences_with_corner_control=diff))
    return out


def component(facade, start, events, width):
    queue = deque([(start, ())])
    seen = {start.player_position}
    paths = {}
    allowed = denied = 0
    while queue:
        current, path = queue.popleft()
        p = current.player_position
        if events[p.y*width+p.x] == 49155:
            paths[p] = path
        for dx, dy in STEPS:
            q = MapPosition(p.floor_id, p.x+dx, p.y+dy)
            step = facade.move_one_cell(current, destination=q)
            require(not step.resolution.warp_triggered, "unexpected automatic transition")
            if not step.resolution.moved:
                require(step.session == current, "rejected step mutated state")
                denied += 1
                continue
            require(step.session.player_position == q, "unexpected local target")
            allowed += 1
            if q not in seen:
                seen.add(q)
                queue.append((step.session, path + (q,)))
    return paths, dict(cells=len(seen), allowed=allowed, blocked=denied,
                       tested_steps=allowed+denied, automatic_transfers=0)


def local_walk(facade, start, path):
    for q in path:
        step = facade.move_one_cell(start, destination=q)
        require(step.resolution.moved and not step.resolution.warp_triggered
                and step.session.player_position == q, "event path drift")
        start = step.session
    return start


def run(runtime):
    prior = json.loads(pinned(PRIOR, PRIOR_BLOB))
    with TemporaryDirectory(prefix="exit-817-") as folder:
        args, rows, base, trial, other = probes(runtime, Path(folder))
        gates = select(rows)
        refs = scan(args)
        differences = compare_approaches(args, base.coordinator.stack, gates)
        planes = source_planes(args, base, gates)
        require(planes == prior["source_comparison"], "server/client selection")
        runs = [inspect_gates(base, trial, other, gates, birth, planes) for birth in (3, 4)]
        require(runs == prior["verified_runs"], "827 birth route, hash or replay drift")
        w, _, _, _, events = parse_dat(args.client_dat_dir / "817.dat")
        seed = other.continue_game("trial-3-2930")
        paths, stats = component(other, seed, events, w)
        landing = seed.player_position
        require(landing in paths and len(paths) == 2 and events.count(49155) == 20, "event reachability")
        target, = set(paths) - {landing}
        path = paths[target]
        reverse = tuple(reversed((landing,) + path[:-1]))
        checks = 0
        for birth in (3, 4):
            for gate in gates:
                slot = f"trial-{birth}-{gate['line']}"
                current = trial.continue_game(slot)
                require(current.player_position == landing, "landing changed")
                end = local_walk(trial, current, path)
                require(end == local_walk(other, other.continue_game(slot), path)
                        and trial.read_viewport(end, radius=0).payload.event_ids[0] == 49155, "second event")
                trial.save_game(slot + "-event", end)
                reopened = other.continue_game(slot + "-event")
                require(end == reopened and local_walk(other, reopened, reverse) == current
                        and local_walk(trial, end, reverse) == current, "event return or disk replay")
                checks += 1
        return dict(schema="stoneage.map-world.preserved-817-exit.r1", runtime_sha256=INPUT_DIGEST,
                    prior_walk_blob=PRIOR_BLOB, isolated_floors=1067, test_only_edges=len(rows),
                    sources=refs, source_static_steps=differences, component=stats,
                    birth_paths=[r["birth_path"] for r in runs], verified_birth_runs=checks,
                    birth_commands=sum(r["command_count"] for group in runs for r in group["rows"]),
                    landing=position_row(landing), other_reachable_event=position_row(target),
                    client_49155_total=events.count(49155), client_49155_reachable=len(paths),
                    steps_each_way=len(path), event_disk_roundtrips=checks, synthetic_test_origins=False,
                    ordinary_return_verified=False, scripted_event_semantics_verified=False,
                    native_collision_verified=False, historical_encounters_verified=False,
                    official_deployment_verified=False, temporary_saves_only=True,
                    production_topology_changed=False, new_active_edges=0, actual_arrivals=[])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    result = run(options.runtime)
    if options.check:
        require(result == json.loads(REPORT.read_bytes()), "817 exit regression")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
