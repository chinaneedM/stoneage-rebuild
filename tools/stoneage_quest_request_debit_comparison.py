"""Contrast literal debit operands with observed physical slot changes.

Keep caller, stage and inventory separate. In particular no projection
is substituted for a missing service response or a skipped selection.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_accept_coverage as openings
from tools import stoneage_quest_request_carried_stops as carried
from tools import stoneage_quest_request_debit_operands as operands
from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_message_debits as messages
from tools import stoneage_quest_request_other_debits as event53
from tools import stoneage_quest_request_quantity as quantity
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_time_windows as timed
from tools import stoneage_quest_request_uncertain as regional
from tools import stoneage_quest_request_unnumbered as anonymous
from tools import stoneage_quest_request_unpaired as unpaired
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize


def _requests(table, routes):
    docs = anonymous.load_report()
    trials = {}
    for entry in docs["sections"]:
        if not entry["debit"]:
            continue
        key = entry["key"]
        state = anonymous._inputs(anonymous._terms(entry["condition"]))
        trials[key.rsplit("#", 1)[0], entry["ordinal"]] = (
            _post(state), docs["observations"][key], anonymous.BLOB)
    for i, site in ((1, 2), (4, 6)):
        rows = routes["initial"]
        trials[split.PATHS[site], rows[i]["selected"][0][0]] = (rows[i-1]["post"], rows[i], split.BLOB)
    first, second = regional.load_report()["observations"]["prefix"]
    trials[regional.HAND, 0] = first["post"], second, regional.BLOB
    path, ordinal, _, start = unpaired.REQUESTS[70]
    trials[path, ordinal] = _post(start), unpaired.load_report()["observations"]["requests"]["70"], unpaired.BLOB
    require(set(trials) == {key for key, r in table.items() if r["role"] == "REQUEST"},
            "unmatched request debit")
    results = []
    for key, (before, trial, blob) in sorted(trials.items()):
        source = table[key]
        require(trial["stop"] == "return" and trial["selected"][0][0] == source["ordinal"]
                and ["take", source["number"]] in [op for _, ops in trial["changes"] for op in ops],
                "wrong request selection")
        bag = dict(before[0])
        require(all(item in bag.values() for item, _ in source["terms"]), "missing starting material")
        # Test the observed split, not a general rule for future inputs.
        if source["form"] == "explicit":
            require(all(q == 1 for _, q in source["terms"]) and not trial["cleared"],
                    "explicit request comparison")
        else:
            require(source["terms"] == [[bag[5], None]] and trial["cleared"] == [5], "bare request comparison")
            del bag[5]
        for pos, item in zip(trial["inserted"], trial["requested"], strict=True):
            require(pos not in bag, "replacing an occupied slot")
            bag[pos] = item
        post = trial["post"]
        require(sorted(bag.items()) == list(map(tuple, post[0])), "request bag mismatch")
        conflict = sorted(set(post[1]) & set(post[2]))
        require(conflict == ([37] if source["number"] == 38 else []), "changed flag conflict")
        results.append(dict(source, receipt=blob, before_slots=before[0], after_slots=post[0],
                            cleared=trial["cleared"], overlap=conflict))
    require(len(results) == 11 and sum(bool(r["cleared"]) for r in results) == 6, "request count")
    return results


def _messages(table):
    blocks = messages._catalogue()
    doc = messages.load_report()
    seen, counts = set(), Counter()
    trials = messages._cases(blocks, doc["conditions"])
    for (key, group, tag, state), row in zip(trials, doc["openings"], strict=True):
        b = blocks[key]
        k = b["script_path"], b["script_block_ordinal"]
        seen.add(k)
        source = table[k]
        outcome = messages._verify_opening(b, key, group, tag, state, row)
        require(source["role"] == "MESSAGE" and source["section"] ==
                b["source_section_decoded_cp950_normalized_UTF8_sha256"], "different message section")
        if outcome == "removed":
            require(source["terms"] in ([[2593, None]], [[2603, None]]) and row["cleared"],
                    "unobserved opening removal")
        counts["primary" if tag == "primary" else "control", source["form"], outcome] += 1
    require(seen == {k for k, r in table.items() if r["role"] == "MESSAGE"}
            and counts == {("primary", "omitted", "skipped"): 48, ("primary", "omitted", "service"): 4,
                           ("primary", "omitted", "removed"): 3, ("primary", "explicit", "reasserted"): 5,
                           ("primary", "explicit", "retained"): 2, ("control", "omitted", "removed"): 16,
                           ("control", "omitted", "alternate"): 13, ("control", "explicit", "already_held"): 2,
                           ("control", "explicit", "incomplete"): 2}, "changed opening matrix")
    return dict(sections=len(seen), trials=sum(counts.values()), source=messages.BLOB,
                outcomes=[[*k, v] for k, v in sorted(counts.items())])


def _mixed(table, routes, boundary):
    keys = {key for key, r in table.items() if r["form"] == "mixed"}
    a, b = (split.PATHS[8], 3), ("poru/mary01", 0)
    require(keys == {a, b} and table[a]["terms"] == [[2534, 1], [2536, None]]
            and table[b]["terms"] == [[18556, None], [18557, None], [18558, 1], [18559, None]],
            "mixed operands changed")
    for tag, slots in (("exchange27", []), ("exchange_both", [6])):
        ask, result = routes[tag]
        require(ask["post"][0] == [[5, 2534]] + ([[6, 2536]] if slots else [])
                and result["selected"][0] == [3, 1] and result["cleared"] == slots
                and result["post"][0] == [[5, 2534], [6, 2535]], "different mixed debit")
    expected = carried._verify(carried._load(carried.NAME, carried.BLOB))["trials"]["64"]["boundary"]
    require(_same(boundary, expected) and boundary["stop"] == carried.service.PET and not boundary["calls"]
            and not boundary["cleared"] and "post" not in boundary, "unreached 64 debit")
    return [dict(table[a], cleared_with_both=[6], cleared_with_first_only=[]),
            dict(table[b], stop=boundary["stop"], debit_observed=False)]


def _exceptions(table, routes):
    doc = quantity.source_scope()
    last = doc["windows"][-1]
    actual = quantity.sequence.load_report()["observation"]["entrance"]["chains"]["full_relay"][2]
    require(table[quantity.entrance.FIRST, 0]["terms"] == [[2417, 15]]
            and actual["attempts"][0][1] == [0] and not actual["cleared"] and not actual["inserted"]
            and actual["post"][0] == [[s, 2417] for s in range(5, 20)] and actual["post"][2] == [4]
            and last["deletion"]["cleared"] == 0 and last["completed"] == [4] and not last["inserted"],
            "different full inventory outcome")
    row = stations.load_report()["observations"]["chain"][6]
    require(table[stations.PATHS[24], 0]["terms"] == [[item, 1] for item in stations.REQUIRED]
            and not row["cleared"] and row["post"][2] == [28], "changed five-item declaration")
    require(table[split.PATHS[11], 1]["terms"] == [[2767, None], [2768, None]]
            and table[split.PATHS[10], 0]["terms"] == [[2769, None]], "changed 46 declaration")
    inputs = {"items2-2767": [5, 6], "items1-2767": [5], "items1-2768": [5]}
    for key, cleared in inputs.items():
        case, = routes[key]
        require(case["cleared"] == cleared and case["post"][0] == [[5, 2769]], "46 debit mismatch")
    for key in ("from39", "from40", "from42"):
        ask, mid, final = routes[key]
        require(not ask["post"][0] and not mid["cleared"] and mid["selected"][0] == [1, 2]
                and mid["post"][0] == [[5, 2769]] and final["cleared"] == [5], "46 empty input")
    cases = event53.collect()["observations"]
    confirmed = [r for r in cases.values() if "effects" in r]
    require(table[event53.PATH, 0]["terms"] == [[n, 1] for n in event53.DECLARED]
            and len(confirmed) == 38 and all(r["effects"]["flags"] == [0] and not r["cleared"]
            and 53 in r["post"][2] for r in confirmed), "53 confirmation scope")
    by_input = {"fixed": [0]*4, "drift": [0]*4, "injected": [0]*4}
    for case in event53._cases():
        r = cases[case.tag]
        if "effects" in r:
            kind = "injected" if case.fault else "drift" if case.drift else "fixed"
            by_input[kind][len(r["inserted"])] += 1
    require(by_input == dict(fixed=[2, 3, 2, 17], drift=[2, 0, 0, 6], injected=[2, 2, 2, 0]),
            "different event-53 input classes")
    return dict(event4_quantity=15, event28_retained=5, event46_empty_prefixes=3, event53_by_input=by_input,
                event46_controls=inputs, event53_confirmed=len(confirmed),
                event53_inserted_histogram=dict(Counter(str(len(r["inserted"])) for r in confirmed)))


def _accepts(table, recovered):
    # The old ACCEPT matrix predates the separate time-window experiment.
    # Require the very same nine sections, not just the same number of hits.
    old = openings.report()
    expected = {k for k, r in table.items() if r["role"] == "ACCEPT"}
    seen, timed_keys, unresolved = set(), set(), []
    found = 0
    for row in old["entries"]:
        key = row["script"], row["ordinal"]
        if key not in expected:
            continue
        require(key not in seen and row["section"] == table[key]["section"]
                and row["number"] == table[key]["number"], "different acceptance owner")
        seen.add(key)
        if row["opening"]:
            found += 1
        elif row["hold"] == "time_stop":
            timed_keys.add(key)
        else:
            reason = row["hold"] or "service_stop"
            require(reason == "malformed" or row["groups"] == ["service_stop"], "wrong opening status")
            unresolved.append(dict(key=list(key), reason=reason, form=table[key]["form"]))
    require(seen == expected and found == 362 and timed_keys == recovered and len(timed_keys) == 9
            and Counter(r["reason"] for r in unresolved) == {"service_stop": 2, "malformed": 1},
            "changed acceptance coverage")
    return dict(sections=len(seen), baseline_openings=found, later_timed=len(timed_keys),
                opening_evidence=found+len(timed_keys), unresolved_openings=unresolved)


def _clock(table):
    hits = Counter()
    for row in timed.report()["entries"]:
        if row["outcome"] != "credit_without_debit":
            continue
        key = row["script"], row["ordinal"]
        source = table[key]
        last = row["phases"][-1]
        require(source["section"] == row["section"] and source["terms"] ==
                [[item, 1] for _, item in row["before"][0]] and len(source["terms"]) == 2
                and not last[6] and last[9][0] == row["before"][0]+[[7, row["credit"]]],
                "clock inputs or physical result")
        hits[key] += 1
    require(hits == {("sainasu/event/nevent01_2", i): 3 for i in range(9)}, "timed debit scope")
    return dict(sections=len(hits), returned_credits=sum(hits.values()), input_slots_cleared=0), set(hits)


@cache
def _verified():
    table = operands.by_section()
    routes = split.load_report()["observations"]
    edge = carried._verify(carried._load(carried.NAME, carried.BLOB))["trials"]["64"]["boundary"]
    clocks, keys = _clock(table)
    return serialize(dict(schema="stoneage.quest.request-debit-comparison.r1", source=operands.BLOB,
                          requests=_requests(table, routes), message_openings=_messages(table),
                          mixed=_mixed(table, routes, edge), selected_cases=_exceptions(table, routes),
                          accepts=_accepts(table, keys), timed=clocks,
                          limits=dict(universal_rule=False, caller_rewritten=False,
                          service_returns_inferred=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_verified())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    if not parser.parse_args().details:
        data["requests"] = dict(Counter(r["form"] for r in data["requests"]))
    print(serialize(data))
