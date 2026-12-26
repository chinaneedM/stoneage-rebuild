"""Audit two local birth approaches and the two directed event-2 walks.

Only endpoints, distances and hashes are retained. The two station numbers
are script references, not birth inputs. No field 30 or live actor is used.
"""
import argparse
from collections import defaultdict
from pathlib import Path

from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_jaruga_walk as walk
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

MAPS = {f: (path, w, h, (0, 0, w-1, h-1), pin) for f, (path, w, h, pin) in home.MAPS.items()}
MAPS[100] = (*home.villages.MAPS[100][:3], (0, 0, 799, 799), home.villages.MAPS[100][-1])
EVENT = "sainasu/event/event02.create"
STANDS = {21: ((2000, 55, 93), 0), 22: ((1000, 56, 124), 2)}
REFS = {(1, 22): (4054,), (2, 21): (4184,), (21, 22): (870, 856), (22, 21): (861, 866)}
OWNERS = {**home.OWNERS, 4053: ("genout/warp_y.create", 22), 4183: ("genout/warp_y.create", 152),
          856: (home.villages.WARP, 8), 866: (home.villages.WARP, 18)}
REVERSE = {4053: 4054, 4054: 4053, 4183: 4184, 4184: 4183}
INPUT_HASH = "a01dba07885df821ffca3004b4e479ce324eb57530619588b11402573ad47ad9"
SAMPLE_HASH = "ee72c8b4afc051e18277bacbd029370a5b2bd10883c73ee66c6d66d8e8c4912a"
SAMPLES = (
    (5, 7, "313107b3b38e1323723e93112bcf54bdd306691025b8b8bae87c34431df408b1"),
    (82, 122, "1f357ba13288d1dd838d4f32adb158b50fbbec26af76b34c7dee9299f5856f13"),
    (5, 5, "f526cd41f09e4685ff82cead2fee6320ce70869dc7252402d890806986ad4313"),
    (46, 48, "a5f4533d44c5447c3786d1793efa0341a9d5c49ea10ee2a660f0ed7f04ea4201"),
    (62, 79, "a491d01ecada8ac71bf07eb8c3b5e87d9fe026e7b4bbb3a4e278f0aa93b66769"),
    (628, 796, "7cf32c985b082ff89b59638fd7492851705bd17ad622ea9e5173de4ff5b6e2ae"),
    (64, 76, "3150320f750a98eedc0e8041fe7621be8d29d6585c259e2615d505faa6c61f3d"),
    (65, 77, "d7efc0287935bf429cadf773fd26b1641a02243a5a4571542ff711cb820052d0"),
    (636, 796, "de7443083177b363561bd9e2f791dffddf5e3c1e09148761ca7e1a97096456ab"),
    (61, 77, "1877dc1fe4dbccb034fd3ac126913ac2d3ada60af175bbda4e7c5a1d5e78876c"),
)


def _sources():
    rows, links, _, blocked = home._inputs()
    actors = defaultdict(list)
    for key, row in rows.items():
        floor, box, center = row[5], row[7], row[8]
        if floor not in MAPS:
            continue
        require(row[9] == 1, "unexpected placement count")
        if floor == 100:
            cells = home.villages._footprint(row)
        elif box or center:
            # home._inputs checked the extent and agreement of both forms.
            cells = [(floor, *(box or center)[:2])]
        else:
            cells = [home.CENTERS[key[0]][key[1]]]
        for cell in cells:
            actors[cell].append(key)
    local = [e for e in links if e.source[0] in MAPS]
    edges = {e.ref: e for e in local}
    triggers = {p for p, keys in actors.items() if any(rows[k][11] == "npcgen_warp" for k in keys)}
    require(len(edges) == len(local) == len(triggers) == 120 and {e.source for e in local} == triggers
            and actors.keys() == {p for p in blocked if p[0] in MAPS}
            and actors.get((100, *home.GUARD)) == [("100/sb_ganzo.create", 0)], "coverage or guard")
    sites = [s for s in branch.load_report()["sources"]["sites"] if s[0] in STANDS]
    return rows, dict(actors), edges, sites


def _plans(rows, actors, edges, sites):
    require([s[0] for s in sites] == [21, 22], "station coverage")
    for n, floor, x, y, block, script in sites:
        key = EVENT, n-21
        row = rows[key]
        stand, facing = STANDS[n]
        require(stand[0] == floor == row[5] and stand not in actors and actors.get((floor, x, y)) == [key]
                and home.walk.front_cell(dict(xy=stand[1:], direction=facing), 1) == (x, y)
                and row[4] == block and row[7] == [x, y]*2 and row[10:12] == [(facing+4) % 8, "changeevent"]
                and row[15] == [[branch.PATHS[n], "EXACT_SAME_NPC_SUBTREE_PATH", script]],
                "wrong station, stand or script")
    for ref, key in OWNERS.items():
        e, row = edges[ref], rows[key]
        require(e.ref == ref and not e.condition and actors.get(e.source) == [key]
                and e.source == (row[5], *row[7][:2]) and row[11] == "npcgen_warp",
                "wrong transfer source")
        if ref in REVERSE:
            back = edges[REVERSE[ref]]
            require(e.destination == back.source and back.destination == e.source, "changed reverse landing")
        else:
            require(e.destination not in actors, "occupied field or village landing")
    plans = {}
    for (origin, target), refs in REFS.items():
        point = home.STARTS[origin-1] if origin in (1, 2) else STANDS[origin][0]
        require(point not in actors, "blocked departure")
        legs = []
        for ref in refs:
            edge = edges[ref]
            require(ref in OWNERS and point[0] == edge.source[0] and point != edge.source,
                    "disconnected walk or immediate return")
            legs.append((point, edge.source, ref, edge.destination))
            point = edge.destination
        end = STANDS[target][0]
        require(point[0] == end[0] and point != end, "wrong destination")
        plans[origin, target] = [*legs, (point, end, None, None)]
    return plans


