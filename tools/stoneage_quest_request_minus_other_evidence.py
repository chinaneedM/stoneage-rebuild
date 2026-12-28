"""Group historical comparisons by MINUS scan, keeping original addresses.

A matching input is an independent observation. The opening itself never
received a reply. A missing field is not a match, a stop is not a return,
and repeated archive projections do not increase the witness count.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_minus_adjacent as adjacent
from tools import stoneage_quest_request_minus_compact as compact
from tools import stoneage_quest_request_minus_credits as credits
from tools import stoneage_quest_request_minus_flag_controls as flag_controls
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_sink_stops as sink_stops
from tools import stoneage_quest_request_minus_ticket_checks as ticket_checks
from tools import stoneage_quest_request_minus_warp_checks as warp_checks
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FAMILIES = dict(GetStone="有金额发放声明", NpcWarp="有转移声明", other="其余")
RESULTS = ("returned", "stopped", "comparison_only", "opening_only")


def _address(w):
    return w["blob"], serialize(w["position"])


def _ref(kind, op, w):
    unknown = w.get("unknown", [])
    same = not (unknown or w["differences"])
    if kind == "ticket_checks":
        require(not same and w["prior"] is None and w["starts_at_target"] and w["stop"] == "return",
                "repeated or unrelated ticket")
        status = "ticket"
    else:
        require(w["same_input"] is same and (not same or _same(w["before"], op["before"])),
                "different or incomplete input")
        status = w["status"] if kind != "sink_stops" else "service_stop"
    verdict = "comparison"
    if same and status == "complete":
        require(w["stop"] == "return" and w["same_selection"] and "post" in w,
                "unverified return")
        verdict = "returned"
    elif same and status == "service_stop" and not w.get("fault"):
        require(w["stop"] == "_NPC_EventWarpNpc" and not w.get("closed") and "post" not in w,
                "unverified service boundary")
        verdict = "stopped"
    elif same:
        require(status in ("factory", "insert", "reselected", "declined") or w.get("fault"),
                "unclassified control")
        verdict = "control"
    return dict(archive=kind, source=w["source"], blob=w["blob"], position=w["position"], trace=w["trace"],
                status=status, stop=w["stop"], same_input=same, unknown=unknown, differences=w["differences"],
                verdict=verdict)


def _join(parent, catalogue, archives):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "wrong MINUS scope")
    rows = {}
    for op in parent["entries"]:
        if op["category"] != "other":
            continue
        b = catalogue[op["catalogue_index"]]
        kinds = set(b["source_operations"]).intersection({"GetStone", "NpcWarp"})
        require(op["status"] == "selected" and op["section"] == b[positions.SECTION] and len(kinds) <= 1
                and _same([op["script"], op["ordinal"]], [b["script_path"], b["script_block_ordinal"]])
                and _same(op["selected"], [op["ordinal"], op["group"]]), "wrong selected group")
        rows[op["index"]] = dict(**op, family=next(iter(kinds), "other"), witnesses=[])
    seen, links = {}, {}
    for kind, report in archives.items():
        require(report["sources"]["positions"] == parent["sha256"]
                and digest(report["entries"]) == report["sha256"], "different comparison set")
        for op in report["entries"]:
            i = op["index"]
            require(type(i) is int and type(op["input_index"]) is int and 0 <= op["input_index"] < len(parent["entries"]),
                    "invalid scan or input")
            orig = parent["entries"][op["input_index"]]
            require(all(_same(op[k], v) for k,v in orig.items()), "foreign opening")
            if i not in rows:
                require(kind == "ticket_checks" and orig["category"] == "prior_exchange", "wrong scope")
                continue
            row = rows[i]
            for w in op["witnesses"]:
                key = _address(w)
                require(key not in seen, "duplicate reply")
                seen[key] = (i, w["source"], w["trace"])
                row["witnesses"].append(_ref(kind, op, w))
            prior = [w["prior"] for w in op.get("repeated", [])] if kind == "ticket_checks" else (
                    op.get("adjacent", []) if kind == "credits" else op.get("prior", []))
            for w in prior:
                key = _address(w)
                require(key not in links, "duplicate archive reference")
                links[key] = (i, w["source"], w["trace"])
    require(len(links) == 65 and all(seen.get(k) == v for k,v in links.items()), "unmatched prior reference")
    require(len(rows) == 228 and len(seen) == 146, "missing group or record")
    for r in rows.values():
        decisions = [w for w in r["witnesses"] if w["verdict"] in ("returned", "stopped")]
        require(len(decisions) <= 1 and (decisions or not any(w["same_input"] for w in r["witnesses"])),
                "ambiguous outcome or unmatched control")
        r["result"] = decisions[0]["verdict"] if decisions else (
            "comparison_only" if r["witnesses"] else "opening_only")
    return list(rows.values())


def _summary(rows):
    refs = [w for r in rows for w in r["witnesses"]]
    return dict(groups=len(rows), scripts=len({r["script"] for r in rows}),
                sections=len({r["catalogue_index"] for r in rows}), observations=len(refs),
                results=dict(Counter(r["result"] for r in rows)), verdicts=dict(Counter(w["verdict"] for w in refs)),
                sources=dict(Counter(w["archive"] for w in refs)),
                returned=[r["index"] for r in rows if r["result"] == "returned"],
                stopped=[r["index"] for r in rows if r["result"] == "stopped"])


def table(rows):
    yield "| 分组 | 组数 | 同输入返回 | 同输入停点 | 仅有异输入或缺字段对照 | 仅有首窗 | 独立记录 |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"
    for kind, label in [*FAMILIES.items(), (None, "合计")]:
        s = _summary([r for r in rows if kind is None or r["family"] == kind])
        cells = [label, s["groups"], *(s["results"].get(k, 0) for k in RESULTS), s["observations"]]
        yield "| " + " | ".join(map(str, cells)) + " |"


@cache
def _public():
    parent = positions.report()
    archives = dict(compact=compact.report(), adjacent=adjacent.report(), sink_stops=sink_stops.report(),
                    flag_controls=flag_controls.report(), credits=credits.report(),
                    ticket_checks=ticket_checks.report(), warp_checks=warp_checks.report())
    rows = _join(parent, frozen_catalogue()["source_event_blocks"], archives)
    return serialize(dict(schema="stoneage.quest.request-minus-other-evidence.r1", entries=rows,
                          sources=dict(positions=parent["sha256"], **{k:v["sha256"] for k,v in archives.items()}),
                          summary=_summary(rows), sha256=digest(rows),
                          limits=dict(same_trial=False, inferred_reward=False, service_return=False,
                                      full_route=False, player_write=False, gameplay=False)))


def report(*, index=None):
    data = json.loads(_public())
    if index is None:
        return data
    found = [r for r in data["entries"] if _same(index, r["index"])]
    require(len(found) == 1, "expected a scan index in the 228-group scope")
    return found[0]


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
        print(serialize(result if args.index is not None else {k: result[k] for k in ("summary","sha256")}))
