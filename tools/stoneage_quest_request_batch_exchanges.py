"""Index only old EXCHANGE inventory evidence for multi-item GetItem sections.

Positions refer to the unfiltered files. Array rows are the verified numerical
reconstruction, not stored rows. Rechecks and direct controls can overlap other
observations. No entry is a complete interaction or authorizes player writes.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_exchange_debit as debit
from tools import stoneage_quest_exchange_outcomes as outcomes
from tools import stoneage_quest_exchange_pending as pending
from tools import stoneage_quest_exchange_probe as probe
from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_exchange_window as windows
from tools import stoneage_quest_request_grant_operands as operands
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


ROWS_SHA256 = "b6205d4751ca9dd53c6401f50354d1c0e7ef4e11841fbffcfcab53bc334649f9"


def _slots(ids):
    return [[i, item] for i, item in enumerate(ids, 5)]


def _inputs(ids, changed=None, when=0):
    require((changed is None and when == 0) or (changed is not None and when in (1, 2)),
            "change position")
    return dict(initial=_slots(ids), changed=None if changed is None else _slots(changed), when=when)


def _effects(entry, row):
    """Check the actual request prefix, including the unsuccessful final call."""
    before = row["initial"] if row["changed"] is None else row["changed"]
    bag = dict(before)
    require(len(bag) <= 15 and _same(before, _slots(bag.values())), "input slots")
    cleared, requested, inserted = (row[k] for k in ("cleared", "requested", "inserted"))
    grant, outer, failure = (row[k] for k in ("grant", "outer", "failure"))
    if grant is None:
        require(_same([row["check"], outer, failure, cleared, requested, inserted],
                      [0, 0, None, [], [], []]), "capacity stop")
        status = "capacity_stop"
    else:
        require(type(grant) is int and grant in (0, 1) and _same(outer, 1)
                and _same(row.get("check", 1), 1), "grant returns")
        require(_same(cleared, sorted(set(cleared)))
                and all(type(slot) is int and slot in bag for slot in cleared), "cleared slots")
        for slot in cleared:
            del bag[slot]
        free = [slot for slot in range(5, 20) if slot not in bag]
        require(_same(inserted, free[:len(inserted)]), "inserted slots")
        terms = [item for item, q in entry["terms"] for _ in range(1 if q is None else q)]
        require(requested and _same(requested, terms[:len(requested)])
                and len(requested) == len(inserted) + 1 - grant, "request prefix")
        if grant:
            require(failure is None and _same(requested, terms), "incomplete success")
            operands.check_requests((entry["script"], entry["ordinal"]), entry["section"], requested)
            status = "complete"
        elif failure is not None:
            require(failure in ("factory", "insert") and not inserted and free, "injected failure")
            status = failure + "_failure"
        else:
            require(len(free) == len(inserted), "unexplained failure")
            status = "partial" if inserted else "no_room"
        bag.update(zip(inserted, requested[:len(inserted)], strict=True))
    if "post" in row:
        require(_same(row["post"], [[i, bag[i]] for i in sorted(bag)]), "post slots")
    return status


def _selection(selected, when, end, stopped):
    start = selected[0]
    expected = [start, end if when == 1 else start, end]
    if stopped:
        expected.append(None)
    require(_same(selected, expected) and (when or _same(start, end)), "selection order")


def _record(scope, path, ordinal, branch, *, source, position, inputs, fields,
            failure=None, evidence="stored", **details):
    entry = scope[path, ordinal]
    row = dict(source=source, position=position, evidence=evidence, branch=branch,
               failure=failure, **inputs, **fields, **details)
    if "selected" in row:
        _selection(row["selected"], row["when"], [ordinal, branch], fields["grant"] is None)
    row["status"] = _effects(entry, row)
    entry["observations"].append(row)


def _windows(scope, departures, boundary, window):
    # load_outcomes checks both complete arrays and the original inventory grid.
    offsets = Counter()
    for (path, ids), obs in outcomes.load_outcomes().items():
        offset = offsets[path]
        offsets[path] += 1
        if (path, obs.ordinal) not in scope:
            continue
        i = outcomes.PATHS["08"].index(path)
        group = window["observations"][i]
        require(obs.kind == "accepted" and group["group"] == "08"
                and group["script_index"] == i, "original window index")
        fields = dict(cleared=list(obs.cleared), requested=list(obs.requested),
                      inserted=list(obs.inserted), grant=obs.grant, outer=obs.outer)
        _record(scope, path, obs.ordinal, obs.branch, inputs=_inputs(ids), fields=fields,
                source="windows", position=["observations", i, "original_effects_sha256"],
                evidence="array_digest", array_index=offset, grid_index=len(ids),
                array_sha256=group["original_effects_sha256"])

    for tag, path, old, new, stage, fault in windows.changes():
        if path not in outcomes.PATHS["08"]:
            continue
        raw = window["controls"][tag]
        selected = raw["choices"]
        require(stage in ("first", "last") and fault is None
                and (path, selected[0][0]) in scope, "window control")
        inputs = _inputs(old, new, 1 if stage == "first" else 2)
        meta = dict(source="windows", position=["controls", tag], selected=selected, tag=tag)
        if raw["outcome"] == "no_accept":
            require(raw["effects"] is None and (path, selected[-1][0]) not in scope, "departed window")
            _selection(selected, inputs["when"], selected[-1], False)
            departures.append(dict(script=path, **meta, **inputs))
            continue
        require(raw["outcome"] == "accepted", "unexpected transition")
        cleared, requested, inserted, retired, grant, outer = raw["effects"]
        fields = dict(cleared=cleared, requested=requested, inserted=inserted,
                      retired=retired, grant=grant, outer=outer)
        _record(scope, path, *selected[-1], inputs=inputs, fields=fields, **meta)

    for tag, path, bag, value, fault in probe.control_cases():
        if path not in outcomes.PATHS["08"] or value is not None:
            continue
        raw = boundary["controls"][tag]
        direct = raw["direct"]
        returns = direct["returns"]
        branch = returns["ExChangeManEventCheck"][-1]
        require(fault is None and direct["boundary"] == "return" and direct["checked"][-1] == raw["section"]
                and raw["selector"]["returns"]["ExChangeManEventCheck"][-1] == branch, "direct control")
        inputs = _inputs(x[0] for x in bag.values())
        require(list(bag) == [i for i, _ in inputs["initial"]], "control slots")
        fields = dict(cleared=direct["removed"], requested=direct["requested"], inserted=direct["added"],
                      retired=direct["retired"], check=returns["ItemFullCheck"][0],
                      grant=returns["EventAddItem"][0], outer=direct["result"])
        _record(scope, path, raw["section"], branch, source="boundaries", tag=tag,
                position=["controls", tag, "direct"], inputs=inputs, fields=fields,
                field8=[[slot, x[1]] for slot, x in bag.items()])


def _compact(scope, departures, guards, module, source):
    doc = module.load_report()
    module.verify(doc)
    pending_rows = module is pending
    for i, group in enumerate(doc["windows"]):
        path = group["path"]
        for j, raw in enumerate(group.get("guards", [])):
            tag, choice, header, fields, sha = raw
            if (path, choice[0]) in scope:
                guards.append(dict(script=path, ordinal=choice[0], branch=choice[1], tag=tag,
                                   source=source, position=["windows", i, "guards", j],
                                   header=header, fields=fields, trace_sha256=sha))
        if path not in (remaining.MARY, remaining.MULTI):
            continue
        cases = pending.cases(path) if pending_rows else remaining.vectors(path)
        for j, (case, raw) in enumerate(zip(cases, group["rows"], strict=True)):
            r = dict(zip(module.COLUMNS, raw, strict=True))
            selected = r["selected" if pending_rows else "selection"]
            ordinal, branch = next(s for s in reversed(selected) if s is not None)
            when = case.when if pending_rows else (2 if case.changed is not None else 0)
            inputs = _inputs(case.ids, case.changed, when)
            require(case.tag == r["tag"], "case order")
            meta = dict(source=source, position=["windows", i, "rows", j], tag=case.tag, selected=selected)
            if (path, ordinal) not in scope:
                if (path, selected[0][0]) in scope:
                    _selection(selected, when, [ordinal, branch], False)
                    departures.append(dict(script=path, **meta, **inputs))
                continue
            fields = dict(cleared=r["cleared"], requested=r["requested"], inserted=r["inserted"],
                          post=r["post"], check=r["capacity" if pending_rows else "check"],
                          grant=r["granted" if pending_rows else "grant"],
                          outer=r["accepted" if pending_rows else "outer"])
            _record(scope, path, ordinal, branch, inputs=inputs, fields=fields, failure=case.failure, **meta)


def _rechecks(scope):
    doc = debit.load_report()
    debit.verify(doc)
    for i, raw in enumerate(doc["sections"]):
        key = raw["path"], raw["ordinal"]
        if key not in scope:
            continue
        entry = scope[key]
        r = dict(zip(debit.COLUMNS, raw["effects"][0], strict=True))
        require(raw["section_sha256"] == entry["section"] and r["mode"] == "original", "debit source")
        fields = {k: r[k] for k in ("cleared", "requested", "inserted", "grant", "outer")}
        inputs = _inputs(raw["ids"])
        matches = [obs for obs in entry["observations"] if obs["source"] in ("remaining", "windows")
                   and obs["changed"] is None and obs["failure"] is None
                   and _same(obs["initial"], inputs["initial"]) and obs["branch"] == raw["branch"]]
        require(len(matches) == 1 and all(_same(matches[0][k], v) for k, v in fields.items()), "debit recheck")
        _record(scope, *key, raw["branch"], source="debit", position=["sections", i, "effects", 0],
                inputs=inputs, fields=fields, recheck=True)


@cache
def _public():
    source = operands.report()
    scope = {(r["script"], r["ordinal"]): dict(**r, observations=[]) for r in source["grants"]
             if len(r["terms"]) > 1 or any(q is not None and q > 1 for _, q in r["terms"])}
    require(len(scope) == 31, "batch section count")
    boundary, window = (outcomes._read(f) for f in (outcomes.BOUNDARIES, outcomes.WINDOWS))
    departures, guards = [], []
    _windows(scope, departures, json.loads(boundary), json.loads(window))
    _compact(scope, departures, guards, remaining, "remaining")
    _compact(scope, departures, guards, pending, "pending")
    _rechecks(scope)
    entries = list(scope.values())
    observations = [row for e in entries for row in e["observations"]]
    sha = digest([entries, departures, guards])
    require(sha == ROWS_SHA256, "exchange evidence drift")
    summary = dict(sections=len(entries), with_observations=sum(bool(e["observations"]) for e in entries),
                   observations=len(observations), departures=len(departures), guards=len(guards),
                   sources=dict(Counter(r["source"] for r in observations)),
                   evidence=dict(Counter(r["evidence"] for r in observations)),
                   status=dict(Counter(r["status"] for r in observations)))
    return serialize(dict(schema="stoneage.quest.request-batch-exchanges.r1", operands=source["sha256"],
                          sources=dict(boundaries=git_blob(boundary), windows=git_blob(window),
                                       remaining=remaining.BLOB, pending=pending.BLOB, debit=debit.BLOB),
                          sha256=sha, summary=summary, entries=entries, departures=departures, guards=guards,
                          limits=dict(independent_trials=False, complete_interaction=False,
                                      new_replay=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report()
    print(serialize(result if args.details else result["summary"]))
