"""Bounded numeric walk to the five witnessed task callbacks on six PC floors."""
import argparse
from collections import deque
from pathlib import Path
import re

from tools import stoneage_quest_request_routes as routes
from tools.stoneage_map_collision_model import ordinary_step_allowed, static_point_walkable
from tools.stoneage_map_world_chatroom_approach import front_cell
from tools.stoneage_quest_exchange_audit import NPC, ROOT, REC, read, git_blob, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_server_static_map import parse_ls2map, parse_mapset_collision_profile
from tools.stoneage_singleplayer_domain import MapPosition

PINS = (
    "2629659f1fa7d1a96611b4e2afc73c46ed490a8d9ed13a61b34145214ddbeb32",
    "532048be7437b7b179914f925393a85cfeaf6b91f3b100b15d3f6bf390149f74",
    "b30ac0ea3903cc17932021250f2adaa8fe95053722371d6eaaf2cd8830de56e4",
    "d80ff075e79f86871b15bfc82c6f1aad5e66647c16c974e9f492c72d1e6962ee",
    "fb09991e0232dc0ac57b1b4a3a395f78c34405885a0334119a17227236f6a3f9",
    "62647e2611aab761d1630e8a251afd46b81deb49530cb25dd61586f5dd22fe9d",
)
DIRECTIONS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
FLOORS = tuple(range(20401, 20407))
ENTRY = (20401, 29, 49)
OTHER = (20401, 28, 49)
WARP = "STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt"
FACING = "STONEAGE-MAP-WORLD-FACING-PROBE-CI-20261220.json"
MAPSET = "efc0b793c901509e6387697c6b2c2a706bd7b9a2af09f1260b592566299cc7a6"


def _geometry():
    raw = (ROOT / REC / WARP).read_bytes()
    require(git_blob(raw) == "41d900714e2b302e4563ed7399fa7b20d7ad9a7b", "warp source")
    points = {}
    for row in raw.decode().splitlines():
        if not row.startswith("MATERIALIZABLE_WARP|"):
            continue
        fields = dict(pair.split("=") for pair in row.split("|")[1:])
        source, dest = (tuple(map(int, fields[k].split(","))) for k in ("source", "destination"))
        if source[0] not in FLOORS and dest[0] not in FLOORS:
            continue
        require(source not in points and fields["conditional_time"] == "0", "conditional or ambiguous warp")
        points[source] = (int(fields["placement"]), dest)
    require(sorted(k for k, _ in points.values()) == list(range(1822, 1840)) and
            points[200, 98, 425] == (1822, ENTRY) and points[200, 99, 425] == (1824, OTHER), "warp set")
    require(all(points[dest][1] == src for src, (_, dest) in points.items()), "nonreciprocal warp")
    return {p: v for p, v in points.items() if p[0] in FLOORS}


def _avoid(warps):
    occupied = set()
    for row in read(NPC)["create_rows"]:
        if row[5] not in FLOORS:
            continue
        require(row[7] and row[7][:2] == row[7][2:] and row[9] == 1, "unreviewed placement")
        pos = row[5], *row[7][:2]
        if row[0] == "genout/dungeon01.create":
            require(pos in warps, "unreviewed warp source")
        else:
            require(pos not in warps and pos not in occupied, "conflicting placement")
            occupied.add(pos)
    require(len(occupied) == 16, "placement count")
    return occupied


def _maps(root):
    root = Path(root) / "data" / "map"
    profile = parse_mapset_collision_profile((root / "mapset.txt").read_bytes())
    require(profile.payload_sha256 == MAPSET, "mapset")
    result = {}
    for floor, sha in zip(FLOORS, PINS, strict=True):
        path = root / "jyaruga" / "dungeon" / f"dan_2-04-0{floor - 20400}"
        m = parse_ls2map(path.read_bytes())
        require(m.payload_sha256 == sha and m.floor_id == floor and
                (m.width, m.height) == (50, 70 if floor == 20406 else 50), "server floor identity")
        result[floor] = m.collision_map(), profile.collision_profile_for(m)
    return result


def _point(maps, pos):
    (f, x, y) = pos
    grid, profile = maps[f]
    if not (0 <= x < grid.width and 0 <= y < grid.height):
        return False
    cell = grid.cell_at(MapPosition(*pos))
    return static_point_walkable(tile=profile.meta(cell.tile_image_id),
                                 object_part=profile.meta(cell.object_image_id)).allowed


