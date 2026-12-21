"""Isolated PC geometry audit for the 5540 group with all its original boundary rows.

The only seeds are synthetic neighbours on 5580 and 5582. No birth route,
script dispatch, flag, payment, release, or production graph change. Stop at
117 on every branch. Never synthesize a way back or install the trial overlay.
"""
import argparse
from collections import Counter, deque
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_103_corridor_replay import chain
from tools.stoneage_map_world_gate_facing_replay import CHAR, pinned
from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_mapwarp_frontier import preserved, reachable, PLAIN
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST, arguments, digest
from tools.stoneage_map_world_preserved_corridors import adjacent, ordinary_routes, replay, save, walk
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_region300_birth_walk import configuration
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_regional_overlap import placement_rectangle
from tools.stoneage_map_world_start import apply_expansion_admissions, facade_from_stack, make_facade
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology, LegacyWarpEdge
from tools.stoneage_transport_usage_probe import iter_blocks

REPORT = ROOT / "STONEAGE-MAP-WORLD-5540-BOUNDARY-20261221.json"
CORE = {5540, 5541, 5542, 5543, *range(5570, 5577)}
FEEDERS = {5580, 5582}
ENTRY = {416, 417}
EXIT = set(range(418, 423))
LIVE = set(range(2916, 2930))
TRIAL = set(range(401, 423))
INTERNAL = (LIVE | TRIAL) - ENTRY - EXIT


def select(table):
    """Use both directed closures over the full table, even outside loaded floors."""
    arcs = [(r["origin"][0], r["destination"][0]) for r in table]
    floors = {f for arc in arcs for f in arc}
    onward = reachable({5540}, arcs, floors)
    before = reachable({5540}, ((b, a) for a, b in arcs), floors)
    require(onward == CORE | {117} and before == CORE | FEEDERS, "directed boundary changed")
    rows = unique((r["line"], r) for r in table if {r["origin"][0], r["destination"][0]} & CORE)
    require(set(rows) == LIVE | TRIAL and len({r["origin"] for r in rows.values()}) == len(rows)
            and all(r["flags"] == PLAIN for r in rows.values()), "source partition changed")
    require({n for n, r in rows.items() if r["origin"][0] not in CORE} == ENTRY
            and {n for n, r in rows.items() if r["destination"][0] not in CORE} == EXIT
            and {rows[n]["destination"] for n in EXIT} == {(117, 180, 99)}, "boundary endpoints")
    return rows


def census(npc, rows):
    """Check original file identities. Numeric matches alone cannot establish transport."""
    index = pinned(CHAR, "a088b61a3212f7049e7793f587123ffb29bebad7")
    inventory = unique((r[0], r) for r in index["source_files"])
    paths = {p.relative_to(npc).as_posix(): p for p in npc.rglob("*") if p.is_file()}
    require(len(paths) == 2205 and paths.keys() == inventory.keys(), "source inventory changed")
    token = re.compile(rb"(?<![0-9])(" + b"|".join(str(n).encode() for n in sorted(CORE | FEEDERS))
                       + rb")(?![0-9])")
    counts = Counter()
    for key, path in paths.items():
        raw = path.read_bytes()
        require(len(raw) == inventory[key][1] and sha256(raw).hexdigest() == inventory[key][2],
                "source identity changed")
        counts.update(int(m[1]) for m in token.finditer(raw))
    require(set(counts) == {5540, 5541, 5542, 5543}, "review additional numeric matches")
    placements = [r for r in index["create_rows"] if r[5] in CORE | FEEDERS]
    custom = [r for r in placements if r[0].startswith("my/")]
    require(len(placements) == 40 and len(custom) == 1 and custom[0][11] == "transman",
            "placement scope changed")
    links = set()
    for block in iter_blocks(npc / "poru/nowhero_warp.create"):
        fields = dict(block)
        x, y, x2, y2 = placement_rectangle(block)
        family, *coords = fields[b"enemy"].split(b"|")
        require(family == b"npcgen_warp" and (x,y) == (x2,y2), "inline transport placement")
        links.add(((int(fields[b"floorid"]), x, y), tuple(map(int, coords))))
    require(links == {(rows[n]["origin"], rows[n]["destination"]) for n in LIVE}
            and sum(r[11] == "npcgen_warp" for r in placements) == len(LIVE), "side passage drift")
    return dict(files_verified=len(paths), literal_hits=[[k, v] for k, v in sorted(counts.items())],
                placements=len(placements), custom_excluded=len(custom), inline_matches=len(links),
                dynamic_references_ruled_out=False)


