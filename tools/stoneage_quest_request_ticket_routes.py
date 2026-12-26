"""Independent ticket-counter walks, including the required final heading.

Walks exclude CREATE anchors and both flanks of diagonals. The separate
reachability upper bound removes all anchors, allows corner cuts, ignores
clock restrictions and only distinguishes terrain components on 10202.
Never link two trips through a purchase, gate, or other NPC service.
"""
import argparse
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_gate_walks as walk
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

home, crossing = walk.home, walk.crossing
TABLE = (110674, "b7b50f42efa8e5a3f740d49a8d0c01cbf994d1bb66151b16ff5b5e7c14e7595c")
SHOP = (1100, 85, 107)
NORTH, SOUTH = (10202, 21, 28), crossing.GATE
STANDS = {SHOP: crossing.SHOPS[1100], crossing.SHOP: crossing.SHOPS[4000],
          NORTH: ("genout/10200npc.create", 0), SOUTH: ("genout/10200npc.create", 1)}
TRIPS = (
    ("1100_to_28", SHOP, (1640, 1642), NORTH),
    ("28_to_1100", NORTH, (1643, 1641), SHOP),
    ("27_to_1100", walk.LANDING, (1643, 1641), SHOP),
    ("4000_to_32", crossing.SHOP, (1089, 1648, 1645), SOUTH),
)
PAIRS = {**walk.REVERSE, 1640: 1641, 1642: 1643}
FLOORS = (1100, 10201, 10202, 10203, 200, 4000)
INPUT = "a7eb2f90a36e77855e225c9aa1285e13e53aec0a4a71e3586208702c346e472c"
OBS = "34f313b450d5143141284fe9f198a062fd055ff2bb592fc34ccae2da2262d004"
SAMPLES = {'regions': [[28, 366, '44bb21e31fd6f06d3c2ddf290c60905be241c2c2babb8a772076474cb9b9970f'],
             [32, 250, '871e578ef5501eb010ab9c66c194bd5f1d6d629538053b9edeec4a1735250924']],
 'samples': [[[45, 0, 1],
              [56, 0, 2],
              'ca638eb20a012a5dee247225bb2265e3b6f88c32a33809e89aa5276ab341c6e7',
              None],
             [[49, 3, 7],
              [66, 2, 6],
              '9c644a0c3d466d0109464b7e4b99cb1b28d782c1842181803b3c167b98e9208f',
              None],
             [[22, 2, 4],
              [33, 2, 4],
              '0288f17f4341053dbe32b13bb9852c91f66866097b97b592c7f5104411c96394',
              [[23, 2, 2, '6e2c9bfb61cedce721ac9a64da5d399bc9202dba23962675325b1b3162f22d74'],
               [35, 2, 2, '6a4519ece365760a63bb0b884ea9685b7174b2a2a6f2ebbbfaacb8918a022bb9']]],
             [[22, 0, 7],
              [33, 0, 6],
              '7906681f07c9f5499eafa56946260c76df8447425c0750e186b1de61894e3105',
              None],
             [[49, 2, 7],
              [66, 2, 6],
              'fb88aa528bf0bb92760af3949f9389b52d44488fb9cd156bf829fba3bc018c6b',
              None],
             [[45, 4, 4],
              [56, 4, 4],
              '2c815dd02b1485938e5b07c10a802d2627c90655376ba638829f6ec6ae3629b3',
              [[46, 4, 2, 'dca34f4dd51c72b9f3844b96fbf5699cd51f06822fadb08499e510d26c9cf09c'],
               [58, 4, 2, 'fb002157aea4cf6d9591e333854b05b0ea74b682b6125b6e430709b7b0f324b6']]],
             [[21, 0, 7],
              [32, 0, 6],
              '6b6fc0394070b80749ae0ddf7f3fb3a99d3b61b996eda2559a5a4d56d4438bbc',
              None],
             [[38, 7, 2],
              [42, 0, 2],
              '3999f05edef3d70d24e501ff69425a52c84ca3586e6b0e3d506f35b38a1469eb',
              None],
             [[204, 0, 7],
              [327, 0, 6],
              '6842dd819195f1c400a32a078702bead1c7dd2c26c01d0a1d5e69391db1bc3b0',
              None],
             [[40, 0, 7],
              [63, 0, 6],
              'aed61de7b421d41be4d4a2dd82a906132331b3bc3a6b42166885bad98bdb6e25',
              None],
             [[26, 5, 0],
              [29, 6, 0],
              '4e550d64f99d1676a2229c35a0048d18e0df4700f6d88c6624d8e6d1b580f0f9',
              [[27, 5, 2, '08099794ab2d7c84e025d636cc77552a0426e0baa8376a129e0279cf1aafad22'],
               [31, 6, 2, 'b707d940126134c8d977dfe19ab313953b8112e4c9acada0b58736b4372ad2bb']]]],
 'scopes': [[2828, 242, 132, '9867a0d120e5eb0d333ce1f00df437de2492b3a38bab6051096b4ed25580fee3'],
            [2928, 254, 133, 'f6a5259dfe486fcae907724ebb886b029c4e61fcac25edbb78df3d2dbe58eded'],
            [2929, 254, 133, 'f6a5259dfe486fcae907724ebb886b029c4e61fcac25edbb78df3d2dbe58eded']]}


