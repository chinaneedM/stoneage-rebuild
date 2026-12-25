"""Q16 static round trip to stand 5 via ordinary, ordered 20301 links.

The two field components stay disconnected. The guard, service points,
other occupied cells and unused warp sources remain excluded throughout.
Only numerical positions, measurements and digests are returned.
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
from tools.stoneage_quest_request_relay import serialize

STANDS = {**base.STANDS, 5: ((3000, 113, 69), 2)}
REFS = {(3, 5): (1121, 1788, 1785, 1067), (5, 3): (1071, 1784, 1789, 1119)}
GUARD = ("200/sb_kinzo.create", 0)
CENTERS = {("my/tiancai/transfer.create", 2): (93, 94), ("sa60/newbie/newbie.create", 2): (97, 86)}
MAPS = {
    3300: base.MAPS[3300],
    200: (*base.MAPS[200][:3], (0, 0, 799, 1199), base.MAPS[200][-1]),
    3000: ("jyaruga/jaja/jaja", 150, 150, (0, 0, 149, 149),
           "552334627965251e54e6fafa9802dbe4fc8da3d0f311a298c204f63da6f50c5f"),
    20301: ("jyaruga/dungeon/dan_2-03-01", 300, 150, (0, 0, 299, 149),
            "3d7a1e6e96673b50bef63ded60b1842d54c8d34fad0958c851fb4a571d6ac99c"),
}
SAMPLES = {'regions': {'south_cells': 140321,
             'north_cells': 140299,
             'transit_cells': 9194,
             'regions_sha256': '58ca730e9b921ca8021af999d4bf3dc32c02bd3788e342127bf985d7cd2d8327'},
 'walks': [[[(18, 'b046b5e5f07bee29b36d9e0c50b077876e4aa4333833a7f37e4714488d041fdd'),
             (25, 'd664de89b821ce428d404d022c46f748ffdef5a7c90bfbcbbe8968b3a5dd5600')],
            [(119, '22b9ec487d99c7618f790f628a36d388b4aa49292366d56ed3a55c8bb8a5df3c'),
             (135, '42f20498fa4e485217039063653930521b949b3249ef3c1bd5000afbd6ae425f')],
            [(312, 'b221f6d4e8bdf45460bcb1dee6899da595668431dd7cfb3c9060320c3744ce82'),
             (430, '3a1181f63d63721d463180e672c449b91a04e7646baee38be0baf91d6bfa47a4')],
            [(455, '127bff9264d78debbc209fce1f70bc979f5b3ed3751fecae9dea01e9f294d17f'),
             (621, 'fc127d3b30dc1a08c19ada6f9418f9ab952802d1a044f139fd153a879bb3ccb3')],
            [(59, 'a081ec65086d4c8a44091e4b46ff9a7d83da13d59247e34ab6912e82b3d994db'),
             (104, '1f0bfaab47f661abaf0e3c4c5ba080e6b4b406bc30657f0eb23beb58000fd06a')]],
           [[(60, '186ec9d9318beeb482fd2cba57e7c7ba7ac2579876ea045c000a485bbf7e5011'),
             (105, '3b609234d72f02c326bf16df9eb0b30d33e5f31529f3fd96347f806e65004b98')],
            [(454, 'a391ba2d79a13d7a8dc373a85df7e83a22d6ba1030f4f15dfdb7381725992c39'),
             (620, '6589e98f26d0c5c20dc70ca8d4b6461a79dc8a14ee870683c6a83ef8c1b90a12')],
            [(312, 'e9ccb319556b2035121f5a040abf931ce477258074b363ea49c1fa05a937b267'),
             (430, '83a9146b4053b753f962b58836634288a279b6c0465a66a9eea25ab60a76007e')],
            [(120, '9c72566cd606b36dd83917b4380027723c9c90017781fae4327152977a761982'),
             (136, 'baa90ff47793105906560fe2896e596320c31049688d1b5d6163a664bca1cc8c')],
            [(17, '63bf6fab371eac0e212977eafd55a83280eb2fccd51358dfce8ec74b29ecaf0c'),
             (24, 'f1465493923f52edd2db95bb314705d76dc2113bc435ace6ebdd5e1d9b744e13')]]]}
SAMPLE_HASH = "7f075e646fbdc931295c718ae950c82c33688d5bc508835593f547df4d909882"


def _occupancy(rows):
    actors = defaultdict(list)
    short = set()
    for key, r in rows.items():
        if r[5] not in MAPS:
            continue
        box, center = r[7:9]
        require(r[9] == 1, "multiple placements")
        if not box and not center:
            require(r[5] == 3000 and key in CENTERS, "unresolved center")
            short.add(key)
            xy = CENTERS[key]
        else:
            require((box and not center and box[:2] == box[2:]) or
                    (center and not box and center[2:] == [1, 1]), "placement extent")
            xy = (box or center)[:2]
        actors[(r[5], *xy)].append(key)
    require(short == CENTERS.keys() and actors.get((200, 479, 507)) == [GUARD]
            and rows[GUARD][8] == [479, 507, 1, 1] and rows[GUARD][11] == "sb_kinzo", "field occupancy")
    return actors


def _sites(rows, actors):
    q = base._report("16")
    creates = {r["ordinal"]: r for r in q["source_creates"]}
    scripts = {r["path"]: r["sha256"] for r in q["source_event_blocks"]}
    result = []
    for n in (3, 5):
        key = base.EVENT, n-1
        r, ref = rows[key], creates[n-1]
        pos, facing = STANDS[n]
        site = pos[0], *base.walk.front_cell(dict(xy=pos[1:], direction=facing), 1)
        script = f"jaruga/event/20501ev{n}"
        require(pos not in actors and actors.get(site) == [key] and r[5] == ref["floor"] == pos[0]
                and r[7] == ref["borncorner"] == list(site[1:])*2 and r[10] == ref["direction"] == 6
                and r[11] == ref["function"] == "changeevent" and r[15][0][0] == ref["script_ref"] == script
                and r[15][0][2] == scripts[script] and r[2:4] ==
                [ref["source_offset_start"], ref["source_offset_end_exclusive"]+1], "Q16 stand binding")
        result.append(dict(number=n, key=list(key), stand=list(pos), facing=facing, site=list(site),
                           block_sha256=r[4], q16_block_sha256=ref["original_block_sha256"],
                           script_sha256=scripts[script]))
    return result


def _owner(ref):
    return (base.FIELD, ref-1067) if ref < 1784 else (base.DUNGEON, ref-1730)


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = _occupancy(rows)
    sites = _sites(rows, actors)
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    points = {e.source for e in ordinary + timed if e.source[0] in MAPS}
    require(len(points) == 106 and points == {p for p, keys in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in keys)}, "unmapped trigger")
    refs = {r for route in REFS.values() for r in route}
    edges = {e.ref: e for e in ordinary if e.ref in refs}
    require(len(edges) == len(refs) == 8, "missing ordered link")
    for ref, e in edges.items():
        keys = [_owner(ref), _owner(ref+2)] if ref in (1785, 1789) else [_owner(ref)]
        require(not e.condition and actors.get(e.source) == keys
                and all(rows[k][11] == "npcgen_warp" for k in keys)
                and (e.destination not in actors or (e.destination in points and
                     all(rows[k][11] == "npcgen_warp" for k in actors[e.destination]))),
                "unexpected trigger or occupied arrival")
    for a, b in ((1784, 1785), (1788, 1789)):
        require(edges[a].source == edges[b].destination and edges[a].destination == edges[b].source,
                "unmatched ordered arrival")
    return rows, actors, sites, edges


def _check_files(root, sources):
    rows, _, sites, edges = sources
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {_owner(ref): e.destination for ref, e in edges.items()}
    targets.update({_owner(1787): (200, 421, 578), _owner(1791): (200, 502, 647)})
    events = {tuple(s["key"]): s for s in sites}
    grouped = defaultdict(list)
    for k in (*targets, *events, *CENTERS, GUARD):
        grouped[k[0]].append(k)
    for name, keys in grouped.items():
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for key in keys:
            row = rows[key]
            values = blocks[key[1]]
            fields = dict(values)
            require(len(values) == len(fields) and int(fields[b"floorid"]) == row[5]
                    and fields[b"createnum"] == b"1", "placement owner")
            if key in CENTERS or key == GUARD:
                xy = tuple(map(int, fields[b"borncenter"].split(b",")))
                require(b"borncorner" not in fields and xy == CENTERS.get(key, (479, 507, 1, 1)), "center")
                continue
            require(list(map(int, fields[b"borncorner"].split(b","))) == row[7]
                    and fields[b"time"] == b"0", "placement changed")
            if key in events:
                block = raw[row[2]:row[3]]
                require(int(fields[b"dir"]) == row[10] and block.endswith(b"\n")
                        and sha256(block).hexdigest() == row[4]
                        and sha256(block[:-1]).hexdigest() == events[key]["q16_block_sha256"],
                        "Q16 block or direction")
                expected = "changeevent|file:" + row[15][0][0]
            else:
                expected = "npcgen_warp|" + "|".join(map(str, targets[key]))
            require(fields[b"enemy"] == expected.encode(), "wrong target")


def _plans(edges):
    plans = {}
    for (a, b), refs in REFS.items():
        start = STANDS[a][0]
        route = []
        for ref in refs:
            edge = edges[ref]
            require(start[0] == edge.source[0] and not edge.condition and start != edge.source,
                    "broken directed segment")
            route.append((start, edge.source, ref, edge.destination))
            start = edge.destination
        stand = STANDS[b][0]
        require(start[0] == stand[0], "arrival mismatch")
        plans[a, b] = [*route, (start, stand, None, None)]
    return plans


def _regions(grids, edges):
    field, transit = grids[200], grids[20301]
    south = base.home._fill(field, edges[1121].destination[1:])
    north = base.home._fill(field, edges[1071].destination[1:])
    require(south.isdisjoint(north) and (479, 507) in field.blocked
            and (479, 508) in south and (479, 506) in north, "changed field separation")
    def neighbors(grid, ref):
        p = edges[ref].source[1:]
        return {n for n in base.home._neighbors(p) if grid.free(n)}
    # Village triggers have another neighbor outside both components.
    # Only demand an approach from the measured side. The two tunnel
    # triggers also serve as landings, so check *all* their neighbors.
    for tunnel, village, region, other in ((1788, 1119, south, north), (1784, 1067, north, south)):
        cells = neighbors(field, tunnel)
        approach = neighbors(field, village)
        require(cells and cells <= region and approach & region and approach.isdisjoint(other),
                "unexpected field exit")
    a, b = (neighbors(transit, r) for r in (1785, 1789))
    require(a and b and (200, 39) in transit.blocked, "unverified transit floor")
    common = base.home._fill(transit, min(a))
    require(a | b <= common, "separated transit points")
    return dict(south_cells=len(south), north_cells=len(north), transit_cells=len(common),
                regions_sha256=digest([sorted(c) for c in (south, north, common)]))


def _measure(root, sources):
    _, actors, _, edges = sources
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "collision input")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    walks = [[base._sample(grids[s[0][0]], s) for s in route] for route in _plans(edges).values()]
    return dict(regions=_regions(grids, edges), walks=walks)


def _collect(samples, sources, prior):
    rows, actors, sites, edges = sources
    require(digest(samples) == SAMPLE_HASH, "return measurements")
    require(sites[0] == prior["sites"][0] and prior["routes"][0]["from_site"] == 3
            and prior["routes"][0]["to_site"] == 1 and prior["routes"][0]["complete"],
            "station 3 differs from the original departure")
    # The two reused field crossings bind to the same exact first and last
    # walks on 3300. All segments on the field itself were measured anew.
    plans = _plans(edges)
    for n, i, pair in ((0, 0, (3, 5)), (-1, -1, (5, 3))):
        old = prior["routes"][n]["segment_ids"][i]
        prior_leg = prior["segments"][old]
        start, end, ref, landing = plans[pair][i]
        require(prior_leg == dict(start=list(start), end=list(end), placement=ref,
                                  landing=list(landing) if landing else None)
                and digest(samples["walks"][n][i]) == digest(prior["samples"]["walks"][old]),
                "changed 3300 segment")
    routes, segments = [], []
    for ((a, b), legs), values in zip(plans.items(), samples["walks"], strict=True):
        steps, axis = ([x[i][0] for x in values] for i in (0, 1))
        require(len(values) == len(legs) == 5 and all(0 < u <= v for u, v in zip(steps, axis, strict=True)),
                "directional count")
        offset = len(segments)
        segments.extend(dict(start=list(start), end=list(end), placement=ref,
                             landing=list(landing) if landing else None) for start, end, ref, landing in legs)
        routes.append(dict(from_site=a, to_site=b, start=list(STANDS[a][0]), facing_start=STANDS[a][1],
                           stand=list(STANDS[b][0]), facing=STANDS[b][1], complete=True,
                           steps=sum(steps), cardinal_steps=sum(axis), segment_steps=steps, segment_cardinal=axis,
                           segment_ids=list(range(offset, len(segments))), placements=list(REFS[a, b]),
                           walk_sha256=digest([a, b, legs, values])))
    return dict(schema="stoneage.quest.request-jaruga-return.r1", walk_blob=base.BLOB,
                reused_departure_sha256=prior["routes"][0]["walk_sha256"], sites=sites, routes=routes,
                segments=segments, samples=samples, mapset_sha256=base.walk.MAPSET,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), list(CENTERS.items())]),
                excluded_guard=dict(key=list(GUARD), site=[200, 479, 507], block_sha256=rows[GUARD][4]),
                summary=dict(steps=sum(r["steps"] for r in routes),
                             cardinal_steps=sum(r["cardinal_steps"] for r in routes), placements=8),
                limits=dict(actual_presence=False, live_travel=False, guard_crossed=False, service_used=False,
                            dialogue=False, payment=False, combat=False, topology_changed=False, player_write=False))


def source_scope():
    return _collect(SAMPLES, _sources(), base.source_scope())


def private_check(root):
    root = Path(root).resolve()
    sources = _sources()
    _check_files(root, sources)
    return _collect(_measure(root, sources), sources, base.source_scope())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()))
