"""Bounded round trips for the two fixed task-3/5 sites.

The reported alternatives are ordered pairs of ordinary warp sources.
No original map, move list, dialogue or user save is retained here.
"""
import argparse
from collections import defaultdict
from itertools import product
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_lab as lab
from tools import stoneage_quest_request_postfare as path
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

MAPS = {
    1300: ("sainasu/hotoru/hotoru", 100, 100, (0, 0, 99, 99),
           "9180d0abcecbde45e08f2a5af9ae990b470dc40f5ac9c9a9c4d03f150cd9b30f"),
    1400: ("sainasu/katan/katan", 150, 150, (0, 0, 149, 149),
           "fccf2c1eba1e2328bfb516d8721e6ede4d0ddcd15041fa89ac6ff11b04df2a66"),
    100: ("sainasu/sainasu", 800, 800, (175, 60, 710, 390),
          "20ae120c511d0219070dc9970aaf3dd4d783adb18bafd13ca90266e60e6c4496"),
}
WARP = "genout/100warp.create"
EVENT = "sainasu/event/event03.create"
AREA = "seimu/event/event02_n.create"
PAIRS = ((range(911, 914), range(892, 900)), (range(900, 908), range(908, 911)))
PRIMARY = ((911, 892), (900, 908))
STANDS = ((1400, 70, 89), (1300, 19, 42))
NAME = "STONEAGE-QUEST-REQUEST-VILLAGES-20261225.json"
BLOB = "8bcdd97324f6af2cd654efc8b3d34fa261428a44"


def _footprint(row):
    f, box, center = row[5], row[7], row[8]
    if box:
        require(not center and (box[:2] == box[2:] or
                (row[:2] == [AREA, 0] and f == 100 and box == [230, 180, 525, 200])), "unknown bounds")
        return {(f, x, y) for x in range(box[0], box[2]+1) for y in range(box[1], box[3]+1)}
    require(center and center[2:] == [1, 1], "unresolved center")
    return {(f, *center[:2])}


def _scope():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    for k, row in rows.items():
        if row[5] in MAPS:
            for p in _footprint(row):
                actors[p].append(k)
    ordinary, clocks = access._classic()
    ordinary += access._extension()
    triggers = {e.source for e in ordinary + clocks if e.source[0] in MAPS}
    require(len(triggers) == 96 and triggers <= actors.keys(), "unmapped source")
    selected = [e for e in ordinary if e.ref in range(892, 914)]
    edges = {e.ref: e for e in selected}
    require(len(selected) == len(edges) == 22 and len({e.source for e in selected}) == 22, "warp coverage")
    for ref, e in edges.items():
        owner = WARP, ref - 848
        require(not e.condition and actors.get(e.source) == [owner] and e.destination not in actors
                and rows[owner][11] == "npcgen_warp", "ambiguous trigger or occupied arrival")
    for step, i in zip(lab._chain(), (0, 1, 1, 0), strict=True):
        site = step.site
        f, x, y = STANDS[i]
        require((site.floor, site.x, site.y) == (f, x-1, y) and site.key == (EVENT, i)
                and actors.get((f, x-1, y)) == [site.key] and (f, x, y) not in actors
                and walk.front_cell(dict(xy=(x, y), direction=6), 1) == (x-1, y), "incorrect stand")
    return rows, set(actors), edges


def _originals(root, rows, edges):
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    for name, ordinals in ((WARP, range(44, 66)), (EVENT, range(2)), (AREA, (0,))):
        file = "data/npc/" + name
        checked(root, file, pins[name])
        sections = list(iter_blocks(root / file))
        for ordinal in ordinals:
            row = rows[name, ordinal]
            values = dict(sections[ordinal])
            require(len(values) == len(sections[ordinal]) and int(values[b"floorid"]) == row[5]
                    and list(map(int, values[b"borncorner"].split(b","))) == row[7]
                    and values[b"createnum"] == b"1" and values[b"time"] == b"0", "village placement")
            if name == WARP:
                edge = edges[ordinal+848]
                expected = b"npcgen_warp|" + b"|".join(str(x).encode() for x in edge.destination)
                require(values[b"enemy"] == expected and row[7] == list(edge.source[1:])*2, "warp target")


