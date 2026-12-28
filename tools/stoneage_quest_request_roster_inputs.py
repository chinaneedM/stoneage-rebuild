"""Compare ordered inputs for the three paired offers outside the 178-window array.

The independent declines and the carried trials describe visible offer
inputs. A final-page control can change the team after the decision. Its
last scan is comparable, but it contributes no additional opening.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_accept_openings as openings
from tools import stoneage_quest_request_carried_teams as carried
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_team_checks as checks
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _groups():
    doc = openings.collect()
    targets = openings._targets(openings.index.collect()[1])
    array = {(p, i, j) for p, i, j, _ in openings._vectors(targets, doc["inputs"])}
    extra = set(openings._roster_cases(targets))
    require(len(doc["openings"]) == 178 and len(array) == 132 and len(extra) == 3
            and array.isdisjoint(extra) and digest(sorted(array | extra)) == doc["groups_sha256"],
            "changed paired opening coverage")
    return {(p, i, j): (targets[p, i]["number"], targets[p, i]["section"]) for p, i, j in extra}


def _declines():
    """Include every old offer, separating the two unnumbered regional controls."""
    pets, region = openings.roster, openings.region
    old = pets.load_report()["observations"]
    for n, _, _, code, bound in pets.CASES:
        for tag, units in pets._rosters(code, bound).items():
            row = old[str(n)]["offers"][tag]
            if _same(row["header"], decisions.OFFER):
                require(row["declined_header"] is None, "missing independent decline")
                yield n, row["section"], units, row, ["observations", str(n), "offers", tag]
    other = region.load_report()["observations"]["offers35"]
    for code, offers in other.items():
        for tag, units in region._rosters(int(code)).items():
            row = offers[tag]
            if _same(row["header"], decisions.OFFER):
                require(row["declined"] is True, "missing regional decline")
                yield 35, row["selected"], units, row, ["observations", "offers35", code, tag]


def _baselines(groups):
    doc, rows = decisions.collect()
    owners = {}
    team_index = 0
    for pos, row in enumerate(rows):
        decisions.check_observation(row, position=pos)
        if row["stop"] != decisions.TEAM:
            continue
        key = decisions._key(row)
        if key in groups:
            n, section = groups[key]
            require(n not in owners and row["section"] == section and row["debit"] == "not_entered"
                    and row["header"] == decisions.OFFER and "post" not in row,
                    "changed roster decision")
            owners[n] = (row, pos, team_index, digest(doc["trials"][pos]))
        team_index += 1
    require(team_index == 12 and {n: (p, t) for n, (_, p, t, _) in owners.items()}
            == {15: (52, 3), 16: (53, 4), 35: (60, 9)}, "different decision or team position")
    return owners


def _controls(owners):
    """Use the original permutation order, not the sorted keys of the carried JSON."""
    doc = _load(checks.NAME, checks.BLOB)
    fixed, switches = doc["observations"][:12], doc["observations"][12:]
    require(doc["previous"][0] == decisions.BLOB and sum(map(len, fixed)) == 113
            and len(switches) == 30 and all(len(group) == 3 for group in switches),
            "changed final-page controls")
    by_scan = defaultdict(list)
    for i, group in enumerate(switches, 12):
        for j, scan in enumerate(group):
            by_scan[serialize(scan)].append(["observations", i, j])
    controls = {}
    for n, (decision, _, i, _) in owners.items():
        for j, ((tag, units), scan) in enumerate(zip(checks._orders(decision["roster"]), fixed[i], strict=True)):
            controls[n, tag] = (units, scan, ["observations", i, j], by_scan.get(serialize(scan), []))
    require(len(controls) == 19, "missing final-page controls")
    scope = dict(decision_groups=len(fixed), other_decision_groups=len(fixed)-len(owners),
                 matched_controls=len(controls), other_controls=sum(map(len, fixed))-len(controls),
                 switch_controls=sum(map(len, switches)))
    return controls, scope


def _join(owners, declines, records, reviews, controls):
    inputs, excluded = {}, []

    def attach(n, before, units, source, witness):
        decision = owners[n][0]
        require(_same(before, decision["before"]), "different offer actor")
        identity = dict(checks._origin(decision), number=n, before=before,
                        header=decision["header"], roster=units)
        row = inputs.setdefault(serialize(identity), identity)
        require(source not in row, "duplicate source for an ordered input")
        row[source] = witness

    for n, selected, units, row, path in declines:
        roster = list(map(list, units))
        if n == 35 and path[2] == "223":
            require(_same(selected, [2, 1]) and not row["post"][0], "changed unnumbered offer")
            excluded.append(dict(position=path, selected=selected, trace=digest(row)))
            continue
        d = owners[n][0]
        require(_same(selected, [d["ordinal"], d["group"]]) and _same(row["header"], d["header"]),
                "different independent selection")
        attach(n, row["post"], roster, "decline", dict(position=path, trace=digest(row)))
    require(len(excluded) == 2 and {r["position"][-1] for r in excluded} == {"both", "reverse"},
            "unmatched regional controls")

    seen = set()
    for review in reviews:
        n, tag = review["number"], review["case"]
        require((n, tag) in controls and (n, tag) not in seen, "unbound or duplicate confirmation")
        seen.add((n, tag))
        decision, pos, _, _ = owners[n]
        units, scan, position, collisions = controls[n, tag]
        original = records[str(n)][tag]
        require(_same(checks._origin(review), checks._origin(decision))
                and _same(original["scans"], decision["scans"][:-1])
                and _same(original["request"]["post"], review["before"])
                and _same(original["units"], units)
                and all(_same(review[k], units) for k in ("initial", "decision", "final")),
                "changed carried origin or ordered team")
        require(_same(original["final"], scan) and digest(scan) == review["trace_sha256"]
                and review["stop"] == scan[2] == checks.TRANSFER and "post" not in review,
                "different final-page evidence or inferred transfer")
        comparison = dict(position=position, trace=digest(scan), decision_position=["trials", pos],
                          initial_roster=decision["roster"],
                          same_initial_roster=_same(units, decision["roster"]),
                          switch_scan_matches=collisions)
        attach(n, review["before"], units, "carried",
               dict(position=["records", str(n), tag], trace=digest(original),
                    stop=review["stop"], final_control=comparison))
    require(seen == controls.keys(), "missing carried input")

    for n, (row, pos, _, trace) in owners.items():
        attach(n, row["before"], row["roster"], "decision",
               dict(position=["trials", pos], trace=trace, stop=row["stop"]))
    entries = sorted(inputs.values(), key=lambda r: (r["number"], r["roster"]))
    for row in entries:
        a, b = "decline" in row, "carried" in row
        require((a or b) and ("decision" not in row or (a and b)), "detached decision baseline")
        row["coverage"] = "shared" if a and b else "decline_only" if a else "carried_only"
    return entries, excluded


@cache
def _archive():
    owners = _baselines(_groups())
    doc = _load(carried.NAME, carried.BLOB)
    controls, scope = _controls(owners)
    entries, excluded = _join(owners, _declines(), doc["records"], carried._verify(doc), controls)
    counts = Counter(r["coverage"] for r in entries)
    by_number = Counter(str(r["number"]) for r in entries)
    comparisons = [r["carried"]["final_control"] for r in entries if "carried" in r]
    require(counts == dict(shared=4, decline_only=2, carried_only=15)
            and by_number == {"15": 7, "16": 7, "35": 7}, "changed ordered input union")
    summary = dict(groups=len(owners), ordered_inputs=len(entries), inputs_by_number=dict(by_number),
                   independent_declines=sum("decline" in r for r in entries), carried_stops=len(comparisons),
                   coverage=dict(counts), decision_baselines=sum("decision" in r for r in entries),
                   team_check_scope=scope,
                   excluded_regional_offers=len(excluded), distinct_final_scans=len({c["trace"] for c in comparisons}),
                   different_initial_rosters=sum(not c["same_initial_roster"] for c in comparisons),
                   carried_with_switch_scan_match=sum(bool(c["switch_scan_matches"]) for c in comparisons),
                   verified_transfers=0, service_returns=0)
    sources = {m.NAME: m.BLOB for m in (openings, openings.roster, openings.region, decisions, checks, carried)}
    result = dict(schema="stoneage.quest.request-roster-inputs.r1", sources=sources,
                  summary=summary, entries=entries, excluded_regional=excluded,
                  limits=dict(added_opening_array_rows=False, independent_trials_joined=False,
                              switch_scan_is_input_match=False, earned_materials=False,
                              team_transfer=False, reward=False, service_return=False,
                              player_write=False, gameplay_enabled=False))
    result["sha256"] = digest(result)
    return serialize(result)


def report():
    return json.loads(_archive())


def verify(document):
    """Bind a supplied report to the pinned evidence, even if its digest was recomputed."""
    require(_same(document, report()), "changed roster input comparison")
    return document


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else
                    {k: data[k] for k in ("schema", "summary", "sha256")}))