class NoPath(ValueError):
    """A finite reachability result for this map and occupancy input only."""

    def __init__(self, cells):
        super().__init__("no path in the measured grid")
        self.count = len(cells)
        self.reachable_sha256 = digest(sorted(cells))


def _search(maps, warps, occupied, start, site, *, diagonal=True, no_entry=()):
    """A blocked trigger cannot be entered on foot, but may be a landing."""
    f, x, y = site
    goals = {(f, x - a, y - b): d for d, (a, b) in enumerate(DIRECTIONS)}
    queue = deque([start])
    parent = {start: None}
    while queue:
        src = queue.popleft()
        if src in goals and src not in warps:
            moves = []
            here = src
            while parent[here] is not None:
                prev, bearing, trigger, placement = parent[here]
                moves.append((prev, bearing, trigger, placement, here))
                here = prev
            return src, goals[src], moves[::-1]
        floor, x, y = src
        grid, profile = maps[floor]
        for bearing, (dx, dy) in enumerate(DIRECTIONS):
            if not diagonal and dx and dy:
                continue
            trigger = (floor, x + dx, y + dy)
            if trigger in no_entry:
                continue
            placement, dest = warps.get(trigger, (None, trigger))
            if dest in parent or dest[0] not in maps or trigger in occupied or dest in occupied:
                continue
            if not (0 <= trigger[1] < grid.width and 0 <= trigger[2] < grid.height):
                continue
            if placement and not _point(maps, dest):
                continue
            if ordinary_step_allowed(grid, profile, origin=MapPosition(*src),
                                     destination=MapPosition(*trigger)).allowed:
                parent[dest] = src, bearing, trigger, placement
                queue.append(dest)
    raise NoPath(parent)


def _facing():
    receipt = _load(FACING, "59249b01090f45d8de661a33378c5ff5d1734002")
    samples = receipt["result"]["grid"]["_NPC_ExChangeManTalked"]
    require([(s["distance"], s["cases"], s["disagreement_count"]) for s in samples]
            == [(d, 512, 0) for d in (1, 2, 3)] and samples[0]["counts"] ==
            {"mutual": 8, "single": 56, "refused": 448}, "adjacent facing evidence")
    require(all(front_cell(dict(xy=(0, 0), direction=d), 1) == delta
                for d, delta in enumerate(DIRECTIONS)), "direction mismatch")


def _replay(maps, warps, occupied, start, site, stand, facing, moves, diagonal, *, no_entry=()):
    """Verify each move independently of BFS and its parent table."""
    pos = start
    require(pos not in occupied and _point(maps, pos), "invalid landing")
    for previous, direction, trigger, number, dest in moves:
        require(previous == pos and type(direction) is int and 0 <= direction < 8
                and (diagonal or direction % 2 == 0), "move origin or direction")
        f, x, y = pos
        tx, ty = front_cell(dict(xy=(x, y), direction=direction), 1)
        require(trigger == (f, tx, ty) and trigger not in no_entry
                and trigger not in occupied and _point(maps, trigger),
                "invalid walking target")
        if x != tx and y != ty:
            require(_point(maps, (f, x, ty)) and _point(maps, (f, tx, y)), "cutting a corner")
        require((number, dest) == warps.get(trigger, (None, trigger)) and dest[0] in maps
                and dest not in occupied and _point(maps, dest), "invalid warp or landing")
        pos = dest
    require(pos == stand and pos not in warps and site in occupied and site[0] == pos[0]
            and front_cell(dict(xy=pos[1:], direction=facing), 1) == site[1:], "invalid approach")


MODES = {"primary": (ENTRY, True), "secondary": (OTHER, True),
         "axis_primary": (ENTRY, False), "axis_secondary": (OTHER, False)}
NAME = "STONEAGE-QUEST-REQUEST-WALK-20261225.json"
BLOB = "f367685e37387dfcae0c462c7baa88c0c0b0f50f"
LIMITS = dict(approach_to_entrance=False, acquired_2414=False, native_path_execution=False,
              encounters=False, dynamic_presence=False, player_write=False, full_world=False)


