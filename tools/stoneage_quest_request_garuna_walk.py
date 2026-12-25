"""Static approaches for 23/24 and independent returns to 25/26.

Numerical receipts only. The occupied 31204 cell remains excluded. The
31205 samples start at separate stands and never continue either prefix.
"""
import argparse
from collections import defaultdict
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_ingress as ingress
from tools import stoneage_quest_request_postfare as path
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-GARUNA-WALK-20261225.json"
BLOB = "020ff286dc92cf6a693d55493b3dff567eaa43ad"
SAMPLE_HASH = "c05cbd7cef067b37b4f549e9dbfadd52accca02956439ba1781cc3c7348721cc"
EVENT = "giiru/event/garunaev1.create"
WARP = "genout/dungeon02.create"
WARP_OFFSET = 1987  # placement ID minus the zero-based CREATE ordinal for this file
GUARD = ("300/sb_hag.create", 0)
MAPS = (*ingress.MAPS[:7], ingress.MAPS[8],
        ("giiru/dungeon/dan_3-12-01", 31201, 50, 50,
         "c439e02b5ccf427a0679e8debf7d80e60dd406ef21e0892d44404d5153cf5df8"),
        ("giiru/dungeon/dan_3-12-02", 31202, 40, 60,
         "546e6372ac3bd82c6381446d1d8f2ebeceee4da065b19e0a5a5f1e86f09502af"),
        ("giiru/dungeon/dan_3-12-03", 31203, 50, 50,
         "2650fbf12f8ceba781c8265a2e5ef42e75ba97ed4f381e50533d806b9739b578"),
        ("giiru/dungeon/dan_3-12-04", 31204, 60, 60,
         "65a9d7a5f4be85aaf69cf2c250bc3181bdcec85cb2e883f27d645b90e6e0a380"),
        ("giiru/dungeon/dan_3-12-05", 31205, 25, 25,
         "984a62d6d5fab7737b29b1292b79402f311bf64d927fa6b6f5aa508527877c25"))
# Keys 1..6 are file suffixes, not quest IDs. Zero is the near side only.
STANDS = {0: ((31204, 43, 27), 2), 1: ((31103, 19, 10), 6), 2: ((31103, 17, 8), 6),
          3: ((31205, 11, 11), 2), 4: ((31003, 14, 5), 6), 5: ((31003, 17, 8), 6),
          6: ((31205, 11, 12), 2)}
PREFIXES = ((2, 3), (5, 6))
PAIRS = PREFIXES + ((3, 1), (3, 4), (6, 1), (6, 4), (1, 4), (4, 1))


