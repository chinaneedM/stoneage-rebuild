"""Directed returns from the completed event-1 stand to birth 3 or 4.

New walks follow ordinary edges in the return direction. Exact home points
must be unoccupied, non-trigger cells beyond the last indoor landing.
The final native facing is unknown.
"""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_first_birth as birth
from tools import stoneage_quest_request_first_walk as first
from tools import stoneage_quest_request_hometown as home
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-FIRST-HOME-20261226.json"
BLOB = "1a83e04dd732946430017b877a16507984762c14"
SAMPLE_HASH = "a8bfc8b54b464fe797dca1089ab2829c9eb7747018146c1fdea87e63a3a880ef"
REFS = {3: (4341, 1109, 1067, 4256), 4: (4341, 1109, 1087, 4302)}
START, FACING = first.STANDS[1]


def _plans(sources):
    _, actors, edges = sources
    points = {e.source for e in edges.values()}
    require(START not in actors and START not in points, "occupied departure")
    plans = {}
    for n, refs in REFS.items():
        target = home.STARTS[n-1]
        require(target not in points and target not in actors, "home is occupied or triggers a transfer")
        start, legs = START, []
        for i, ref in enumerate(refs):
            edge = edges[ref]
            require(edge.ref == ref and not edge.condition and start[0] == edge.source[0]
                    and start != edge.source and edge.source in actors, "broken directed return")
            # Two arrivals are on reverse triggers. The two field crossings
            # have their own separate open landings in both directions.
            if i in (0, 3):
                reverse = edges[4340 if i == 0 else birth.REFS[n][0]]
                require(edge.destination == reverse.source and edge.source == reverse.destination,
                        "unverified indoor landing")
            else:
                require(edge.destination not in actors and edge.destination not in points,
                        "occupied field landing")
            legs.append((start, edge.source, ref, edge.destination))
            start = edge.destination
        require(start[0] == target[0] and start != target, "last walk missing")
        plans[n] = [*legs, (start, target, None, None)]
    return plans


def _history(plans):
    history = _load(home.BASE, home.PIN)["result"]
    require(history["temporary_saves_only"] and not history["native_execution_verified"], "history scope")
    for n, route in plans.items():
        trips = [r for r in history["trips"] if r["birth"] == n]
        # The leading number in each historical crossing is its step
        # counter, so compare the two physical endpoints independently.
        expected = [[list(s[1]), list(s[3])] for s in route[-3:-1]]
        require(len(trips) == 2 and {r["reverse_order"] for r in trips} == {False, True}
                and all(r["start"] == list(route[-1][1]) and [v[1:] for v in r["crossings"][-2:]] ==
                        expected for r in trips), "historical return mismatch")


def _measure(root, sources):
    birth._check_files(root, sources)
    _, actors, edges = sources
    profile = home.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == home.walk.MAPSET, "mapset identity")
    grids = {f: home.path._Grid(root, f, profile.images, actors, spec=spec) for f, spec in birth.MAPS.items()}
    plans = _plans(sources)
    north = home._fill(grids[200], edges[1109].destination[1:])
    require((479, 507) in grids[200].blocked, "field guard missing")
    for route in plans.values():
        field_exit = route[2][1][1:]
        target = route[-1][1]
        require(any(p in north for p in home._neighbors(field_exit)) and grids[target[0]].free(target[1:]),
                "field exit or home endpoint unavailable")
    unique = dict.fromkeys(leg for route in plans.values() for leg in route)
    return dict(north_cells=len(north), north_sha256=digest(sorted(north)),
                walks=[first.base._sample(grids[leg[0][0]], leg) for leg in unique])


def _collect(samples, sources, departure, task):
    require(digest(samples) == SAMPLE_HASH, "home measurements")
    plans = _plans(sources)
    _history(plans)
    legs = list(dict.fromkeys(s for route in plans.values() for s in route))
    segments = [dict(start=list(a), end=list(b), placement=ref, landing=list(p) if p else None)
                for a, b, ref, p in legs]
    require(len(legs) == len(samples["walks"]) == 8 and segments[:2] == task["segments"][:2]
            and digest(samples["walks"][:2]) == digest(task["samples"][0][:2])
            and task["routes"][-1]["stand"] == list(START) and task["routes"][-1]["facing"] == FACING,
            "station or departure mismatch")
    require(all(samples[k] == departure["samples"][k] for k in ("north_cells", "north_sha256")),
            "changed field region")
    routes = []
    for n, route in plans.items():
        prior, = [r for r in departure["routes"] if r["birth"] == n]
        target = route[-1][1]
        require(prior["complete"] and prior["start"] == list(target) and prior["stand"] == list(START)
                and prior["facing"] == FACING and not set(prior["placements"]).intersection(REFS[n]),
                "wrong hometown or reused outbound placement")
        ids = [legs.index(s) for s in route]
        observed = [samples["walks"][i] for i in ids]
        steps, axis = ([v[i][0] for v in observed] for i in (0, 1))
        require(all(0 < a <= b for a, b in zip(steps, axis, strict=True)), "directional lengths")
        routes.append(dict(birth=n, start=list(START), facing_start=FACING, stand=list(target), facing=None,
                           complete=True, steps=sum(steps), cardinal_steps=sum(axis), placements=list(REFS[n]),
                           segment_steps=steps, segment_cardinal=axis, segment_ids=ids,
                           walk_sha256=digest([n, route, observed])))
    return dict(schema="stoneage.quest.request-first-home.r1", birth_blob=birth.BLOB, walk_blob=first.BLOB,
                history_blob=home.PIN, mapset_sha256=home.walk.MAPSET, inputs_sha256=departure["inputs_sha256"],
                routes=routes, segments=segments, samples=samples,
                summary=dict(steps=[r["steps"] for r in routes], cardinal_steps=[r["cardinal_steps"] for r in routes],
                             final_walks=[r["segment_steps"][-1] for r in routes], unique_segments=len(legs)),
                limits=dict(home_trigger_used=False, native_facing_verified=False, actual_presence=False,
                            service_used=False, live_travel=False, player_write=False, guard_crossed=False,
                            combat=False, payment=False, topology_changed=False))


def source_scope():
    report = _load(NAME, BLOB)
    rebuilt = _collect(report["samples"], birth._sources(), birth.source_scope(), first.source_scope())
    require(digest(rebuilt) == digest(report), "home return receipt")
    return report


def private_check(root):
    sources = birth._sources()
    return _collect(_measure(Path(root).resolve(), sources), sources, birth.source_scope(), first.source_scope())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(private_check(args.root) if args.root else source_scope()["summary"]))
