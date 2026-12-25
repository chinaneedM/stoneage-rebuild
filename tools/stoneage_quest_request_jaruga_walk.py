"""Read-only static evidence for the five Q16 stops and their directed links.

The first arrival on 20507 is transit. Only a later visit reaches the middle
handoff stand. Store counts and hashes, never move lists or source payloads.
"""
import argparse
from collections import defaultdict
from pathlib import Path
from hashlib import sha256

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_ingress as ingress
from tools import stoneage_quest_request_postfare as path
from tools import stoneage_quest_request_walk as walk
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import NPC, REPORTS, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-JARUGA-WALK-20261225.json"
BLOB = "cf279d8b2827e33a5ff51a3ec30e0c96336ee73a"
SAMPLE_HASH = "92363d33f36b51eb8385e34f46d541754401d29ffdf95e5ab8dc1f9531c40a9a"
EVENT = "jaruga/event/20501ev.create"
FIELD = "genout/200warp.create"
DUNGEON = "genout/dungeon01.create"
STANDS = {3: ((3300, 59, 75), 2), 1: ((20508, 12, 12), 0), 2: ((20507, 31, 29), 2)}
# Separate CREATE records in each direction. Neither ingress nor return
# uses the reverse of the field placement from the other direction.
TO_ONE = (1868, 1864, 1862, 1858, 1854, 1850, 1844)
REFS = {(3, 1): (1121, 1840, 1842, 1848, 1852, 1856, 1860, 1866, *TO_ONE),
        (1, 2): (1845, 1851, 1855, 1859, 1863, 1865, 1869),
        (2, 1): TO_ONE, (1, 3): (1870, 1119)}
PINS = (
    "f5cf6df50790537c8262e994e768b818d86d72c70fb9a0a77b73d729d2127aae",
    "ff4e34f4db39f50e17672f2d5dba00fbf52b22de79be7f3d64ee1b181673ef9b",
    "c29cf9567b30fe6be02f6ae46ccb0be4b73bd1091f71ea127021e5947da89784",
    "60462454a54a2644ce870668971ad3600f626f6a156d156b1002617df1d308d1",
    "77360a820a90af7c6af1a164dda131bcc008f42e75235e4dc3a820a535e46339",
    "e9277e45f5fd2791e0ddb68bd4d088e69ea69dbb9e7a1b8f131cb0089a00f680",
    "f3fd976db32b227d05b8242f3f14b9a9456b6d689730cd5abbbe957bb0f730d6",
    "19d0ee3d6044fee57f51004b26b90d405d728f1e39dc09605989b5f76db9feb4",
)
MAPS = {
    3300: ("jyaruga/ururi/ururi", 120, 120, (0, 0, 119, 119),
           "2f0751a12a7ba234126b45e0f97c918005a491b3a317a0a5bba77d553afc9aae"),
    200: (*path.MAPS[200][:3], (320, 690, 615, 925), path.MAPS[200][-1]),
    **{20500+n: (f"jyaruga/dungeon/dan_2-05-0{n}", size, size, (0, 0, size-1, size-1), pin)
       for n, (size, pin) in enumerate(zip((60,)*7 + (25,), PINS, strict=True), 1)},
}


def _sites(rows, actors):
    q = _report("16")
    scripts = {s["path"]: s["sha256"] for s in q["source_event_blocks"]}
    sites = []
    for n, (pos, facing) in STANDS.items():
        key = EVENT, n-1
        row = rows[key]
        ref, = [r for r in q["source_creates"] if r["ordinal"] == n-1]
        script = f"jaruga/event/20501ev{n}"
        xy = walk.front_cell(dict(xy=pos[1:], direction=facing), 1)
        # Q16 excludes the terminal LF retained by the NPC census.
        require(row[2:4] == [ref["source_offset_start"], ref["source_offset_end_exclusive"] + 1]
                and row[5] == ref["floor"] == pos[0]
                and row[7] == ref["borncorner"] == list(xy)*2 and row[11] == ref["function"] == "changeevent"
                and row[15][0][0] == ref["script_ref"] == script and row[15][0][2] == scripts[script]
                and row[10] == ref["direction"] == (facing + 4) % 8, "Q16 source or facing mismatch")
        target = (pos[0], *xy)
        require(actors.get(target) == [key] and pos not in actors, "occupied stand or wrong owner")
        sites.append(dict(number=n, key=list(key), site=list(target), stand=list(pos), facing=facing,
                          block_sha256=row[4], q16_block_sha256=ref["original_block_sha256"],
                          script_sha256=scripts[script]))
    return sites


def _owner(ref):
    return (FIELD, ref-1067) if ref in (1119, 1121) else (DUNGEON, ref-1730)


