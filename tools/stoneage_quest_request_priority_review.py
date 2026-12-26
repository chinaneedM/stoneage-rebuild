"""Public condition and first-window QA for the 338 redirects and 23 masks.

Each row keeps its original outcome. A literal relation describes just the
two predicates. An observed input does not prove an ordering for other bags,
and a true predicate need not have been visited during the recorded scan.
"""
import argparse
from collections import Counter
from hashlib import sha256

from tools import stoneage_quest_request_accept_openings as paired
from tools import stoneage_quest_request_accept_redirects as accepts
from tools import stoneage_quest_request_event_review as review
from tools import stoneage_quest_request_message_alternates as alternates
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

# Sorted (script, ordinal, group, section, kind, outcome, reason, selected)
# from event_review.report()["entries"], only redirected and masked findings.
# Rebuild from the same public receipts without rerunning unrelated services.
PROJECTION_SHA256 = "a3de7a5257363538fe3985340347738ee10ad376de7c6a83c5b2a8c5c87e1495"
COUNTS_SHA256 = "4df84bd9ebaaaf02de97fa78a71bd94c193f5398541dd5f913ad6f317f4872e9"
SECTION = review.messages.SECTION


def _key(r):
    return r["script"], r["ordinal"], r["group"], r["section"]


def _count_keys(entries):
    keys = sorted(_key(r) for r in entries if r["reason"] == "observed_counts")
    require(len(set(keys)) == 9 and digest(keys) == COUNTS_SHA256, "quantity group identities")
    return keys


def outputs():
    """Only the nine original unit-count targets, without any extra trials."""
    return _count_keys(accepts._ordinary()[0])


def _sources():
    entries = [dict(r, kind="ACCEPT") for r in accepts._ordinary()[0]]
    entries.extend(dict(r, kind="MESSAGE") for r in review.messages.report()["entries"])
    entries.extend(dict(r, kind="MESSAGE", reason="position_redirected")
                   for r in review.ordinal.report()["entries"]
                   if r["prior"] == "held" and r["status"] == "redirected")
    targets = paired._targets(paired.index.collect()[1])
    doc = _load(paired.NAME, paired.BLOB)
    masked = accepts._station_rows(doc, targets, stations.load_report())
    entries.extend(dict(r, kind="ACCEPT", status="masked",
                        selected=[r["same_selected"], r["earlier_selected"]]) for r in masked)
    # Resolve the four "contained" cases down to individual ordered groups.
    _, base = alternates._original()
    blocks, groups = alternates._resolve(base, _load(alternates.NAME, alternates.BLOB)["supplements"])
    return entries, targets, doc, blocks, groups


def _bound(entries):
    rows = sorted(entries, key=_key)
    keys = [_key(r)[:3] for r in rows]
    require(len(set(keys)) == len(rows) == 361, "duplicate or missing target")
    projection = [(*_key(r), r["kind"], r["status"], r["reason"], r["selected"]) for r in rows]
    require(digest(projection) == PROJECTION_SHA256, "changed event-review projection")
    _count_keys(rows)
    return rows


def _contained(goal, earlier):
    if goal == earlier:
        return "identical"
    left, right = Counter(map(tuple, goal)), Counter(map(tuple, earlier))
    require(not right-left, "earlier group has a different condition")
    extra = list((left-right).elements())
    if extra == [("NOWEV", "=", 29, None, None)]:
        return "additional_active_29"
    require(extra == [("LV", ">", 0, None, None)], "unexpected additional term")
    return "additional_level_above_0"


def _redirect(r, blocks, groups):
    p, i, j, section = _key(r)
    reason = r["reason"]
    require(blocks[p, i][SECTION] == section, "target section")
    if reason == "uncatalogued_physical":
        require(r["selected"] is None and r["physical_selected"] == [2, 1]
                and r["selected_section"] is None, "physical block is outside catalogue")
        return dict(r, basis="position", relation="outside_catalogue")
    k, g = r["selected"]
    dest = blocks[p, k][SECTION]
    require((k, g) < (i, j) and r.get("selected_section", dest) == dest, "earlier section")
    if reason == "position_redirected":
        require(dest == section and r["physical_selected"] == [k, g], "duplicate position")
        return dict(r, basis="position", relation="duplicate_section", selected_section=dest)
    if reason == "observed_counts":
        require((r["baseline_units"], r["target_units"]) ==
                {(1, 2): (11, 12), (1, 3): (11, 13), (2, 3): (9, 10)}[i, j],
                "changed unit-item witness")
        return dict(r, basis="quantity_inputs", relation=reason)
    if reason in ("bait_sibling", "item_contrast"):
        return dict(r, basis="inventory_controls", relation=reason)
    if reason == "contained":
        relation = _contained(groups((p, i))[j-1], groups((p, k))[g-1])
    else:
        relation = dict(long_identical="identical", same_order="identical",
                        identical_roster_accept="identical", same_terms="reordered",
                        long_additional_end="additional_end_2",
                        extra_active_29="additional_active_29")[reason]
    return dict(r, basis="literal_comparison", relation=relation)


