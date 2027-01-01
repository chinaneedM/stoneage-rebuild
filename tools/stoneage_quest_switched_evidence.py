"""Join the 22 condition changes selecting another REQUEST or ACCEPT address."""
import argparse
from collections import Counter

from tools import stoneage_quest_issue_evidence as issued
from tools import stoneage_quest_lifecycle_frontier as lifecycle
from tools import stoneage_quest_currency_returns as currency
from tools import stoneage_quest_redirect_evidence as links
from tools import stoneage_quest_station_switched_inputs as changes
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-SWITCHED-REPLIES-20270101.json"
PIN = "4aff8c1e7fdc2a25c3d474177ee99fe854f8f60f"


def _additional(receipt):
    targets = changes.targets()
    rows = links._check(receipt,"switched-inputs",list(targets))
    require(receipt["inputs"] == changes.PIN and receipt["intended_selection"] is False,
            "incorrect switch scope")
    mail = changes.ordinary.targets()[0][34]
    cash = changes.credit.targets()[0][59]
    extra = {}
    for i,identity,yes,no in rows:
        target = targets[i]
        require(identity == digest({k:v for k,v in target.items() if k!="state"}), "different target or actor")
        if i == 6:
            ref = changes._bind(target,mail)[0]
            details = links._ordinary_reply(ref,yes,no)
        elif i == 17:
            ref = changes._bind(target,cash)[0]
            checked = currency._credit(ref,yes,no)
            details = dict(status="returned",funds=checked["funds"],effects=checked["effects"])
        else:
            require(target["role"] == "REQUEST" and issued._check_branch(target,no,False) == "declined",
                    "unconfirmed refusal")
            details = dict(status=issued._check_branch(target,yes,True), added=list(map(list,zip(yes[6],yes[5],strict=True))),
                           cleared=yes[4], post=yes[7])
        extra[i] = dict(source="switch",position=["records",len(extra)],trace=digest([i,identity,yes,no]),
                        **details)
    return extra


def _issue(r, replies):
    first = r["comparison"]
    require(first["same_input"] and not first["differences"] and first["before"] == r["before"],
            "different issue input")
    if r["same_input_replies"]:
        return dict(source="independent_issue",status="recorded",references=r["same_input_replies"])
    pos = first["position"][1]
    old = replies[pos]
    require(first["position"] == ["observations",pos] and old["before"] == r["before"]
            and old["section"] == r["target"]["section"] and old["group"] == r["selected"][1]
            and old["opening"][0] == r["selected"] and not old["field30"]
            and digest(old["opening"]) == r["trace"], "incorrect issue comparison")
    return dict(source="issue_replies",position=pos,status=old["status"],trace=digest(old))


def _accept(r, replies):
    if r["status"] == "control":
        ctrl = r["control"]
        require(ctrl["before"] == r["before"] and ctrl["selected"][0] == r["selected"],
                "foreign control")
        return dict(source="mail",position=ctrl["position"],status="returned",trace=ctrl["trace"])
    std = r["standard"]
    pos = std["position"][1]
    old = replies[pos]
    require(r["status"] == "opening" and std["same_input"] and old["status"] == "returned"
            and old["section"] == r["selected_section"] and std["position"] == ["scans",pos]
            and old["before"] == r["before"] == std["before"] and not old["keyword"]
            and old["header"] == r["header"] and [old["ordinal"],old["group"]] == r["selected"],
            "incorrect delivery comparison")
    return dict(source="ordinary",position=pos,status="returned",trace=digest(old))


def report():
    receipt = _load(NAME,PIN)
    others = _load(links.REDIRECT,links.REDIRECT_PIN)
    require(all(receipt[k] == others[k] for k in ("commit","run","job")), "unrelated input batch")
    extra = _additional(receipt)
    previous = {r["index"]:r for r in issued.report(lifecycle.report())["entries"]}
    deliveries = {r["index"]:r for r in links.ordinary.report()["entries"]}
    records = []
    for label, group in (("REQUEST",changes.issues),("ACCEPT",changes.deliveries)):
        for r in group.report()["entries"]:
            i = r["index"]
            if i in extra:
                result = extra.pop(i)
            elif label == "REQUEST":
                result = _issue(r,previous)
            else:
                result = _accept(r,deliveries)
            records.append(dict(index=i,script=r["script"],ordinal=r["ordinal"],group=r["group"],
                                section=r["section"],before=r["before"],selected=r["selected"],
                                selection_type=label,selected_section=(r["target"]["section"] if label=="REQUEST"
                                                                      else r["selected_section"]),
                                evidence=result,opening=r["trace"]))
    records.sort(key=lambda r:r["index"])
    require(not extra and len({r["index"] for r in records}) == len(records) == 22,
            "unused or duplicate reply")
    summary = dict(inputs=len(records),selections=dict(Counter(r["selection_type"] for r in records)),
                   sources=dict(Counter(r["evidence"]["source"] for r in records)))
    return dict(schema="stoneage.quest.switched-evidence.r1", entries=records, summary=summary,
                receipt=PIN,sha256=digest(records),limits=dict(gameplay=False,player_write=False,
                                                            intended_selection=False,live_wallet=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index",type=int)
    args = parser.parse_args()
    doc = report()
    rows = doc.pop("entries")
    if args.index is not None:
        doc["entry"] = next((r for r in rows if r["index"] == args.index),None)
        if doc["entry"] is None:
            parser.error("no REQUEST or ACCEPT switch at this address")
    print(serialize(doc))