def _owners(rows):
    actors = defaultdict(list)
    floors = {s[1] for s in MAPS}
    for key, r in rows.items():
        if r[5] not in floors:
            continue
        corner, center = r[7:9]
        require(r[9] == 1 and ((corner and not center and corner[:2] == corner[2:]) or
                (center and not corner and center[2:] == [1, 1])), "unknown placement shape")
        actors[(r[5], *(corner or center)[:2])].append(key)
    for n, (pos, facing) in STANDS.items():
        xy = walk.front_cell(dict(xy=pos[1:], direction=facing), 1)
        key = (EVENT, n - 1) if n else GUARD
        r = rows[key]
        require(pos not in actors and actors.get((pos[0], *xy)) == [key], "stand or target mismatch")
        if n:
            require(r[11] == "changeevent" and r[15][0][0] == f"giiru/event/garunaev{n}", "wrong site")
        else:
            require(r[8] == [44, 27, 1, 1] and r[10:12] == [2, "sb_hag"]
                    and r[15][0][0] == "300/sb_hag.arg", "guard placement")
    return actors


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = _owners(rows)
    ordinary, timed = access._classic()
    ordinary += access._extension()
    floors = {s[1] for s in MAPS}
    points = {e.source for e in ordinary + timed if e.source[0] in floors}
    require(len(points) == 66 and points == {p for p, keys in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in keys)}, "missing trigger")
    mixed = {p for p in points if any(rows[k][11] != "npcgen_warp" for k in actors[p])}
    require(mixed == {(300, 247, 222), (300, 182, 162)}, "mixed trigger")
    points -= mixed
    incoming = {e.ref: (e.source, e.destination) for e in ordinary + timed
                if e.destination[0] in (31204, 31205)}
    require(incoming == {2063: ((31203, 23, 3), (31204, 10, 3)),
                         2065: ((31204, 55, 29), (31205, 0, 13)),
                         2066: ((31205, 0, 13), (31204, 55, 29)),
                         2068: ((31205, 0, 14), (31204, 55, 29))}, "new ordered ingress")
    graph = access._graph(ordinary)
    plans = {}
    for pair in PAIRS:
        a, b = pair
        start = STANDS[a][0]
        route = access._path(graph, start[0], STANDS[b][0][0])
        require(route and all(not e.condition and e.source in points and e.destination in points
                              and (WARP, e.ref - WARP_OFFSET) in actors[e.source] for e in route),
                "unbound or conditional edge")
        if pair in PREFIXES:
            require([e.ref for e in route[-2:]] == [2063, 2065], "unexpected guard approach")
            route = route[:-1]
        legs = []
        for edge in route:
            require(start[0] == edge.source[0], "discontinuous warp")
            legs.append((start, edge.source, edge.ref, edge.destination))
            start = edge.destination
        end = STANDS[0 if pair in PREFIXES else b][0]
        require(start[0] == end[0], "incorrect terminal floor")
        plans[pair] = [*legs, (start, end, None, None)]
    # At this one source a later non-selected record would skip the cut.
    order = access.parse_create_order_audit(access._text(
        access.CREATE_ORDER_REPORT_REF, "12c5601926c998a67517d67af1140cfc3999408c"))
    owner, = [r for r in order.sources if access._point(r.source) == (300, 444, 494)]
    alternatives = {c.placement_id: access._point(c.destination) for c in owner.candidates}
    require(owner.first_placement_id == 2055 and alternatives ==
            {2055: (31201, 23, 49), 2057: (31201, 24, 49), 2070: (31205, 20, 11)}
            and all(c.create_path == WARP and c.placement_id - WARP_OFFSET == c.block_ordinal - 1
                    and (WARP, c.block_ordinal - 1) in actors[(300, 444, 494)] for c in owner.candidates), "competing entrance")
    return rows, actors, plans, alternatives


def _check_files(root, rows, plans, alternatives):
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {ref: landing for legs in plans.values() for _, _, ref, landing in legs if ref}
    targets.update(alternatives)
    targets[2065] = (31205, 0, 13)
    for name, ordinals in ((WARP, [ref - WARP_OFFSET for ref in targets]), (EVENT, range(6)), (GUARD[0], (0,))):
        file = "data/npc/" + name
        checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for i in ordinals:
            v, row = dict(blocks[i]), rows[name, i]
            require(len(v) == len(blocks[i]) and int(v[b"floorid"]) == row[5]
                    and v[b"createnum"] == b"1", "CREATE owner")
            if name == GUARD[0]:
                require(b"time" not in v and b"borncorner" not in v
                        and list(map(int, v[b"borncenter"].split(b","))) == row[8]
                        and v[b"enemy"] == b"sb_hag|file:300/sb_hag.arg", "guard reference")
                continue
            require(v[b"time"] == b"0" and list(map(int, v[b"borncorner"].split(b","))) == row[7],
                    "fixed placement")
            expected = ("npcgen_warp|" + "|".join(map(str, targets[i + WARP_OFFSET])) if name == WARP
                        else f"changeevent|file:giiru/event/garunaev{i+1}")
            require(v[b"enemy"] == expected.encode(), "wrong target")


def _partition(grid):
    # The landing and exit are trigger cells. Inspect all their free
    # neighbors without unblocking either trigger or the guard.
    left, right = home._fill(grid, (43, 27)), home._fill(grid, (45, 27))
    require(left.isdisjoint(right) and grid.blocked == {(10, 3), (44, 27), (55, 29)},
            "changed separation")
    for p, region in (((10, 3), left), ((55, 29), right)):
        exits = {q for q in home._neighbors(p) if grid.free(q)}
        require(grid.point(p) and exits and exits <= region, "unaccounted trigger neighbor")
    bridges = [p for p in grid.blocked if grid.point(p)
               and all(any(q in region for q in home._neighbors(p)) for region in (left, right))]
    require(bridges == [(44, 27)], "guard no longer the sole occupied connection")
    return dict(free_cells=[len(left), len(right)], free_components_sha256=digest([sorted(left), sorted(right)]))


