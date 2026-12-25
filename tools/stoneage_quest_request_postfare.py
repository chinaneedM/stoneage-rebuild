"""Bounded static walks from the conditional 31501 landing to either 20401 entry.

No payment or live movement is performed. Only numeric endpoints, counts and
digests leave the local map check. Bounds are inclusive. The large map uses
two bytes per retained cell for classification and predecessor direction.
"""
import argparse
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_timed as timed
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_map_collision_model import static_point_walkable
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_server_static_map import LS2MAP_HEADER_SIZE, LS2MAP_MAGIC, parse_mapset_collision_profile


MAPS = {
    31501: ("giiru/dungeon/dun_3-15-01", 40, 120, (0, 0, 39, 119),
            "15df10a2c1906ec58ba89bcf68f8790f841bef05cebd74e8e3a4b33e98422031"),
    200: ("jyaruga/jalga", 800, 1200, (48, 64, 527, 479),
          "3172b0dc9619002016676fa6973f6f3865298e6ed7d0db5fd3903e628ffb5efc"),
    20401: ("jyaruga/dungeon/dan_2-04-01", 50, 50, (28, 49, 29, 49), walk.PINS[0]),
}
# Eight-way and cardinal-only measurements include the final trigger step.
SAMPLES = {
    2142: (118, "5a67be9f08f02b0d4b30e520d599591ace86a77a70b154dd70a7424ecba1699b",
           140, "036517b621c828cb19bce719b53043c54a63a37eb37f9e5c32aad07f561a1f3f"),
    1822: (577, "e80451f2d20695119949e39174ff9122b96ca52acf5557149d43aeda1e9bbb3a",
           738, "d25dc0658a484658817347074e9851a5167beaf031e30f85d444430c02233dfb"),
    1824: (575, "ec29379cd35fdef8a31e4694b9eac611c2a3987031699d4ba7e2eb5af8581bc3",
           737, "54b19f2595b92c28d893178f6481e24d658f02db4a7e7a17b419cabcbc98440a"),
}


def _inside(bounds, point):
    x, y = point
    left, top, right, bottom = bounds
    return left <= x <= right and top <= y <= bottom


def _sources():
    fee, = [g for g in timed.source_scope()["paid"] if g["target"][0] == 31501]
    require(fee["money"] == 300 and fee["confirmation_required"] and fee["target"] == [31501, 32, 2],
            "post-fare origin")
    ordinary, clock = access._classic()
    edges = {e.source: e for e in ordinary + access._extension() + clock if e.source[0] in MAPS}
    warps, npcs = set(), set()
    for r in read(NPC)["create_rows"]:
        if r[5] not in MAPS:
            continue
        corner, center = r[7:9]
        require(r[9] == 1 and ((corner and not center and corner[:2] == corner[2:]) or
                (center and not corner and center[2:] == [1, 1])), "unbounded CREATE")
        (warps if r[11] == "npcgen_warp" else npcs).add((r[5], *(corner or center)[:2]))
    require(warps == set(edges) and not warps & npcs, "Warp coverage or conflicting NPC")
    numbered = {e.ref: e for e in edges.values()}
    starts = {2142: tuple(fee["target"]), 1822: numbered[2142].destination, 1824: numbered[2142].destination}
    require(starts[2142] not in warps | npcs and starts[1822] == (200, 470, 127)
            and (numbered[1822].destination, numbered[1824].destination) == (walk.ENTRY, walk.OTHER),
            "unmatched transfer seam")
    segments = []
    for ref, reverse in ((2142, 2141), (1822, 1823), (1824, 1825)):
        e = numbered[ref]
        back = edges[e.destination]
        require(not e.condition and not back.condition and back.ref == reverse and back.destination == e.source
                and starts[ref][0] == e.source[0], "transfer direction")
        for floor, x, y in (starts[ref], e.source, e.destination):
            require(_inside(MAPS[floor][3], (x, y)), "endpoint outside retained bounds")
        segments.append(dict(placement=ref, start=list(starts[ref]), trigger=list(e.source), landing=list(e.destination)))
    return fee, segments, warps, npcs


class _Grid:
    """Read only queried cell pairs from the pinned two-plane LS2MAP payload."""

    def __init__(self, root, floor, images, blocked, *, spec=None):
        path, width, height, self.bounds, pin = MAPS[floor] if spec is None else spec
        self.width = width
        self.plane_bytes = width * height * 2
        self.raw = checked(root, "data/map/" + path, (LS2MAP_HEADER_SIZE + 2 * self.plane_bytes, pin))
        require(self.raw.startswith(LS2MAP_MAGIC) and unpack_from(">H", self.raw, 6)[0] == floor
                and unpack_from(">HH", self.raw, 40) == (width, height), "map header")
        left, top, right, bottom = self.bounds
        require(0 <= left <= right < width and 0 <= top <= bottom < height, "invalid crop")
        self.stride = right - left + 1
        self.cache = bytearray(self.stride * (bottom - top + 1))
        self.blocked = {p[1:] for p in blocked if p[0] == floor}
        self.images = images

    def index(self, p):
        return (p[1] - self.bounds[1]) * self.stride + p[0] - self.bounds[0]

    def point(self, p):
        if not _inside(self.bounds, p):
            return False
        offset = LS2MAP_HEADER_SIZE + 2 * (self.width * p[1] + p[0])
        tile = unpack_from(">H", self.raw, offset)[0]
        obj = unpack_from(">H", self.raw, offset + self.plane_bytes)[0]
        require(tile in self.images and obj in self.images, "missing mapset collision entry")
        return static_point_walkable(tile=self.images[tile], object_part=self.images[obj]).allowed

    def free(self, p):
        if not _inside(self.bounds, p) or p in self.blocked:
            return False
        k = self.index(p)
        if not self.cache[k]:
            self.cache[k] = 1 + self.point(p)
        return self.cache[k] == 2