def _segments(edges, direction, refs):
    a, b = (edges[r] for r in refs)
    start, end = STANDS[direction], STANDS[1-direction]
    require(start[0] == a.source[0] and a.destination[0] == b.source[0] == 100
            and b.destination[0] == end[0], "interrupted journey")
    return ((start, a.source), (a.destination, b.source), (b.destination, end))


def _leg(g, start, end, diagonal):
    require(g.free(start) and (g.free(end) if end in [s[1:] for s in STANDS] else end in g.blocked),
            "unsafe stand or landing")
    # The shared finder requires a reserved endpoint. Only reserve an
    # ordinary endpoint after proving it is walkable and unoccupied.
    reserve = end not in g.blocked
    if reserve:
        g.blocked.add(end)
    try:
        moves = path._find(g, start, end, diagonal)
    finally:
        if reserve:
            g.blocked.remove(end)
    path._replay(g, start, end, moves, diagonal)
    return len(moves), digest([start, end, diagonal, moves])


def measure(root):
    root = Path(root).resolve()
    rows, blocked, edges = _scope()
    _originals(root, rows, edges)
    profile = path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == walk.MAPSET, "mapset identity")
    grids = {f: path._Grid(root, f, profile.images, blocked, spec=spec) for f, spec in MAPS.items()}
    cache, samples = {}, []
    for direction, groups in enumerate(PAIRS):
        for pair in product(*groups):
            segments = _segments(edges, direction, pair)
            for diagonal in ((True, False) if pair == PRIMARY[direction] else (True,)):
                legs = []
                for first, last in segments:
                    key = first, last, diagonal
                    if key not in cache:
                        cache[key] = _leg(grids[first[0]], first[1:], last[1:], diagonal)
                    legs.append(cache[key])
                samples.append([list(pair), diagonal, [r[0] for r in legs], digest([segments, pair, legs])])
    return samples


def _collect(samples):
    expected = [(list(pair), diagonal)
                for i, groups in enumerate(PAIRS) for pair in product(*groups)
                for diagonal in ((True, False) if pair == PRIMARY[i] else (True,))]
    require([(s[0], s[1]) for s in samples] == expected and len(samples) == 50
            and len({r[3] for r in samples}) == 50
            and digest(samples) == "23703fe3543f831fd01589cafeb1304b5fdebd1bfe384cd524c26d9f2a7354d4",
            "directed village samples")
    _, actors, edges = _scope()
    routes = []
    for i, pair in enumerate(PRIMARY):
        first, axis, *other = samples[i*25:(i+1)*25]
        distances = [sum(v[2]) for v in [first, *other]]
        require((min(distances), max(distances)) == (409, 415) and sum(first[2]) == 409
                and sum(axis[2]) == 438, "unexpected journey distance")
        routes.append(dict(start=list(STANDS[i]), facing_start=6, stand=list(STANDS[1-i]), facing=6,
                           steps=sum(first[2]), walk_sha256=first[3], placements=list(pair)))
    return dict(schema="stoneage.quest.request-villages.r1", chain_blob=chain.BLOB,
                inputs_sha256=digest([MAPS, walk.MAPSET, sorted(actors), sorted(edges.items())]),
                samples=samples, routes=routes,
                summary=dict(outbound_pairs=24, return_pairs=24, triggers=96, excluded_area_cells=6216,
                             diagonals_allowed_total=sum(r["steps"] for r in routes),
                             cardinal_only_total=sum(sum(r[2]) for r in samples if not r[1])),
                limits=dict(actual_presence=False, complete_map_search=False, live_travel=False,
                            player_write=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"])) == digest(report), "village route mismatch")
    return report


def private_check(root):
    return _collect(measure(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
