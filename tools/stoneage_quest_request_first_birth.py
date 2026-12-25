"""Static approaches from birth references 3 and 4 to the first Q28 stand.

Both field arrivals are in the northern region. The two return-trigger
landings on each approach require a walk before another transfer.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_first_walk as first
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_jaruga_return as field
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-FIRST-BIRTH-20261226.json"
BLOB = "f71df5de13d77fdd4d12777b3b5160c5f950d9e9"
SAMPLE_HASH = "41470fac8d5482a1a47dbcdbce1469231ba8108cafbd944c237457f8dd83f00e"
REFS = {3: (4257, 1071, 1105, 4340), 4: (4303, 1089, 1105, 4340)}
MAPS = {
    3006: ("jyaruga/jaja/3006", 40, 30, (0, 0, 39, 29),
           "cb5c211b3ff924a6a7322d27667a5b734bf9a5ca746e1a5f02244859a5b9375b"),
    4006: ("jyaruga/karutana/4006", 30, 40, (0, 0, 29, 39),
           "4c9e9f0e141ca89736bf2a1a1336671c1f582b79f48cbd3d2560e873a693d666"),
    4000: ("jyaruga/karutana/karutana", 150, 150, (0, 0, 149, 149),
           "2982d3a725a535e83070f43fe6faeb2523a514652e5d10d87d839a1419e70929"),
    3000: field.MAPS[3000], 200: field.MAPS[200], 3100: first.MAPS[3100], 3110: first.MAPS[3110],
}
CENTERS = {**field.CENTERS, ("my/tiancai/transfer.create", 3): (69, 57),
           ("sa60/newbie/newbie.create", 3): (86, 61)}
CLOCK = {4267: "M", 4270: "A", 4306: "M", 4309: "A"}
ALTERNATES = {1871: (20601, 10, 59), 1890: (20701, 0, 24), 3344: (3413, 10, 16)}


def _occupancy(rows):
    actors, short = defaultdict(list), set()
    for key, r in rows.items():
        if r[5] not in MAPS:
            continue
        box, center = r[7:9]
        require(r[9] == 1, "multiple placements")
        if not box and not center:
            require(key in CENTERS and r[5] == {2: 3000, 3: 4000}[key[1]], "unresolved center")
            short.add(key)
            xy = CENTERS[key]
        else:
            require((box and not center and box[:2] == box[2:]) or
                    (center and not box and center[2:] == [1, 1]), "placement extent")
            xy = (box or center)[:2]
        actors[r[5], *xy].append(key)
    require(short == CENTERS.keys() and len(actors) == 280 and actors.get((200, 479, 507)) == [field.GUARD],
            "missing footprint or field guard")
    return actors


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = _occupancy(rows)
    ordinary, timed = home.access._classic()
    links = [e for e in ordinary + home.access._extension() + timed if e.source[0] in MAPS]
    edges = {e.ref: e for e in links}
    triggers = {p for p, keys in actors.items() if any(rows[k][11] == "npcgen_warp" for k in keys)}
    require(len(links) == len(edges) == len(triggers) == 131 and {e.source for e in links} == triggers
            and {e.ref for e in links if e.condition} == CLOCK.keys(), "trigger coverage")
    for ref, e in edges.items():
        owners = actors[e.source]
        require(len(owners) == 1 + (ref in ALTERNATES) and all(rows[k][11] == "npcgen_warp" for k in owners),
                "ambiguous trigger")
    for ref, reverse in ((4257, 4256), (4303, 4302), (4340, 4341)):
        require(edges[ref].destination == edges[reverse].source and edges[ref].source == edges[reverse].destination,
                "unmatched reverse trigger")
    history = _load(home.BASE, home.PIN)["result"]
    require(history["temporary_saves_only"] and not history["native_execution_verified"], "birth scope")
    for birth, refs in REFS.items():
        trips = [r for r in history["trips"] if r["birth"] == birth]
        e = edges[refs[0]]
        # Only the first exit is common to these two historical trips and this approach.
        require(len(trips) == 2 and {r["reverse_order"] for r in trips} == {True, False}
                and all(tuple(r["start"]) == home.STARTS[birth-1] and r["crossings"][0][1:] ==
                        [list(e.source), list(e.destination)] for r in trips)
                and home.STARTS[birth-1] not in actors and edges[refs[1]].destination not in actors
                and edges[1105].destination not in actors, "birth or occupied landing")
    return rows, actors, edges


def _check_files(root, sources):
    rows, actors, edges = sources
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {}
    for ref, edge in edges.items():
        for i, key in enumerate(actors[edge.source]):
            dest = ALTERNATES[ref] if i else edge.destination
            suffix = "|" + CLOCK[ref] if ref in CLOCK else ""
            targets[key] = ("npcgen_warp|" + "|".join(map(str, dest)) + suffix).encode()
    targets[first.EVENT, 0] = b"changeevent|file:jaruga/event/event01_1"
    groups = defaultdict(list)
    for key in (*targets, *CENTERS, field.GUARD):
        groups[key[0]].append(key)
    for name, keys in groups.items():
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        for key in keys:
            row, entries = rows[key], blocks[key[1]]
            v = dict(entries)
            require(len(v) == len(entries) and int(v[b"floorid"]) == row[5] and v[b"createnum"] == b"1"
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "block identity")
            if key in CENTERS or key == field.GUARD:
                require(b"borncorner" not in v and tuple(map(int, v[b"borncenter"].split(b","))) ==
                        CENTERS.get(key, (479, 507, 1, 1)), "center coordinates")
            else:
                require(v[b"time"] == b"0" and list(map(int, v[b"borncorner"].split(b","))) == row[7]
                        and v[b"enemy"] == targets[key], "trigger or station mismatch")


def _plans(edges):
    plans = {}
    for birth, refs in REFS.items():
        start, legs = home.STARTS[birth-1], []
        for ref in refs:
            e = edges[ref]
            require(e.ref == ref and not e.condition and start[0] == e.source[0] and start != e.source,
                    "broken or repeated transfer")
            legs.append((start, e.source, ref, e.destination))
            start = e.destination
        require(start == (3110, 15, 21), "wrong indoor arrival")
        plans[birth] = [*legs, (start, first.STANDS[1][0], None, None)]
    return plans


def _measure(root, sources):
    _, actors, edges = sources
    _check_files(root, sources)
    profile = home.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == home.walk.MAPSET, "mapset identity")
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in MAPS.items()}
    north = home._fill(grids[200], edges[1071].destination[1:])
    # The western neighbor is also free but belongs to a different component.
    neighbors = [p for p in home._neighbors(edges[1105].source[1:]) if grids[200].free(p)]
    approach = [p for p in neighbors if p in north]
    require(len(north) == field.SAMPLES["regions"]["north_cells"] and edges[1089].destination[1:] in north
            and neighbors == [(479, 92), (481, 92)] and approach == [(481, 92)]
            and (479, 507) in grids[200].blocked,
            "field component mismatch")
    legs = dict.fromkeys(s for plan in _plans(edges).values() for s in plan)
    return dict(north_cells=len(north), north_sha256=digest(sorted(north)), exit_neighbor=list(approach[0]),
                walks=[field.base._sample(grids[s[0][0]], s) for s in legs])


def _collect(samples, sources, previous):
    rows, actors, edges = sources
    require(digest(samples) == SAMPLE_HASH, "birth measurements")
    plans = _plans(edges)
    legs = list(dict.fromkeys(s for plan in plans.values() for s in plan))
    segments = [dict(start=list(a), end=list(b), placement=k, landing=list(p) if p else None)
                for a, b, k, p in legs]
    stand, facing = first.STANDS[1]
    site = previous["sites"][0]
    require(site["stand"] == list(stand) and site["facing"] == facing and stand not in actors
            and actors.get(tuple(site["site"])) == [(first.EVENT, 0)]
            and rows[first.EVENT, 0][4] == site["block_sha256"]
            and previous["routes"][-1]["placements"][-2:] == [1105, 4340], "station identity")
    require(len(segments) == len(samples["walks"]) == 8 and plans[3][-2:] == plans[4][-2:]
            and segments[3:5] == previous["segments"][-2:]
            and digest(samples["walks"][3:5]) == digest(previous["samples"][-1][-2:]), "shared approach")
    routes = []
    for birth, route in plans.items():
        ids = [legs.index(s) for s in route]
        values = [samples["walks"][i] for i in ids]
        steps, axis = ([v[i][0] for v in values] for i in (0, 1))
        require(all(0 < a <= b for a, b in zip(steps, axis, strict=True)), "invalid steps")
        routes.append(dict(birth=birth, start=list(route[0][0]), stand=list(stand), facing=facing,
                           placements=list(REFS[birth]), complete=True, steps=sum(steps), cardinal_steps=sum(axis),
                           segment_steps=steps, segment_cardinal=axis, segment_ids=ids,
                           walk_sha256=digest([birth, route, values])))
    return dict(schema="stoneage.quest.request-first-birth.r1", birth_blob=home.PIN, walk_blob=first.BLOB,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), sorted(CENTERS.items())]),
                mapset_sha256=home.walk.MAPSET, site=site, samples=samples, routes=routes, segments=segments,
                summary=dict(steps=[r["steps"] for r in routes], cardinal_steps=[r["cardinal_steps"] for r in routes],
                             short_centers=len(CENTERS), trigger_cells=len(edges), shared_segments=2),
                limits=dict(initial_balance_verified=False, actual_presence=False, live_travel=False,
                            service_used=False, combat=False, dialogue=False, payment=False, guard_crossed=False,
                            player_write=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources(), first.source_scope())) == digest(report),
            "first birth receipt")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources, first.source_scope())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