def _sources():
    data = walk._sources()
    rows, actors, edges, _ = data
    require(walk._identity(data, walk._plans(*data)) == walk.INPUT_HASH, "different gate geography")
    for (floor, x, y), key in STANDS.items():
        require((floor, x, y) not in actors and actors[floor, x+1, y] == [key] and rows[key][10] == 6,
                "counter or gate facing")
    prior = crossing.report()
    starts = [r["start"] for r in prior["routes"] if r["kind"] == "gate" and r["birth"] in (3, 4)]
    require(starts == [[3006, 21, 16], [4006, 14, 20]], "different returned positions")
    ordinary, timed = home.access._classic()
    base = ordinary+home.access._extension()+timed
    bounds = crossing._bounds(base)
    plans = []
    for _, start, refs, end in TRIPS:
        point, legs = start, []
        for ref in refs:
            e = edges[ref]
            require(point[0] == e.source[0] and not e.condition and len(actors[e.source]) == 1,
                    "different corridor")
            if ref in PAIRS:
                other = edges[PAIRS[ref]]
                require(e.destination == other.source and e.source == other.destination
                        and not other.condition and len(actors[other.source]) == 1, "reverse marker")
            else:
                require(e.destination not in actors, "occupied landing")
            legs.append((point, e.source, ref, e.destination))
            point = e.destination
        require(point[0] == end[0] and end in STANDS, "different final floor")
        plans.append([*legs, (point, end, None, None)])
    pin = digest([walk.INPUT_HASH, walk.SAMPLE_HASH, crossing.SAMPLE_HASH, TABLE, TRIPS, PAIRS,
                  list(STANDS.items()), starts, plans, bounds, base, home.walk.DIRECTIONS])
    require(pin == INPUT, "changed ticket route inputs")
    return rows, actors, edges, starts, base, plans


def _loose(grid, start):
    # Even diagonally touching terrain counts as connected in this upper bound.
    require(grid.point(start), "invalid gateway")
    seen, stack = {start}, [start]
    while stack:
        x, y = stack.pop()
        for dx, dy in home.walk.DIRECTIONS:
            nxt = x+dx, y+dy
            if nxt not in seen and grid.point(nxt):
                seen.add(nxt)
                stack.append(nxt)
    return seen


