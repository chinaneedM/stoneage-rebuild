"""Independent ordinary walks between the two static task 6 contacts.

The two dungeon entries land on reciprocal trigger cells. Walk off those
cells before any other transfer. The village exits have distinct landings.
These checks do not move a player or infer which dialogue is offered.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_first_approaches as approach
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

home = approach.home
MAPS = {200: approach.MAPS[200], 20401: approach.MAPS[20401], 4000: approach.birth.MAPS[4000]}
STANDS = (approach.SITES[6][2], (4000, 71, 98))
EVENT = "jaruga/event/event06n.create"
PATHS = (approach.SITES[6][1], "jaruga/event/event06_2")
ROUTES = (("out", (1823, 1087)), ("out", (1825, 1087)),
          ("back", (1089, 1822)), ("back", (1089, 1824)))
RECIPROCAL = {1822: 1823, 1824: 1825, 1823: 1822, 1825: 1824}

INPUT_HASH = "896fd59fac172311e1913c0301b4de0d13001687231b0268df4a19357be096e3"
SAMPLE_HASH = "c6d9b58f9c605a016043bd272b3d251d2959b5a7398c76d4ea5ceda56286ba79"
ADJACENT = ((0, 1, 2, 4, 5, 6, 7), (0, 1, 2, 3, 4, 5, 6))
WALKS = (
    ((47, "bcd0debd8cf8582503eae3c65e50fd64c487fb9079b747fe1d0b6ed7c3e8f6f7"),
     (58, "880b2e7caf027b2feecbc1a64003d6d560bae1f64a0fa265ce18724b512fefa4")),
    ((264, "60f122f5b3492a06b49cbcc6c9cba7554fa9e05c2506156118642337449a5c50"),
     (381, "2f1d06f64d45a4e2fb02778444243a5116248a2aa644703755631229801a045f")),
    ((75, "3488cb02c6e35126ac30bfc68232d6c66f845b37bc9140170f8d6db87d061f38"),
     (89, "7f47ab2da1be8063483f679b557473c97b33536fbe6521443748d339ef8f8e04")),
    ((47, "7a21770d3d99450cae7bbb23cea95fea28d40b8cbdc34195b96376f51921101c"),
     (57, "43bc489ea77b10a8b5690e0123369fd73b7dd0d818ff0b95cf8ff52394392cec")),
    ((262, "1e71aae9f6599c8bc31504b128394afb0e70c2e565e246e2e4cf40e8c6ea9a75"),
     (380, "bb810c360d5a1b4dc1db69dd29336d12af9e2cfa0104d0dac8c1228b29576bfd")),
    ((76, "9e17172ecc216000fd064ad70788f55e68d2b96193aa57df24d88fe2345295c1"),
     (90, "8e51c010b80d13e3a42b7389de2b0bdb827d093313b96e2676769782a6c73ab7")),
)


def _sites(rows, actors):
    blocks = frozen_catalogue()["source_event_blocks"]
    result = []
    for i, (stand, path) in enumerate(zip(STANDS, PATHS, strict=True)):
        key = EVENT, i
        row = rows[key]
        center = (stand[0], *home.walk.front_cell(dict(xy=stand[1:], direction=0), 1))
        require(stand not in actors and actors.get(center) == [key] and row[5] == center[0]
                and row[7] == list(center[1:])*2 and row[9:12] == [1, 4, "changeevent"]
                and len(row[15]) == 1 and row[15][0][:2] == [path, "EXACT_SAME_NPC_SUBTREE_PATH"],
                "wrong task six station")
        matching = [b for b in blocks if b["script_path"] == path and b["event_number"] == 6
                    and b["raw_type"] == ("REQUEST" if i == 0 else "ACCEPT")]
        require([b["script_block_ordinal"] for b in matching] == ([2] if i == 0 else [0, 2])
                and all(b["source_End_found"] and b["source_file_sha"] == row[15][0][2] for b in matching),
                "different task binding")
        result.append(dict(number=6, site=list(center), stand=list(stand), facing=0,
                           block_sha256=row[4], script_sha256=row[15][0][2]))
    return result


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors, links, prior = approach._sources()
    actors = {pos: keys for pos, keys in actors.items() if pos[0] in MAPS}
    edges = {ref: links[ref] for _, refs in ROUTES for ref in refs}
    require(len(edges) == 6 and actors.get((200, 479, 507)) == [approach.field.GUARD], "field guard")
    sites = _sites(rows, actors)
    require(sites[0] == prior[0], "mismatched task six start")
    return rows, actors, edges, sites


def _plans(actors, edges):
    result = []
    for direction, refs in ROUTES:
        start, stand = STANDS if direction == "out" else STANDS[::-1]
        legs = []
        for ref in refs:
            edge = edges[ref]
            require(edge.ref == ref and not edge.condition and edge.source[0] == start[0]
                    and edge.source != start and len(actors.get(edge.source, ())) == 1,
                    "wrong or immediate transfer")
            if ref in RECIPROCAL:
                reverse = edges[RECIPROCAL[ref]]
                require(edge.destination == reverse.source and edge.source == reverse.destination,
                        "mismatched dungeon entrance")
            else:
                require(edge.destination not in actors, "occupied village landing")
            legs.append((start, edge.source, ref, edge.destination))
            start = edge.destination
        require(start[0] == stand[0] and start != stand and stand not in actors, "unavailable final stand")
        result.append([*legs, (start, stand, None, None)])
    return result


def _check_files(root, rows, actors, edges):
    pins = {row[0]: tuple(row[1:3]) for row in read(NPC)["source_files"]}
    expected = {}
    for edge in edges.values():
        key, = actors[edge.source]
        expected[key] = ("npcgen_warp|" + "|".join(map(str, edge.destination))).encode()
    for i, path in enumerate(PATHS):
        checked(root, "data/npc/" + path, pins[path])
        expected[EVENT, i] = ("changeevent|file:" + path).encode()
    for name in sorted({key[0] for key in expected}):
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for key, target in expected.items():
            if key[0] != name:
                continue
            row, entries = rows[key], blocks[key[1]]
            v = dict(entries)
            require(len(v) == len(entries) and int(v[b"floorid"]) == row[5] and v[b"createnum"] == b"1"
                    and v[b"time"] == b"0" and list(map(int, v[b"borncorner"].split(b","))) == row[7]
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and v[b"enemy"] == target
                    and (name != EVENT or int(v[b"dir"]) == 4), "transfer or station source")


def _measure(root, sources, legs):
    rows, actors, edges, sites = sources
    _check_files(root, rows, actors, edges)
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    north = home._fill(grids[200], edges[1089].destination[1:])
    require(digest(sorted(north)) == approach.birth.source_scope()["samples"]["north_sha256"]
            and (479, 507) in grids[200].blocked, "different field component")
    adjacent = []
    for site in sites:
        floor, x, y = site["site"]
        adjacent.append([d for d, (dx, dy) in enumerate(home.walk.DIRECTIONS)
                         if grids[floor].free((x-dx, y-dy))])
    return dict(adjacent=adjacent, walks=[approach.field.base._sample(grids[s[0][0]], s) for s in legs])


def _collect(sources, prior, root=None):
    _, actors, edges, sites = sources
    plans = _plans(actors, edges)
    legs = list(dict.fromkeys(leg for route in plans for leg in route))
    inputs = [MAPS, home.walk.MAPSET, sorted(actors.items()), sorted(edges.items()), sites, plans]
    require(digest(inputs) == INPUT_HASH and len(legs) == 10 and prior["sites"][0] == sites[0]
            and prior["mapset_sha256"] == home.walk.MAPSET, "different roundtrip inputs")
    # The four final return legs are shared with the birth 4 approaches.
    segments = [approach._segment(s) for s in legs]
    shared = [prior["samples"][prior["segments"].index(s)] for s in segments[len(WALKS):]]
    samples = dict(adjacent=ADJACENT, walks=[*WALKS, *shared])
    if root is not None:
        samples = _measure(Path(root).resolve(), sources, legs)
        require(digest(samples["walks"][len(WALKS):]) == digest(shared), "different return walks")
    require(digest(samples) == SAMPLE_HASH and all(0 in ds for ds in samples["adjacent"]),
            "different distances or adjacent cells")
    routes = []
    for (direction, refs), route in zip(ROUTES, plans, strict=True):
        ids = [legs.index(s) for s in route]
        values = [samples["walks"][i] for i in ids]
        steps, axis = ([pair[i][0] for pair in values] for i in (0, 1))
        require(all(0 < a <= b for a, b in zip(steps, axis, strict=True)), "missing walk")
        routes.append(dict(direction=direction, start=list(route[0][0]), facing_start=0,
                           placements=list(refs), stand=list(route[-1][1]), facing=0, complete=True,
                           steps=sum(steps), cardinal_steps=sum(axis), segment_ids=ids,
                           segment_steps=steps, segment_cardinal=axis,
                           walk_sha256=digest([direction, route, 0, values])))
    return dict(schema="stoneage.quest.request-six-roundtrip.r1", routes=routes, sites=sites,
                inputs_sha256=INPUT_HASH, samples_sha256=SAMPLE_HASH, mapset_sha256=home.walk.MAPSET,
                segments=segments, samples=dict(adjacent=list(map(list, samples["adjacent"])),
                                                walks=[list(map(list, v)) for v in samples["walks"]]),
                limits=dict(live_travel=False, guard_crossed=False, immediate_return=False, actual_presence=False,
                            dialogue=False, task_accepted=False, combat=False, player_write=False))


def report(root=None):
    return _collect(_sources(), approach.report(), root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
