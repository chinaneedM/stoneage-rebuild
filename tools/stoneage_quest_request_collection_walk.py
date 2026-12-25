"""Controlled static approaches to four initial CREATE positions.

Keys 151 and 152 identify the first and second event15 actors. Tasks
15 and 16 share 151. A stand near 152 does not imply a conversation.
No incoming service is invoked, and no post-relocation position is used.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_jaruga_walk as base
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-COLLECTION-WALK-20261226.json"
BLOB = "477eee4917d9775cb8fccf0d865b34427e869eb8"
SAMPLE_HASH = "eb351b8d91e1aa6673cf6901687891b790f772d7467ff2efeaad1aba6e0f7925"
STANDS = {13: ((1112, 15, 15), 2), 45: ((6000, 58, 45), 0),
          151: ((11006, 11, 12), 0), 152: ((11006, 10, 7), 2)}
SITES = {13: ("sainasu/event/event13n.create", 0, "sainasu/event/event13_1"),
         45: ("extra/event/hougyoku.create", 0, "extra/event/hougyoku"),
         151: ("sainasu/event/event15.create", 0, "sainasu/event/event15_1"),
         152: ("sainasu/event/event15.create", 1, "sainasu/event/event15_2")}
REFS = {1112: (4104, 4106), 11006: (1728,),
        6000: (1311, 1312, 1315, 1316, 1317, 1321, 1322, 2186, 4416, 4418, 4420, 4422, 4423, 4425, 4427, 4429)}
MAPS = {
    1112: ("sainasu/kuo/1112", 30, 30, (0, 0, 29, 29),
           "83a1863764338fb8def16925ac424e81c2d16b10e1280ecac91d1a070007305b"),
    6000: ("seimu/kinui/6000", 92, 117, (0, 0, 91, 116),
           "95ccd928eff9dec04d511869272ec0efac0567d9edcca4c27f1eb6db14b984bd"),
    11006: ("sainasu/dungeon/dan_1-10-06", 50, 50, (0, 0, 49, 49),
            "c85b85551b8e7379b23159298899625844ca86eb3b786c3ba71d6762120ee244"),
}


def _sites(rows, actors):
    result = []
    for n, (stand, facing) in STANDS.items():
        name, i, script = SITES[n]
        row = rows[name, i]
        target = (stand[0], *base.walk.front_cell(dict(xy=stand[1:], direction=facing), 1))
        require(stand not in actors and actors.get(target) == [(name, i)] and
                row[10:12] == [(facing+4) % 8, "changeevent"] and row[15][0][0] == script,
                "station or facing mismatch")
        result.append(dict(number=n, key=[name, i], stand=list(stand), facing=facing, site=list(target),
                           block_sha256=row[4], script_sha256=row[15][0][2]))
    return result


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    owners = defaultdict(list)
    for key, row in rows.items():
        box = row[7]
        if row[5] in MAPS:
            require(row[9] == 1 and box and not row[8] and box[:2] == box[2:], "unknown footprint")
            actors[row[5], *box[:2]].append(key)
        if box and box[:2] == box[2:] and row[11] == "npcgen_warp":
            owners[row[5], *box[:2]].append(key)
    sites = _sites(rows, actors)
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    triggers = {e.source for e in ordinary + timed if e.source[0] in MAPS}
    require(len(actors) == 38 and all(len(v) == 1 for v in actors.values())
            and len(triggers) == 18 and triggers == {p for p in actors if p in owners}, "trigger coverage")
    # Restrict by destination first. Reference 2186 also occurs outside
    # these maps in the base geometry.
    inbound = [e for e in ordinary if e.destination[0] in MAPS]
    edges = {e.ref: e for e in inbound}
    require(len(edges) == len(inbound) == 19 and not any(e.destination[0] in MAPS for e in timed)
            and all({e.ref for e in inbound if e.destination[0] == f} == set(ids) for f, ids in REFS.items())
            and edges[2186].source == (40, 6, 3), "wrong incoming coverage")
    reverse = {e.source: e.destination for e in ordinary if e.source[0] in MAPS}
    keys = {}
    for ref, e in edges.items():
        require(not e.condition and len(owners[e.source]) == 1 and
                (e.destination not in actors or reverse.get(e.destination) == e.source),
                "ambiguous or occupied landing")
        key = owners[e.source][0]
        require(rows[key][9] == 1, "multiple owners")
        keys[ref] = key
    return rows, actors, sites, edges, keys


def _check_files(root, sources):
    rows, _, _, edges, keys = sources
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {key: edges[ref] for ref, key in keys.items()}
    groups = defaultdict(list)
    for name, i in (*targets, *((name, i) for name, i, _ in SITES.values())):
        groups[name].append(i)
    for name, indices in groups.items():
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for i in indices:
            row = rows[name, i]
            v = dict(blocks[i])
            require(len(v) == len(blocks[i]) and int(v[b"floorid"]) == row[5] and v[b"time"] == b"0"
                    and v[b"createnum"] == b"1" and list(map(int, v[b"borncorner"].split(b","))) == row[7]
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "fixed placement")
            if (name, i) in targets:
                e = targets[name, i]
                require(e.source == (row[5], *row[7][:2]), "wrong direction")
                expected = "npcgen_warp|" + "|".join(map(str, e.destination))
            else:
                require(int(v[b"dir"]) == row[10], "actor direction")
                expected = "changeevent|file:" + row[15][0][0]
            require(v[b"enemy"] == expected.encode(), "wrong target")


def _plans(edges):
    for n, (stand, _) in STANDS.items():
        for ref in REFS[stand[0]]:
            edge = edges[ref]
            require(not edge.condition and edge.ref == ref and edge.destination[0] == stand[0]
                    and edge.destination != stand, "invalid start")
            yield None, n, ref, edge.destination, stand
    for a, b in ((151, 152), (152, 151)):
        yield a, b, None, STANDS[a][0], STANDS[b][0]


def _measure(root, sources):
    _check_files(root, sources)
    _, actors, sites, edges, _ = sources
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "collision profile")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=s) for f, s in MAPS.items()}
    adjacency = []
    for site in sites:
        f, x, y = site["site"]
        grid = grids[f]
        region = base.home._fill(grid, tuple(site["stand"][1:]))
        free = []
        for direction, (dx, dy) in enumerate(base.walk.DIRECTIONS):
            p = x-dx, y-dy
            if grid.free(p):
                require(p in region and base.walk.front_cell(dict(xy=p, direction=direction), 1) == (x, y),
                        "isolated adjacent stand")
                free.append([*p, direction])
        adjacency.append(dict(number=site["number"], free_and_facing=free, region_cells=len(region),
                              region_sha256=digest(sorted(region))))
    walks = [base._sample(grids[start[0]], (start, end, None, None))
             for _, _, _, start, end in _plans(edges)]
    return dict(adjacency=adjacency, walks=walks)


def _collect(samples, sources):
    require(digest(samples) == SAMPLE_HASH, "collection measurements")
    rows, actors, sites, edges, keys = sources
    for site, adjacent in zip(sites, samples["adjacency"], strict=True):
        require(site["number"] == adjacent["number"] and
                [*site["stand"][1:], site["facing"]] in adjacent["free_and_facing"], "adjacent stand")
    arrivals = []
    for ref, key in keys.items():
        edge = edges[ref]
        arrivals.append(dict(arrival=ref, source=list(edge.source), landing=list(edge.destination),
                             return_trigger=edge.destination in actors, key=list(key), block_sha256=rows[key][4]))
    routes = []
    for plan, walks in zip(_plans(edges), samples["walks"], strict=True):
        a, b, ref, start, end = plan
        (steps, path_hash), (axis, axis_hash) = walks
        require(0 < steps <= axis and start[0] == end[0] and end not in actors, "walk continuity")
        # An arrival is only a controlled input. No pre-landing step or
        # transfer is counted as part of the observed local walk.
        routes.append(dict(from_site=a, to_site=b, arrival=ref, start=list(start), stand=list(end),
                           facing_start=STANDS[a][1] if a is not None else None, facing=STANDS[b][1],
                           complete=True, placements=[], steps=steps, cardinal_steps=axis,
                           walk_sha256=digest([plan, path_hash]), cardinal_sha256=digest([plan, axis_hash])))
    return dict(schema="stoneage.quest.request-collection-walk.r1",
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), STANDS]),
                mapset_sha256=base.walk.MAPSET, sites=sites, arrivals=arrivals, routes=routes, samples=samples,
                summary=dict(incoming_records=len(edges), arrival_walks=sum(r["arrival"] is not None for r in routes),
                             between_stands=sum(r["from_site"] is not None for r in routes),
                             adjacent_counts=[len(r["free_and_facing"]) for r in samples["adjacency"]]),
                limits=dict(pre_landing_walk=False, transfer_executed=False, dialogue=False, native_relocation=False,
                            post_relocation_approach=False, actual_presence=False, live_travel=False, combat=False,
                            payment=False, player_write=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "collection approach receipt")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