def _scope(pairs, starts, sides):
    # At other floors allow any coordinate to reach every exit on its floor.
    def node(point):
        if point[0] != 10202:
            return point[0], 0
        key, = [k for k, cells in sides.items() if point[1:] in cells]
        return 10202, key

    links = defaultdict(set)
    for a, b in pairs:
        links[node(a)].add(node(b))
    results = []
    for point in starts:
        origin = node(point)
        seen, stack = {origin}, [origin]
        while stack:
            for nxt in links[stack.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        landings = sorted({b for a, b in pairs if b[0] == 10202 and node(a) in seen})
        require((1100, 0) not in seen and (10202, 28) not in seen and (10202, 32) in seen
                and landings == [(10202, 33, 49)], "additional ordinary approach")
        results.append(seen)
    require(results[0] == results[1], "different returned components")
    # Compare with deleting just the 1643 directed transfer in the
    # collapsed floor graph, without presuming that transfer is disabled.
    reduced = [home.access.Edge(i, a, b) for i, (a, b) in enumerate(sorted(pairs))
               if (a, b) != ((10202, 9, 7), (10201, 18, 48))]
    floors = {node[0] for node in results[0]}
    require(all(home._reachable(reduced, point[0]) == floors for point in starts),
            "terrain partition no longer matches the single directed cut")
    return [len(results[0]), digest(sorted(results[0]))]


def _bounds(root, grid, base, starts, edges):
    require(crossing._regions(grid, edges) == crossing.SAMPLES["regions"], "changed strict regions")
    sides = {28: _loose(grid, NORTH[1:]), 32: _loose(grid, SOUTH[1:])}
    require(sides[28].isdisjoint(sides[32]) and (21, 27) in sides[28] and (21, 33) in sides[32]
            and (31, 15) in sides[28], "different terrain connection")
    raw = []
    for line in checked(root, "data/map/mapwarp.txt", TABLE).splitlines():
        _, _, a, b, _ = line.split(b":")
        raw.append((tuple(map(int, a.split(b","))), tuple(map(int, b.split(b",")))))
    known = {(e.source, e.destination) for e in base}
    union = known | set(raw)
    relevant = {e.ref: e for e in base if e.ref in range(1640, 1648)}
    require(len(raw) == 2981 and len(relevant) == 8 and
            all(raw[2552+r-1640] == (e.source, e.destination) for r, e in relevant.items())
            and known-set(raw) == {((10601, 30, 49), (100, 411, 339))}, "different table alignment")
    require({(a, b) for a, b in union if 10202 in (a[0], b[0])} ==
            {(relevant[i].source, relevant[i].destination) for i in range(1642, 1648)},
            "new side entrance")
    scopes = []
    for pairs in (known, set(raw), union):
        plain = [home.access.Edge(i, a, b) for i, (a, b) in enumerate(sorted(pairs))]
        uncut = [home._reachable(plain, p[0]) for p in starts]
        require(uncut[0] == uncut[1] and 1100 in uncut[0], "changed floor-only graph")
        scopes.append([len(pairs), len(uncut[0]), *_scope(pairs, starts, sides)])
    return [[[side, len(cells), digest(sorted(cells))] for side, cells in sides.items()], scopes]


def _aligned(grid, start, goal, diagonal):
    # Keep the stand inaccessible even as a diagonal flank until the
    # approach from the west is complete, then replay the entire walk.
    west = goal[0]-1, goal[1]
    require(start != goal and grid.free(west) and grid.free(goal), "blocked west entrance")
    grid.blocked.update((west, goal))
    try:
        moves = home.path._find(grid, start, west, diagonal)
        home.path._replay(grid, start, west, moves, diagonal)
    finally:
        grid.blocked.difference_update((west, goal))
    moves.append(2)
    home.path._replay(grid, start, goal, moves, diagonal)
    return moves


def _walk(grid, leg):
    first, end, ref, _ = leg
    start, goal = first[1:], end[1:]
    pair = walk.station.walk._sample(grid, leg)
    results = []
    for i, diagonal in enumerate((True, False)):
        if ref is None:
            grid.blocked.add(goal)
        try:
            moves = home.path._find(grid, start, goal, diagonal)
        finally:
            if ref is None:
                grid.blocked.remove(goal)
        home.path._replay(grid, start, goal, moves, diagonal)
        require(len(moves) == pair[i][0], "different ordinary distance")
        results.append([len(moves), moves[0], moves[-1]])
    if ref is not None:
        return [*results, digest(pair), None]
    aligned = []
    for diagonal in (True, False):
        moves = _aligned(grid, start, goal, diagonal)
        aligned.append([len(moves), moves[0], moves[-1], digest(moves)])
    return [*results, digest(pair), aligned]


def _measure(root, sources):
    rows, actors, edges, starts, base, plans = sources
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    names = {k[0] for p, group in actors.items() if p[0] in FLOORS for k in group}
    files = {name: checked(root, "data/npc/"+name, pins[name]) for name in names}
    targets = {}
    for ref in {r for _, _, refs, _ in TRIPS for r in refs} | set(PAIRS.values()):
        edge = edges[ref]
        owner, = actors[edge.source]
        targets[owner] = b"npcgen_warp|"+b"|".join(str(n).encode() for n in edge.destination)
    for key in STANDS.values():
        (arg, match, pin), = rows[key][15]
        require(match == "EXACT_SAME_NPC_SUBTREE_PATH" and pin == pins[arg][1], "argument binding")
        checked(root, "data/npc/"+arg, pins[arg])
        targets[key] = rows[key][11].encode()+b"|file:"+arg.encode()
    for key, enemy in targets.items():
        name, ordinal = key
        r = rows[key]
        block = list(home.iter_blocks(root/"data/npc"/name))[ordinal]
        fields = dict(block)
        require(len(block) == len(fields) and sha256(files[name][r[2]:r[3]]).hexdigest() == r[4]
                and int(fields[b"floorid"]) == r[5]
                and list(map(int, fields[b"borncorner"].split(b","))) == r[7] and fields[b"enemy"] == enemy
                and fields[b"time"] == b"0" and fields[b"createnum"] == b"1", "changed marker or stand")
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=walk.MAPS[f]) for f in FLOORS}
    regions, scopes = _bounds(root, grids[10202], base, starts, edges)
    legs = list(dict.fromkeys(leg for plan in plans for leg in plan))
    samples = [_walk(grids[leg[0][0]], leg) for leg in legs]
    return dict(regions=regions, scopes=scopes, samples=samples)