def _sources():
    rows = indexed(read(NPC)["create_rows"])
    actors = defaultdict(list)
    for key, row in rows.items():
        if row[5] not in MAPS:
            continue
        box, center = row[7:9]
        require(row[9] == 1 and ((box and not center and box[:2] == box[2:]) or
                (center and not box and center[2:] == [1, 1])), "unresolved footprint")
        actors[(row[5], *(box or center)[:2])].append(key)
    sites = _sites(rows, actors)
    ordinary, timed = access._classic()
    ordinary += access._extension()
    triggers = {e.source for e in ordinary + timed if e.source[0] in MAPS}
    require(len(triggers) == 103 and triggers == {p for p, keys in actors.items()
            if any(rows[k][11] == "npcgen_warp" for k in keys)}
            and all(all(rows[k][11] == "npcgen_warp" for k in actors[p]) for p in triggers),
            "trigger coverage")
    refs = {ref for ids in REFS.values() for ref in ids}
    # Seven of the arrivals also trigger a possible reverse transfer.
    # Include their real CREATE records in the partition census only.
    selected = [e for e in ordinary if e.ref in refs or 20501 <= e.source[0] <= 20507]
    edges = {e.ref: e for e in selected}
    require(len(edges) == len(selected) == 31 and len(refs) == 24 and refs <= edges.keys()
            and set(edges) - refs == {1841, 1843, 1849, 1853, 1857, 1861, 1867}, "ordinary edge set")
    for ref, edge in edges.items():
        owners = [_owner(ref), _owner(1846)] if ref == 1844 else [_owner(ref)]
        require(not edge.condition and actors.get(edge.source) == owners
                and (edge.destination in triggers or edge.destination not in actors)
                and all(path._inside(MAPS[p[0]][3], p[1:]) for p in (edge.source, edge.destination)),
                "unexpected owner, destination or out-of-bounds endpoint")
    require(edges[1844].destination == (20508, 7, 24) and edges[1845].destination == edges[1844].source
            and edges[1870].destination == edges[1840].source, "directed entrance")
    return rows, actors, sites, edges


def _check_files(root, rows, edges):
    pins = {r[0]: (r[1], r[2]) for r in read(NPC)["source_files"]}
    targets = {_owner(ref): edge.destination for ref, edge in edges.items()}
    targets[_owner(1846)] = (20508, 8, 24)
    q16 = {r["ordinal"]: r for r in _report("16")["source_creates"]}
    for name in (FIELD, DUNGEON, EVENT):
        file = "data/npc/" + name
        raw = checked(root, file, pins[name])
        sections = list(iter_blocks(root / file))
        indices = range(3) if name == EVENT else [i for f, i in targets if f == name]
        for i in indices:
            row, fields = rows[name, i], dict(sections[i])
            require(len(fields) == len(sections[i]) and int(fields[b"floorid"]) == row[5]
                    and list(map(int, fields[b"borncorner"].split(b","))) == row[7]
                    and fields[b"createnum"] == b"1" and fields[b"time"] == b"0", "fixed placement")
            if name == EVENT:
                block = raw[row[2]:row[3]]
                require(int(fields[b"dir"]) == row[10] and block.endswith(b"\n")
                        and sha256(block).hexdigest() == row[4]
                        and sha256(block[:-1]).hexdigest() == q16[i]["original_block_sha256"],
                        "owner direction or block identity")
                expected = "changeevent|file:" + row[15][0][0]
            else:
                expected = "npcgen_warp|" + "|".join(map(str, targets[name, i]))
            require(fields[b"enemy"] == expected.encode(), "target mismatch")


def _legs(pair, refs, edges):
    start = STANDS[pair[0]][0]
    legs = []
    for ref in refs:
        require(ref in edges and not edges[ref].condition, "unselected edge")
        e = edges[ref]
        require(start[0] == e.source[0] and start != e.source, "discontinuous or repeated trigger")
        legs.append((start, e.source, ref, e.destination))
        start = e.destination
    end = STANDS[pair[1]][0]
    require(start[0] == end[0], "wrong arrival floor")
    return [*legs, (start, end, None, None)]


def _partitions(grids, edges):
    # Diagonals must have two free side cells. A cardinal flood therefore
    # suffices to distinguish disconnected regions on the six paired floors.
    result = []
    for floor in range(20501, 20508):
        grid = grids[floor]
        groups = []
        for edge in sorted((e for e in edges.values() if e.source[0] == floor), key=lambda e: e.ref):
            point = edge.source[1:]
            neighbors = {q for q in home._neighbors(point) if grid.free(q)}
            require(point in grid.blocked and grid.point(point) and neighbors, "inaccessible trigger")
            for region, refs in groups:
                if neighbors <= region:
                    refs.append(edge.ref)
                    break
            else:
                region = home._fill(grid, min(neighbors))
                require(neighbors <= region and all(region.isdisjoint(x) for x, _ in groups),
                        "trigger spans multiple components")
                groups.append((region, [edge.ref]))
        require(len(groups) == (1 if floor == 20507 else 2), "changed transit partition")
        result.append(dict(floor=floor, groups=[dict(cells=len(c), placements=refs,
                                                      cells_sha256=digest(sorted(c))) for c, refs in groups]))
    return result


