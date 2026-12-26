"""Static, independent approaches from the two returned birth positions.

Reuse the two verified departure legs for each birth. A landing on a return
trigger is only the starting cell of the next walk. No automatic reverse
transfer, actual presence, task eligibility, dialogue or save is assumed.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_first_birth as birth
from tools import stoneage_quest_request_first_home as returned
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

home, field = birth.home, birth.field
MAPS = {
    200: birth.MAPS[200], 20301: field.MAPS[20301],
    20401: ("jyaruga/dungeon/dan_2-04-01", 50, 50, (0, 0, 49, 49), home.walk.PINS[0]),
    20801: ("jyaruga/dungeon/20801", 70, 70, (0, 0, 69, 69),
            "650fcdd8deefab1a4ecc68786624fcae90baeddb7521d47fe46c53504379b493"),
}
SITES = {
    6: (("jaruga/event/event06n.create", 0), "jaruga/event/event06_1", (20401, 12, 14), 0),
    17: (("jaruga/event/event17.create", 3), "jaruga/event/event17_4", (20801, 12, 63), 2),
}
BRANCHES = {1822: (6, (1822,)), 1824: (6, (1824,)), 1179: (17, (1784, 1789, 1179))}
REVERSE = {1784: 1785, 1789: 1788, 1822: 1823, 1824: 1825, 1179: 1180}

INPUT_HASH = "e67ff1f77ebaabfca65e1c5e8d10f07a15ba1615fb81af9df3dee3d525e8752c"
SAMPLE_HASH = "549dc7f91e3e4f61fac98c6de7dd5373306488bc3867d087beceef40a0aefe91"
SAMPLES = (
    ((473, "2c5034410f63892538172cc39f7b6e1ba7f66262bda2a5d63449f43727c55403"),
     (531, "d97bb2b8522d3639a0cc709363e824655e94e2c7d93da1721b8e7550d6703499")),
    ((47, "597ecb87c0353949838c8e4ff5e8e3c3f5b832046b849c1bd582f76d15590e4e"),
     (58, "9ba3bc081146a6947fe5669100818817de922eb757f4a4d2b710824d4d6ce0e5")),
    ((471, "eb3aad374788e5f1649cdb5a95b3de616415f84dc4a8c34da7a31d3c4b42fb11"),
     (530, "586ce1f4ce9ea14f68c2acd8250e33065f4c869c16d9360abff74fe2f51b61c4")),
    ((47, "1bb3dac2912dc99a868dc4520474f8065d4920bfc23b4f2f6dee4f1dd67c2f42"),
     (57, "2cfdad2a0d626555024f9cc7360a0c4e18e02a46ddc4a383b8543bb4857aca53")),
    ((454, "a391ba2d79a13d7a8dc373a85df7e83a22d6ba1030f4f15dfdb7381725992c39"),
     (620, "6589e98f26d0c5c20dc70ca8d4b6461a79dc8a14ee870683c6a83ef8c1b90a12")),
    ((312, "e9ccb319556b2035121f5a040abf931ce477258074b363ea49c1fa05a937b267"),
     (430, "83a9146b4053b753f962b58836634288a279b6c0465a66a9eea25ab60a76007e")),
    ((130, "ea01615a537e313082824c5797348ab6f46a8e32b7e27ba6604fda158135235a"),
     (171, "0c56ed3f4f800003047deac6dc5e4017f48fec8946365e99a9a5a3fa4d8f6d07")),
    ((40, "bdf3460e3e3c051b7b8b0bd218cd5cee74385a0e3676f562bbe4eb0d7d158fcb"),
     (51, "f6ce7c8bca2963174c11a563092afcdb673b1c6a732dec11aa0037d12432465d")),
    ((263, "9062a5008eb61d8a4766f22e0779398b80c0a79cea1ce8f6ae0767321fb33ab2"),
     (380, "c46245e48ff517715055c3aa3f0bed4425a756f446bf1e40e7b6921ef78b2198")),
    ((261, "ba88823fd1917c0b52ea158f7a3e73e459473adb9738d6a3dbb93abf64e3feb6"),
     (379, "59da5f9a859f0c9337dca6081ec99c5f8eae5238c1c0f166ffebfefa37893fc4")),
    ((117, "02d3c6439dc06bba218e8d96c12191b9d928555caac6d0d05248f252be4757cc"),
     (139, "da532249c9571f99201e0faea5588d75fc4d60b34caac8f2ae6d3c2c0dc317ad")),
)


def _sites(rows, actors):
    sites = []
    blocks = frozen_catalogue()["source_event_blocks"]
    for number, (key, path, stand, facing) in SITES.items():
        row = rows[key]
        site = (stand[0], *home.walk.front_cell(dict(xy=stand[1:], direction=facing), 1))
        require(stand not in actors and actors.get(site) == [key] and row[5] == site[0]
                and row[7] == list(site[1:])*2 and row[10:12] == [(facing+4) % 8, "changeevent"]
                and len(row[15]) == 1 and row[15][0][:2] == [path, "EXACT_SAME_NPC_SUBTREE_PATH"],
                "wrong station, direction or script")
        request, = [b for b in blocks if b["script_path"] == path and b["raw_type"] == "REQUEST"]
        require(request["event_number"] == number and request["source_file_sha"] == row[15][0][2]
                and request["source_End_found"], "wrong request binding")
        sites.append(dict(number=number, site=list(site), stand=list(stand), facing=facing,
                          block_sha256=row[4], script_sha256=row[15][0][2]))
    return sites


def _sources():
    rows, actors, edges = birth._sources()
    _, more, _, extra = field._sources()
    actors.update({p: keys for p, keys in more.items() if p[0] == 20301})
    for key, row in rows.items():
        if row[5] in (20401, 20801):
            require(row[9] == 1 and row[7] and row[7][:2] == row[7][2:] and not row[8],
                    "unknown footprint")
            actors[row[5], *row[7][:2]].append(key)
    ordinary, timed = home.access._classic()
    local = [e for e in ordinary + home.access._extension() + timed if e.source[0] in MAPS]
    triggers = {p for p, keys in actors.items() if p[0] in MAPS
                and any(rows[k][11] == "npcgen_warp" for k in keys)}
    require({e.source for e in local} == triggers and len(local) == len(triggers), "missing warp")
    edges.update({e.ref: e for e in local})
    for ref, back in REVERSE.items():
        edge, reverse = edges[ref], edges[back]
        require(not edge.condition and not reverse.condition and edge.source == reverse.destination
                and edge.destination == reverse.source and edge.source in triggers and edge.destination in triggers
                and all(rows[k][11] == "npcgen_warp" for p in (edge.source, edge.destination) for k in actors[p]),
                "unbound return landing")
    require(all(edges[ref] == extra[ref] for ref in (1071, 1784, 1789, 1785, 1788))
            and actors.get((200, 479, 507)) == [field.GUARD], "changed tunnel or guard")
    edges[1121] = extra[1121]  # South component seed only.
    return actors, edges, _sites(rows, actors)


def _legs(edges):
    plans = {}
    for origin in (3, 4):
        start = edges[birth.REFS[origin][1]].destination
        for branch, (number, refs) in BRANCHES.items():
            point, route = start, []
            for ref in refs:
                e = edges[ref]
                require(e.ref == ref and e.source[0] == point[0] and point != e.source
                        and not e.condition, "disconnected or immediate transfer")
                route.append((point, e.source, ref, e.destination))
                point = e.destination
            stand = SITES[number][2]
            require(point[0] == stand[0] and point != stand, "unlinked stand")
            plans[origin, branch] = [*route, (point, stand, None, None)]
    return plans


def _measure(root, actors, edges, legs):
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    require(field._regions(grids, edges) == field.SAMPLES["regions"], "changed field partition")
    return [field.base._sample(grids[leg[0][0]], leg) for leg in legs]


def _segment(leg):
    start, end, ref, landing = leg
    return dict(start=list(start), end=list(end), placement=ref, landing=list(landing) if landing else None)


def _collect(sources, samples, departure, arrivals, tunnel):
    actors, edges, sites = sources
    plans = _legs(edges)
    legs = list(dict.fromkeys(leg for route in plans.values() for leg in route))
    inputs = [MAPS, home.walk.MAPSET, sorted(actors.items()), sorted(edges.items(), key=lambda z: str(z[0])),
              sites, list(plans.items())]
    require(digest(inputs) == INPUT_HASH and digest(samples) == SAMPLE_HASH and len(legs) == 11,
            "changed approach inputs or distances")
    observed = dict(zip(legs, samples, strict=True))
    # The final part of the northern approach and the tunnel are also
    # measured independently in the reverse Q16 journey.
    shared = plans[3, 1179][:2]
    require([_segment(s) for s in shared] == tunnel["segments"][6:8]
            and digest([observed[s] for s in shared]) == digest(tunnel["samples"]["walks"][1][1:3]),
            "different tunnel samples")
    routes = []
    for (origin, branch), legs_here in plans.items():
        number, refs = BRANCHES[branch]
        prior, = [r for r in departure["routes"] if r["birth"] == origin]
        homeward, = [r for r in arrivals["routes"] if r["birth"] == origin]
        prefix = birth._plans(edges)[origin][:2]
        ids = prior["segment_ids"][:2]
        require(prior["complete"] and homeward["complete"]
                and homeward["stand"] == prior["start"] == list(home.STARTS[origin-1])
                and prior["placements"][:2] == list(birth.REFS[origin][:2])
                and [_segment(s) for s in prefix] == [departure["segments"][i] for i in ids]
                and prefix[-1][-1] == legs_here[0][0], "changed birth checkpoint")
        values = [departure["samples"]["walks"][i] for i in ids] + [observed[s] for s in legs_here]
        steps, axis = ([v[i][0] for v in values] for i in (0, 1))
        require(steps[:2] == prior["segment_steps"][:2] and axis[:2] == prior["segment_cardinal"][:2]
                and all(0 < a <= b for a, b in zip(steps, axis, strict=True)), "wrong prefix or distances")
        stand, facing = SITES[number][2:]
        routes.append(dict(birth=origin, number=number, start=list(prior["start"]), entry=branch,
                           placements=[*prior["placements"][:2], *refs], stand=list(stand), facing=facing,
                           complete=True, steps=sum(steps), cardinal_steps=sum(axis),
                           segment_steps=steps, segment_cardinal=axis,
                           walk_sha256=digest([origin, number, prefix + legs_here, facing, values])))
    return dict(schema="stoneage.quest.request-first-approaches.r1", birth_blob=birth.BLOB,
                home_blob=returned.BLOB, inputs_sha256=INPUT_HASH, samples_sha256=SAMPLE_HASH,
                mapset_sha256=home.walk.MAPSET, sites=sites, routes=routes,
                segments=[_segment(s) for s in legs], samples=[list(map(list, pair)) for pair in samples],
                limits=dict(live_travel=False, guard_crossed=False, immediate_return=False, actual_presence=False,
                            dialogue=False, task_accepted=False, combat=False, player_write=False))


def report(root=None):
    sources = _sources()
    actors, edges, _ = sources
    legs = list(dict.fromkeys(s for route in _legs(edges).values() for s in route))
    samples = SAMPLES if root is None else _measure(Path(root).resolve(), actors, edges, legs)
    return _collect(sources, samples, birth.source_scope(), returned.source_scope(), field.source_scope())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
