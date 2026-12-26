"""Static cell checks at the four literal service operands of collection 45.

A facing code describes a neighbor looking at the center. This neither selects
an operand nor guarantees a path to that neighbor or a live actor there.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_collection_retry as retry
from tools import stoneage_quest_request_collection_walk as walk
from tools import stoneage_quest_request_first_birth as birth
from tools import stoneage_quest_request_hometown as home
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_request_relay import serialize

MEASURED = "838a69378a36b537963bc647c130652a3c0035332cb05c90c604597c1885c798"
MAPS = {
    4000: birth.MAPS[4000],
    2000: (*home.MAPS[2000][:3], (0, 0, 149, 149), home.MAPS[2000][3]),
    5105: ("giiru/north/hospital_5105", 30, 30, (0, 0, 29, 29),
           "5c28ad3e21e52f37bab09e37b43810e81f42bb6d990a58b3e8e4cba9c78694b7"),
    6000: walk.MAPS[6000],
}
FACING = {4000: (0, 1, 2, 6), 2000: (0, 1, 2, 7), 5105: (0, 1, 3, 4, 5), 6000: (0, 1, 2, 4, 5, 6, 7)}


def _occupied():
    rows, edges, _, blocked = home._inputs()
    occupied = {p for p in blocked if p[0] == 2000}
    occupied.update(p for p in birth._occupancy(rows) if p[0] == 4000)
    for key, row in rows.items():
        if row[5] in (5105, 6000):
            require(row[9] == 1 and row[7] and row[7][:2] == row[7][2:] and not row[8],
                    "non-point placement")
            occupied.add((row[5], *row[7][:2]))
    triggers = {edge.source for edge in edges if edge.source[0] in MAPS}
    site = retry.POINTS[-1]
    require(site in occupied and site not in triggers and site == (6000, 58, 44), "lost initial site")
    return occupied | triggers


def _faces(x, y):
    for direction, (dx, dy) in enumerate(walk.base.walk.DIRECTIONS):
        yield direction, x-dx, y-dy


def _measure(root, points):
    root = Path(root).resolve()
    profile = walk.base.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, walk.base.walk.MAPSET)))
    measured = {}
    for floor, x, y in points:
        grid = walk.base.path._Grid(root, floor, profile.images, (), spec=MAPS[floor])
        require(grid.point((x, y)), "blocked operand on terrain")
        measured[floor] = tuple(d for d, a, b in _faces(x, y) if grid.point((a, b)))
    return measured


def report(root=None):
    operands = retry._operands(root)
    points = operands["operands"]
    require(tuple(MAPS) == tuple(f for f, _, _ in points), "unbound floor")
    if root is not None:
        require(_measure(root, points) == FACING, "different static neighbors")
    occupied = _occupied()
    locations = []
    for floor, x, y in points:
        _, width, height, _, pin = MAPS[floor]
        center = floor, x, y
        require(1 <= x < width-1 and 1 <= y < height-1 and
                (center in occupied) == (center == points[-1]), "unexpected center or placement")
        stands = []
        for d, a, b in _faces(x, y):
            require((floor, a, b) not in occupied, "neighbor intersects actor or trigger")
            if d in FACING[floor]:
                require(walk.base.walk.front_cell(dict(xy=(a, b), direction=d), 1) == (x, y), "wrong facing")
                stands.append([a, b, d])
        locations.append(dict(operand=center, map_sha256=pin, initial=center == points[-1],
                              terrain_open=True, facing_neighbors=stands))
    require(sum(len(v["facing_neighbors"]) for v in locations) == 20
            and [58, 45, 0] in locations[-1]["facing_neighbors"], "initial approach")
    prior, = [r for r in walk.source_scope()["samples"]["adjacency"] if r["number"] == 45]
    require(locations[-1]["facing_neighbors"] == prior["free_and_facing"], "initial neighborhood drift")
    data = dict(schema="stoneage.quest.collection-points.r1", argument_sha256=retry.ARGUMENT,
                mapset_sha256=walk.base.walk.MAPSET, locations=locations, chosen=None,
                limits=dict(movement=False, route=False, live_presence=False, service_returned=False))
    require(retry.digest(data) == MEASURED, "static measurement drift")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
