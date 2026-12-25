"""From retained hometown positions to the field, without activating a battle.

All ordinary and time-qualified edges outside floor 100 are over-approximated.
Only two static approaches are executed. Neither can assume an NPC disappears.
"""
import argparse
from collections import deque
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_postfare as path
from tools import stoneage_quest_request_villages as villages
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, git_blob, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_funding import _reachable
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-HOMETOWN-20261225.json"
BLOB = "71f78eaf6770a468a814e80bd6aa02ac1ff5bdf6"
BASE = "STONEAGE-MAP-WORLD-FOUR-BIRTH-ROUNDTRIPS-20261221.json"
PIN = "ed808dc5382644cb4e0d490a0fb51f759df17aae"
MAPS = {
    1006: ("sainasu/samugiru/1006", 30, 40, "4904f18cf286800598bfc07b26e7d9ea4373703549b52be63c5a59a289de1fa2"),
    1000: ("sainasu/samugiru/samugiru", 160, 160, "ae6f98ca63de56431d63f5ce6471a0504171434dfe4e7c77e4f9ae98a305a789"),
    2006: ("sainasu/marinasu/2006", 40, 30, "549a8f309854ae2d9c5c7e7314aff254b9e35c184539f74ded5ba77f7e851305"),
    2000: ("sainasu/marinasu/marinasu", 150, 150, "2dc49464ae468b0ef337024855314726bb6de46245d73cb78cdba7b32f72f4a4"),
}
CENTERS = {
    "my/chengren/chengren.create": [(2000, 54, 50)],
    "my/shop/shopall.create": [(2000, 61, 67), (2000, 63, 67), (2000, 65, 67)],
    "my/tiancai/transfer.create": [(1000, 94, 102), (2000, 63, 61)],
    "my/vipshop/vipshop.create": [(2000, 70, 68)],
    "my/zhuansheng/zhuans.create": [(2000, x, 58) for x in range(47, 52)],
    "sa60/newbie/newbie.create": [(1000, 48, 62), (2000, 89, 79)],
}
STARTS = ((1006, 15, 22), (2006, 20, 16), (3006, 21, 16), (4006, 14, 20))
REFS = ((4054, 861), (4184, 870))
OWNERS = {4054: ("genout/warp_y.create", 23), 4184: ("genout/warp_y.create", 153),
          861: (villages.WARP, 13), 870: (villages.WARP, 22)}
GUARD = (472, 297)


def _inputs():
    base = _load(BASE, PIN)["result"]
    require(base["temporary_saves_only"] and not base["native_execution_verified"]
            and base["initial_stone"] == 10000000 and len(base["trips"]) == 8, "birth controls")
    rows, blocked, _ = villages._scope()
    centers = {(name, i): loc for name, group in CENTERS.items() for i, loc in enumerate(group)}
    seen = set()
    for key, row in rows.items():
        if row[5] not in MAPS:
            continue
        box, center = row[7:9]
        if box or center:
            xy = (box or center)[:2]
            require((not box or box[2:] == xy) and (not center or center == xy + [1, 1]),
                    "unknown hometown footprint")
            blocked.add((row[5], *xy))
        else:
            require(key in centers and row[5] == centers[key][0], "unknown short center")
            seen.add(key)
            blocked.add(centers[key])
    require(seen == centers.keys() and len(seen) == 14, "short center coverage")
    ordinary, clock = access._classic()
    edges = ordinary + access._extension() + clock
    require(len(edges) == 2828 and len(clock) == 14, "topology")
    blocked.update(e.source for e in edges if e.source[0] in MAPS)
    by_id = {e.ref: e for e in edges if e.ref in OWNERS or e.ref in (4053, 4183)}
    for ref, key in OWNERS.items():
        e, row = by_id[ref], rows[key]
        require(row[11] == "npcgen_warp" and (row[5], *row[7][:2]) == e.source and not e.condition,
                "village transfer identity")
    for i, start in enumerate(STARTS):
        trips = [t for t in base["trips"] if t["birth"] == i + 1]
        require(len(trips) == 2 and {t["reverse_order"] for t in trips} == {True, False}
                and all(tuple(t["start"]) == start for t in trips), "birth direction")
        if i >= 2:
            continue
        a, b = [by_id[k] for k in REFS[i]]
        back = by_id[a.ref - 1]
        require(a.destination == back.source and back.destination == a.source and start not in blocked
                and a.destination[0] == b.source[0] and b.destination[0] == 100 and b.destination not in blocked
                and all([k[1:] for k in t["crossings"][:2]] ==
                        [[list(e.source), list(e.destination)] for e in (a, b)] for t in trips),
                "birth crossing mismatch")
    require((100, *GUARD) in blocked and rows["100/sb_ganzo.create", 0][8] == [472, 297, 1, 1],
            "crossing identity")
    return rows, edges, by_id, blocked


def _check_files(root, rows, by_id):
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    groups = {}
    for name in set(CENTERS) | {k[0] for k in OWNERS.values()}:
        key = "data/npc/" + name
        checked(root, key, pins[name])
        groups[name] = list(iter_blocks(root / key))
    for name, points in CENTERS.items():
        for i, p in enumerate(points):
            v = dict(groups[name][i])
            require(int(v[b"floorid"]) == p[0] and tuple(map(int, v[b"borncenter"].split(b","))) == p[1:]
                    and b"borncorner" not in v, "center drift")
    for ref, (name, i) in OWNERS.items():
        v = dict(groups[name][i])
        e = by_id[ref]
        require(int(v[b"floorid"]) == e.source[0] and list(map(int, v[b"borncorner"].split(b","))) == rows[name, i][7]
                and v[b"enemy"] == b"npcgen_warp|" + b"|".join(str(n).encode() for n in e.destination),
                "warp drift")


