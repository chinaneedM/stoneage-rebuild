"""Index independent opening inputs matching the 30 recorded REQUEST -1 posts.

An opening in two ledgers is one comparison target with two source addresses.
A matching state does not establish that the sessions were consecutive.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_minus_evidence as minus
from tools import stoneage_quest_request_unnumbered_deliveries as deliveries
from tools import stoneage_quest_request_unnumbered_issues as issues
from tools import stoneage_quest_request_unnumbered_messages as messages
from tools import stoneage_quest_request_unnumbered_rechecks as rechecks
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

ADDR = ("source", "blob", "position", "trace")
NAMES = dict(early_remove="首窗清格", confirmed_remove="确认后清格", reasserted="重写已有标志",
             message="消息首窗", same_request="选回原接取段", unmatched="未找到相同输入")


def _ref(r):
    return {k:r[k] for k in ADDR}


def _message(r, a, b):
    matched = a["recheck"]
    records = []
    if matched and matched["matches_post"]:
        t = matched["target"]
        require(t["script"] == r["script"] and _same(a["same_script_matches"], [matched["index"]])
                and _same(matched["selected"], [t["ordinal"], t["group"]]), "foreign condition")
        records.append(dict(**_ref(matched), section=t["section"], role=t["role"],
                            **{k:matched[k] for k in ("selected","before","header","stop","early_change")}))
    else:
        require(not a["same_script_matches"], "unaccounted condition")
    for w in b["witnesses"]:
        require(w["script"] == r["script"] and not w.get("roster"), "different actor")
        records.append(dict(**_ref(w), section=w["selected_section"], role=w["selected_type"],
                            **{k:w[k] for k in ("selected","before","header","stop","early_change")}))
    if not records:
        return None
    first = records[0]
    fields = ("section","role","selected","before","header","stop","early_change")
    require(all(_same(w[k],first[k]) for w in records for k in fields)
            and _same(first["before"], r["post"]) and first["stop"] == "return",
            "different observed opening or effect")
    change = first["early_change"]
    if first["role"] == "REQUEST":
        require(_same(first["selected"], [r["ordinal"],r["group"]]) and r["section"] == first["section"]
                and _same(first["header"], r["header"]) and change is None and _same(r["before"],r["post"]),
                "different repeated opening")
        result = "same_request"
    else:
        require(first["role"] == "MESSAGE" and _same(first["header"], [0,4,231]), "wrong message")
        if change is None:
            result = "message"
        elif change[0] == [["remove"]]:
            require(_same(change, [[["remove"]],[5],[],[],r["before"]]), "different early removal")
            result = "early_remove"
        else:
            require(len(r["post"][1]) == 1 and _same(change, [[["take",r["post"][1][0]]],[],[],[],r["post"]]),
                    "expected an unchanged active flag")
            result = "reasserted"
    return dict(result=result, selected=first["selected"], section=first["section"], role=first["role"],
                header=first["header"], input=r["post"], change=change, addresses=[_ref(w) for w in records])


def _accept(r, w, scans):
    i = w["index"]
    require(w["kind"] == "minus" and type(i) is int and 0 <= i < len(scans), "expected MINUS position")
    scan = scans[i]
    require(scan["case"] == "standard" and scan["category"] == "keyword_competing"
            and scan["script"] == r["script"] and _same(scan["before"],r["post"])
            and _same([scan["ordinal"],scan["group"]],w["selected"]) and not scan["keyword"]
            and all(_same(w[k],scan[k]) for k in (*ADDR,"section","selected","header","before","keyword")),
            "wrong delivery comparison")
    trial = scan["trial"]
    stages = trial["stages"]
    require(w["fork"]["reference"] == "reused_trial" and _same(_ref(w["fork"]), _ref(trial))
            and trial["returned"] is True and trial["stop"] == "return" and trial["status"] == "debit_only"
            and _same(trial["replies"], [4,1]) and _same(stages["final"]["selected"],w["selected"])
            and not any(stages[k]["ops"] for k in ("open", "decision", "decline"))
            and _same(stages["final"]["ops"], [["remove"]]) and _same(stages["final"]["reply"],1)
            and _same(trial["removed"],r["added"]) and _same(trial["cleared"], [5])
            and not trial["credit"] and not trial["inserted"] and _same(trial["post"],r["before"]),
            "wrong confirmation or post state")
    return dict(result="confirmed_remove", role="ACCEPT", selected=w["selected"], section=w["section"],
                header=w["header"], input=w["before"], addresses=[_ref(w)], confirmation=_ref(trial),
                final=stages["final"], removed=trial["removed"], post=trial["post"])


def _join(source, checks, news, offers, scans):
    seen = set()
    entries = []
    for r, a, b, c in zip(source, checks, news, offers, strict=True):
        i = r["opening"]["position"][1]
        require(type(i) is int and all(_same(t["index"],i) and all(_same(v,t[k]) for k,v in r.items())
                                      for t in (a,b,c)), "different REQUEST receipt")
        match = _message(r,a,b)
        for w in c["comparisons"]:
            if not w["differences"]:
                require(match is None, "multiple comparison targets")
                match = _accept(r,w,scans)
        result = match["result"] if match else "unmatched"
        if result in ("early_remove","confirmed_remove"):
            require(not r["removed"] and _same(r["added"],[[5,*r["requested"]]]) and len(r["requested"]) == 1
                    and _same(r["before"][0],[]) and _same(r["post"],[r["added"],*r["before"][1:]]),
                    "not an isolated single-slot difference")
        if match:
            for w in match["addresses"]:
                addr = w["blob"], serialize(w["position"])
                require(addr not in seen, "repeated comparison position")
                seen.add(addr)
        entries.append(dict(**r, index=i, comparison=match, result=result))
    require(len(entries) == len({r["index"] for r in entries}) == 30 and len(seen) == 20, "comparison scope")
    return entries


def _summary(entries):
    found = [r for r in entries if r["comparison"]]
    return dict(groups=len(entries), matched=len(found), addresses=sum(len(r["comparison"]["addresses"]) for r in found),
                results=dict(Counter(r["result"] for r in entries)),
                two_sources=[r["index"] for r in found if len(r["comparison"]["addresses"]) == 2],
                original_state=[r["index"] for r in found if r["result"] in ("early_remove","confirmed_remove")])


def table(rows):
    yield "| 无编号接取后态的对照结果 | 条件组数 | 原接取开窗位置 |"
    yield "| --- | ---: | --- |"
    for key, label in NAMES.items():
        ids = [str(r["index"]) for r in rows if r["result"] == key]
        yield f"| {label} | {len(ids)} | {'、'.join(ids)} |"


@cache
def _public():
    docs = dict(issues=issues.report(), checks=rechecks.report(), messages=messages.report(),
                deliveries=deliveries.report(), scans=minus.report())
    rows = _join(*(d["entries"] for d in docs.values()))
    return serialize(dict(schema="stoneage.quest.request-unnumbered-post-matches.r1", entries=rows,
                          sources={k:d["sha256"] for k,d in docs.items()}, summary=_summary(rows),
                          sha256=digest(rows), limits=dict(continuous_play=False, same_run=False, repeatable=False,
                          balance_checked=False, native_effect=False, player_write=False, gameplay=False)))


def report(*, index=None):
    data = json.loads(_public())
    if index is None:
        return data
    found = [r for r in data["entries"] if _same(r["index"], index)]
    require(len(found) == 1, "expected an unnumbered REQUEST opening position")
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
        print(serialize(result if args.index is not None else {k:result[k] for k in ("summary","sha256")}))
