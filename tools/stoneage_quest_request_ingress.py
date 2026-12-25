"""Bounded approaches from the two 2414 sources to the first floor-40 landing.

No service invocation. The two 31001 server files are measured independently.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_origin as origin
from tools import stoneage_quest_request_postfare as postfare
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_walk import MAPSET, front_cell, parse_mapset_collision_profile

MAPS = (
    ("giiru/dan_3-10-01", 31001, 50, 50,
     "ede28a6b78d87d8a69f277bda7dc6a39c9749a86b7ca9d658e94d736e1f353cb"),
    ("giiru/dungeon/dan_3-10-01", 31001, 50, 50,
     "14fb22b40bf8d798197c286d1fdf0fc78f7c7d7bd8b37e8d9a80201218786b33"),
    ("giiru/dungeon/dan_3-10-02", 31002, 50, 50,
     "ff683b4ccdfb2791a07b12b241714222427963baed7a2caceff72353a1b57e60"),
    ("giiru/dungeon/dan_3-10-03", 31003, 25, 25,
     "197a26a803a071a6037ef420abff1c14ffd919698ba0f0f6aab6abca12f130d7"),
    ("giiru/dungeon/dan_3-11-01", 31101, 50, 50,
     "429ea95ceb13c6e54d70eed71650a5c2bc79acd698b6e8b3d8a4d646341c6802"),
    ("giiru/dungeon/dan_3-11-02", 31102, 50, 50,
     "c62e672b3bfb7028ed652829aefe9704c1d572ca5f64789f3b7b4b1ab702c816"),
    ("giiru/dungeon/dan_3-11-03", 31103, 25, 25,
     "20a508bf0eafa6b01b6f4baab76ef34c28747ab45229e4ef8e4c932ea7fa93f5"),
    ("giiru/dungeon/dun_3-13-01", 31301, 40, 120,
     "798d72d3ba48b5405ad10de80d73c61d8590a485009eaa19784d700de6f82f7e"),
    ("giiru/giiru", 300, 600, 600,
     "086f2ea165cf654bed70deede6ceb238f63b06c139a382d45c722a7ffd04f6b4"),
    ("giiru/south/furuudo", 5000, 90, 90,
     "402944a4a9167bd91722b0ac443b6ed8ce08147583e345f38ea948e9da6c1e25"),
)
REFS = {23: (2052, 2050, 2046, 3863, 2144, 2183), 24: (2042, 2040, 2036, 3863, 2144, 2183)}
TRIALS = {23: (6, 5, 4, 8, 9, 7), 24: (3, 2, 1, 8, 9, 7)}
LANDING = (40, 12, 1)


def _sources():
    ordinary, timed = access._classic()
    edges = ordinary + access._extension()
    floors = {s[1] for s in MAPS}
    points = {e.source for e in edges + timed if e.source[0] in floors}
    actors = set()
    for r in read(NPC)["create_rows"]:
        if r[5] not in floors:
            continue
        rect = r[7] or r[8]
        require(rect and (rect[:2] == rect[2:] if r[7] else rect[2:] == [1, 1]), "unknown placement shape")
        actors.add((r[5], *rect[:2]))
    # Warp sources, including the destination of a reverse edge, may be
    # entered only as the intended final step or the arrival of this segment.
    blocked = actors | points
    anchors = {r[0]: tuple(r[3:6]) for r in origin.source_scope()["sites"]}
    routes = {}
    for n, refs in REFS.items():
        f, x, y = anchors[n]
        pos = (f, x + 1, y)
        require(anchors[n] in actors - points and pos not in blocked and
                front_cell(dict(xy=pos[1:], direction=6), 1) == (x, y), "origin position")
        segments = []
        for ref, index in zip(refs, TRIALS[n], strict=True):
            choices = [e for e in edges if e.ref == ref and e.source[0] == pos[0]]
            require(len(choices) == 1 and not choices[0].condition and MAPS[index][1] == pos[0],
                    "source mismatch")
            edge = choices[0]
            segments.append(dict(start=list(pos), placement=ref, trigger=list(edge.source),
                                 landing=list(edge.destination)))
            pos = edge.destination
        require(pos == LANDING, "wrong floor-40 anchor")
        routes[n] = segments
    return anchors, routes, blocked


def _sample(grid, segment):
    start, goal = (tuple(segment[key][1:]) for key in ("start", "trigger"))
    values = []
    for diagonal in (True, False):
        moves = postfare._find(grid, start, goal, diagonal)
        postfare._replay(grid, start, goal, moves, diagonal)
        values.append((len(moves), digest([segment, diagonal, moves])))
    return values


def measure(root):
    root = Path(root).resolve()
    profile = parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == MAPSET, "mapset identity")
    _, routes, blocked = _sources()
    grids = [postfare._Grid(root, floor, profile.images, blocked,
                           spec=(name, w, h, (0, 0, w - 1, h - 1), pin)) for name, floor, w, h, pin in MAPS]
    result = {}
    for n, segments in routes.items():
        cases = [_sample(grids[index], s) for index, s in zip(TRIALS[n], segments, strict=True)]
        if n == 24:
            require(cases[2] == _sample(grids[0], segments[2]), "31001 server observations differ")
        result[str(n)] = dict(steps=[v[0][0] for v in cases], cardinal=[v[1][0] for v in cases],
                              walk_sha256=digest([v[0] for v in cases]),
                              cardinal_sha256=digest([v[1] for v in cases]))
    return result


SAMPLES = {
    "23": {
        "steps": [
            18,
            35,
            38,
            186,
            15,
            131
        ],
        "cardinal": [
            21,
            46,
            49,
            252,
            18,
            153
        ],
        "walk_sha256": "5df349db66473ba6d560ea06d05677cee53976ccbbb85169d2dafb4b48d34a44",
        "cardinal_sha256": "d4d6fec7480e81d31871de2cfe7b7b706816f3f8a08893d2826485f1fea46f52"
    },
    "24": {
        "steps": [
            16,
            34,
            50,
            120,
            15,
            131
        ],
        "cardinal": [
            20,
            44,
            64,
            138,
            18,
            153
        ],
        "walk_sha256": "5fb8796b8b6bcceaab4f47588dd4d10516dca61aadbf17660f696bbfacbbb917",
        "cardinal_sha256": "b0865d68631f2abc2253b7ac9f52e82279f8cf037297e2c5dd9fca7914c28477"
    }
}


def _collect(samples):
    require(digest(samples) == digest(SAMPLES), "ingress measurements")
    anchors, routes, blocked = _sources()
    records = {}
    for n, segments in routes.items():
        v = samples[str(n)]
        require(len(segments) == len(v["steps"]) == len(v["cardinal"]) == 6
                and all(0 < a <= b for a, b in zip(v["steps"], v["cardinal"], strict=True)),
                "directional walks")
        records[str(n)] = dict(start=segments[0]["start"], site=list(anchors[n]), facing=6,
                               landing=segments[-1]["landing"], placements=list(REFS[n]),
                               segments=segments, segment_steps=v["steps"], steps=sum(v["steps"]),
                               cardinal_steps=sum(v["cardinal"]), walk_sha256=v["walk_sha256"],
                               cardinal_sha256=v["cardinal_sha256"])
    return dict(schema="stoneage.quest.request-ingress.r1", origins=records,
                map_sha256=digest([MAPS, MAPSET, sorted(blocked)]), server_31001_samples=2,
                limits=dict(official_map_choice=False, dynamic_presence=False,
                            floor40_walk=False, payment=False, production_write=False))


def source_scope():
    return _collect(SAMPLES)


def private_check(root):
    return _collect(measure(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
