"""Reconcile independent issue receipts against the 62 numbered condition groups.

The 72 primary positions and all 48 delivery intervals stay immutable.
Only a returned take on the same recorded input is a new positive comparison.
A failed attempt, an early write or a second copy of the first window is not.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_additional_issues as extra
from tools import stoneage_quest_request_garuna_issues as garuna_aux
from tools import stoneage_quest_request_issue_openings as openings
from tools import stoneage_quest_request_level_slot_issues as levels
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _address(row):
    return row["source"], serialize(row["position"])


def _candidates(detail):
    if "matches" in detail:
        yield from detail["matches"]
        yield from detail["different"]
        yield from detail["failed"]
        return
    for s in detail["replies"]:
        if s["indexed"]:
            require(any(all(_same(s[k], ref[k]) for k in ("source", "blob", "position", "trace", "before"))
                        for ref in detail["issues"]), "misidentified primary address")
        else:
            yield s


def _check(base, r):
    n = base["number"]
    diff = [k for k, a, b in zip(openings.FIELDS, [*base["before"], base["field30"]],
                                [*r["before"], r.get("field30")], strict=True) if not _same(a, b)]
    require(_same(diff, r["differences"]) and r["same_input"] is (not diff)
            and r["source"] != base["source"] and r.get("stop", "return") == "return",
            "wrong input comparison or stop")
    takes = [[p, i, v[1]] for p, ops in r["changes"] for i, v in enumerate(ops) if v[0] == "take"]
    status = "taken" if r["outcome"] == "take" else r["outcome"]
    require(status in ("taken", "factory", "insert", "full", "abandon", "refusal")
            and len(takes) == int(status == "taken"), "wrong issue classification")
    if takes:
        phase, _, flag = takes[0]
        require(type(phase) is int and 0 < phase <= len(r["replies"]) and _same(flag, n)
                and _same(r["replies"][phase-1], 4) and n not in r["before"][1]+r["before"][2]
                and n in r["post"][1] and n not in r["post"][2], "unconfirmed or repeated take")
    return dict(**{k: r[k] for k in ("source", "blob", "position", "trace", "before", "post", "requested",
                                     "inserted", "replies", "differences", "same_input")},
                outcome=status, take_call=takes[0] if takes else None)


def _merge(primary, supplements):
    address = [_address(s) for r in primary for s in r["issues"]]
    used = set(address)
    require(len(used) == len(address) == 72, "changed primary set")
    additions = {}
    for label, detail in supplements.items():
        for row in detail["entries"]:
            k = _address(row)
            require(k not in additions, "duplicate comparison group")
            additions[k] = label, row
    rows = []
    for target in primary:
        available = target["has_same_input"]
        incoming = additions.pop(_address(target), None)
        require(available is (incoming is None), "different comparison scope")
        label, observed = None, []
        if incoming:
            label, detail = incoming
            require(all(_same(v, detail[k]) for k, v in target.items()), "misattributed opening")
            for candidate in _candidates(detail):
                key = _address(candidate)
                require(key not in used, "duplicate or primary reply")
                used.add(key)
                observed.append(_check(target, candidate))
        matches = [r for r in observed if r["same_input"] and r["take_call"]]
        status = "primary" if available else "independent" if matches else "different_only"
        rows.append(dict(**target, comparison=label, additional=observed, status=status))
    require(not additions, "unused supplemental opening")
    return rows


def _summary(rows):
    trials = [v for r in rows for v in r["additional"]]
    primary = [v for r in rows for v in r["issues"]]
    return dict(numbers=len({r["number"] for r in rows}), groups=len(rows),
                statuses=dict(Counter(r["status"] for r in rows)),
                primary=len(primary), primary_equal=sum(v["same_input"] for v in primary),
                extra=len(trials), outcomes=dict(Counter(v["outcome"] for v in trials)),
                extra_equal_takes=sum(bool(v["take_call"]) and v["same_input"] for v in trials),
                extra_equal_failures=sum(not v["take_call"] and v["same_input"] for v in trials),
                unmatched=[r["position"][-1] for r in rows if r["status"] == "different_only"])


@cache
def _public():
    base = openings.report()
    supplements = dict(other=extra.report(), level_slot=levels.report(), garuna=garuna_aux.report())
    rows = _merge(base["entries"], supplements)
    sources = {k: doc["sha256"] for k, doc in supplements.items()}
    return serialize(dict(schema="stoneage.quest.request-issue-comparisons.r1", entries=rows,
                          sources=dict(openings=base["sha256"], **sources), summary=_summary(rows),
                          sha256=digest(rows), limits=dict(new_delivery_intervals=False, service_returns=False,
                          full_hidden_state=False, natural_route=False, player_write=False, gameplay_enabled=False)))


def report(*, number=None):
    data = json.loads(_public())
    if number is not None:
        rows = [r for r in data["entries"] if _same(r["number"], number)]
        require(rows, "unknown positive request number")
        data.update(entries=rows, summary=_summary(rows), scope_sha256=data["sha256"], sha256=digest(rows))
    return data


def table(rows):
    yield "| 接取首窗索引 | 编号 | 段序号 | 条件组 | 原接取地址 | 另核回复 | 同输入接取 | 同输入未接取 |"
    yield "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for r in rows:
        if r["comparison"] is not None:
            s = _summary([r])
            values = [r["position"][-1], r["number"], r["ordinal"], r["group"], s["primary"],
                      s["extra"], s["extra_equal_takes"], s["extra_equal_failures"]]
            yield "| " + " | ".join(map(str, values)) + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--table", action="store_true")
    group.add_argument("--number", type=int)
    args = parser.parse_args()
    try:
        result = report(number=args.number)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(result["entries"]), sep="\n")
    elif args.number is not None:
        print(serialize(result))
    else:
        print(serialize({k: result[k] for k in ("summary", "sha256")}))