def _measure(maps, warps, occupied, plan, start, diagonal):
    for i, step in enumerate(plan):
        site = step["site"]
        stand, facing, moves = _search(maps, warps, occupied, start, site, diagonal=diagonal)
        _replay(maps, warps, occupied, start, site, stand, facing, moves, diagonal)
        # No map payload, tile values or movement command stream is published.
        yield dict(start=list(start), stand=list(stand), facing=facing, steps=len(moves),
                   warps=[m[3] for m in moves if m[3] is not None],
                   walk_sha256=digest([i, step, start, diagonal, stand, facing, moves]))
        start = stand


def private_check(root):
    warps, maps = _geometry(), _maps(root)
    occupied, plan = _avoid(warps), routes.replay_steps("transfer")
    old = [step["site"] for step in plan[:3]]
    require(all(_point(maps, point) for point in warps), "blocked transfer cell")
    return dict(adjacent_east=[_point(maps, (f, x + 1, y)) for f, x, y in old],
                paths={k: list(_measure(maps, warps, occupied, plan, *args)) for k, args in MODES.items()})


def _inspect(data, plan, warps, occupied):
    require(set(data) == {"adjacent_east", "paths"} and
            digest(data["adjacent_east"]) == digest([False, True, False])
            and set(data["paths"]) == set(MODES), "walk controls")
    totals = {}
    for name, (start, diagonal) in MODES.items():
        path = data["paths"][name]
        require(len(path) == len(plan) == 5, "walk lengths")
        total, transfers = 0, 0
        for j, (segment, step) in enumerate(zip(path, plan, strict=True)):
            require(set(segment) == {"start", "stand", "facing", "steps", "warps", "walk_sha256"}
                    and digest(segment["start"]) == digest(start), "broken walk seam")
            stand = tuple(segment["stand"])
            site = step["site"]
            require(len(stand) == 3 and all(type(n) is int for n in stand) and site in occupied
                    and stand not in occupied and stand not in warps and stand[0] == site[0]
                    and front_cell(dict(xy=stand[1:], direction=segment["facing"]), 1) == site[1:],
                    "wrong standing cell or direction")
            floor, position, shortest = start[0], start, 0
            for number in segment["warps"]:
                matches = [(s, d) for s, (p, d) in warps.items() if p == number and s[0] == floor]
                require(type(number) is int and len(matches) == 1, "unavailable warp")
                source, dest = matches[0]
                require(dest[0] in FLOORS, "left the measured corridor")
                shortest += _distance(position, source, diagonal)
                floor, position = dest[0], dest
                transfers += 1
            shortest += _distance(position, stand, diagonal)
            count = segment["steps"]
            require(stand[0] == floor and type(count) is int and count >= shortest
                    and (count == 0) == (j == 3) and (count or start == stand)
                    and re.fullmatch("[0-9a-f]{64}", segment["walk_sha256"]), "segment evidence")
            total += count
            start = stand
        require(transfers == 10, "crossings")
        totals[name] = total
    require(totals == dict(primary=536, secondary=536, axis_primary=721, axis_secondary=720),
            "measured distances")
    return totals


def _distance(a, b, diagonal):
    require(a[0] == b[0], "unrecorded floor change")
    dx, dy = abs(a[1] - b[1]), abs(a[2] - b[2])
    return max(dx, dy) if diagonal else dx + dy


def collect(data):
    _facing()
    plan, warps = routes.replay_steps("transfer"), _geometry()
    occupied = _avoid(warps)
    totals = _inspect(data, plan, warps, occupied)
    return dict(schema="stoneage.quest.request-walk.r1", routes_blob=routes.BLOB,
                source_sha256=digest([PINS, MAPSET, plan, sorted(warps.items()), sorted(occupied)]),
                observation=data, summary=dict(steps=totals, floors=6, warps_per_path=10,
                                               avoided=len(occupied), events=len(plan)), limits=LIMITS)


def load_report():
    return _load(NAME, BLOB)


def verify(report):
    require(digest(collect(report["observation"])) == digest(report), "changed walk scope")
    require(git_blob((serialize(report) + "\n").encode()) == BLOB, "unverified walk")


def replay_walk():
    report = load_report()
    verify(report)
    return tuple(dict(step, start=tuple(segment["start"]), stand=tuple(segment["stand"]),
                      facing=segment["facing"], steps=segment["steps"], warps=tuple(segment["warps"]),
                      walk_sha256=segment["walk_sha256"])
                 for step, segment in zip(routes.replay_steps("transfer"),
                                          report["observation"]["paths"]["primary"], strict=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        print(serialize(collect(private_check(args.root))))
    else:
        report = load_report()
        verify(report)
        print(serialize(report["summary"]))