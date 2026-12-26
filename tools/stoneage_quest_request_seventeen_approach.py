"""Static walk from the task 17 request station to the near side of the gate.

All CREATE positions stay blocked, including the timed window. Each arrival
starts on the reverse trigger and must leave it on foot. No gate interaction,
combat, item acquisition, same-save movement or live execution is modelled.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_first_approaches as approach
from tools import stoneage_quest_request_seventeen_sources as materials
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

home = approach.home
START, FACING_START = approach.SITES[17][2:]
STAND, FACING = (20807, 10, 37), 2
REFS = tuple(range(1182, 1194, 2))
GATE = "genout/20800npc.create", 0
WINDOW = "jaruga/event/e_17.create", 0
MAPS = {20801: approach.MAPS[20801]}
for floor, pin in (
    (20802, "477946c6b582659c2d6ed3b125012f87d543ba35afe90315af2413d37998fe2a"),
    (20803, "03402cfdd098d921d39f8493bedc2b9639d7b39a2f9fcb1d4105284adaab30e3"),
    (20804, "fb1798f14dc479eb002378166383d3072da1e6f9bb3ce0c15650b78337a05c6a"),
    (20805, "ce8503bc8c2cfec7a6002a17f2a12a8735cdd6e212fc3ffc68843bbfecc12b8c"),
    (20806, "6c9b8d4e6a6c9155192acd6671f08af03953b74e5134149d99fd8c561ce00958"),
    (20807, "3bd2353403b2333061e6ae4add8e4b0377d7a0ce109ab974d1aaf39dd3091a12"),
):
    MAPS[floor] = (f"jyaruga/dungeon/{floor}", 50, 50, (0, 0, 49, 49), pin)

INPUT_HASH = "d5be9f767a6be0382e1075e676891e9fcc354e90502f3577a602ce2bfe2a267d"
SAMPLE_HASH = "3339ad1170e853762e2942ddfb73eaa3e04191aeefb91dd4c1f0758c96d8c2b3"
SAMPLES = dict(cells=65, cells_sha256="f938a0d0fc88dd977cb8f5dfa18bd2d7d3065e560f5fc6d0e2f5c56089737867",
               adjacent=[0, 1, 2, 3, 7], touching=[1193], walks=(
    ((135, "8d3f6789987a8198cf146c989f282b857ea21a087c6a07320775bd3c85d1588f"),
     (173, "f7cfc312328b6f3695f11e167ba26601e0baf3a51b33bc5d2229457bebdf2658")),
    ((81, "d5a637226a5f4e9afa934b8d20c516977550f1aa3b234ce886d6c89bb1c83ddf"),
     (102, "67673f9abfdff454848c4a154ba2852d1287a92d42dfa4cce0429c53bfcaadf4")),
    ((74, "99f522dad46931b661be5cc1fe9701e8f9449b9bf7e0cd2e6c622bcb33cc73f2"),
     (89, "a4c38ab3293393f399f097f51319bed7b289c643d72a565153291ece860805e3")),
    ((53, "ae560ba55d3cea30caecdcc760b0d955a3cda0dee655713f709f329ef0e7c6fc"),
     (61, "b22ab34213f123d0f9f93490cb2f44bdc1ec0f7a5fa8d664a1ccacc02ebdbb21")),
    ((118, "350b9f1443dcdedcb41c76167337df1c50599b55f0b337fab7ed2d3c17605f25"),
     (146, "2c930c3c320fb94900fb93ca1036380dc6832dcfb83bf195b38ef791ac71e02a")),
    ((116, "e6826e1cac57c905ac5d0d95697c23b788cc54503f1137f0b072917931b84ba1"),
     (144, "a43baf8ec17a0356ece2b1d3eb5bf93d571552858921f656ac82d08c92b8b590")),
    ((6, "f2c7295b31d798e919ff5b659ace80a8679d45539e392527d562fd06e39a02ae"),
     (6, "ebfac0cee54107855595cb0b0305e3a450d03462f87246426ba85f53a2f22fa7")),
))


def _sources():
    doc = read(NPC)
    rows = {key: r for key, r in indexed(doc["create_rows"]).items() if r[5] in MAPS}
    actors = {}
    for key, row in rows.items():
        box, center = row[7:9]
        require(row[9] == 1 and ((key == WINDOW and not box and center == [23, 25, 1, 1])
                or (key != WINDOW and box and not center and box[:2] == box[2:])), "unknown footprint")
        actors[row[5], *(box or center)[:2]] = key
    ordinary, timed = home.access._classic()
    links = [e for e in ordinary + home.access._extension() + timed if e.source[0] in MAPS]
    edges = {e.ref: e for e in links}
    triggers = {p for p, key in actors.items() if rows[key][11] == "npcgen_warp"}
    require(len(rows) == len(actors) == 27 and len(links) == len(edges) == len(triggers) == 17
            and {e.source for e in links} == triggers and not any(e.condition for e in links),
            "ambiguous occupancy or transfer")
    return rows, actors, edges, materials._gate(doc)


def _legs(sources):
    rows, actors, edges, gate = sources
    key, script = approach.SITES[17][:2]
    center = START[0], *home.walk.front_cell(dict(xy=START[1:], direction=FACING_START), 1)
    gate_cell = STAND[0], *home.walk.front_cell(dict(xy=STAND[1:], direction=FACING), 1)
    require(START not in actors and actors.get(center) == key and rows[key][10:12] == [6, "changeevent"]
            and rows[key][15][0][0] == script and STAND not in actors and actors.get(gate_cell) == GATE
            and gate["source"] == list(gate_cell) and rows[GATE][11] == "npcgen_warpman",
            "wrong request or gate stand")
    point, legs = START, []
    for ref in REFS:
        edge, reverse = edges[ref], edges[ref+1]
        require(edge.ref == ref and reverse.ref == ref+1 and not edge.condition and not reverse.condition
                and point != edge.source and point[0] == edge.source[0] == edge.destination[0]-1
                and edge.destination == reverse.source and edge.source == reverse.destination
                and all(p in actors and rows[actors[p]][11] == "npcgen_warp"
                        for p in (edge.source, edge.destination)), "wrong transfer or reverse landing")
        legs.append((point, edge.source, ref, edge.destination))
        point = edge.destination
    require(point[0] == STAND[0] and point != STAND, "wrong final landing")
    return [*legs, (point, STAND, None, None)]


def _check_files(root, sources):
    rows, actors, edges, gate = sources
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    for script in (materials.GATE, approach.SITES[17][1]):
        checked(root, "data/npc/" + script, pins[script])
    expected = {actors[e.source]: ("npcgen_warp|" + "|".join(map(str, e.destination))).encode()
                for e in edges.values()}
    expected[GATE] = ("npcgen_warpman|file:" + materials.GATE).encode()
    expected[approach.SITES[17][0]] = ("changeevent|file:" + approach.SITES[17][1]).encode()
    for name in sorted({k[0] for k in rows}):
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for key, row in rows.items():
            if key[0] != name:
                continue
            entries = blocks[key[1]]
            v = dict(entries)
            box = v[b"borncenter" if key == WINDOW else b"borncorner"]
            require(len(v) == len(entries) and int(v[b"floorid"]) == row[5] and v[b"createnum"] == b"1"
                    and list(map(int, box.split(b","))) == (row[7] or row[8])
                    and v[b"time"] == (b"200000" if key == WINDOW else b"0")
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                    and (key not in expected or expected[key] == v[b"enemy"]), "changed placement")


def _measure(root, sources, legs):
    _, actors, edges, gate = sources
    _check_files(root, sources)
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    walks = [approach.field.base._sample(grids[s[0][0]], s) for s in legs]
    grid = grids[STAND[0]]
    region = home._fill(grid, STAND[1:])
    _, x, y = gate["source"]
    touching = sorted(e.ref for e in edges.values() if e.source[0] == STAND[0]
                      and any(p in region for p in home._neighbors(e.source[1:])))
    require((x, y) in grid.blocked and tuple(gate["target"][1:]) not in region and touching == [1193],
            "changed near-side boundary")
    adjacent = [d for d, (dx, dy) in enumerate(home.walk.DIRECTIONS) if (x-dx, y-dy) in region]
    return dict(walks=walks, cells=len(region), cells_sha256=digest(sorted(region)),
                adjacent=adjacent, touching=touching)


def _collect(sources, prior, samples):
    rows, actors, edges, gate = sources
    legs = _legs(sources)
    inputs = [MAPS, home.walk.MAPSET, sorted(actors.items()), sorted(edges.items()), gate, legs,
              sorted((k, v[4]) for k, v in rows.items())]
    require(digest(inputs) == INPUT_HASH and digest(samples) == SAMPLE_HASH and FACING in samples["adjacent"],
            "changed approaches or gate boundary")
    request = rows[approach.SITES[17][0]]
    site, = [s for s in prior["sites"] if s["number"] == 17]
    arrivals = [r for r in prior["routes"] if r["number"] == 17]
    require(site["block_sha256"] == request[4] and site["script_sha256"] == request[15][0][2]
            and site["stand"] == list(START) and site["facing"] == FACING_START
            and [r["birth"] for r in arrivals] == [3, 4] and all(r["complete"] and r["stand"] == list(START)
            and r["facing"] == FACING_START for r in arrivals), "different request checkpoint")
    walks = samples["walks"]
    steps, axis = ([pair[i][0] for pair in walks] for i in (0, 1))
    require(len(steps) == len(legs) and all(0 < a <= b for a, b in zip(steps, axis, strict=True)),
            "missing walk")
    route = dict(number=17, start=list(START), facing_start=FACING_START, stand=list(STAND), facing=FACING,
                 placements=list(REFS), landings=[list(leg[-1]) for leg in legs[:-1]], complete=True,
                 steps=sum(steps), cardinal_steps=sum(axis), segment_steps=steps, segment_cardinal=axis,
                 walk_sha256=digest([legs, FACING_START, FACING, walks]))
    return dict(schema="stoneage.quest.request-seventeen-approach.r1", inputs_sha256=INPUT_HASH,
                samples_sha256=SAMPLE_HASH, mapset_sha256=home.walk.MAPSET,
                route=route, gate=gate["source"], segments=[approach._segment(s) for s in legs],
                samples=dict(walks=[list(map(list, pair)) for pair in walks], cells=samples["cells"],
                             cells_sha256=samples["cells_sha256"], adjacent=list(samples["adjacent"]),
                             touching=list(samples["touching"])),
                limits=dict(live_travel=False, immediate_return=False, gate_crossed=False, service=False,
                            battle=False, drop_observed=False, material_obtained=False, player_write=False))


def report(root=None):
    sources = _sources()
    samples = SAMPLES if root is None else _measure(Path(root).resolve(), sources, _legs(sources))
    return _collect(sources, approach.report(), samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