def _measure(root, sources, plans):
    rows, actors, edges, _ = sources
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    # Include every file that contributes a footprint, including unselected
    # and time-qualified triggers. Recheck short centers and chosen exits.
    files = {name for (name, _), row in rows.items() if row[5] in MAPS}
    for name in files | {branch.PATHS[n] for n in STANDS}:
        checked(root, "data/npc/" + name, pins[name])
    home._check_files(root, rows, edges)
    for name in {name for name, _ in OWNERS.values()}:
        blocks = list(home.iter_blocks(root / "data/npc" / name))
        for ref, (owner, i) in OWNERS.items():
            if owner != name:
                continue
            data = dict(blocks[i])
            edge = edges[ref]
            require(len(data) == len(blocks[i]) and int(data[b"floorid"]) == edge.source[0]
                    and tuple(map(int, data[b"borncorner"].split(b","))) == edge.source[1:]*2
                    and data[b"time"] == b"0" and data[b"createnum"] == b"1"
                    and data[b"enemy"] == ("npcgen_warp|" + "|".join(map(str, edge.destination))).encode(),
                    "directed transfer mismatch")
    blocks = list(home.iter_blocks(root / "data/npc" / EVENT))
    for n, (_, facing) in STANDS.items():
        data = dict(blocks[n-21])
        require(len(data) == len(blocks[n-21]) and int(data[b"dir"]) == (facing+4) % 8
                and data[b"time"] == b"0" and data[b"enemy"] == b"changeevent|file:" + branch.PATHS[n].encode(),
                "station source mismatch")
    profile = home.path.parse_mapset_collision_profile(checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=s) for f, s in MAPS.items()}
    samples = []
    for legs in plans.values():
        for leg in legs:
            # Both walks are independently replayed, including diagonal side
            # cells. A blocked starting point can only be an exit's reverse.
            pair = walk._sample(grids[leg[0][0]], leg)
            samples.append((pair[0][0], pair[1][0], digest(pair)))
    return samples


def _identity(sources, plans):
    _, actors, edges, sites = sources
    return digest([MAPS, home.walk.MAPSET, sorted(actors.items()), sorted(edges.items()),
                   sites, STANDS, list(plans.items())])


def _collect(sources, samples):
    plans = _plans(*sources)
    require(_identity(sources, plans) == INPUT_HASH and digest(samples) == SAMPLE_HASH
            and len(samples) == sum(map(len, plans.values())) == 10, "changed route inputs or measurements")
    routes, offset = [], 0
    for (origin, target), legs in plans.items():
        values = samples[offset:offset+len(legs)]
        offset += len(legs)
        steps, axis, _ = zip(*values, strict=True)
        require(all(0 < n <= m for n, m, _ in values), "invalid distance")
        stand, facing = STANDS[target]
        routes.append(dict(origin=origin, to_site=target, start=list(legs[0][0]),
                           facing_start=STANDS[origin][1] if origin in STANDS else None,
                           refs=[leg[2] for leg in legs[:-1]], stand=list(stand), facing=facing,
                           steps=sum(steps), cardinal_steps=sum(axis), segment_steps=list(steps),
                           segment_cardinal=list(axis), walk_sha256=digest([origin, target, legs, facing, values])))
    return dict(schema="stoneage.quest.request-two-approaches.r1", birth_blob=home.PIN, branch_blob=branch.BLOB,
                inputs_sha256=INPUT_HASH, samples_sha256=SAMPLE_HASH, routes=routes,
                segments=[dict(start=list(a), end=list(b), ref=ref, landing=list(dest) if dest else None,
                               sample_sha256=sample[2])
                          for (a, b, ref, dest), sample in zip((leg for legs in plans.values() for leg in legs),
                                                              samples, strict=True)],
                limits=dict(field30_inferred=False, eligibility_verified=False, immediate_return=False, live_travel=False,
                            actual_presence=False, dialogue=False, player_write=False, all_routes=False))


def report(root=None):
    sources = _sources()
    samples = SAMPLES if root is None else _measure(Path(root).resolve(), sources, _plans(*sources))
    return _collect(sources, samples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