def trial_stack(stack, rows):
    """Attach 22 test-only records without replacing the 14 active records."""
    adapter = stack.world_adapter
    old = adapter.topology
    require(len(old.maps) == 1067 and len(old.legacy_warps) == 2814, "active profile changed")
    incident = [e for e in old.legacy_warps if e.active and
                {e.source.floor_id, e.destination.floor_id} & (CORE | FEEDERS)]
    require(len(incident) == len(LIVE) and all(e.time_token is None for e in incident)
            and {(e.source, e.destination) for e in incident} ==
            {(MapPosition(*rows[n]["origin"]), MapPosition(*rows[n]["destination"])) for n in LIVE},
            "unexpected existing transport")
    extra = []
    for n in sorted(TRIAL):
        p, q = MapPosition(*rows[n]["origin"]), MapPosition(*rows[n]["destination"])
        require(old.is_valid_position(p) and old.is_valid_position(q) and old.active_warp_at(p) is None,
                "source bounds or conflict")
        extra.append(LegacyWarpEdge(source=p, destination=q, active=True, time_token=None))
    graph = HistoricalWorldTopology.from_provenance_maps(old.maps, legacy_warps=old.legacy_warps + tuple(extra))
    raw = dict(adapter.profile.raw)
    raw["world"] = dict(raw["world"], active_classic_warp_count=len(graph.legacy_warps))
    updated = replace(adapter, profile=replace(adapter.profile, raw=raw),
                      runtime=replace(adapter.runtime, topology=graph))
    updated._validate()
    require(graph.legacy_warps[:2814] == old.legacy_warps and all(graph.active_warp_at(e.source) == e
            for e in extra), "test precedence")
    return replace(stack, profile=updated.profile, world_adapter=updated)


def paths_from_entries(first, rows):
    """Only walk outward from the two original arrivals. Never seed an interior location."""
    coord = first.coordinator
    graph = coord.topology
    sources = unique((MapPosition(*r["origin"]), n) for n, r in rows.items())
    routes, cache = {}, {}
    queue = deque(sorted(ENTRY))
    while queue:
        n = queue.popleft()
        if n in routes:
            continue
        p = MapPosition(*rows[n]["destination"])
        if n in EXIT:
            routes[n] = {}
            continue
        if p not in cache:
            m = graph.maps[p.floor_id]
            paths = ordinary_routes(graph, p, lambda start, end: collision(coord, start, end).allowed,
                                    limit=m.width*m.height + 1)
            require(paths.keys() <= sources.keys(), "unexpected portal in component")
            cache[p] = {sources[k]: path for k, path in paths.items()}
        routes[n] = cache[p]
        queue.extend(sorted(routes[n]))
    require(routes.keys() == rows.keys(), "not all triggers can be reached")
    return routes


def plan(routes, start):
    """Finish on the 5576 side of the last internal crossing before branching."""
    pending = INTERNAL.copy()
    order = [start]
    while pending:
        path = chain(routes, order[-1], pending)
        require(path and set(path) <= INTERNAL, "cannot visit all internal directions")
        order.extend(path)
        pending.difference_update(path)
    final = chain(routes, order[-1], {414})
    require(final is not None and set(final) <= INTERNAL and EXIT <= routes[414].keys(),
            "cannot independently approach all five exits")
    return order + list(final)


def journey(control, first, second, rows, routes, entry):
    graph = first.coordinator.topology
    order = plan(routes, entry)
    src = MapPosition(*rows[entry]["origin"])
    near = next(q for q in adjacent(graph, src) if graph.active_warp_at(q) is None
                and collision(first.coordinator, q, src).allowed)
    seed = replace(first.new_game(1), player_position=near)
    require(walk(control, seed, (src,)).player_position == src, "feeder already active")
    current = seed
    issued = []
    for i, n in enumerate(order):
        path = (src,) if not i else routes[order[i-1]][n]
        require(path[-1] == MapPosition(*rows[n]["origin"]), "wrong source")
        current = replay(first, second, current, path)
        require(current.player_position == MapPosition(*rows[n]["destination"]), "arrival drift")
        slot = f"boundary-{entry}-{i}"
        current = save(first, second, slot, current)
        issued.extend(path)
    exits = []
    for n in sorted(EXIT):
        restored = second.continue_game(slot)
        require(restored == current, "fork slot changed")
        path = routes[order[-1]][n]
        require(path[-1] == MapPosition(*rows[n]["origin"]), "wrong exit")
        target = replay(first, second, restored, path)
        terminal = save(first, second, f"boundary-{entry}-exit-{n}", target)
        require(terminal == replace(seed, player_position=MapPosition(*rows[n]["destination"]))
                and first.continue_game(slot) == current, "exit or fork state drift")
        exits.append(dict(line=n, commands=len(path), landing=position_row(terminal.player_position),
                          command_sha256=digest([position_row(p) for p in path])))
    return dict(seed=position_row(near), order=order, commands_to_fork=len(issued),
                command_sha256=digest([position_row(p) for p in issued]),
                fork=position_row(current.player_position), exits=exits, checkpoints=len(order)+len(exits))