def _sample(grid, leg):
    start, end, ref, landing = leg
    first, last = start[1:], end[1:]
    require((first in grid.blocked or grid.free(first)) and
            (last in grid.blocked if ref is not None else grid.free(last)), "invalid occupancy")
    # The shared finder reserves the goal; only reserve a stand after
    # checking its base collision and all CREATE footprints.
    if ref is None:
        grid.blocked.add(last)
    try:
        return ingress._sample(grid, dict(start=start, trigger=end, placement=ref, landing=landing))
    finally:
        if ref is None:
            grid.blocked.remove(last)


def _measure(root, actors, edges):
    profile = path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == walk.MAPSET, "mapset identity")
    grids = {f: path._Grid(root, f, profile.images, actors, spec=s) for f, s in MAPS.items()}
    samples = {}
    for pair, refs in REFS.items():
        for leg in _legs(pair, refs, edges):
            if leg not in samples:
                samples[leg] = _sample(grids[leg[0][0]], leg)
    return dict(walks=list(samples.values()), partitions=_partitions(grids, edges))


def _collect(samples, sources):
    _, actors, sites, edges = sources
    require(digest(samples) == SAMPLE_HASH, "Q16 static measurements")
    plans = {pair: _legs(pair, refs, edges) for pair, refs in REFS.items()}
    legs = list(dict.fromkeys(s for route in plans.values() for s in route))
    values = dict(zip(legs, samples["walks"], strict=True))
    component = {ref: (r["floor"], i) for r in samples["partitions"]
                 for i, group in enumerate(r["groups"]) for ref in group["placements"]}
    require(component[1841] != component[1844] and component[1867] == component[1868],
            "unexpected direct entry or missing turnaround")
    portals = {e.source: e.ref for e in edges.values()}
    routes = []
    for (a, b), route in plans.items():
        for start, end, ref, _ in route:
            if start[0] in range(20501, 20508) and start in portals and ref is not None:
                require(component[portals[start]] == component[ref], "crossed disconnected regions")
        observed = [values[s] for s in route]
        steps, axis = ([v[i][0] for v in observed] for i in (0, 1))
        require(all(0 < n <= m for n, m in zip(steps, axis, strict=True)), "directional distances")
        routes.append(dict(from_site=a, to_site=b, start=list(STANDS[a][0]), facing_start=STANDS[a][1],
                           stand=list(STANDS[b][0]), facing=STANDS[b][1], complete=True,
                           steps=sum(steps), cardinal_steps=sum(axis), segment_steps=steps, segment_cardinal=axis,
                           placements=list(REFS[a, b]), segment_ids=[legs.index(s) for s in route],
                           walk_sha256=digest([a, b, route, observed])))
    require(all((r["stand"], r["facing"]) == (s["start"], s["facing_start"])
                for r, s in zip(routes, [*routes[1:], routes[0]], strict=True)), "broken round trip")
    return dict(schema="stoneage.quest.request-jaruga-walk.r1", quest16_blob=REPORTS["16"],
                sites=sites, routes=routes, samples=samples, mapset_sha256=walk.MAPSET,
                inputs_sha256=digest([MAPS, sorted(actors.items()), sorted(edges.items()), STANDS]),
                segments=[dict(start=list(start), end=list(end), placement=ref,
                               landing=list(landing) if landing else None) for start, end, ref, landing in legs],
                ordered_entrance=dict(selected=1844, excluded=1846, landing=list(edges[1844].destination)),
                summary=dict(steps=sum(r["steps"] for r in routes),
                             cardinal_steps=sum(r["cardinal_steps"] for r in routes),
                             placements=sum(len(r["placements"]) for r in routes),
                             unique_placements=len({ref for refs in REFS.values() for ref in refs}),
                             unique_segments=len(legs),
                             segments=sum(len(v) for v in plans.values())),
                limits=dict(actual_presence=False, middle_handoff_on_first_pass=False, dialogue=False,
                            live_travel=False, combat=False, payment=False, player_write=False,
                            global_shortest_path=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    require(digest(_collect(report["samples"], _sources())) == digest(report), "Q16 route mismatch")
    return report


def private_check(root):
    root = Path(root).resolve()
    sources = _sources()
    rows, actors, _, edges = sources
    _check_files(root, rows, edges)
    return _collect(_measure(root, actors, edges), sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
