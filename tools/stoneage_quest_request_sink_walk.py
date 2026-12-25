"""Static prefixes for event 40. The three stations remain separate trials.

The last sixteen steps on floor 40 reuse the pinned client observation.
The server measurements stop at its landing. No dialogue, fee, relocation,
combat or movement in a running world is attempted or inferred.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_fare_approach as fare
from tools import stoneage_quest_request_ingress as ingress
from tools import stoneage_quest_request_jaruga_walk as base
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-SINK-WALK-20261226.json"
BLOB = "864c5ad9e80a46529c1d578851dd6cda5e211d5a"
SAMPLE_HASH = "403fa3eb6c63231bce0998e88f3a6ebbf828fbe60ba0be361108fdb3b5a2541e"
EVENT = "giiru/event/sink/sink.create"
ORDINAL = {7: 12, 1: 1, 2: 2}
STANDS = {7: ((5106, 26, 16), 0), 1: ((20309, 46, 46), 0), 2: ((30016, 26, 31), 0)}
STOPS = {7: ((40, 12, 17), 4), 1: ((20309, 43, 47), 4)}
GUARDS = {1: ("200/sb_fusi.create", 2), 2: ("300/sb_sinku.create", 2)}
# The two appearances of floor 300 are in disjoint free-cell components.
REFS = {(7, 1): (3905, 3878, 3929, 3922, 3919, 3925, 3863, 2144, 2183), (1, 2): ()}
APPROACHES = {1814: (1, (20309, 43, 49)), 2017: (2, (30016, 26, 67)),
              "corridor/2944": (2, (30016, 26, 67))}
MAPS = {
    5106: ("giiru/north/hause_5106", 30, 50, (0, 0, 29, 49),
           "c51fffe810deb20f63b1dc3f9fdd64a52d55bbcae3cea69aa87640ccd62a840e"),
    5100: ("giiru/north/dana", 90, 90, (0, 0, 89, 89),
           "3653c84880de961263bc70149929749c45557ed653dca46fb0fb144c08272d65"),
    30105: ("giiru/dungeon/dun_3-01-05", 30, 30, (0, 0, 29, 29),
            "6bde6ced9b1df1af577be6e8cf350b91a7534db1a0600b12b9ce9985c266cf05"),
    30103: ("giiru/dungeon/dun_3-01-03", 70, 70, (0, 0, 69, 69),
            "07a33372e9d06016b424c5db1c115380e3831b5581daec4d7e1c23f8dfed0fb7"),
    30104: ("giiru/dungeon/dun_3-01-04", 50, 50, (0, 0, 49, 49),
            "dd4f39546ab56bc08e5029c784b2f0f40b58c2ebe2ba085ecca92d015da47971"),
    20309: ("jyaruga/dungeon/dan_2-03-09", 120, 140, (0, 0, 119, 139),
            "66bd2a11e0be8d1fd64523372fa3f13a017dc842d871b54cb1454a784ccbfb4c"),
    30016: ("giiru/dungeon/dan_3-00-16", 50, 100, (0, 0, 49, 99),
            "a9bce879ed63264931b3304e081c2fca28b12cc5bd85d4ef166b44d639a5a134"),
    **{f: (name, w, h, (0, 0, w-1, h-1), pin) for name, f, w, h, pin in ingress.MAPS[-3:]},
}


def _reachability(ordinary, timed):
    require(len(ordinary) == 2814 and len(timed) == 14 and all(not e.condition for e in ordinary)
            and all(e.condition for e in timed), "ordered topology")
    profiles = []
    for start, target in ((10204, 5106), (2000, 5106), (5106, 20309), (20309, 30016), (5106, 30016)):
        scopes = []
        for extra in ([], timed):
            reachable = base.home._reachable(ordinary + extra, start)
            require(target not in reachable, "new candidate connection")
            scopes.append(dict(timed_edges=len(extra), floors=len(reachable), sha256=digest(sorted(reachable))))
        profiles.append(dict(origin_floor=start, target_floor=target, connected=False, profiles=scopes))
    return profiles


def _facing(pos, d):
    return (pos[0], *base.walk.front_cell(dict(xy=pos[1:], direction=d), 1))


def _sites(rows, actors):
    result = []
    for n, (pos, facing) in STANDS.items():
        key = EVENT, ORDINAL[n]
        row, site = rows[key], _facing(pos, facing)
        require(pos not in actors and actors.get(site) == [key] and row[10:12] == [4, "changeevent"]
                and row[15][0][0] == f"giiru/event/sink/sink{n:02d}", "station binding")
        result.append(dict(number=n, key=list(key), site=list(site), stand=list(pos), facing=facing,
                           block_sha256=row[4], script_sha256=row[15][0][2]))
    for n, key in GUARDS.items():
        row = rows[key]
        require(row[8] == ([43, 48, 1, 1] if n == 1 else [26, 66, 1, 1]) and
                row[11] == ("sb_fusi" if n == 1 else "sb_hpa")
                and actors.get((row[5], *row[8][:2])) == [key], "guard binding")
    return result


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    for key, row in rows.items():
        if row[5] not in MAPS:
            continue
        box, center = row[7:9]
        require(row[9] == 1 and ((box and not center and box[:2] == box[2:]) or
                (center and not box and center[2:] == [1, 1])), "unbounded occupancy")
        actors[(row[5], *(box or center)[:2])].append(key)
    sites = _sites(rows, actors)
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    profiles = _reachability(ordinary, timed)
    # Placement 2183 is also used by an unrelated 31706 record in
    # the base geometry. Identify the admitted extension by its floor.
    local = [e for e in ordinary if e.source[0] in MAPS or e.destination[0] in (20309, 30016)]
    edges = {e.ref: e for e in local}
    require(len(edges) == len(local) and edges[2183].source == (31301, 10, 103)
            and edges[2183].destination == (40, 12, 1), "ambiguous floor-40 transfer")
    triggers = {e.source for e in ordinary + timed if e.source[0] in MAPS}
    require(len(triggers) == 85 and triggers == {p for p, keys in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in keys)}, "unmapped trigger")
    require({e.ref for e in ordinary + timed if e.destination[0] == 20309} == {1806, 1810, 1814, 1818}
            and {e.ref for e in ordinary + timed if e.destination[0] == 30016} ==
            {2017, 2026, 2027, "corridor/2944"}, "changed arrival coverage")
    for ref in (*REFS[7, 1], 2026, 2027):
        edge = edges[ref]
        require(len(actors[edge.source]) == 1 and rows[actors[edge.source][0]][11] == "npcgen_warp"
                and all(rows[k][11] == "npcgen_warp" for k in actors.get(edge.destination, ())),
                "mixed or occupied trigger")
    for ref, (n, pos) in APPROACHES.items():
        require(edges[ref].destination[0] == pos[0] and pos not in actors
                and actors.get(_facing(pos, 0)) == [GUARDS[n]], "wrong independent arrival")
    require(actors.get(_facing(*STOPS[1])) == [GUARDS[1]] and STOPS[1][0] not in actors, "inner guard")
    return rows, actors, sites, edges, profiles


def _check_files(root, sources):
    rows, actors, _, edges, _ = sources
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {actors[edges[ref].source][0]: edges[ref].destination for ref in (*REFS[7, 1], 2026, 2027)}
    groups = defaultdict(list)
    for name, i in (*targets, *GUARDS.values(), *((EVENT, j) for j in ORDINAL.values())):
        groups[name].append(i)
    for name, indices in groups.items():
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for i in indices:
            key = name, i
            row, fields = rows[key], dict(blocks[i])
            require(len(fields) == len(blocks[i]) and int(fields[b"floorid"]) == row[5]
                    and fields[b"createnum"] == b"1" and sha256(raw[row[2]:row[3]]).hexdigest() == row[4],
                    "CREATE owner")
            if key in GUARDS.values():
                require(list(map(int, fields[b"borncenter"].split(b","))) == row[8]
                        and (b"time" not in fields if key == GUARDS[1] else fields[b"time"] == b"60000"),
                        "guard center or time")
                continue
            require(fields[b"time"] == b"0" and list(map(int, fields[b"borncorner"].split(b","))) == row[7],
                    "fixed trigger")
            if name == EVENT:
                require(int(fields[b"dir"]) == row[10], "station direction")
                expected = "changeevent|file:" + row[15][0][0]
            else:
                expected = "npcgen_warp|" + "|".join(map(str, targets[key]))
            require(fields[b"enemy"] == expected.encode(), "target mismatch")


def _legs(edges):
    start = STANDS[7][0]
    legs = []
    for ref in REFS[7, 1]:
        e = edges[ref]
        require(e.ref == ref and not e.condition and e.source[0] == start[0] and start != e.source,
                "interrupted approach")
        legs.append((start, e.source, ref, e.destination))
        start = e.destination
    require(start == (40, 12, 1), "wrong final landing")
    legs.append((STANDS[1][0], STOPS[1][0], None, None))
    legs.extend((edges[ref].destination, pos, None, None) for ref, (_, pos) in APPROACHES.items())
    return legs


def _partitions(grids, edges):
    # The shared search requires both orthogonal sides of each diagonal.
    # A four-neighbor flood therefore establishes the same connectivity.
    field = grids[300]
    north, south = (base.home._fill(field, p) for p in (edges[3878].destination[1:], (433, 250)))
    require(north.isdisjoint(south) and (451, 223) in north and (262, 416) in south
            and edges[3925].destination == (300, 434, 250), "field component drift")
    records = []
    for n, arrival, guard in ((1, (43, 49), (43, 48)), (2, (26, 67), (26, 66))):
        (floor, x, y), _ = STANDS[n]
        grid = grids[floor]
        near, far = base.home._fill(grid, (x, y)), base.home._fill(grid, arrival)
        site = _facing(*STANDS[n])[1:]
        neighbors = {(site[0]+dx, site[1]+dy) for dx, dy in base.walk.DIRECTIONS
                     if grid.free((site[0]+dx, site[1]+dy))}
        require(neighbors <= near and near.isdisjoint(far) and guard in grid.blocked and grid.point(guard)
                and (n != 1 or STOPS[1][0][1:] in near), "station or guard split")
        incoming = [e for e in edges.values() if e.destination[0] == floor]
        for e in incoming:
            p = e.destination[1:]
            adjacent = {q for q in base.home._neighbors(p) if grid.free(q)}
            require(p not in near and not adjacent & near, "unaccounted access to station")
            if e.ref in APPROACHES:
                require((p in far or p in grid.blocked) and adjacent and adjacent <= far,
                        "wrong side of guard")
        exits = [e for e in edges.values() if e.source[0] == floor and
                 near.intersection(base.home._neighbors(e.source[1:]))]
        require({e.ref for e in exits} == (set() if n == 1 else {2026, 2027})
                and all(e.destination == (30016, 26, 70) and e.destination[1:] in far for e in exits),
                "changed local escape")
        records.append(dict(station=n, adjacent_stands=len(neighbors), station_cells=len(near),
                            arrival_cells=len(far), guard_key=list(GUARDS[n]), guard=[floor, *guard],
                            explicit_time=None if n == 1 else 60000, arrival_refs=[e.ref for e in incoming],
                            outgoing_refs=[e.ref for e in exits], cells_sha256=digest([sorted(near), sorted(far)])))
    return dict(field_cells=[len(north), len(south)], field_sha256=digest([sorted(north), sorted(south)]),
                station_partitions=records)


def _measure(root, sources):
    _check_files(root, sources)
    _, actors, _, edges, _ = sources
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "mapset identity")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    return dict(partitions=_partitions(grids, edges),
                walks=[base._sample(grids[s[0][0]], s) for s in _legs(edges)])


def _fare_segment():
    previous = fare.source_scope()
    row, = [x for x in previous["approaches"] if x["ingress"] == 2183]
    require(row["start"] == [40, 12, 1] and (tuple(row["stand"]), row["facing"]) == STOPS[7]
            and row["site"] == list(_facing(*STOPS[7])) and row["steps"] == 16
            and not previous["limits"]["server_collision_verified"], "client approach drift")
    return row


def _collect(samples, sources, client):
    require(digest(samples) == SAMPLE_HASH, "sink approach measurements")
    _, actors, sites, edges, profiles = sources
    legs = _legs(edges)
    require(len(samples["walks"]) == len(legs) == 13 and client == _fare_segment(), "approach coverage")
    segments = [dict(start=list(a), end=list(b), placement=ref, landing=list(p) if p else None,
                     source="server") for a, b, ref, p in legs]
    segments.append(dict(start=client["start"], end=client["stand"], placement=None, landing=None,
                         source="prior_client_observation"))
    values = [*samples["walks"], [(client["steps"], client["walk_sha256"]),
                                  (client["cardinal_steps"], client["cardinal_sha256"])]]
    routes = []
    for (a, b), refs in REFS.items():
        ids = [*range(9), 13] if a == 7 else [9]
        records = [segments[i] for i in ids]
        observed = [values[i] for i in ids]
        steps, axis = ([v[j][0] for v in observed] for j in (0, 1))
        start, facing_start = STANDS[a]
        end, facing = STOPS[a]
        require(all(prev["landing"] == nxt["start"] for prev, nxt in zip(records, records[1:]))
                and records[0]["start"] == list(start) and records[-1]["end"] == list(end)
                and end != STANDS[b][0] and all(0 < x <= y for x, y in zip(steps, axis, strict=True)),
                "broken or incorrectly completed prefix")
        routes.append(dict(from_site=a, to_site=b, start=list(start), stand=list(end), complete=False,
                           facing_start=facing_start, facing=facing, placements=list(refs), segment_ids=ids,
                           steps=sum(steps), cardinal_steps=sum(axis), segment_steps=steps, segment_cardinal=axis,
                           walk_sha256=digest([a, b, records, observed])))
    approaches = []
    for i, (ref, (n, pos)) in enumerate(APPROACHES.items(), 10):
        approaches.append(dict(arrival=ref, target_site=n, start=segments[i]["start"], stand=list(pos),
                               facing=0, complete=False, segment_id=i, steps=values[i][0][0],
                               cardinal_steps=values[i][1][0], walk_sha256=values[i][0][1]))
    return dict(schema="stoneage.quest.request-sink-walk.r1", mapset_sha256=base.walk.MAPSET,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.values(), key=lambda e: str(e.ref))]),
                routes=routes, sites=sites, independent_approaches=approaches, samples=samples,
                client_approach=client, segments=segments, reachability=profiles,
                summary=dict(prefix_steps=[r["steps"] for r in routes],
                             approach_steps=[r["steps"] for r in approaches], server_segments=len(legs),
                             reused_client_segments=1, complete_connections=0),
                limits=dict(dynamic_occupancy=False, service_used=False, live_travel=False, dialogue=False,
                            combat=False, payment=False, player_write=False, native_relocation=False,
                            complete_route=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    rebuilt = _collect(report["samples"], _sources(), report["client_approach"])
    require(digest(rebuilt) == digest(report), "sink walk receipt")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources, _fare_segment())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