def _neighbors(p):
    x, y = p
    return (x-1, y), (x+1, y), (x, y-1), (x, y+1)


def _fill(grid, start):
    # Diagonals require both cardinal side cells, so they cannot connect
    # different four-neighbor components.
    require(grid.free(start), "blocked start")
    q, seen = deque([start]), {start}
    while q:
        for nxt in _neighbors(q.popleft()):
            if nxt not in seen and grid.free(nxt):
                seen.add(nxt)
                q.append(nxt)
    return seen


def _cut(grid, edges):
    south, north = _fill(grid, (706, 488)), _fill(grid, (258, 171))
    require((79, 614) in south and south.isdisjoint(north) and GUARD in grid.blocked
            and (472, 298) in south and (472, 296) in north and (472, 293) in north,
            "field partition")
    def touches(point, region):
        return any(n in region for n in _neighbors(point))
    bridges = sorted(p for p in grid.blocked if grid.point(p) and touches(p, south) and touches(p, north))
    require(bridges == [GUARD], "unexpected one-cell connection")
    exits = [e for e in edges if e.source[0] == 100]
    allowed = [e for e in edges if e.source[0] != 100 or touches(e.source[1:], south)]
    blocked_exits = {e.source[1:] for e in exits if e not in allowed}
    floors = _reachable(allowed, STARTS[0][0])
    require(all(_reachable(allowed, p[0]) == floors for p in STARTS) and not floors & {1300, 1400},
            "alternate ordinary entry")
    arrivals = {e.destination[1:] for e in allowed if e.destination[0] == 100 and e.source[0] in floors}
    # A landing can itself be a return trigger. Account for its first move
    # before using the component as the only available transit region.
    for p in arrivals - south:
        require(p in grid.blocked and touches(p, south) and p not in blocked_exits and
                all(q not in blocked_exits and (not grid.free(q) or q in south) for q in _neighbors(p)),
                "unaccounted arrival")
    return [len(south), len(north), len(exits), len(blocked_exits), len(floors), len(arrivals),
            len(arrivals - south)]


def _measure(root, edges, by_id, blocked):
    profile = path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == walk.MAPSET, "mapset")
    specs = {f: (p, w, h, (0, 0, w-1, h-1), pin) for f, (p, w, h, pin) in MAPS.items()}
    specs[100] = (*villages.MAPS[100][:3], (0, 0, 799, 799), villages.MAPS[100][-1])
    grids = {f: path._Grid(root, f, profile.images, blocked, spec=spec) for f, spec in specs.items()}
    results = []
    for start, pair in zip(STARTS[:2], REFS, strict=True):
        legs = []
        cur = start
        for ref in pair:
            e = by_id[ref]
            g, a, b = grids[cur[0]], cur[1:], e.source[1:]
            require(cur[0] == e.source[0] and g.point(a) and b in g.blocked, "invalid crossing")
            moves = path._find(g, a, b, True)
            path._replay(g, a, b, moves, True)
            legs.append([len(moves), digest([cur, e, moves])])
            cur = e.destination
        field = grids[100]
        approach = path._find(field, cur[1:], GUARD, True)
        # The terminal is an occupied cell. Only replay the prefix to its
        # neighbor. No movement or dialogue is performed at the barrier.
        path._replay(field, cur[1:], (472, 298), approach[:-1], True)
        results.append([legs, len(approach)-1, digest([cur, approach[:-1]])])
    return dict(approaches=results, cut=_cut(grids[100], edges))


def _collect(records, guard, edges):
    require(digest(records) == "8a52838af1ac3e23237bcaeab941f76e3bcc3d550e0cdfde27111aa9b5b64442",
            "field or approach drift")
    require(guard["source"] == [100, *GUARD] and guard["destination"] is None
            and guard["parameters"]["plain_warp_fields"] == 0 and not any(guard["limits"].values()),
            "unverified crossing")
    approaches = []
    for index, (pair, sample) in enumerate(zip(REFS, records["approaches"], strict=True)):
        legs = sample[0]
        approaches.append(dict(birth=index+1, start=list(STARTS[index]), landing=list(edges[pair[1]].destination),
                               steps=sum(v[0] for v in legs), placements=list(pair),
                               walk_sha256=digest([pair, legs]), reached_station=False))
    keys = ("birth_region", "station_region", "outbound_sources", "excluded_sources",
            "floor_upper_bound", "distinct_landings", "landing_on_blocked_cell")
    return dict(schema="stoneage.quest.request-hometown.r1", birth_blob=PIN, village_blob=villages.BLOB,
                crossing_sha256=digest(guard), inputs_sha256=digest([MAPS, CENTERS, STARTS, REFS, walk.MAPSET]),
                measurements=records, approaches=approaches,
                summary=dict(**dict(zip(keys, records["cut"], strict=True)),
                             to_field_steps=[s["steps"] for s in approaches],
                             to_neighbor_only=[s[1] for s in records["approaches"]],
                             neighbor=[100, 472, 298], conditional_service_included=False),
                limits=dict(dynamic_occupancy=False, crossing_executed=False, actual_birth_balance=False,
                            unmodelled_services_checked=False, player_write=False, reached_station=False))


def source_scope():
    from tools.stoneage_quest_request_crossing import source_scope as guard
    report = _load(NAME, BLOB)
    _, _, edges, _ = _inputs()
    require(digest(_collect(report["measurements"], guard(), edges)) == digest(report), "hometown report")
    return report


def private_check(root):
    from tools.stoneage_quest_request_crossing import private_check as guard
    root = Path(root).resolve()
    rows, all_edges, selected, blocked = _inputs()
    _check_files(root, rows, selected)
    return _collect(_measure(root, all_edges, selected, blocked), guard(root), selected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
