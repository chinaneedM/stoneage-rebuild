"""Check first openings after event 1, separately from static access.

Keep the two hometown save replays, the isolated actor observations and
the navigation bound distinct. Never move a character to an opening.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_first_lab as lab
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_pair_recovery as pairs
from tools import stoneage_quest_request_quiz_walk as quiz
from tools import stoneage_quest_request_sites as sites
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import RequestProbe, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

SITE_HASH = "d4922abf298d91440348a1a3fc4002a22b1f10df5bbb0fed6cc0d78934ddc065"
OPEN_HASH = "7fa35145555575c0df689829d92221f8ba238219cf49db0a107034fb693b2afd"
FLOOR_HASH = "b92568231f896bcc1d046c0a0767a50a12b5f1ce84717419a3f09fed2841987c"
FIELD_EDGES = "5b4f07e9a1d842320129fe4de9f0456829dce40fc5b869458589e1828fa7e742"
# Original placement references excluded by the field partition, not by
# time of day. Retain all clock edges in the input to the calculation.
EXCLUDED = (892, 893, 894, 895, 896, 897, 898, 899, 908, 909, 910, 2138, 2263, 2264, 2265)
POST = [[[5, 2427]], [], [1], 1, 20]


def _departures(profiles):
    result = []
    for birth in (3, 4):
        row = profiles[f"birth{birth}"]
        require(row["start_birth"] == birth and row["stop"] == list(home.STARTS[birth - 1])
                and (row["confirmed"], row["saved"], row["placements"]) == (3, 7, 22)
                and serialize([row["items"], row["now"], row["end"]]) == serialize([[2427], [], [1]]),
                "wrong return checkpoint")
        result.append([birth, row["stop"], row["walked"]])
    return result


def _groups(report):
    require(digest(report) == SITE_HASH, "changed station or script")
    grouped = {}
    for pair in report["pairs"]:
        grouped.setdefault(pair["request"]["path"], []).append(pair["number"])
    return [(path, sorted(ns)) for path, ns in sorted(grouped.items())]


def _readings(groups):
    # One recorded outcome per distinct argument, including no-selection
    # boundaries. The choice is (section ordinal, one-based condition).
    offers = {3: (1, 12), 35: (3, 32), 44: (3, 12), 63: (3, 12)}
    notices = {32: 5, 38: 3, 39: 3, 41: 4, 42: 2, 45: 3, 64: 6}
    rows = []
    for _, numbers in groups:
        n = numbers[0]
        if n in offers:
            ordinal, button = offers[n]
            rows.append([numbers, [ordinal, 1], [0, button, 234], "return"])
        elif n in notices:
            rows.append([numbers, [notices[n], 1], [0, 4, 231], "return"])
        elif n == 1:
            rows.append([numbers, [2, 1], None, "return"])
        else:
            rows.append([numbers, [-1, -1], None, "_rand"])
    require(digest(rows) == OPEN_HASH, "opening projection")
    return rows


def _finish(root, paths, event, probe_type, flags):
    raw, scripts = sources(root, [*first.PATHS.values(), *paths])
    probe = probe_type(raw, symbols(raw))
    probe.allowed_flags = frozenset(flags) | {4, 7, 10, 11, 12, 37, 47, 87, 105, 172, 173}
    bag, work = probe.start(first.STATES[0])
    route = []
    for key in first.ORDER:
        trace, bag, work = talk(probe, scripts[first.PATHS[key]], bag, work, decline=True)
        route.append(compact(trace))
    require(digest(route) == digest(event["observations"]["route"]) and probe.state(bag) == POST
            and probe.gold == 99, "different event 1 history")
    return probe, scripts, bag, work


def _measure(root, groups, event):
    probe, scripts, bag, work = _finish(root, [p for p, _ in groups], event, RequestProbe,
                                        {n for _, ns in groups for n in ns})
    results = []
    for initial in (work, {}):
        rows = []
        for path, ns in groups:
            # Reset actor integers for every independent fork. Keep the
            # actual inventory handles from the completed sequence.
            probe.start(first.STATES[-1])
            require(probe.state(bag) == POST, "actor drift")
            row, post, _ = probe.stage(scripts[path], dict(bag), deepcopy(initial))
            require(post == bag and row["state"] == POST and not row["ops"]
                    and not any(row[k] for k in ("requested", "cleared", "inserted")), "opening effect")
            rows.append([ns, _selected(row), row["header"], row["stop"]])
        results.append(rows)
    return results


def _classify(report, results, same):
    groups = _groups(report)
    expected = _readings(groups)
    require(serialize(results) == serialize([expected, expected]), "carried or fresh opening drift")
    endpoints = {pair["number"]: pair["request"] for pair in report["pairs"]}
    classes = dict(request=[], notice=[], repeat=[], random_boundary=[])
    for ns, selected, header, stop in results[0]:
        hits = [n for n in ns if endpoints[n]["ordinal"] == selected[0]]
        if hits:
            require(len(hits) == 1 and header and header[2] == 234, "not a request")
            classes["request"].extend(hits)
        elif stop == "_rand":
            classes["random_boundary"].extend(ns)
        else:
            classes["notice" if header else "repeat"].extend(ns)
    classes = {k: sorted(v) for k, v in classes.items()}
    require(sorted(n for values in classes.values() for n in values) == sorted(endpoints)
            and len(same) == 16 and sorted(set(classes["request"]) & set(same)) == [3],
            "incomplete coverage")
    return classes


def _field(root, edges, blocked):
    profile = home.path.parse_mapset_collision_profile((root / "data/map/mapset.txt").read_bytes())
    require(profile.payload_sha256 == home.walk.MAPSET, "mapset changed")
    spec = (*home.villages.MAPS[100][:3], (0, 0, 799, 799), home.villages.MAPS[100][-1])
    grid = home.path._Grid(root, 100, profile.images, blocked, spec=spec)
    area = home._fill(grid, (706, 488))
    excluded = sorted(e.ref for e in edges if e.source[0] == 100 and
                      not any(p in area for p in home._neighbors(e.source[1:])))
    return excluded, min(y for x, y in area)


def _bound(edges, field, quiz_walk, cut):
    excluded, min_y = cut
    require(serialize(cut) == serialize([EXCLUDED, 297]) and len(edges) == 2828
            and field["summary"]["excluded_sources"] == len(excluded)
            and not any(field["limits"].values()), "different field cut")
    require(digest([e for e in edges if 100 in (e.source[0], e.destination[0])]) == FIELD_EDGES,
            "different approach or landing on the field")
    allowed = [e for e in edges if e.source[0] != 100 or e.ref not in excluded]
    floors = home._reachable(allowed, home.STARTS[0][0])
    require(len(allowed) == 2813 and len(floors) == field["summary"]["floor_upper_bound"] == 226
            and digest(sorted(floors)) == FLOOR_HASH
            and all(home._reachable(allowed, p[0]) == floors for p in home.STARTS),
            "changed ordinary or clock access")
    landings = {e.destination[1:] for e in allowed if e.source[0] in floors and e.destination[0] == 100}
    require(len(landings) == 44 and min(y for x, y in landings) == 339, "field landing")

    # A first entry to either quiz station cannot use a return from one
    # of the two stations. Check *all* remaining arrivals on each approach.
    targets = set(quiz.REFS)
    removed = set()
    require(len(quiz_walk["cuts"]) == 3 and not any(quiz_walk["limits"].values()), "quiz scope")
    expected = sorted((r["ref"], tuple(r["source"]), tuple(r["landing"]))
                      for r in quiz_walk["transfers"] if r["selected"])
    actual = [e for e in allowed if e.source[0] in quiz.MAPS or e.destination[0] in quiz.MAPS]
    require(len(expected) == 22 and not any(e.condition for e in actual)
            and sorted((e.ref, e.source, e.destination) for e in actual) == expected,
            "different trigger or landing on a quiz route")
    for part in quiz_walk["cuts"]:
        f = part["floor"]
        incoming = sorted(e.ref for e in allowed if e.destination[0] == f and e.source[0] not in targets)
        outgoing = sorted(e.ref for e in allowed if e.source[0] == f and e.destination[0] in targets)
        require(incoming == part["arrivals"] and outgoing == part["unreachable_exits"], "quiz approach")
        removed.update(outgoing)
    require(len(removed) == 6 and removed == {e.ref for e in allowed if e.destination[0] in targets},
            "uncovered first entry")
    limited = [e for e in allowed if e.destination[0] not in targets or e.ref not in removed]
    require(all(home._reachable(limited, p[0]) == floors - targets for p in home.STARTS)
            and targets <= floors, "alternate quiz access")
    return floors, min_y, sorted(removed)


def _access(report, requests, bounds):
    floors, min_y, removed = bounds
    by_key = {tuple(site["key"]): site for site in report["sites"]}
    rows = {}
    for pair in report["pairs"]:
        n = pair["number"]
        if n not in requests:
            continue
        sources = [by_key[tuple(key)] for key in pair["request"]["keys"]]
        locs = sorted(s["floor"] for s in sources)
        if n == 35:
            site, = sources
            require(locs == [100] and site["qualification"] == "random_region"
                    and site["birth_rect"][3] + 1 < min_y, "region may touch approach")
            reason = "outside_field_component"
        elif n == 44:
            require(locs == sorted(quiz.REFS) and set(locs) <= floors and len(removed) == 6,
                    "quiz station identity")
            reason = "disconnected_approaches"
        else:
            require(n in (3, 63) and set(locs).isdisjoint(floors), "station may be reachable")
            reason = "outside_floor_bound"
        rows[str(n)] = dict(floors=locs, held=reason)
    require(set(rows) == {"3", "35", "44", "63"}, "candidate coverage")
    return rows


def report(root=None):
    stations = sites.site_report()
    groups = _groups(stations)
    event = first.load_report()
    departures = _departures(lab.lab_report()["profiles"])
    same = pairs._join(json.loads(pairs._reference()), tuple(pairs._links()))
    last = pairs.recovery._plan("early-1").steps[-1]
    require(last.after == first.STATES[-1] and last.post_slots == ((5, 2427),)
            and serialize(event["observations"]["route"][-1]["post"]) == serialize(POST)
            and event["balance"] == 99, "different slot or completed actor")
    field, quiz_walk = home.source_scope(), quiz.source_scope()
    _, edges, _, blocked = home._inputs()
    if root is not None:
        root = Path(root).resolve()
        sites.verify_private(sites.private_check(root))
        require(digest(home.private_check(root)) == digest(field) and
                digest(quiz.private_check(root)) == digest(quiz_walk), "private geometry")
        results = _measure(root, groups, event)
        cut = _field(root, edges, blocked)
    else:
        results = [_readings(groups) for _ in range(2)]
        cut = EXCLUDED, 297
    classes = _classify(stations, results, same)
    bounds = _bound(edges, field, quiz_walk, cut)
    held = _access(stations, classes["request"], bounds)
    return dict(schema="stoneage.quest.request-first-continuation.r1", carrier_sha256=first.CARRIER,
                inputs=[first.BLOB, home.BLOB, quiz.BLOB, SITE_HASH], opening_sha256=OPEN_HASH,
                departures=departures, post=POST, gold=99, pairs=len(stations["pairs"]),
                distinct_scripts=len(groups), same_sequence=sorted(same), classes=classes,
                field_floor_upper_bound=len(bounds[0]), quiz_exits=bounds[2], candidates=held,
                readings=results[0], limits=dict(player_write=False, second_request_taken=False,
                    forced_position=False, service_return=False, live_presence=False,
                    actual_birth_balance=False, native_save=False, combat=False, canonical_order=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(report(args.root)))
