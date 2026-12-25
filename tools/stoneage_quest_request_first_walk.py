"""Two directed static journeys between the two fixed Q28 event01 sites.

Stand coordinates are independent of the origin of a saved game. The
measurements bind server collision data to ordinary ordered placements.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_jaruga_walk as base
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, REPORTS, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-FIRST-WALK-20261226.json"
BLOB = "d77b09d35d0489ae7a4bfe35286f247ed1bd0aa5"
SAMPLE_HASH = "a89846b3b4b7d1c7d1354d0e9e7ae30e576b76a301455d2771a61beb59ef8a8b"
EVENT = "jaruga/event/event.create"
INDOOR = "genout/warp_y2.create"
STANDS = {1: ((3110, 15, 15), 2), 2: ((20105, 15, 20), 2)}
REFS = {(1, 2): (4341, 1109, 1768, 1772, 1776, 1780, 1782),
        (2, 1): (1783, 1781, 1777, 1773, 1769, 1105, 4340)}
MAPS = {
    3110: ("jyaruga/tamtam/3110", 30, 30, (0, 0, 29, 29),
           "283dad516917a730ce0825a43f6bca535a74bb587edb88c5692102fad416eaa8"),
    3100: ("jyaruga/tamtam/tamtam", 120, 120, (0, 0, 119, 119),
           "395fe55398d75026000d2fef9ccec215919a4a18851fc5c7397c00d77b81c79f"),
    200: (*base.MAPS[200][:3], (380, 24, 556, 230), base.MAPS[200][-1]),
    20101: ("jyaruga/dungeon/dan_2-01-01", 50, 70, (0, 0, 49, 69),
            "986256e03899b7d7c897f0e02147c93f905bc452868c78706f8cde9d5c420cb6"),
    20102: ("jyaruga/dungeon/dan_2-01-02", 40, 70, (0, 0, 39, 69),
            "5e29bf22a9c5324ab62bd86717ade1886f5ef058f443ea17434c3adbf5278976"),
    20103: ("jyaruga/dungeon/dan_2-01-03", 50, 50, (0, 0, 49, 49),
            "0bd0aef667d2c3f19d6ca3deceaf5dbbe3ac21f589b1f63007e49ecf33dd3b77"),
    20104: ("jyaruga/dungeon/dan_2-01-04", 40, 40, (0, 0, 39, 39),
            "134099658e0ccd842a9453e48b254ca5e3ccd2dc65a5b3390e0ba7408848e736"),
    20105: ("jyaruga/dungeon/dan_2-01-05", 50, 70, (0, 0, 49, 69),
            "c1122f07ae90dc2a641504bf3db96b829729e001f28c35f3da0acdfd3597b351"),
}


def _sites(rows, actors):
    report = base._report("28")
    scripts = {r["path"]: r["sha256"] for r in report["source_scripts"]}
    result = []
    for n, (stand, facing) in STANDS.items():
        key = EVENT, n-1
        row = rows[key]
        site = stand[0], *base.walk.front_cell(dict(xy=stand[1:], direction=facing), 1)
        require(stand not in actors and actors.get(site) == [key], "occupied stand or wrong target")
        ref, = [r for r in report["source_creates"] if (r["create_path"], r["create_ordinal"]) == key]
        m, = [r for r in report["original_scene_observations"] if r["floor"] == site[0]]
        point, = [p for p in m["source_points"] if (p["source_create_path"], p["source_create_ordinal"]) == key]
        script = f"jaruga/event/event01_{n}"
        require(row[4] == ref["block_sha256"] and row[5] == ref["floor"] == site[0]
                and row[7] == ref["borncorner"] == point["xy"]*2 == list(site[1:])*2
                and row[10] == ref["direction"] == (facing + 4) % 8 and row[11] == "changeevent"
                and row[15][0][0] == ref["script_path"] == script and row[15][0][2] == scripts[script]
                and m["geometry"] == list(MAPS[site[0]][1:3]), "Q28 site mismatch")
        result.append(dict(number=n, key=list(key), stand=list(stand), facing=facing, site=list(site),
                           block_sha256=row[4], script_sha256=scripts[script]))
    return result


def _owner(ref):
    if ref in (4340, 4341):
        return INDOOR, ref-4240
    if ref in (1105, 1109):
        return base.FIELD, ref-1067
    return base.DUNGEON, ref-1730


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    for key, row in rows.items():
        if row[5] not in MAPS:
            continue
        box, center = row[7:9]
        require(row[9] == 1 and ((box and not center and box[:2] == box[2:]) or
                (center and not box and center[2:] == [1, 1])), "unresolved placement")
        actors[(row[5], *(box or center)[:2])].append(key)
    sites = _sites(rows, actors)
    ordinary, timed = base.access._classic()
    ordinary += base.access._extension()
    triggers = {e.source for e in ordinary + timed if e.source[0] in MAPS}
    require(len(triggers) == 95 and triggers == {p for p, keys in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in keys)}, "incomplete trigger census")
    wanted = {ref for ids in REFS.values() for ref in ids}
    records = [e for e in ordinary if e.ref in wanted]
    edges = {e.ref: e for e in records}
    require(len(edges) == len(records) == len(wanted) == 14, "ordinary edge identity")
    selected = {e.source for e in records}
    for ref, edge in edges.items():
        require(actors.get(edge.source) == [_owner(ref)] and rows[_owner(ref)][11] == "npcgen_warp"
                and (edge.destination not in actors or edge.destination in selected)
                and all(base.path._inside(MAPS[p[0]][3], p[1:]) for p in (edge.source, edge.destination)),
                "unexpected owner or landing")
    # These two field crossings land on open cells adjacent to
    # the return triggers. Check both landings independently.
    require({e.ref: e.destination for e in records if e.destination not in actors} ==
            {1109: (200, 481, 92), 1105: (3100, 84, 77)}, "field landing")
    return rows, actors, sites, edges


def _check_files(root, rows, edges):
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {_owner(ref): edge.destination for ref, edge in edges.items()}
    for name in (EVENT, INDOOR, base.FIELD, base.DUNGEON):
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        blocks = list(iter_blocks(root / file))
        indices = (0, 1) if name == EVENT else [i for f, i in targets if f == name]
        for i in indices:
            row, fields = rows[name, i], dict(blocks[i])
            require(len(fields) == len(blocks[i]) and int(fields[b"floorid"]) == row[5]
                    and list(map(int, fields[b"borncorner"].split(b","))) == row[7]
                    and fields[b"createnum"] == b"1" and fields[b"time"] == b"0"
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "fixed placement")
            if name == EVENT:
                require(int(fields[b"dir"]) == row[10], "event direction")
                expected = "changeevent|file:" + row[15][0][0]
            else:
                expected = "npcgen_warp|" + "|".join(map(str, targets[name, i]))
            require(fields[b"enemy"] == expected.encode(), "wrong target")


def _legs(pair, refs, edges):
    start = STANDS[pair[0]][0]
    legs = []
    for ref in refs:
        require(ref in edges and edges[ref].ref == ref and not edges[ref].condition, "unselected transfer")
        e = edges[ref]
        require(start[0] == e.source[0] and start != e.source, "discontinuous or repeated trigger")
        legs.append((start, e.source, ref, e.destination))
        start = e.destination
    end = STANDS[pair[1]][0]
    require(start[0] == end[0], "wrong end floor")
    return [*legs, (start, end, None, None)]


def _measure(root, sources):
    rows, actors, _, edges = sources
    _check_files(root, rows, edges)
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "mapset identity")
    grids = {f: base.path._Grid(root, f, profile.images, actors, spec=s) for f, s in MAPS.items()}
    return [[base._sample(grids[leg[0][0]], leg) for leg in _legs(pair, refs, edges)]
            for pair, refs in REFS.items()]


def _collect(samples, sources):
    _, actors, sites, edges = sources
    require(digest(samples) == SAMPLE_HASH, "Q28 route measurements")
    routes, segments = [], []
    for ((a, b), refs), observed in zip(REFS.items(), samples, strict=True):
        legs = _legs((a, b), refs, edges)
        start, facing_start = STANDS[a]
        stand, facing = STANDS[b]
        steps, axis = ([v[i][0] for v in observed] for i in (0, 1))
        require(len(observed) == len(legs) == len(MAPS) and {s[0][0] for s in legs} == MAPS.keys()
                and all(0 < n <= m for n, m in zip(steps, axis, strict=True)), "floor and step counts")
        offset = len(segments)
        segments.extend(dict(start=list(first), end=list(last), placement=ref,
                             landing=list(landing) if landing else None) for first, last, ref, landing in legs)
        routes.append(dict(from_site=a, to_site=b, origin_floor=start[0], end_floor=stand[0],
                           start=list(start), facing_start=facing_start, stand=list(stand), facing=facing,
                           complete=True, steps=sum(steps), cardinal_steps=sum(axis),
                           segment_steps=steps, segment_cardinal=axis, placements=list(refs),
                           segment_ids=list(range(offset, len(segments))), walk_sha256=digest([a, b, legs, observed])))
    first, last = routes
    require(first["start"] == last["stand"] and last["start"] == first["stand"]
            and first["walk_sha256"] != last["walk_sha256"], "round trip identity")
    return dict(schema="stoneage.quest.request-first-walk.r1", quest28_blob=REPORTS["28"],
                sites=sites, routes=routes, samples=samples, mapset_sha256=base.walk.MAPSET, segments=segments,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), STANDS]),
                summary=dict(steps=sum(r["steps"] for r in routes),
                             cardinal_steps=sum(r["cardinal_steps"] for r in routes),
                             placements=len(edges), segments=len(segments), origin_floor=first["origin_floor"],
                             end_floor=last["end_floor"]),
                limits=dict(actual_presence=False, live_travel=False, combat=False, service_used=False,
                            payment=False, dialogue=False, player_write=False, topology_changed=False,
                            full_field_search=False, global_shortest_path=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "Q28 route mismatch")
    return report


def private_check(root):
    sources = _sources()
    return _collect(_measure(Path(root).resolve(), sources), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
