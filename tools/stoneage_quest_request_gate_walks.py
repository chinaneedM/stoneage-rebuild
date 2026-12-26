"""Three separate static walking checks around the two sides of 10202.

An approach ends at the gate. Two independent departures use the target
coordinate printed by that service. They share no actor, state or service
result with the approach. Only numeric observations and hashes leave here.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_two_approaches as station
from tools import stoneage_quest_request_two_crossing as crossing
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

home = station.home
MAPS = {
    **{f: crossing.MAPS[f] for f in (4000, 200, 10203, 10202)},
    10201: ("sainasu/dungeon/dan_1-02-01", 40, 60, (0, 0, 39, 59),
            "fad73de51c6895bd43f62b6d0e61617d9530c6094a289b2eb90a94c7c1d1cd06"),
    1100: ("sainasu/kuo/kuomura", 130, 150, (0, 0, 129, 149),
           "f0e3fd9ac9be96f61689937db11019524b3c2d211a6cc42432761302cbb8022a"),
    **{f: station.MAPS[f] for f in (100, 1000, 2000)},
}
LANDING = (10202, 21, 27)
ROUTES = {
    "shop_to_gate": (crossing.SHOP, (1089, 1648, 1645), crossing.GATE, 2),
    "landing_to_21": (LANDING, (1643, 1641, 889, 866), *station.STANDS[21]),
    "landing_to_22": (LANDING, (1643, 1641, 889, 856), *station.STANDS[22]),
}
REVERSE = {1648: 1649, 1645: 1644, 1643: 1642, 1641: 1640}
DESTINATIONS = {
    crossing.SHOP: (2, crossing.SHOPS[4000]),
    crossing.GATE: (2, ("genout/10200npc.create", 1)),
    **{stand: (facing, (station.EVENT, n-21)) for n, (stand, facing) in station.STANDS.items()},
}
INPUT_HASH = "fa5091861f8301efa882c53087417adda99fd2ddceb702bbf46b7d46ed613f77"
SAMPLE_HASH = "90e901c053c68e7c3f996fd61b15c3aa90886bc8943a8278cc4be78a45971a9f"
SAMPLES = (
    (38, 42, "3999f05edef3d70d24e501ff69425a52c84ca3586e6b0e3d506f35b38a1469eb"),
    (204, 327, "6842dd819195f1c400a32a078702bead1c7dd2c26c01d0a1d5e69391db1bc3b0"),
    (40, 63, "aed61de7b421d41be4d4a2dd82a906132331b3bc3a6b42166885bad98bdb6e25"),
    (26, 29, "4e550d64f99d1676a2229c35a0048d18e0df4700f6d88c6624d8e6d1b580f0f9"),
    (21, 32, "6b6fc0394070b80749ae0ddf7f3fb3a99d3b61b996eda2559a5a4d56d4438bbc"),
    (49, 66, "fb88aa528bf0bb92760af3949f9389b52d44488fb9cd156bf829fba3bc018c6b"),
    (39, 59, "08819264e4a7c29c7b5463662ab256851eb444155f2ec42a3c96779357ac1223"),
    (396, 450, "330f71e30d645250e902a3335dc6000346726e543fb2e68e9b9d3452e62805b6"),
    (61, 77, "1877dc1fe4dbccb034fd3ac126913ac2d3ada60af175bbda4e7c5a1d5e78876c"),
    (254, 377, "f3d9ce33d23f19c9ef84b03bab56f695279d57f3ac228a2627e5da0db2d88870"),
    (64, 76, "3150320f750a98eedc0e8041fe7621be8d29d6585c259e2615d505faa6c61f3d"),
)


def _sources():
    rows, left, old, facts = crossing._sources()
    crossing._plans(left, old)
    prior = station._sources()
    require(station._identity(prior, station._plans(*prior)) == station.INPUT_HASH
            and rows == prior[0], "different placements")
    actors = defaultdict(list, {p: v for p, v in {**left, **prior[1]}.items() if p[0] in MAPS})
    for key, row in rows.items():
        if row[5] in (10201, 1100):
            box = row[7]
            require(row[9] == 1 and not row[8] and box and box[:2] == box[2:], "unresolved footprint")
            actors[row[5], *box[:2]].append(key)
    ordinary, timed = home.access._classic()
    local = [e for e in ordinary + home.access._extension() + timed if e.source[0] in MAPS]
    edges = {e.ref: e for e in local}
    triggers = {p for p, keys in actors.items() if any(rows[k][11] == "npcgen_warp" for k in keys)}
    require(len(edges) == len(local) == len(triggers) == 225 and {e.source for e in local} == triggers,
            "missing trigger")
    return rows, dict(actors), edges, facts["gates"][1]


def _plans(rows, actors, edges, service):
    require(service["source"] == [10202, 22, 32] and service["target"] == list(LANDING)
            and service["item"] == 2422 and LANDING not in actors and LANDING != crossing.GATE,
            "wrong service side")
    for stand, (facing, key) in DESTINATIONS.items():
        point = stand[0], *home.walk.front_cell(dict(xy=stand[1:], direction=facing), 1)
        require(stand not in actors and actors.get(point) == [key]
                and rows[key][10] == (facing+4) % 8, "stand or facing mismatch")
    plans = {}
    for name, (start, refs, stand, facing) in ROUTES.items():
        point, legs = start, []
        require(start == (crossing.SHOP if stand == crossing.GATE else LANDING)
                and facing == DESTINATIONS[stand][0], "joined stops or wrong orientation")
        for ref in refs:
            e = edges[ref]
            require(e.ref == ref and not e.condition and point[0] == e.source[0] and point != e.source
                    and len(actors.get(e.source, ())) == 1
                    and rows[actors[e.source][0]][11] == "npcgen_warp", "invalid transfer")
            if ref in REVERSE:
                back = edges[REVERSE[ref]]
                require(e.destination == back.source and back.destination == e.source and not back.condition
                        and len(actors.get(back.source, ())) == 1, "reverse landing changed")
            else:
                require(e.destination not in actors, "occupied landing")
            legs.append((point, e.source, ref, e.destination))
            point = e.destination
        require(point[0] == stand[0] and point != stand, "disconnected approach")
        plans[name] = [*legs, (point, stand, None, None)]
    return plans


def _measure(root, sources, legs):
    rows, actors, edges, _ = sources
    pins = {r[0]: tuple(r[1:3]) for r in read(NPC)["source_files"]}
    for name in {name for (name, _), r in rows.items() if r[5] in MAPS}:
        checked(root, "data/npc/" + name, pins[name])
    # Bind each selected trigger and each exact return trigger to its original
    # direction. Other CREATE footprints remain blocked even at timed sites.
    targets = {}
    for ref in {leg[2] for leg in legs if leg[2] is not None} | set(REVERSE.values()):
        edge = edges[ref]
        key, = actors[edge.source]
        targets[key] = ("npcgen_warp|" + "|".join(map(str, edge.destination))).encode()
    for _, key in DESTINATIONS.values():
        path, match, pin = rows[key][15][0]
        require(match == "EXACT_SAME_NPC_SUBTREE_PATH" and pins[path][1] == pin, "unbound service")
        checked(root, "data/npc/" + path, pins[path])
        targets[key] = (rows[key][11]+"|file:"+path).encode()
    for name in {key[0] for key in targets}:
        raw = checked(root, "data/npc/" + name, pins[name])
        blocks = list(home.iter_blocks(root / "data/npc" / name))
        for key, enemy in targets.items():
            if key[0] != name:
                continue
            row, block = rows[key], blocks[key[1]]
            data = dict(block)
            require(len(data) == len(block) and sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                    and int(data[b"floorid"]) == row[5] and data[b"createnum"] == b"1"
                    and list(map(int, data[b"borncorner"].split(b","))) == row[7]
                    and data[b"time"] == b"0" and data[b"enemy"] == enemy, "changed route source")
    profile = home.path.parse_mapset_collision_profile(
        checked(root, "data/map/mapset.txt", (898336, home.walk.MAPSET)))
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=s) for f, s in MAPS.items()}
    require(crossing._regions(grids[10202], edges) == crossing.SAMPLES["regions"], "different gate sides")
    samples = []
    for leg in legs:
        pair = station.walk._sample(grids[leg[0][0]], leg)
        samples.append((pair[0][0], pair[1][0], digest(pair)))
    return samples


def _identity(sources, plans):
    _, actors, edges, service = sources
    return digest([MAPS, home.walk.MAPSET, sorted(actors.items()), sorted(edges.items()), service,
                   list(DESTINATIONS.items()), list(ROUTES.items()), list(plans.items()), crossing.SAMPLES["regions"]])


def report(root=None):
    sources = _sources()
    plans = _plans(*sources)
    require(_identity(sources, plans) == INPUT_HASH, "changed walking inputs")
    legs = list(dict.fromkeys(s for plan in plans.values() for s in plan))
    samples = SAMPLES if root is None else _measure(Path(root).resolve(), sources, legs)
    require(digest(samples) == SAMPLE_HASH and len(samples) == len(legs) == 11, "different walk")
    segments = []
    for (a, b, ref, dest), (steps, axis, pin) in zip(legs, samples, strict=True):
        dx, dy = abs(a[1]-b[1]), abs(a[2]-b[2])
        require(max(dx, dy) <= steps <= axis and dx+dy <= axis, "distance below geometric bound")
        segments.append(dict(start=list(a), end=list(b), ref=ref, landing=list(dest) if dest else None,
                             steps=steps, cardinal_steps=axis, sample_sha256=pin))
    routes = []
    for name, plan in plans.items():
        indices = [legs.index(leg) for leg in plan]
        routes.append(dict(name=name, start=list(plan[0][0]), stand=list(plan[-1][1]), facing=ROUTES[name][3],
                           refs=list(ROUTES[name][1]), segments=indices,
                           steps=sum(samples[i][0] for i in indices), cardinal_steps=sum(samples[i][1] for i in indices)))
    return dict(schema="stoneage.quest.request-gate-walks.r1", inputs_sha256=INPUT_HASH,
                samples_sha256=SAMPLE_HASH, mapset_sha256=home.walk.MAPSET, service=sources[3],
                routes=routes, segments=segments, limits=dict(purchase=False, ticket_obtained=False,
                    service_result=False, crossed=False, live_walk=False, automatic_return=False,
                    task_accepted=False, battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