def _sample(grid, leg):
    start, end, ref, _ = leg
    first, last = start[1:], end[1:]
    is_stand = start in {pos for pos, facing in STANDS.values()}
    require((grid.free(first) if is_stand else first in grid.blocked)
            and (last in grid.blocked if ref else grid.free(last)), "unexpected endpoint occupancy")
    # The finder reserves its goal. A talking position must first be free.
    if ref is None:
        grid.blocked.add(last)
    try:
        return ingress._sample(grid, dict(start=start, trigger=end, placement=ref, landing=leg[3]))
    finally:
        if ref is None:
            grid.blocked.remove(last)


def _measure(root, actors, plans):
    profile = path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == walk.MAPSET, "mapset identity")
    grids = defaultdict(list)
    for name, f, w, h, pin in MAPS:
        spec = (name, w, h, (0, 0, w-1, h-1), pin)
        grids[f].append(path._Grid(root, f, profile.images, actors, spec=spec))
    measured = {}
    for legs in plans.values():
        for leg in legs:
            if leg in measured:
                continue
            values = [_sample(grid, leg) for grid in grids[leg[0][0]]]
            require(all(v == values[0] for v in values), "31001 server observations differ")
            measured[leg] = values[0]
    return dict(partition=_partition(grids[31204][0]), walks=list(measured.values()))


def _collect(samples, sources):
    rows, actors, plans, alternatives = sources
    require(digest(samples) == SAMPLE_HASH, "static measurement drift")
    legs = list(dict.fromkeys(leg for route in plans.values() for leg in route))
    by_leg = dict(zip(legs, samples["walks"], strict=True))
    routes = []
    for pair, route in plans.items():
        a, b = pair
        complete = pair not in PREFIXES
        stand, facing = STANDS[b if complete else 0]
        values = [by_leg[leg] for leg in route]
        steps, cardinal = ([v[i][0] for v in values] for i in (0, 1))
        require(all(0 < n <= m for n, m in zip(steps, cardinal, strict=True)), "directional lengths")
        if not complete:
            q = 23 if a == 2 else 24
            require(tuple(leg[2] for leg in route[:3]) == ingress.REFS[q][:3]
                    and steps[:3] == ingress.SAMPLES[str(q)]["steps"][:3]
                    and cardinal[:3] == ingress.SAMPLES[str(q)]["cardinal"][:3], "origin mismatch")
        routes.append(dict(from_site=a, to_site=b, start=list(STANDS[a][0]), facing_start=STANDS[a][1],
                           stand=list(stand), facing=facing, complete=complete, steps=sum(steps),
                           cardinal_steps=sum(cardinal), segment_steps=steps, placements=[s[2] for s in route[:-1]],
                           segment_ids=[legs.index(leg) for leg in route], walk_sha256=digest([pair, route, values])))
    guard = rows[GUARD]
    return dict(schema="stoneage.quest.request-garuna-walk.r1", samples=samples, routes=routes,
                segments=[dict(start=list(start), end=list(end), placement=ref,
                               landing=list(landing) if landing else None) for start, end, ref, landing in legs],
                mapset_sha256=walk.MAPSET, inputs_sha256=digest([MAPS, sorted(actors.items()), STANDS]),
                barrier=dict(key=list(GUARD), block_sha256=guard[4], site=[guard[5], *guard[8][:2]],
                             graphic=guard[6], direction=guard[10], explicit_time=False,
                             parameter=guard[15][0][0], parameter_sha256=guard[15][0][2],
                             blocked_exit=2065, ordinary_entry=2055,
                             competing=[[n, *p] for n, p in alternatives.items()]),
                summary=dict(prefix_steps=[r["steps"] for r in routes[:2]], independent_legs=len(routes)-2,
                             unique_segments=len(legs), server_31001_samples=2,
                             free_cells=samples["partition"]["free_cells"]),
                limits=dict(guard_crossed=False, contiguous_journey=False, dynamic_presence=False,
                            alternative_owner_used=False, service_used=False, payment=False, combat=False,
                            live_travel=False, player_write=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "garuna route mismatch")
    return report


def private_check(root):
    root = Path(root).resolve()
    sources = _sources()
    rows, actors, plans, alternatives = sources
    _check_files(root, rows, plans, alternatives)
    return _collect(_measure(root, actors, plans), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
