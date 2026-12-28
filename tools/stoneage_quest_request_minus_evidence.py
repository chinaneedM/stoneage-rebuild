"""Find an unnumbered offer by its scan or by its original input address.

This comparison covers standard and supplementary scans. Outcomes are only
joined for the keyword and ordinary service archives reviewed in this pass.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_minus_keywords as keywords
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_redirects as redirects
from tools import stoneage_quest_request_minus_services as services
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

LABELS = {"keyword_competing":"关键词对照", "service_decisions":"服务选择", "prior_exchange":"历史物品交换",
          "other":"其他选中组", "redirected":"标准输入转选", "control":"附加扫描"}


def _bound(base, by_category):
    extra = {}
    for kind, subset in by_category.items():
        for row in subset:
            i = row["index"]
            require(type(i) is int and i not in extra and row["category"] == kind, "wrong comparison address")
            extra[i] = row
    rows, seen = [], set()
    for i, parent in enumerate(sorted([*base["entries"], *base["controls"]], key=lambda r:r["index"])):
        require(_same(parent["index"], i) and _same(parent["position"], ["scans",i]), "wrong scan sequence")
        kind = parent["category"]
        r = extra.pop(i, None)
        require((r is not None) == (kind in by_category), "missing or foreign evidence")
        if r is None:
            r = parent
        require(all(k in r and _same(v, r[k]) for k,v in parent.items()), "different opening ownership")
        evidence, removed, status = None, None, "opening_only"
        if kind == "keyword_competing":
            evidence = r["trial"]
            returned = evidence["returned"]
            require(returned is ("post" in evidence) and returned is ("partial_snapshot" not in evidence)
                    and evidence["cleared"] and not evidence["inserted"], "wrong debit or returned state")
            removed = evidence["removed"]
            status = "returned_debit" if returned else "service_stop"
        elif kind == "service_decisions":
            require(r["post_observed"] is False and r["service_return_observed"] is False,
                    "service decision cannot verify post-state")
            evidence, removed, status = r["decision"], r["slot_items"], "service_stop"
        if evidence is not None:
            key = evidence["source"], serialize(evidence["position"])
            require(key not in seen and all(slot in r["before"][0] for slot in removed),
                    "duplicate trial or foreign slot")
            seen.add(key)
        rows.append(dict(**r, evidence_status=status, observed_removed=removed))
    require(not extra and len(rows) == 417 and len(seen) == 107, "incomplete comparison")
    return rows


def _summary(rows):
    result = {}
    for kind in LABELS:
        part = [r for r in rows if r["category"] == kind]
        counts = Counter(r["evidence_status"] for r in part)
        result[kind] = dict(scans=len(part), openings=counts["opening_only"], returned=counts["returned_debit"],
                            stopped=counts["service_stop"], cleared=sum(bool(r["observed_removed"]) for r in part))
    return result


def table(rows):
    yield "| 核查范围 | 扫描数 | 本表仅列首窗 | 已返回且只扣物 | 服务停点 | 观察到清格的扫描 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: |"
    for kind, counts in _summary(rows).items():
        values = [LABELS[kind], *(counts[k] for k in ("scans","openings","returned","stopped","cleared"))]
        yield "| " + " | ".join(map(str,values)) + " |"


@cache
def _public():
    base, key, service, redirect = positions.report(), keywords.report(), services.report(), redirects.report()
    rows = _bound(base, dict(keyword_competing=key["entries"], service_decisions=service["entries"],
                            redirected=redirect["entries"], control=redirect["controls"]))
    return serialize(dict(schema="stoneage.quest.request-minus-evidence.r1", entries=rows, summary=_summary(rows),
                          sha256=digest(rows), sources=dict(positions=base["sha256"], keywords=key["sha256"],
                          services=service["sha256"], redirects=redirect["sha256"]),
                          limits=dict(complete_replies=False, service_return=False, gameplay=False, player_write=False)))


def report(*, index=None, input_index=None):
    doc = json.loads(_public())
    if index is not None:
        require(input_index is None and type(index) is int and 0 <= index < len(doc["entries"]),
                "expected an absolute scan index only")
        return doc["entries"][index]
    if input_index is not None:
        group = [r for r in doc["entries"] if _same(r["input_index"], input_index)]
        require(len(group) in (1,2) and group[0]["case"] == "standard", "expected an original input index")
        return group
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int)
    mode.add_argument("--input-index", type=int)
    mode.add_argument("--table", action="store_true")
    args = parser.parse_args()
    try:
        data = report(index=args.index, input_index=args.input_index)
    except ValueError as exc:
        parser.error(str(exc))
    if args.table:
        print(*table(data["entries"]), sep="\n")
    elif args.index is not None or args.input_index is not None:
        print(serialize(data))
    else:
        print(serialize({k:data[k] for k in ("summary","sha256")}))