def _find(grid, start, goal, diagonal):
    require(grid.point(start) and grid.point(goal) and goal in grid.blocked, "invalid segment endpoints")
    queue, parent = deque([start]), bytearray(len(grid.cache))
    parent[grid.index(start)] = 255
    while queue:
        x, y = queue.popleft()
        if (x, y) == goal:
            moves = []
            while (x, y) != start:
                direction = parent[grid.index((x, y))] - 1
                moves.append(direction)
                dx, dy = walk.DIRECTIONS[direction]
                x, y = x - dx, y - dy
            return moves[::-1]
        for direction in range(0, 8, 1 if diagonal else 2):
            dx, dy = walk.DIRECTIONS[direction]
            step = x + dx, y + dy
            if step != goal and not grid.free(step):
                continue
            k = grid.index(step)
            if parent[k] or (dx and dy and not (grid.free((x + dx, y)) and grid.free((x, y + dy)))):
                continue
            parent[k] = direction + 1
            queue.append(step)
    raise ValueError("no route within retained bounds")


def _replay(grid, start, goal, moves, diagonal):
    """Independently re-read raw cells, including the two sides of each diagonal."""
    x, y = start
    require(grid.point(start) and moves, "missing segment")
    for i, d in enumerate(moves):
        require(type(d) is int and 0 <= d < 8 and (diagonal or d % 2 == 0), "invalid direction")
        u, v = walk.front_cell(dict(xy=(x, y), direction=d), 1)
        if x != u and y != v:
            require(all(p not in grid.blocked and grid.point(p) for p in ((u, y), (x, v))), "corner cut")
        require(grid.point((u, v)) and ((u, v) not in grid.blocked or
                ((u, v) == goal and i + 1 == len(moves))), "unexpected trigger or obstacle")
        x, y = u, v
    require((x, y) == goal, "wrong exit")


def _measure(grids, segment):
    floor, x, y = segment["start"]
    grid = grids[floor]
    goal = tuple(segment["trigger"][1:])
    destination, u, v = segment["landing"]
    require(grids[destination].point((u, v)), "blocked arrival")
    values = []
    for diagonal in (True, False):
        moves = _find(grid, (x, y), goal, diagonal)
        _replay(grid, (x, y), goal, moves, diagonal)
        values.extend((len(moves), digest([segment, diagonal, moves])))
    return tuple(values)


def _report(sources, samples):
    fee, segments, warps, npcs = sources
    require(samples == SAMPLES, "post-fare walk digest or distance")
    floors = []
    for floor, (_, width, height, bounds, pin) in MAPS.items():
        w, n = ({p[1:] for p in points if p[0] == floor and _inside(bounds, p[1:])}
                for points in (warps, npcs))
        floors.append(dict(floor=floor, dimensions=[width, height], inclusive_bounds=list(bounds),
                           map_sha256=pin, warp_cells=len(w), npc_cells=len(n),
                           occupancy_sha256=digest([sorted(w), sorted(n)])))
    for s in segments:
        steps, path_hash, cardinal, axis_hash = samples[s["placement"]]
        dx, dy = (abs(a - b) for a, b in zip(s["start"][1:], s["trigger"][1:], strict=True))
        require(max(dx, dy) <= steps <= cardinal and dx + dy <= cardinal, "distance below geometric bound")
        s.update(steps=steps, walk_sha256=path_hash, cardinal_steps=cardinal, cardinal_sha256=axis_hash,
                 endpoint_error_cells=0)
    first, *branches = segments
    require(all(b["start"] == first["landing"] for b in branches), "unlinked segments")
    totals = [dict(exit=b["placement"], steps=first["steps"] + b["steps"],
                   cardinal_steps=first["cardinal_steps"] + b["cardinal_steps"]) for b in branches]
    return dict(schema="stoneage.quest.request-postfare.r1", conditional_source=fee["path"],
                mapset_sha256=walk.MAPSET, floors=floors, segments=segments, totals=totals,
                limits=dict(payment_proved=False, dynamic_occupancy_verified=False, full_floor_search=False,
                            global_shortest_path=False, live_travel=False, topology_changed=False))


def source_scope():
    """Check the public source bindings and report the pinned local measurements."""
    return _report(_sources(), SAMPLES)


def private_check(root):
    root = Path(root).resolve()
    raw = checked(root, "data/map/mapset.txt", (898336, walk.MAPSET))
    profile = parse_mapset_collision_profile(raw)
    sources = _sources()
    _, segments, warps, npcs = sources
    grids = {floor: _Grid(root, floor, profile.images, warps | npcs) for floor in MAPS}
    return _report(sources, {s["placement"]: _measure(grids, s) for s in segments})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="optional local mixed25 root for sparse map verification")
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
