"""Q21 static approach to the service stand and a separate 21015 census.

No interaction at either endpoint. The measured walk ends one cell away
from the service. No service destination is inferred from an outgoing edge.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_jaruga_walk as base
from tools import stoneage_quest_request_jaruga_return as field
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, REPORTS, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-RURI-WALK-20261226.json"
BLOB = "2a368023bc99ba6627e5f87c5d7a7f7222c7f946"
SAMPLE_HASH = "fd22f1b0a3ebcec1f7c61ab105685f214722f36903e07556ef016f3deac3365a"
EVENT = "jaruga/event/ruri.create"
WARP = "genout/ruri.create"
DEADROAD = "genout/deadroad.create"
STANDS = {2: ((3413, 15, 18), 2), 3: ((200, 157, 1005), 2)}
REFS = {(2, 3): (3345,)}
MAPS = {
    3413: ("jyaruga/kikuku/3413", 30, 30, (0, 0, 29, 29),
           "4e18eb9311d565bf831690b8df890f26dce7ea9d3a1d9b41451911bd6ff988fc"),
    200: field.MAPS[200],
}
OUTGOING = {1575+i: ((21015, 8+i, 17), (21014, 13+i, 17)) for i in range(3)}


def _ingress(ordinary, timed):
    require(len(ordinary) == 2814 and len(timed) == 14 and all(not e.condition for e in ordinary)
            and all(e.condition for e in timed), "ordered topology drift")
    outgoing = [e for e in ordinary if e.source[0] == 21015]
    require(not any(e.destination[0] == 21015 for e in ordinary + timed)
            and not any(e.source[0] == 21015 for e in timed) and len(outgoing) == 3
            and {e.ref: (e.source, e.destination) for e in outgoing} == OUTGOING, "21015 edge drift")
    # Inspect all raw geometry records as well as the selected ordinary
    # owners. Unselected records are never added to either reachability set.
    text = base.access._text(base.access.GEOMETRY_REPORT_REF, "41d900714e2b302e4563ed7399fa7b20d7ad9a7b")
    raw = [base.access._fields(line, "MATERIALIZABLE_WARP") for line in text.splitlines()
           if line.startswith("MATERIALIZABLE_WARP|")]
    require(len(raw) == 2826 and not any(v["destination"].startswith("21015,") for v in raw)
            and {int(v["placement"]) for v in raw if v["source"].startswith("21015,")} == OUTGOING.keys(),
            "raw entry changed")
    profiles = []
    for extra, expected in (([], 232), (timed, 242)):
        allowed = ordinary + extra
        floors = base.home._reachable(allowed, 200)
        require(len(floors) == expected and 3413 in floors and not floors.intersection(range(21001, 21016)),
                "field reachability drift")
        profiles.append(dict(origin_floor=200, ordinary_edges=len(ordinary), timed_edges=len(extra),
                             reachable_floors=len(floors), reachable_sha256=digest(sorted(floors)),
                             destination_reachable=21015 in floors))
    return dict(destination=21015, raw_geometry_count=len(raw), incoming_ordinary=0, incoming_timed=0,
                outgoing=[dict(placement=e.ref, source=list(e.source), landing=list(e.destination))
                          for e in outgoing], profiles=profiles)


def _sites(rows, actors, q):
    scripts = {r["path"]: r["sha256"] for r in q["source_scripts"]}
    creates = {r["ordinal"]: r for r in q["source_creates"]}
    sites = []
    for n in (1, 2, 3):
        key = EVENT, n-1
        row, ref = rows[key], creates[n-1]
        script = f"jaruga/event/ruri0{n}"
        point = (row[5], *row[7][:2])
        require(row[5] == ref["floor"] and row[7] == ref["borncorner"] == list(point[1:])*2
                and row[11] == "changeevent" and row[15][0][0] == ref["script_ref"] == script
                and row[15][0][2] == scripts[script], "Q21 placement mismatch")
        if n == 1:
            require(point == (21015, 10, 8), "wrong downstream anchor")
            stand, facing = None, None
        else:
            pos, facing = STANDS[n]
            xy = base.walk.front_cell(dict(xy=pos[1:], direction=facing), 1)
            require(pos not in actors and actors.get(point) == [key] and (pos[0], *xy) == point,
                    "occupied stand or incorrect facing")
            stand = list(pos)
        sites.append(dict(number=n, key=list(key), site=list(point), direction=row[10], stand=stand,
                          facing=facing, block_sha256=row[4], script_sha256=scripts[script],
                          q21_block_sha256=ref["source_block_sha256"]))
    return sites


def _sources():
    q = base._report("21")
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    for key, r in rows.items():
        if r[5] not in MAPS:
            continue
        box, center = r[7:9]
        require(r[9] == 1 and ((box and not center and box[:2] == box[2:]) or
                (center and not box and center[2:] == [1, 1])), "unresolved occupancy")
        actors[(r[5], *(box or center)[:2])].append(key)
    sites = _sites(rows, actors, q)
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    entrance = _ingress(ordinary, timed)
    triggers = {e.source for e in ordinary + timed if e.source[0] in MAPS}
    require(len(triggers) == 65 and triggers == {p for p, keys in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in keys)}, "trigger coverage")
    edges = {e.ref: e for e in ordinary if e.ref in (3344, 3345, 3347)}
    create = q["original_map_create"]
    require(create["path"] == WARP and edges.keys() == {3344, 3345, 3347}, "approach directions")
    for i in range(54, 58):
        r, ref = rows[WARP, i], create["creates"][i]
        require(i == ref["ordinal"] and r[5] == ref["floor"] and r[7] == ref["borncorner"]
                and r[11] == ref["template"] == "npcgen_warp", "approach CREATE")
        if i != 56:
            edge = edges[3290+i]
            require(edge.source == (r[5], *r[7][:2]) and edge.destination == tuple(ref["target"]),
                    "source or destination drift")
    landing = edges[3345].destination
    require(landing == edges[3347].destination == edges[3344].source == (200, 229, 988)
            and actors[landing] == [(WARP, 54), (WARP, 56)]
            and edges[3344].destination == edges[3345].source
            and tuple(create["creates"][56]["target"]) == edges[3347].source
            and actors[edges[3345].source] == [(WARP, 55)] and actors[edges[3347].source] == [(WARP, 57)],
            "competing origin or unexpected landing")
    return rows, actors, sites, edges, entrance


def _check_files(root, rows):
    q = base._report("21")
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    for name, indices in ((EVENT, range(3)), (WARP, range(54, 58)), (DEADROAD, range(25, 28))):
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for i in indices:
            row, v = rows[name, i], dict(blocks[i])
            block = raw[row[2]:row[3]]
            require(len(v) == len(blocks[i]) and int(v[b"floorid"]) == row[5]
                    and list(map(int, v[b"borncorner"].split(b","))) == row[7]
                    and sha256(block).hexdigest() == row[4] and v[b"createnum"] == b"1"
                    and v[b"time"] == b"0", "fixed owner")
            if name == EVENT:
                require(int(v[b"dir"]) == row[10], "actor direction")
                expected = "changeevent|file:" + row[15][0][0]
                qpin = q["source_creates"][i]["source_block_sha256"]
            else:
                if name == WARP:
                    r = q["original_map_create"]["creates"][i]
                    destination, qpin = r["target"], r["block_sha256"]
                else:
                    point, destination = OUTGOING[i + 1550]
                    require(point == (row[5], *row[7][:2]), "outgoing owner")
                expected = "npcgen_warp|" + "|".join(map(str, destination))
            if name != DEADROAD:
                require(block.endswith(b"\n") and sha256(block[:-1]).hexdigest() == qpin, "Q21 block identity")
            require(v[b"enemy"] == expected.encode(), "unverified direction")


def _legs(edges):
    departures = []
    for ref in (3345, 3347):
        e = edges[ref]
        require(e.ref == ref and not e.condition and e.source[0] == STANDS[2][0][0]
                and e.destination == edges[3344].source == (200, 229, 988), "invalid first transfer")
        departures.append((STANDS[2][0], e.source, ref, e.destination))
    return [*departures, (edges[3345].destination, STANDS[3][0], None, None)]


def _measure(root, sources):
    rows, actors, _, edges, _ = sources
    _check_files(root, rows)
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "mapset identity")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    # The front of the CREATE row at (16,18) is blocked. Measure the
    # adjacent stand to the west, with the observer looking east.
    require(not grids[3413].point((16, 19)) and (16, 18) in grids[3413].blocked
            and (158, 1005) in grids[200].blocked, "changed approach occupancy")
    return [base._sample(grids[leg[0][0]], leg) for leg in _legs(edges)]


def _collect(samples, sources):
    _, actors, sites, edges, entrance = sources
    require(digest(samples) == SAMPLE_HASH, "service stand measurements")
    legs = _legs(edges)
    segments = [dict(start=list(a), end=list(b), placement=ref, landing=list(p) if p else None)
                for a, b, ref, p in legs]
    start, facing_start = STANDS[2]
    stand, facing = STANDS[3]
    routes = []
    for i in (0, 1):
        a, b = legs[i], legs[-1]
        require(a[3] == b[0] and b[1] == stand, "broken approach")
        values = [samples[i], samples[-1]]
        steps, axis = ([v[j][0] for v in values] for j in (0, 1))
        require(all(0 < n <= m for n, m in zip(steps, axis, strict=True)), "invalid distance")
        routes.append(dict(from_site=2, to_site=3, start=list(start), stand=list(stand),
                           origin_floor=start[0], end_floor=stand[0], facing_start=facing_start, facing=facing,
                           complete=True, steps=sum(steps), cardinal_steps=sum(axis), segment_steps=steps,
                           segment_cardinal=axis, segment_ids=[i, 2], placements=[a[2]],
                           walk_sha256=digest([2, 3, [a, b], values])))
    return dict(schema="stoneage.quest.request-ruri-walk.r1", quest21_blob=REPORTS["21"],
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), STANDS]),
                mapset_sha256=base.walk.MAPSET, sites=sites, samples=samples, segments=segments,
                routes=routes[:1], alternate_approach=routes[1], ingress=entrance,
                summary=dict(steps=routes[0]["steps"], cardinal_steps=routes[0]["cardinal_steps"],
                             alternate_steps=routes[1]["steps"], service_stand=list(stand),
                             inbound_ordinary=entrance["incoming_ordinary"], inbound_timed=entrance["incoming_timed"]),
                limits=dict(dialogue=False, service_used=False, reached_21015=False, actual_presence=False,
                            combat=False, payment=False, live_travel=False, player_write=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "service approach receipt")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
