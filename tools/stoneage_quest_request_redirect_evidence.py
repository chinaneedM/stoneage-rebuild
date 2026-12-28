"""Read a condition trial and its independent comparison at one absolute address."""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_condition_inversions as controls
from tools import stoneage_quest_request_redirect_accepts as accepts
from tools import stoneage_quest_request_redirect_messages as messages
from tools import stoneage_quest_request_redirect_requests as requests
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FIELDS = {"end": "结束标志", "level": "等级", "slots": "物品格位", "now": "进行标志", "field30": "字段 30"}
KINDS = ("REQUEST", "ACCEPT", "MESSAGE", "random_stop", "empty_return")


def _check(row, detail):
    require(all(_same(row[k], detail[k]) for k in
                ("source", "blob", "position", "index", "trace", "selected", "before", "header", "script",
                 "stop", "field30_read", "early_change")), "different redirect evidence")
    kind, target = row["status"], row["target"]
    require(kind == target["role"], "different selection type")
    owner = detail["request"] if kind == "MESSAGE" else detail
    require(all(_same(owner[k], row[k]) for k in ("ordinal", "group", "section", "number", "inverted")),
            "different original request")
    if kind == "MESSAGE":
        require(owner["field"] == row["term"][0], "different inverted field")
    else:
        require(_same(detail["term"], row["term"]), "different inverted term")
    if kind == "REQUEST":
        require(_same(detail["target"], target), "different request target")
        return detail["comparison"]["same_input"]
    if kind == "ACCEPT":
        require(_same(detail["selected_number"], target["number"])
                and detail["selected_section"] == target["section"], "different accept target")
        match = detail["standard"]["same_input"] or detail["control"] is not None
        require(match == (detail["status"] in ("opening", "control")), "different acceptance evidence")
        return match
    require(kind == "MESSAGE" and all(_same(detail[k], target[k])
                                      for k in ("ordinal", "group", "section", "number")), "different message target")
    match = any(r["same_input"] for r in detail["witnesses"])
    require(match == (detail["outcome"] == "same_input"), "different message comparison")
    return match


def _join(rows, supplements):
    positions = {}
    for kind, group in supplements.items():
        for detail in group["entries"]:
            i = detail["index"]
            require(type(i) is int and i not in positions, "duplicate or invalid index")
            positions[i] = kind, detail
    results = []
    for row in rows:
        i = row["index"]
        if row["target"] is None:
            require(row["status"] in KINDS[3:] and i not in positions, "unselected case has a target")
            results.append(dict(row, evidence=None, same_input=None))
        else:
            require(i in positions and positions[i][0] == row["status"], "missing or wrong target kind")
            kind, detail = positions.pop(i)
            match = _check(row, detail)
            results.append(dict(row, evidence=detail, same_input=match))
    require(not positions and len(results) == len({r["index"] for r in results}) == 193,
            "unmatched or missing contrast")
    return results


def table(rows):
    yield "| 变化项 | 转接取 | 转交付 | 转消息 | 随机停点 | 空返回 | 合计 | 转选后有同输入对照 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for k, label in [*FIELDS.items(), (None, "合计")]:
        part = [r for r in rows if k is None or r["changed_field"] == k]
        counts = Counter(r["status"] for r in part)
        values = [label, *(counts[n] for n in KINDS), len(part), sum(r["same_input"] is True for r in part)]
        yield "| " + " | ".join(map(str, values)) + " |"


@cache
def _public():
    base = controls.report()
    groups = dict(REQUEST=requests.report(), ACCEPT=accepts.report(), MESSAGE=messages.report())
    rows = _join(base["entries"], groups)
    summary = dict(base["summary"],
                   same_input=dict(Counter(r["status"] for r in rows if r["same_input"] is True)),
                   different_only=dict(Counter(r["status"] for r in rows if r["same_input"] is False)))
    return serialize(dict(schema="stoneage.quest.request-redirect-evidence.r1", summary=summary,
                          sources=dict(controls=base["sha256"], **{k: d["sha256"] for k, d in groups.items()}),
                          entries=rows, sha256=digest(rows), limits=base["limits"]))


def report(*, index=None):
    doc = json.loads(_public())
    if index is not None:
        found = [r for r in doc["entries"] if _same(index, r["index"])]
        require(len(found) == 1, "expected a single-term CONDITIONS address")
        return found[0]
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int)
    mode.add_argument("--table", action="store_true")
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(result["entries"]), sep="\n")
    else:
        print(serialize(result if args.index is not None else {k: result[k] for k in ("summary", "sha256")}))