def _witnesses(targets, doc):
    paths = stations.PATHS[1:24]
    require(sorted(map(tuple, doc["masked"])) == sorted((p, 2, 2) for p in paths), "station scope")
    vectors = list(paired._vectors(targets, doc["inputs"]))
    require(digest([[p, i, j, paired._post(s)] for p, i, j, s in vectors]) == doc["vector_sha256"],
            "opening vector identity")
    observations = {}
    for n, ((p, i, j, state), row) in enumerate(zip(vectors, doc["openings"], strict=True)):
        if p in paths:
            key = p, state.ids
            require(key not in observations and state == Start(state.ids, (28,), level=31)
                    and row[0] == [i, j], "repeated or misaligned input")
            observations[key] = n, row
    require(len(observations) == 115, "station witness count")
    return observations


def _station(r, targets, observations):
    site, p = r["station"], r["script"]
    require(1 <= site <= 23 and stations.PATHS[site] == p and r["section"] == targets[p, 2]["section"],
            "wrong station")
    odd, _ = stations._material(site)
    items = [odd, odd+1]
    absent = items[::-1] if site == 5 else items
    predicates = []
    for i, (number, kind, expr, *_) in enumerate(stations._rules(site)):
        target = targets[p, i]
        require(number == target["number"] == 28 and kind == "ACCEPT"
                and target["owners"] == [[stations.CREATE, site]]
                and sha256(expr.encode("ascii")).hexdigest() == target["condition"],
                "wrong owner or condition")
        for j, terms in enumerate(_terms(expr), 1):
            predicates.append(([i, j], terms))
    require([key for key, _ in predicates] == [[0, 1], [1, 1], [2, 1], [2, 2]], "station groups")
    cells = []
    for mask in range(4):
        ids = tuple(v for b, v in enumerate(items) if mask & (1 << b))
        state = Start(ids, (28,), level=31)
        # This truth table includes clauses after the actual scan stopped.
        true_groups = [key for key, terms in predicates if all(paired.qa._truth(terms, state, 0))]
        expected = [[i, 1] for i, v in enumerate(items) if v in ids]
        expected += [[2, j] for j, v in enumerate(absent, 1) if v not in ids]
        require(true_groups == expected, "presence or missing-material order")
        first = true_groups[0]
        i = first[0]
        scan = [first, [0, 12, 235], list(range(i+1))*2, ([-1]*i+[1])*2]
        trials = []
        for order in ((ids, ids[::-1]) if mask == 3 else (ids,)):
            require((p, order) in observations, "missing station input or reverse order")
            n, row = observations.pop((p, order))
            require(serialize(row) == serialize(scan), "opening, header or repeat scan mismatch")
            trials.append(dict(opening_index=n, ids=list(order)))
        cells.append(dict(present=list(ids), true_groups=true_groups, selected=first, trials=trials))
    # Only two cells satisfy group 2. With no items its sibling wins, and
    # with just the first omission's material the scan ends before section 2.
    matches = [c for c in cells if [2, 2] in c["true_groups"]]
    require([c["selected"] for c in matches] == r["selected"]
            and [c["present"] for c in matches] == [r["same_items"], r["earlier_items"]]
            and r["earlier_section"] == targets[p, int(site == 5)]["section"], "mask witnesses")
    return dict(r, basis="station_matrix", relation="dual_priority", materials=items,
                omission_order=absent, sections=[targets[p, i]["section"] for i in range(3)], cells=cells)


def _report(entries, targets, doc, blocks, groups):
    rows = _bound(entries)
    observations = _witnesses(targets, doc)
    reviewed = [_station(r, targets, observations) if r["status"] == "masked" else _redirect(r, blocks, groups)
                for r in rows]
    bases = Counter(r["basis"] for r in reviewed)
    relations = Counter(r["relation"] for r in reviewed)
    require(not observations and bases == dict(literal_comparison=318, quantity_inputs=9,
            inventory_controls=9, position=2, station_matrix=23)
            and relations == dict(identical=281, reordered=1, additional_end_2=33,
                                  additional_active_29=2, additional_level_above_0=1,
                                  bait_sibling=8, item_contrast=1, observed_counts=9,
                                  duplicate_section=1, outside_catalogue=1, dual_priority=23),
            "priority evidence coverage")
    cells = [cell for r in reviewed for cell in r.get("cells", [])]
    summary = dict(groups=len(rows), sections=len({_key(r)[:2] for r in rows}),
                   outcomes=dict(Counter(r["status"] for r in reviewed)), bases=dict(bases),
                   relations=dict(relations), station_cells=len(cells),
                   station_openings=sum(len(c["trials"]) for c in cells),
                   station_cells_matching_second=sum([2, 2] in c["true_groups"] for c in cells))
    return dict(schema="stoneage.quest.request-priority-review.r1", carrier=CARRIER,
                review_sha256=review.REVIEW_SHA256, projection_sha256=PROJECTION_SHA256,
                counts_sha256=COUNTS_SHA256, paired_blob=paired.BLOB, stations_blob=stations.BLOB,
                station_input=dict(now=[28], end=[], level=31), summary=summary, entries=reviewed,
                limits=dict(new_selection=False, all_quantities=False, all_inputs=False,
                            universal_priority=False, unreachable=False, carrier_execution=False,
                            natural_reachability=False, player_write=False, release=False))


def report():
    return _report(*_sources())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report()
    if not args.details:
        result.pop("entries")
    print(serialize(result))