def inspect(args, first, second):
    table = preserved(args.server_map_root / "mapwarp.txt")
    rows = select(table)
    sources = census(args.npc_dir, rows)
    trial = facade_from_stack(trial_stack(first.coordinator.stack, rows), args)
    other = facade_from_stack(trial_stack(second.coordinator.stack, rows), args)
    require(trial.coordinator.stack.collision_router is not other.coordinator.stack.collision_router
            and trial.coordinator.topology.legacy_warps == other.coordinator.topology.legacy_warps,
            "independent trial geometry")
    routes = paths_from_entries(trial, rows)
    runs = [journey(first, trial, other, rows, routes, n) for n in sorted(ENTRY)]
    for base in (first, second):
        graph = base.coordinator.topology
        require(len(graph.legacy_warps) == 2814 and
                all(graph.active_warp_at(MapPosition(*rows[n]["origin"])) is None for n in TRIAL),
                "production topology changed")
    return dict(schema="stoneage.map-world.5540-boundary.r1", source_records=len(table),
                component=sorted(CORE), feeders=sorted(FEEDERS), matched_active=len(LIVE),
                temporary_edges=len(TRIAL), internal_directions=len(INTERNAL), sources=sources,
                journeys=runs, synthetic_initial_placement=True, temporary_saves_only=True,
                birth_access_verified=False, return_from_117_verified=False, new_active_edges=0)


def local(runtime):
    with TemporaryDirectory(prefix="boundary-5540-") as tmp:
        args = arguments(runtime, Path(tmp))
        def build():
            base, _ = configuration(args)
            stack = apply_expansion_admissions(base.coordinator.stack, args.server_map_root / "mapwarp.txt")
            return facade_from_stack(stack, args)
        return dict(runtime_sha256=INPUT_DIGEST, result=inspect(args, build(), build()))


def desktop(a):
    from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
    require(a.bundle.stat().st_size == 361255180 and hash_file(a.bundle) == CARRIER_SHA,
            "desktop carrier identity")
    with TemporaryDirectory(prefix="boundary-5540-desktop-") as tmp:
        args = argparse.Namespace(saves=Path(tmp), client_dat_dir=a.client, npc_dir=a.npc,
            server_map_root=a.server, setup=a.setup, mapset=a.mapset, client_adrn=a.adrn,
            expansion_1067=True, expansion_carrier=a.bundle)
        result = inspect(args, make_facade(args), make_facade(args))
    prior = json.loads(REPORT.read_bytes())
    require(prior["runtime_sha256"] == INPUT_DIGEST and
            json.loads(json.dumps(result)) == prior["result"], "boundary replay drift")
    runs = result["journeys"]
    return dict(complete_report_equal=True, report_sha256=sha256(REPORT.read_bytes()).hexdigest(),
                internal_directions=result["internal_directions"], feeder_runs=len(runs),
                exits_verified=sum(len(r["exits"]) for r in runs),
                commands=sum(r["commands_to_fork"] + sum(e["commands"] for e in r["exits"]) for r in runs),
                checkpoints=sum(r["checkpoints"] for r in runs), synthetic_initial_placement=True,
                birth_access_verified=False, return_from_117_verified=False, new_active_edges=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--runtime", type=Path, help="verified private R3 runtime directory")
    sources.add_argument("--bundle", type=Path, help="reference desktop carrier")
    parts = ("client", "npc", "server", "setup", "mapset", "adrn")
    for key in parts:
        parser.add_argument("--" + key, type=Path)
    options = parser.parse_args()
    if options.bundle:
        if not all(getattr(options, key) for key in parts):
            parser.error("desktop replay requires all six source paths")
        print(json.dumps(desktop(options), sort_keys=True))
    else:
        if any(getattr(options, key) for key in parts):
            parser.error("do not mix R3 and carrier inputs")
        print(json.dumps(local(options.runtime), sort_keys=True, indent=2))
