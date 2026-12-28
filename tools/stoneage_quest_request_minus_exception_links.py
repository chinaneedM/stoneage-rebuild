"""Link the fifteen MINUS exceptions to existing public numeric receipts.

Time samples are separate trials from the stopped scans. Only the two
contacts inside one verified revisit pair share state. The ticket controls
do not interpret DR. The irregular expression is linked by identity only.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_condition_exceptions as defects
from tools import stoneage_quest_request_delivery_revisits as revisits
from tools import stoneage_quest_request_minus_exceptions as exceptions
from tools import stoneage_quest_request_minus_remaining as remaining
from tools import stoneage_quest_request_minus_ticket_checks as tickets
from tools import stoneage_quest_request_time_windows as timed
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _ref(module, field, index, row):
    return dict(source=module.NAME, blob=module.BLOB, position=[field, index], trace=digest(row))


def _identity(r):
    return [r[k] for k in ("script", "ordinal", "section", "condition")]


def _irregular(entry, row):
    require(_same(_identity(entry), _identity(row)) and row["kind"] == "ACCEPT" and row["bytes"] == 66
            and _same(row["defects"], [[2, 1, "empty"], [2, 2, "joined"]]), "wrong defect or source")
    return dict(**row, **_ref(defects, "entries", 4, row))


def _ticket(entry, op):
    checks = op["condition_checks"]
    old = entry["ticket"]
    require(entry["script"] == op["script"] and entry["ordinal"] == 0 and op["index"] == 2*entry["index"]
            and _same(op["selected"], [2, 1]) and _same([r["level"] for r in checks], [1, 9, 10, 11, 12])
            and _same(old["levels"], [r["level"] for r in checks[2:]])
            and _same(old["checks_and_choices"], [[r["first"], r["selected"]] for r in checks[2:]]),
            "wrong ticket control or prior choice")
    for j, row in enumerate(checks):
        require(row["script"] == op["script"] and row["tested_section"] == entry["section"]
                and row["selected_section"] == (entry if j < 3 else op)["section"]
                and _same(row["selected"], [0 if j < 3 else 2, 1])
                and _same(row["position"], ["observations", 5*entry["index"]+j])
                and bool(row["prior"]) == (j >= 2) and (not row["prior"] or row["trace"] == row["prior"]["trace"]),
                "misbound level or duplicated control")

    # The verified ticket parent is indexed by ordinal 2. Bind both endpoints
    # independently here, including the old REMAINING rows it already counted.
    rows = [r for k in ("witnesses", "repeated", "other_starts") for r in op[k] if [0, 1] in r["selection"]]
    rows.sort(key=lambda r: r["position"])
    require(_same([r["position"][-1] for r in rows], [*range(9), 29, 30, 38, 39]), "wrong ticket session set")
    sessions = []
    for row in rows:
        initial, middle, final = row["selection"]
        at_start, at_end = _same(initial, [0, 1]), _same(final, [0, 1])
        change = row["change_at"]
        require(row["script"] == op["script"] and (at_start or at_end)
                and row["start_section"] == (entry if at_start else op)["section"]
                and row["final_section"] == (entry if at_end else op)["section"]
                and _same(middle, final if change == 1 else initial)
                and bool(row["prior"]) == (at_start and at_end)
                and _same(row["charged"], 0 if at_end else 33)
                and (at_start == at_end or change in (1, 2) and _same(
                    [row["initial"]["level"], row["supplied_level"]], [10, 11] if at_start else [11, 10])),
                "wrong ticket start, control change or charge owner")
        sessions.append(dict(**row, starts_at_exception=at_start, ends_at_exception=at_end))
    return dict(minus_index=op["index"], minus_section=op["section"], condition_checks=checks,
                unresolved_groups=[2, 3, 4], sessions=sessions)


def _trial(entry, receipt, row, j, name, plan):
    i = entry["ordinal"]
    n = 26*i+j
    p = receipt["indices"][n]
    phases = receipt["patterns"][p]
    require(row["script"] == entry["script"] and row["section"] == entry["section"] and row["ordinal"] == i
            and _same(row["before"], entry["before"]) and row["credit"] == entry["credit"]
            and row["case"] == name and _same(row["plan"], [list(s) for s in plan])
            and _same(row["phases"], phases), "wrong time trial, offset, pattern or input")
    selections = []
    for (_, reply), phase in zip(plan, phases, strict=True):
        _, checked, calls, header, _, _, cleared, _, _, post = phase
        # Replies can check a trailing empty fragment. A confirmation header
        # alone cannot establish that the target was selected.
        hits = [k for k, value in zip(checked, calls.get(timed.CHECK, []), strict=True) if value == 1]
        require(all(k == i for k in hits) and not cleared and _same(post[0][:2], entry["before"][0])
                and (reply != 4 or _same(header, timed.CONFIRM)), "unrelated selection or changed materials")
        selections.append([i, 1] if hits else None)
    last = phases[-1]
    if last[8]:
        require(_same(last[7:9], [[entry["credit"]], [7]]) and selections[-1] is not None
                and _same([last[2][k] for k in ("EventDelItem", "AcceptDel", "EventAddItem")], [[1]]*3),
                "missing timed confirmation returns")
    return dict(**_ref(timed, "indices", n, p), pattern_position=["patterns", p], pattern_trace=digest(phases),
                case=name, plan=row["plan"], outcome=row["outcome"], selections=selections,
                headers=[s[3] for s in phases], stop=last[4], cleared=last[6], requested=last[7],
                inserted=last[8], post=last[9], final_returns=last[2])


def _repeat(entry, controls, case, raw, j):
    i = entry["ordinal"]
    tag = revisits.CLOCK_CASES[j]
    pair = [case.first, case.again]
    require(case.ordinal == i and case.path == entry["script"] and case.key == f"time-{i}-{tag}"
            and case.second_plan == (tag if tag in timed.PLANS else "steady")
            and _same(raw[:2], [case.key, digest(pair)]), "wrong timed pair or source")
    result = revisits._join(case, pair)
    contacts = [result["first"], result["again"]]
    require(_same(raw[2:], [[r["requested"], r["inserted"], r["post"]] for r in contacts])
            and _same(case.again[0][9], result["first"]["post"])
            and _same(result["before"], entry["before"]) == (tag != "last_space")
            and _same(result["before"][0][:2], entry["before"][0]), "wrong retained contacts or carried slots")
    # The receipt stores the digest of both contacts and the two compact
    # outcomes. The complete phases are checked against that digest above.
    for trial, steps in zip((controls["steady"], controls[case.second_plan]), pair, strict=True):
        require(_same(trial["headers"], [s[3] for s in steps])
                and _same([s[0:2] for s in steps], [s[0:2] for s in trial["phases"]]),
                "wrong time baseline")
    return dict(**_ref(revisits, "checks", 45+8*i+j, raw), **result, pair_sha256=raw[1],
                retained_trace=digest(raw[2:]), first_trial=controls["steady"]["position"],
                again_trial=controls[case.second_plan]["position"])


def _comparison(entry, target):
    credit = entry["credit"]
    i = target["index"]-341
    require(target["script"] == "sainasu/event/nevent01_1" and 0 <= i < 3 and target["ordinal"] == i
            and _same(target["selected"], [i, 1]) and _same(target["before"], _post(Start((credit,))))
            and _same(target["baseline"], ["windows", 14, "rows", 8*i]) and not target["baseline_differences"],
            "different MINUS comparison source or initial state")
    witnesses = target["witnesses"]
    rows = entry["trials"] + [pair[k] for pair in entry["revisits"] for k in ("first", "again")]
    added = [r for r in rows if r["inserted"]]
    for row in added:
        slots = row["post"][0]
        require(_same(row["requested"], [credit]) and _same(slots[-1], [row["inserted"][0], credit])
                and _same(slots[:2], entry["before"][0]) and _same(row["post"][1:], target["before"][1:])
                and not _same(slots, target["before"][0])
                and all(not _same(slots, w["input"]["slots"]) for w in witnesses),
                "wrong product, replaced material or unexpected matching input")
    refs = [{k: w[k] for k in ("source", "blob", "position", "trace", "input_trace", "input")} for w in witnesses]
    return dict(**{k: target[k] for k in ("index", "script", "ordinal", "section", "source", "blob", "position",
                                          "trace", "input_position", "input_trace", "before", "baseline", "unknown")},
                witnesses=refs, insertions=len(added), slot_counts=dict(Counter(str(r["inserted"][0]) for r in added)),
                matching_inputs=0, differences=["slots"])


def _time(entry, refs, receipt, trials, repeat_doc, cases, targets):
    i = entry["ordinal"]
    state = Start(tuple(refs["predicate_ITEM"]))
    credit, = refs["GetItem"]
    clock = entry["clock"]
    require(clock["stop"] == exceptions.STOP and not clock["headers"] and not clock["changes"]
            and _same(clock["checks"], list(range(i+1))) and _same(clock["returns"], [-1]*i)
            and clock["input_sha256"] == digest(asdict(state)) and len(state.ids) == 2, "different stopped scan")
    entry.update(before=_post(state), credit=credit)
    observed = trials[26*i:26*i+26]
    entry["trials"] = [_trial(entry, receipt, r, j, tag, plan) for j, (r, (tag, plan)) in
                       enumerate(zip(observed, timed._plans(credit), strict=True))]
    controls = {r["case"]: dict(t, phases=r["phases"]) for t, r in zip(entry["trials"], observed, strict=True)
                if r["case"] != "open"}
    entry["revisits"] = [_repeat(entry, controls, cases[8*i+j], repeat_doc["checks"][45+8*i+j], j)
                         for j in range(8)]
    target, = [t for t in targets if _same(t["before"][0], [[5, credit]])]
    entry["comparison"] = _comparison(entry, target)


def _join(old, irregular, ticket_rows, receipt, trials, repeat_doc, cases, prior, catalogue):
    for data, mod in ((old, exceptions), (irregular, defects), (receipt, timed), (repeat_doc, revisits)):
        require(git_blob((serialize(data)+"\n").encode()) == mod.BLOB, "changed exception evidence")
    require(digest(trials) == receipt["entries_sha256"] and len(cases) == 72
            and digest(ticket_rows["entries"]) == ticket_rows["sha256"] == tickets.report()["sha256"]
            and digest(prior["entries"]) == prior["sha256"] == remaining.report()["sha256"],
            "changed time, ticket or comparison table")
    blocks = {(r["script_path"], r["script_block_ordinal"]): (n, r) for n, r in enumerate(catalogue)}
    shops = {r["script"]: r for r in ticket_rows["entries"] if r["condition_checks"]}
    targets = [r for r in prior["entries"] if 341 <= r["index"] <= 343]
    entries = []
    for n, row in enumerate(old["entries"]):
        idx, block = blocks[row["script"], row["ordinal"]]
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == -1
                and block[defects.SECTION] == row["section"] and block[defects.CONDITION] == row["condition"],
                "wrong exception section or condition")
        entry = dict(**row, index=n, catalogue_index=idx, **_ref(exceptions, "entries", n, row))
        if row["status"] == "prior_dr":
            entry.update(_ticket(entry, shops.pop(row["script"])))
        elif row["status"] == "malformed":
            entry["defect"] = _irregular(entry, irregular["entries"][4])
        else:
            require(row["status"] == "time_stop" and row["ordinal"] == n-6, "wrong clock row")
            _time(entry, block["item_numeric_refs"], receipt, trials, repeat_doc, cases, targets)
        entries.append(entry)
    require(not shops and len(targets) == 3 and sum(bool(s["prior"]) for e in entries for s in e.get("sessions", []))
            == prior["summary"]["excluded"]["unresolved_dr"], "unbound shop or prior session")
    return entries


def _summary(entries):
    samples = [r for e in entries for r in e.get("condition_checks", [])]
    sessions = [r for e in entries for r in e.get("sessions", [])]
    final = [r for r in sessions if r["ends_at_exception"]]
    trials = [r for e in entries for r in e.get("trials", [])]
    pairs = [r for e in entries for r in e.get("revisits", [])]
    comparisons = [e["comparison"] for e in entries if "comparison" in e]
    slots = Counter()
    for row in comparisons:
        slots.update(row["slot_counts"])
    return dict(sections=len(entries), counts=dict(Counter(e["status"] for e in entries)),
                level_checks=len(samples), earlier_levels=sum(bool(r["prior"]) for r in samples),
                level_hits=sum(r["first"] == 1 for r in samples),
                unresolved_dr=sum(len(e.get("unresolved_groups", [])) for e in entries),
                sessions=len(sessions), repeated_sessions=sum(bool(r["prior"]) for r in sessions),
                to_exception=sum(not r["starts_at_exception"] for r in final),
                from_exception=len(sessions)-len(final), exception_inserts=sum(len(r["added"]) for r in final),
                exception_charges=sum(bool(r["writes"]) for r in final),
                time_trials=len(trials), patterns=len({t["pattern_position"][1] for t in trials}),
                phases=sum(len(t["plan"]) for t in trials), outcomes=dict(Counter(t["outcome"] for t in trials)),
                confirmation_without_selection=sum(h == timed.CONFIRM and s is None for t in trials
                    for h, s in zip(t["headers"], t["selections"], strict=True)),
                revisits=len(pairs), pair_digests=len({r["pair_sha256"] for r in pairs}),
                distinct_retained_pairs=len({r["retained_trace"] for r in pairs}),
                revisit_outcomes=dict(Counter(r["outcome"] for r in pairs)),
                first_insertions=sum(bool(r["first"]["inserted"]) for r in pairs),
                again_insertions=sum(bool(r["again"]["inserted"]) for r in pairs),
                comparisons=dict(Counter(str(r["index"]) for r in comparisons)), slots=dict(slots),
                insertion_checks=sum(r["insertions"] for r in comparisons),
                matching_inputs=sum(r["matching_inputs"] for r in comparisons))


@cache
def _public():
    ticket_rows = tickets.report()
    prior = remaining.report()
    receipt, trials = timed.collect()
    entries = _join(exceptions.report(), defects.report(), ticket_rows, receipt, trials,
                    _load(revisits.NAME, revisits.BLOB), list(revisits._timed_cases()), prior,
                    frozen_catalogue()["source_event_blocks"])
    return serialize(dict(schema="stoneage.quest.request-minus-exception-links.r1", entries=entries,
                          sources=dict(exceptions=exceptions.BLOB, defects=defects.BLOB, tickets=ticket_rows["sha256"],
                                       time=timed.BLOB, revisits=revisits.BLOB, remaining=prior["sha256"]),
                          summary=_summary(entries), sha256=digest(entries),
                          limits=dict(dr_interpreted=False, malformed_executed=False, stopped_scan_continued=False,
                                      natural_clock=False, complete_ticket_actor=False, cross_trial_carry=False,
                                      new_replay=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
