"""Static 9–12 approaches and separate walks on opposite sides of locked cells.

Each fragment has its own start and facing. No transfer, position change,
service use or dialogue is inserted between disconnected fragments.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_jaruga_walk as base
from tools import stoneage_quest_request_villages as villages
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, REPORTS, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-QUARTET-WALK-20261226.json"
BLOB = "d3cba44c3f296595fea2ea4c72d6744153e14601"
SAMPLE_HASH = "f961a25763752e8defa9cca8f076472df792f35096d59c50bcd95f86c750c65c"
EVENT = "sainasu/event/event09-12.create"
SERVICE = ("genout/11100npc.create", 6)
GUARD = ("100/sb_ganzo.create", 0)
INNER = "100/sb_gd.create"
STANDS = {9: ((1200, 96, 75), 2), 10: ((1300, 64, 65), 2),
          11: ((1400, 71, 77), 0), 12: ((11107, 24, 7), 0)}
SOUTH, NORTH = ((100, 472, 298), 0), ((100, 472, 296), 4)
DESK = ((100, 442, 127), 2)
STOPS = {(9, 10): SOUTH, (9, 11): SOUTH, (10, 9): NORTH, (10, 12): DESK, (11, 12): DESK}
FROM_9 = (1639, 1637, 1635, 1633)
REFS = {(9, 10): FROM_9, (10, 11): (900, 908), (11, 12): (911,),
        (12, 11): (1016, 908), (11, 10): (911, 892), (10, 9): (900,),
        (9, 11): FROM_9, (10, 12): (900,)}
# The two controlled starts on 11107 are on different sides of the guards.
EXTRA = ((SOUTH, 9, (1632, 1634, 1636, 1638), STANDS[9]),
         (NORTH, 10, (892,), STANDS[10]), (NORTH, 11, (908,), STANDS[11]),
         (((11107, 18, 41), None), 12, (), ((11107, 23, 42), 0)),
         (((11107, 23, 40), 4), 12, (), STANDS[12]))
MAPS = {
    **villages.MAPS,
    100: (*villages.MAPS[100][:3], (0, 0, 799, 799), villages.MAPS[100][-1]),
    1200: ("sainasu/kuruku/kuruku", 130, 150, (0, 0, 129, 149),
           "fa952159b49cceb3f369a178fdd7470d4965b337515aa36ae97f84ea2af968a6"),
    10101: ("sainasu/dungeon/dan_1-01-01", 50, 50, (0, 0, 49, 49),
            "185cd85da0d6ec97ed4e0089779d3650d91271de100f0db4f0c2c4dbc8909805"),
    10102: ("sainasu/dungeon/dan_1-01-02", 50, 50, (0, 0, 49, 49),
            "778b1a98fb67422794848bc2a6b1acee36646f7e9aaa8275dbbe1310dadd2999"),
    10103: ("sainasu/dungeon/dan_1-01-03", 50, 50, (0, 0, 49, 49),
            "fb8df5b1f02a54d987d07727cab17c6809f6f10ef9f15ec3805b69f73e65a2a4"),
    11107: ("sainasu/dungeon/11107", 50, 50, (0, 0, 49, 49),
            "9718418b2ff97f9feea8e7116246289bb16c69f3c28335cded9d35e076375e82"),
}


def _front(stop):
    point, facing = stop
    return point[0], *base.walk.front_cell(dict(xy=point[1:], direction=facing), 1)


def _sites(rows, actors):
    q = base._report("31")
    scripts = {r["path"]: r["sha256"] for r in q["source_scripts"]}
    refs = {r["ordinal"]: r for r in q["source_create_records"]}
    sites = []
    for n, stop in STANDS.items():
        key = EVENT, n-9
        pos, facing = stop
        site, row, ref = _front(stop), rows[key], refs[n-9]
        script = f"sainasu/event/event{n:02d}"
        require(pos not in actors and actors.get(site) == [key] and ref["create_path"] == EVENT
                and ref["source_block_sha256"] == row[4] and row[5] == ref["floor"] == pos[0]
                and row[7] == ref["borncorner_original_four_numbers"] == list(site[1:])*2
                and row[10] == ref["direction"] == (facing + 4) % 8 and row[11] == "changeevent"
                and row[15][0][0] == ref["script_path"] == script and row[15][0][2] == scripts[script],
                "Q31 station mismatch")
        sites.append(dict(number=n, key=list(key), site=list(site), stand=list(pos), facing=facing,
                          block_sha256=row[4], script_sha256=scripts[script]))
    for stop, key in ((NORTH, GUARD), (SOUTH, GUARD), (DESK, SERVICE),
                      (EXTRA[3][3], (INNER, 1)), (EXTRA[4][0], (INNER, 1))):
        require(stop[0] not in actors and actors.get(_front(stop)) == [key], "unexpected barrier or stand")
    require(actors.get((11107, 22, 41)) == [(INNER, 0)] and rows[SERVICE][11] == "npcgen_warpman"
            and rows[SERVICE][15][0][0] == "genout/wpm_100_443_127", "guard or service identity")
    return sites


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    for k, r in rows.items():
        if r[5] in MAPS:
            require(r[9] == 1, "unbounded placement")
            for pos in villages._footprint(r):
                actors[pos].append(k)
    sites = _sites(rows, actors)
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    links = ordinary + timed
    triggers = {e.source for e in links if e.source[0] in MAPS}
    require(len(triggers) == 122 and triggers == {p for p, ks in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in ks)}, "incomplete trigger coverage")
    island = set(range(11101, 11108))
    require(not any(e.destination[0] in island and e.source[0] not in island for e in links)
            and {e.ref for e in links if e.source[0] in island and e.destination[0] not in island} == {1003, 1016}
            and {e.ref for e in links if e.destination[0] == 11107} == {1014}, "new external ingress")
    used = {892, 900, 908, 911, 1014, 1015, 1016, *range(1632, 1640)}
    edges = {e.ref: e for e in ordinary if e.ref in used}
    require(edges.keys() == used and edges[1014].destination == edges[1015].source == EXTRA[3][0][0]
            and edges[1016].destination == (100, 466, 128), "wrong entrance or exit")
    for ref, e in edges.items():
        if ref != 1014:
            require(len(actors[e.source]) == 1 and rows[actors[e.source][0]][11] == "npcgen_warp"
                    and all(rows[k][11] == "npcgen_warp" for k in actors.get(e.destination, ())),
                    "occupied warp or landing")
    return rows, actors, sites, edges, links


def _check_files(root, sources):
    rows, actors, _, edges, _ = sources
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {actors[e.source][0]: e for ref, e in edges.items() if ref != 1014}
    targets["genout/11101d.create", 11] = edges[1014]
    groups = defaultdict(list)
    for name, i in (*targets, *((EVENT, i) for i in range(4)), GUARD, SERVICE,
                    (INNER, 0), (INNER, 1), (villages.AREA, 0)):
        groups[name].append(i)
    for name, indices in groups.items():
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for i in indices:
            k = name, i
            row, v = rows[k], dict(blocks[i])
            require(len(v) == len(blocks[i]) and int(v[b"floorid"]) == row[5] and v[b"createnum"] == b"1"
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "CREATE owner")
            if k == GUARD or name == INNER:
                require(list(map(int, v[b"borncenter"].split(b","))) == row[8]
                        and (b"time" not in v if k == GUARD else v[b"time"] == b"60000"), "guard metadata")
                continue
            require(v[b"time"] == b"0" and list(map(int, v[b"borncorner"].split(b","))) == row[7],
                    "placement mismatch")
            if name == villages.AREA:
                continue
            if k in targets:
                e = targets[k]
                require(e.source == (row[5], *row[7][:2]), "wrong entry point")
                expected = "npcgen_warp|" + "|".join(map(str, e.destination))
            else:
                require(int(v[b"dir"]) == row[10], "owner direction")
                expected = row[11] + "|file:" + row[15][0][0]
            require(v[b"enemy"] == expected.encode(), "target mismatch")


def _field_side(grid, links, stop, required, excluded):
    region = base.home._fill(grid, stop[0][1:])
    blocked = {e.source[1:] for e in links if e.source[0] == 100
               and not region.intersection(base.home._neighbors(e.source[1:]))}
    allowed = [e for e in links if e.source[0] != 100 or e.source[1:] not in blocked]
    floors = base.home._reachable(allowed, 100)
    require(required <= floors and not floors & excluded
            and all(base.home._reachable(allowed, f) == floors for f in required), "other field ingress")
    # Include clock edges in this upper bound only. A return onto a
    # trigger may leave it, but cannot open a new adjacent component.
    arrivals = {e.destination[1:] for e in allowed if e.destination[0] == 100 and e.source[0] in floors}
    for p in arrivals - region:
        require(p in grid.blocked and region.intersection(base.home._neighbors(p))
                and all(n not in blocked and (not grid.free(n) or n in region)
                        for n in base.home._neighbors(p)), "unaccounted field arrival")
    return region, dict(cells=len(region), floors=len(floors), blocked_exits=len(blocked),
                        arrivals=len(arrivals), region_sha256=digest(sorted(region)))


def _cuts(grids, links):
    field = grids[100]
    south, s = _field_side(field, links, SOUTH, {1200}, {1300, 1400})
    north, n = _field_side(field, links, NORTH, {1300, 1400}, {1200})
    require(south.isdisjoint(north) and (472, 297) in field.blocked and DESK[0][1:] in north,
            "field separation")
    inside = grids[11107]
    near = base.home._fill(inside, (23, 42))
    far = base.home._fill(inside, STANDS[12][0][1:])
    require(near.isdisjoint(far) and (23, 40) in far and {(22, 41), (23, 41)} <= inside.blocked,
            "inner separation")
    for trigger, region in (((18, 41), near), ((32, 7), far)):
        moves = {p for p in base.home._neighbors(trigger) if inside.free(p)}
        require(trigger in inside.blocked and moves and moves <= region, "inner transfer side")
    return dict(south=s, north=n, inner_cells=[len(near), len(far)], timed_edges_in_upper_bound=14,
                inner_sha256=digest([sorted(near), sorted(far)]))


def _links(start, refs, end, edges):
    legs = []
    for ref in refs:
        e = edges[ref]
        require(ref not in (1014, 1015) and e.ref == ref and not e.condition
                and start[0] == e.source[0] and start != e.source, "unverified transfer")
        legs.append((start, e.source, ref, e.destination))
        start = e.destination
    require(start[0] == end[0] and start != end, "wrong endpoint")
    return [*legs, (start, end, None, None)]


def _plans(edges):
    specs = [(a, STANDS[a], b, refs, STOPS.get((a, b), STANDS[b])) for (a, b), refs in REFS.items()]
    specs += [(None, *extra) for extra in EXTRA]
    routes = [_links(start[0], refs, end[0], edges) for _, start, _, refs, end in specs]
    legs = list(dict.fromkeys(leg for route in routes for leg in route))
    return specs, routes, legs


def _measure(root, sources):
    _check_files(root, sources)
    _, actors, _, edges, links = sources
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "collision inputs")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    _, _, legs = _plans(edges)
    return dict(partitions=_cuts(grids, links), walks=[base._sample(grids[s[0][0]], s) for s in legs])


def _collect(samples, sources):
    _, actors, sites, edges, _ = sources
    require(digest(samples) == SAMPLE_HASH, "quartet measurements")
    specs, plans, legs = _plans(edges)
    require(len(legs) == len(samples["walks"]), "segment coverage")
    routes = []
    for spec, route in zip(specs, plans, strict=True):
        a, (start, heading), b, refs, (stand, facing) = spec
        ids = [legs.index(leg) for leg in route]
        observed = [samples["walks"][i] for i in ids]
        steps, cardinal = ([v[j][0] for v in observed] for j in (0, 1))
        require(all(0 < x <= y for x, y in zip(steps, cardinal, strict=True)), "step bounds")
        routes.append(dict(from_site=a, to_site=b, start=list(start), facing_start=heading, stand=list(stand),
                           facing=facing, complete=(stand, facing) == STANDS[b], placements=list(refs),
                           segment_ids=ids, segment_steps=steps, segment_cardinal=cardinal, steps=sum(steps),
                           cardinal_steps=sum(cardinal), walk_sha256=digest([spec, route, observed])))
    primary, independent = routes[:len(REFS)], routes[len(REFS):]
    return dict(schema="stoneage.quest.request-quartet-walk.r1", quest31_blob=REPORTS["31"],
                mapset_sha256=base.walk.MAPSET, sites=sites, routes=primary, extra_approaches=independent,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), STANDS]),
                segments=[dict(start=list(a), end=list(b), placement=ref, landing=list(p) if p else None)
                          for a, b, ref, p in legs], samples=samples,
                barriers=dict(field=[100, 472, 297], service=[100, 443, 127], inner=[[11107, 22, 41], [11107, 23, 41]],
                              external_ordinary_or_timed_entries=0, controlled_landing=1014, inner_time=60000),
                summary=dict(unique_segments=len(legs), completed_legs=sum(r["complete"] for r in primary),
                             steps=[r["steps"] for r in primary], independent_steps=[r["steps"] for r in independent]),
                limits=dict(actual_presence=False, service_used=False, guard_crossed=False, timed_edges_traversed=False,
                            dialogue=False, live_travel=False, player_write=False, topology_changed=False,
                            through_journey=False, combat=False, payment=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "quartet receipt")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