def report(root=None):
    sources = _sources()
    _, _, edges, starts, base, plans = sources
    observed = deepcopy(SAMPLES) if root is None else _measure(Path(root).resolve(), sources)
    require(digest(observed) == OBS and serialize(observed) == serialize(SAMPLES), "changed ticket walks")
    values = observed["samples"]
    legs = list(dict.fromkeys(s for plan in plans for s in plan))
    # Six segments also occur in the earlier gate-to-station investigation.
    for i, j in enumerate((7, 8, 9, 10, 6, 4)):
        a, b, pin, _ = values[j]
        require((a[0], b[0], pin) == walk.SAMPLES[i], "different shared walk")
    segments = []
    for (a, b, ref, dest), (free, axis, pin, aligned) in zip(legs, values, strict=True):
        dx, dy = abs(a[1]-b[1]), abs(a[2]-b[2])
        require(max(dx, dy) <= free[0] <= axis[0] and dx+dy <= axis[0] and
                (aligned is None) == (ref is not None), "invalid segment")
        segments.append(dict(start=list(a), end=list(b), ref=ref, landing=list(dest) if dest else None,
                             reverse_marker=PAIRS.get(ref), steps=free[0], cardinal_steps=axis[0],
                             first_last=[free[1:], axis[1:]], sample_sha256=pin, aligned=aligned))
    routes = []
    for (name, start, refs, stand), plan in zip(TRIPS, plans, strict=True):
        ids = [legs.index(leg) for leg in plan]
        samples = [values[j] for j in ids]
        last = samples[-1]
        require(all(row[2] == 2 and row[0] >= last[i][0] for i, row in enumerate(last[3])),
                "different final approach")
        totals = [sum(s[i][0] for s in samples) for i in (0, 1)]
        aligned = [totals[i]-last[i][0]+last[3][i][0] for i in (0, 1)]
        routes.append(dict(name=name, start=list(start), stand=list(stand), refs=list(refs), segments=ids,
                           steps=totals[0], cardinal_steps=totals[1], facing=2,
                           west=[stand[0], stand[1]-1, stand[2]],
                           aligned_steps=aligned[0], aligned_cardinal_steps=aligned[1]))
    scopes = [dict(source=label, coordinate_pairs=count, floor_only=uncut, terrain_split=cut,
                   terrain_split_sha256=pin) for label, (count, uncut, cut, pin) in
              zip(("placements", "mapwarp", "union"), observed["scopes"], strict=True)]
    sites = {e.ref: e for e in base if e.ref in range(1642, 1648)}
    require(sites[1643] == edges[1643] and sites[1645] == edges[1645], "different cut or landing")
    boundary = dict(returned_starts=starts, scopes=scopes, strict_regions=crossing.SAMPLES["regions"],
                    terrain_columns=["stand_y", "cells", "cells_sha256"], terrain_regions=observed["regions"],
                    table_rows=2981, table_sha256=TABLE[1], equivalent_directed_cut=1643,
                    only_inbound=1645, floor_only_1100=True, terrain_split_1100=False,
                    terrain_split_28=False, terrain_split_32=True,
                    adjacent=[[ref, list(e.source), list(e.destination)] for ref, e in sorted(sites.items())])
    return dict(schema="stoneage.quest.request-ticket-routes.r1", inputs_sha256=INPUT, observations_sha256=OBS,
                mapset_sha256=home.walk.MAPSET, boundary=boundary, routes=routes, segments=segments,
                aligned_columns=["steps", "first", "last", "path_sha256"], order=["eight", "cardinal"],
                limits=dict(clock_verified=False, live_walk=False, dynamic_occupancy=False, purchase=False,
                            turn_in_place=False, automatic_return=False, crossed=False, service_result=False,
                            ticket_obtained=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
