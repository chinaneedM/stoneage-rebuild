"""Static approaches to two counter-facing positions, with no interaction.

Only four walks are new. Existing pinned approach samples supply the
other segments, including the stop before the occupied cell on 31204.
No state is transferred between a counter and a conversation.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_garuna_walk as base
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

# Positions are two cells in front of the CREATE row, on the approach side.
STANDS = {**base.STANDS, 7: ((31102, 43, 42), 2), 8: ((31002, 43, 21), 2)}
PAIRS = ((1, 8), (8, 1), (4, 7), (7, 4), (7, 3), (7, 6), (8, 3), (8, 6))
# Two walks per shop. The second starts from the same near-side stand.
SAMPLES = {'partitions': [{'approach_cells': 792,
                 'opposite_cells': 11,
                 'adjacent_cells': 5,
                 'components_sha256': 'e95ea8442d15793cb64cf8ecbf7eb2dd5590a8936aed363ee8ae898a8456c730'},
                {'approach_cells': 863,
                 'opposite_cells': 8,
                 'adjacent_cells': 5,
                 'components_sha256': '0f9eb61b50542d939454c6d384ad54a405c3a45e08efd882fcd358ae04355bf1'}],
 'walks': [[(40, '49c95594a8387886345cb9dedaafde996a2194456f52de06c6eff6b2e78876f6'),
            (57, '7ef6a1fefa946ba92154d4ea545e06e6c6131f878b698f15ef54a0ec4d7f83d8')],
           [(40, 'edcafa7166e878b978de04b4a1b2485388bc4036f3d2926b879a50784a0cdbca'),
            (57, '4c3e13426e9a6a403222eb3ab2a25bb54850c0c6242ffcad6a9eef2289708bc4')],
           [(62, '8bfe30abd13a350ce6ee2a950e7187726355854a37041aacde6b3b8d2bb1a893'),
            (73, 'f2a2e5fcf42bb7f8c51a425ee797166b64c4da3562d2e6378b9e3ef0d21f019f')],
           [(62, '0efd5e3964fdddc785c7dc339035900dc847c326d8a69a44540e55ea6d1b6a31'),
            (73, '08d568f28345f0dce2b0326a513dfd9ed5ef32eccbc604cb74f0e78654210e69')]]}
SAMPLE_HASH = "22777197068856f1717e0b87b6bfbe2d7ae315a8865bd39eb9fb875a3dd46c0c"


def _facing():
    """The PC probe used controlled actors on floor 811, with no talk dispatch."""
    from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA
    from tools.stoneage_quest_exchange_sites import _load

    pin = "59249b01090f45d8de661a33378c5ff5d1734002"
    doc = _load(base.walk.FACING, pin)
    result = doc["result"]
    grid = result["grid"]["_NPC_ExChangeManTalked"]
    require(doc["run_id"] == 50592958757 and doc["job_id"] == 156110695254
            and result["exe_sha256"] == EXE_EXPECTED_SHA and result["emulator_only"]
            and not any(result[k] for k in ("dialogue_dispatched", "real_actor_state", "native_process_started"))
            and [(x["distance"], x["cases"], x["disagreement_count"]) for x in grid] ==
            [(1, 512, 0), (2, 512, 0), (3, 512, 0)]
            and grid[1]["counts"] == {"mutual": 8, "refused": 504}
            and grid[2]["counts"] == {"refused": 512}, "exchange facing evidence")
    return dict(blob=pin, controlled_floor=811, two_cell_grid=grid[1]["counts"],
                middle_tile_tested=False, counter_dispatch_verified=False)


def _counters(rows, actors):
    records = []
    for n in (7, 8):
        pos, facing = STANDS[n]
        key = base.EVENT, n-1
        row = rows[key]
        xy = row[7][:2]
        site = row[5], *xy
        require(row[7] == xy * 2 and row[8:12] == [None, 1, 6, "changeevent"] and
                row[15][0][0] == f"giiru/event/garunaev{n}" and actors.get(site) == [key],
                "counter owner")
        mid = site[0], *base.walk.front_cell(dict(xy=xy, direction=row[10]), 1)
        require(pos[0] == site[0] and pos not in actors and mid not in actors
                and base.walk.front_cell(dict(xy=xy, direction=row[10]), 2) == pos[1:]
                and base.walk.front_cell(dict(xy=pos[1:], direction=facing), 2) == tuple(xy),
                "counter facing")
        records.append(dict(number=n, key=list(key), site=list(site), direction=row[10], block_sha256=row[4],
                            stand=list(pos), facing=facing, middle=list(mid), script_sha256=row[15][0][2]))
    return records


def _plans(report):
    routes = {(r["from_site"], r["to_site"]): r["segment_ids"] for r in report["routes"]}
    segments = report["segments"].copy()
    first_new = len(segments)
    plans = {}
    for origin, shop, other, prefix in ((1, 8, 4, (5, 6)), (4, 7, 1, (2, 3))):
        outward, inbound = routes[origin, other], routes[other, origin]
        entry, exit_leg = segments[outward[-2]], segments[inbound[1]]
        pos = list(STANDS[shop][0])
        require(entry["start"] == exit_leg["end"] == segments[outward[-3]]["landing"]
                and entry["start"][0] == pos[0] and inbound[1] == routes[prefix][1],
                "counter approach seam")
        n = len(segments)
        segments.extend([dict(start=entry["start"], end=pos, placement=None, landing=None),
                         {**exit_leg, "start": pos}])
        plans[origin, shop] = outward[:-2] + [n]
        plans[shop, origin] = [n+1] + inbound[2:]
        for target in (3, 6):
            plans[shop, target] = [n+1] + routes[prefix][2:]
    return segments, plans, first_new


def _partition(grid, counter, entry):
    site, pos, mid = (tuple(counter[k][1:]) for k in ("site", "stand", "middle"))
    floor = counter["site"][0]
    near = base.home._fill(grid, pos)
    far = base.home._fill(grid, (site[0]+1, site[1]))
    triggers = {tuple(s[1:]) for s in entry if s[0] == floor}
    require(len(triggers) == 2 and not grid.point(mid) and grid.point(site) and site in grid.blocked
            and near.isdisjoint(far), "counter separation")
    for p in triggers:
        moves = {q for q in base.home._neighbors(p) if grid.free(q)}
        require(p in grid.blocked and grid.point(p) and moves and moves <= near, "counter floor trigger")
    adjacent = {(site[0]+dx, site[1]+dy) for dx, dy in base.walk.DIRECTIONS
                if grid.free((site[0]+dx, site[1]+dy))}
    require(len(adjacent) == 5 and adjacent <= far, "unexpected adjacent access")
    return dict(approach_cells=len(near), opposite_cells=len(far), adjacent_cells=len(adjacent),
                components_sha256=digest([sorted(near), sorted(far), sorted(adjacent)]))


def _measure(root, report, counters):
    rows, actors, _, _ = base._sources()
    file = "data/npc/" + base.EVENT
    blocks = list(base.iter_blocks(root / file))
    profile = base.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == base.walk.MAPSET, "counter mapset")
    segments, _, offset = _plans(report)
    triggers = [s["end"] for s in report["segments"] if s["placement"]]
    grids, partitions = {}, []
    for counter in counters:
        name, i = counter["key"]
        v, row = dict(blocks[i]), rows[name, i]
        require(len(v) == len(blocks[i]) and int(v[b"floorid"]) == row[5] and v[b"createnum"] == b"1"
                and int(v[b"dir"]) == row[10] and v[b"time"] == b"0"
                and list(map(int, v[b"borncorner"].split(b","))) == row[7]
                and v[b"enemy"] == b"changeevent|file:" + row[15][0][0].encode(), "fixed counter")
        spec, = [s for s in base.MAPS if s[1] == row[5]]
        path, f, w, h, pin = spec
        grid = base.path._Grid(root, f, profile.images, actors, spec=(path, w, h, (0, 0, w-1, h-1), pin))
        grids[f] = grid
        partitions.append(_partition(grid, counter, triggers))
    walks = []
    for s in segments[offset:]:
        grid = grids[s["start"][0]]
        if s["placement"] is None:
            walks.append(base._sample(grid, (tuple(s["start"]), tuple(s["end"]), None, None)))
        else:
            require(grid.free(tuple(s["start"][1:])) and tuple(s["end"][1:]) in grid.blocked,
                    "invalid departure")
            walks.append(base.ingress._sample(grid, dict(start=s["start"], trigger=s["end"],
                                                         placement=s["placement"], landing=s["landing"])))
    return dict(partitions=partitions, walks=walks)


def _collect(report, counters, samples):
    require(digest(samples) == SAMPLE_HASH, "counter samples")
    segments, plans, offset = _plans(report)
    walks = report["samples"]["walks"] + samples["walks"]
    require(len(walks) == len(segments) == offset + 4, "counter coverage")
    routes = []
    for a, b in PAIRS:
        ids = plans[a, b]
        legs = [segments[i] for i in ids]
        complete = b not in (3, 6)
        start, heading = STANDS[a]
        end, facing = STANDS[b if complete else 0]
        require(legs[0]["start"] == list(start) and legs[-1]["end"] == list(end)
                and all(prev["landing"] == nxt["start"] for prev, nxt in zip(legs, legs[1:]))
                and all(s["placement"] and s["placement"] not in (2057, 2065, 2070) for s in legs[:-1])
                and legs[-1]["placement"] is None and legs[-1]["landing"] is None,
                "counter route disconnected")
        if not complete:
            require(legs[-2]["placement"] == 2063 and end == (31204, 43, 27), "unverified guard crossing")
        values = [walks[i] for i in ids]
        steps = [v[0][0] for v in values]
        routes.append(dict(from_site=a, to_site=b, start=list(start), facing_start=heading,
                           stand=list(end), facing=facing, complete=complete, target_distance=2 if b in (7, 8) else 1,
                           dialogue_verified=False, steps=sum(steps), cardinal_steps=sum(v[1][0] for v in values),
                           placements=[s["placement"] for s in legs[:-1]], segment_ids=ids, segment_steps=steps,
                           walk_sha256=digest([a, b, legs, values])))
    return dict(schema="stoneage.quest.request-garuna-shops.r1", walk_blob=base.BLOB,
                facing_reference=_facing(), counters=counters, samples=samples, first_new_segment=offset, new_segments=segments[offset:],
                routes=routes, summary=dict(round_trips=[r["steps"] + s["steps"] for r, s in
                                                         ((routes[0], routes[1]), (routes[2], routes[3]))],
                                            prefix_steps=[r["steps"] for r in routes[4:]],
                                            completed_returns_to_31205=0),
                limits=dict(counter_interaction=False, adjacency_reached=False, player_write=False,
                            live_travel=False, guard_crossed=False, topology_changed=False,
                            dynamic_presence=False, payment=False, item_granted=False))


def source_scope():
    rows, actors, _, _ = base._sources()
    return _collect(base.source_scope(), _counters(rows, actors), SAMPLES)


def private_check(root):
    root = Path(root).resolve()
    report = base.private_check(root)
    require(digest(report) == digest(base.source_scope()), "walk evidence mismatch")
    rows, actors, _, _ = base._sources()
    counters = _counters(rows, actors)
    return _collect(report, counters, _measure(root, report, counters))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()))
