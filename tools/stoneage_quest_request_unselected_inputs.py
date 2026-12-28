"""Find every unselected CONDITIONS address for the same archived input.

Partition before counting evidence. A repeated scan in CONDITIONS itself,
a different roster and a different field 30 stay outside the independent set.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_competing_groups as competing
from tools import stoneage_quest_request_unselected_controls as controls
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _address(row):
    return serialize([row["source"], row["blob"], row["position"]])


def _inputs(all_rows, stops):
    expected = {r["index"]:r for r in all_rows if r["status"] in ("random_stop", "empty_return")}
    grouped, seen = defaultdict(list), {}
    for r in stops:
        i = r["index"]
        require(type(i) is int and i in expected, "unexpected or repeated stop")
        full = expected.pop(i)
        require(all(k in r and _same(v, r[k]) for k, v in full.items()
                    if k not in ("matches", "groups_compared", "distinct_sections", "first_literal_differs"))
                and not any(m["selected"] for m in full["matches"]), "different condition or choice")
        key = serialize([r["script"], r["before"], r["field30"]])
        for w in r["matches"]:
            require(_same([w["script"],w["before"],w["stop"]], [r["script"],r["before"],r["stop"]])
                    and not w.get("roster") and w["source"] != r["source"]
                    and _same(w["field30"], r["field30"] if r["number"] == 2 else None),
                    "invalid independent input")
            require(seen.setdefault(_address(w), key) == key, "address shared by different inputs")
        grouped[key].append((r, full))
    require(not expected and len(stops) == 115, "missing unselected input")
    for pairs in grouped.values():
        r = pairs[0][0]
        common = ("source","blob","script","before","field30","status","selected","stop","header","trace",
                  "matches","different_field30","different_roster","same_receipt")
        require(all(all(_same(a[k], r[k]) for k in common) for a,_ in pairs),
                "equal input has different comparison")
        occurrences = [dict(index=a["index"], position=a["position"], ordinal=a["ordinal"],
                            group=a["group"], section=a["section"], number=a["number"], inverted=a["inverted"],
                            term=a["term"], changed_field=a["changed_field"], field30_read=a["field30_read"],
                            true_groups=b["matches"]) for a,b in pairs]
        yield dict(**{k:r[k] for k in common}, indices=[o["index"] for o in occurrences], occurrences=occurrences)


def _summary(rows):
    def counts(group):
        return dict(inputs=len(group), trials=sum(len(r["indices"]) for r in group),
                    scripts=len({r["script"] for r in group}),
                    fields=dict(Counter(o["changed_field"] for r in group for o in r["occurrences"])))
    return dict(total=counts(rows), independent=counts([r for r in rows if r["matches"]]),
                pending=counts([r for r in rows if not r["matches"]]),
                distinct_controls=len({_address(w) for r in rows for w in r["matches"]}),
                repeated=[r["indices"] for r in rows if len(r["indices"]) > 1],
                literal_match=[o["index"] for r in rows for o in r["occurrences"] if o["true_groups"]])


def table(rows):
    yield "| 暂缺独立同输入对照的脚本 | 输入数 | CONDITIONS 原始位置 |"
    yield "| --- | ---: | --- |"
    pending = defaultdict(list)
    for row in rows:
        if not row["matches"]:
            pending[row["script"]].append("、".join(map(str, row["indices"])))
    for path, groups in sorted(pending.items()):
        yield f'| `{path}` | {len(groups)} | {" / ".join(groups)} |'


@cache
def _public():
    trials, references = competing.report(), controls.report()
    rows = list(_inputs(trials["entries"], references["entries"]))
    counts, prior = _summary(rows), references["summary"]
    require([counts["distinct_controls"], counts["independent"]["inputs"], counts["independent"]["trials"]]
            == [prior["matched_addresses"], prior["matched_inputs"], prior["matched_trials"]],
            "different distinct control totals")
    return serialize(dict(schema="stoneage.quest.request-unselected-inputs.r1", entries=rows, summary=counts,
                          sources=dict(comparisons=trials["sha256"], controls=references["sha256"]),
                          sha256=digest(rows), limits=references["limits"]))


def report(*, index=None):
    data = json.loads(_public())
    if index is not None:
        matches = [r for r in data["entries"] if type(index) is int and index in r["indices"]]
        require(len(matches) == 1, "expected an unselected CONDITIONS position")
        return matches[0]
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int)
    mode.add_argument("--pending", action="store_true")
    args = parser.parse_args()
    try:
        data = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    if args.pending:
        print(*table(data["entries"]), sep="\n")
    else:
        print(serialize(data if args.index is not None else {k:data[k] for k in ("summary","sha256")}))
