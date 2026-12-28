"""Compare the controlled first windows of numbered REQUESTs to take receipts.

A matching input is a comparison of recorded fields across two addresses.
Joint-condition controls stop at the first window and have no attached take.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_interval_issues as intervals
from tools import stoneage_quest_request_other_issues as other
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

FIELDS = ("slots", "now", "end", "level", "field17", "field30")


def _openings(refs, groups, doc):
    # Use the full trial order. Filtering first changes the absolute source indices.
    cases = list(conditions._cases(groups))
    inputs = [[key, g, inv, conditions.anon._post(s), bits] for key, g, inv, s, bits in cases]
    require(digest(inputs) == doc["inputs_sha256"] and digest(groups) == doc["groups_sha256"],
            "different opening inputs or group order")
    positive = {conditions.anon._key(r): r for r in refs if r["event_number"] > 0}
    seen = set()
    for pos, (case, raw) in enumerate(zip(inputs, doc["observations"], strict=True)):
        key, group, inverted, before, bits = case
        if inverted or key not in positive:
            continue
        ref = positive[key]
        number, ordinal = ref["event_number"], ref["ordinal"]
        selected, stop, header, read, change = raw
        require(ref["type"] == "REQUEST" and type(group) is int and group in (0, 1, 2)
                and (key, group) not in seen and _same(selected, [ordinal, group or 1])
                and stop == "return" and change is None
                and (_same(header, [0, 12, 234]) or _same(header, [0, 32, 234])),
                "unexpected opening, selection or early change")
        require(read is (number == 2) and type(bits) is int and (bits > 0 if read else bits == 0),
                "wrong first-window field control")
        seen.add((key, group))
        yield dict(key=key, number=number, script=ref["path"], ordinal=ordinal, group=group,
                   section=ref["section_sha256"], closed=ref["closed"], condition=ref["condition_sha256"],
                   source=conditions.NAME, blob=conditions.BLOB, position=["observations", pos],
                   trace=digest(raw), selected=selected, header=header, field30_read=read,
                   before=before, field30=bits if read else None)


def _compare(opening, terms, issue, raw):
    group = opening["group"]
    fields = ("script", "ordinal", "number", "section", "group")
    require(group > 0 and all(_same(issue[k], opening[k]) for k in fields)
            and issue["source"] != opening["source"] and issue["trace"] == digest(raw),
            "wrong issue owner or receipt")
    takes = [[phase, i, op[1]] for phase, ops in raw["changes"]
             for i, op in enumerate(ops) if op[0] == "take"]
    require(_same(takes, [issue["take_call"]]) and len(takes) == 1
            and _same(takes[0][2], opening["number"]), "different take call")
    phase = takes[0][0]
    require(type(phase) is int and 1 <= phase <= len(raw["replies"])
            and raw["stop"] == "return" and _same(raw["replies"][phase-1], 4)
            and _same(raw["selected"][0], opening["selected"])
            and _same(raw["selected"][phase], opening["selected"])
            and _same(raw["headers"], issue["headers"])
            and _same([0, *raw["headers"][0]], opening["header"]), "different first window or confirmation")
    before, bits = issue["before"], issue.get("field30")
    require(_same(bits, opening["field30"]), "different branch control")
    slots, now, end, level, field17 = before
    actor = Start(tuple(item for _, item in slots), tuple(now), tuple(end), level, field17)
    matches = [i for i, branch in enumerate(terms, 1) if all(conditions._truth(branch, actor, bits or 0))]
    require(_same(matches, [group]), "issue input does not select the individual group")
    delta = [name for name, a, b in zip(FIELDS, [*opening["before"], opening["field30"]],
                                       [*before, bits], strict=True) if not _same(a, b)]
    return dict(source=issue["source"], blob=issue["blob"], position=issue["position"], trace=issue["trace"],
                before=before, field30=bits, take_call=issue["take_call"], differences=delta, same_input=not delta)


def _join(openings, groups, parents):
    by_group, addresses = defaultdict(list), set()
    for cohort, doc in parents.items():
        require(doc["sha256"] == digest(doc["entries"]), "changed issue list or ordering")
        for index, issue in enumerate(doc["entries"]):
            address = issue["source"], serialize(issue["position"])
            require(address not in addresses, "duplicate issue address")
            addresses.add(address)
            by_group[issue["script"], issue["ordinal"], issue["group"]].append((cohort, index, issue))
    rows, joint = [], []
    load = cache(_load)
    for op in openings:
        if op["group"] == 0:
            joint.append(op)
            continue
        key = op["script"], op["ordinal"], op["group"]
        require(key in by_group, "missing issue for independent opening")
        comparisons = []
        for cohort, index, issue in by_group.pop(key):
            raw = _at(load(issue["source"], issue["blob"]), issue["position"])
            detail = _compare(op, groups[op["key"]], issue, raw)
            comparisons.append(dict(cohort=cohort, index=index, **detail))
        rows.append(dict(**op, issues=comparisons, has_same_input=any(r["same_input"] for r in comparisons)))
    require(not by_group and len(rows) == 62 and len(joint) == 4 and len(addresses) == 72,
            "unexpected opening or issue scope")
    return rows, joint


def _summary(entries, joint):
    links = [v for r in entries for v in r["issues"]]
    return dict(groups=len(entries), sections=len({r["key"] for r in entries}),
                numbers=len({r["number"] for r in entries}), joint_openings=len(joint),
                opening_traces=len({r["trace"] for r in entries}), issues=len(links),
                issue_traces=len({v["trace"] for v in links}), cohorts=dict(Counter(v["cohort"] for v in links)),
                multiple_issues=sum(len(r["issues"]) > 1 for r in entries),
                same_input_issues=sum(v["same_input"] for v in links),
                different_input_issues=sum(not v["same_input"] for v in links),
                same_input_groups=sum(r["has_same_input"] for r in entries),
                different_only_groups=sum(not r["has_same_input"] for r in entries),
                differences={k: sum(k in v["differences"] for v in links) for k in FIELDS})


@cache
def _public():
    first = conditions.load_report()
    refs = conditions.request_index()["requests"]
    groups = conditions._resolve(refs, first["supplements"])
    parents = dict(interval=intervals.report(), other=other.report())
    rows, joint = _join(_openings(refs, groups, first), groups, parents)
    sources = dict(conditions=conditions.BLOB, inputs=first["inputs_sha256"], groups=first["groups_sha256"],
                   interval=parents["interval"]["sha256"], other=parents["other"]["sha256"])
    return serialize(dict(schema="stoneage.quest.request-issue-openings.r1", entries=rows, joint=joint,
                          summary=_summary(rows, joint), sources=sources, sha256=digest([rows, joint]),
                          limits=dict(shared_address=False, joint_reply=False, added_receipts=False,
                                      full_state_equality=False, natural_inputs=False, player_write=False,
                                      gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
