"""Verify replies by actual MESSAGE input, then attribute each condition separately."""
import argparse
from collections import Counter

from tools import stoneage_quest_station_long_messages as lab
from tools import stoneage_quest_message_reply_evidence as ordinary
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-LONG-MESSAGE-REPLIES-20270101.json"
PIN = "3c4603ea278130a79f26c923c037e46b759afd07"


def _bind(doc, cases, original):
    data = doc["records"]
    require(doc["schema"]=="stoneage.quest.long-message-replies.r1" and doc["repeat"]==2
            and doc["base"]==lab.previous.BLOB and doc["sha256"]==digest(data)
            and type(doc["repeat"]) is int and type(doc["rows"]) is int
            and doc["rows"]==len(data)==len(cases) and doc["service_return"] is False
            and doc["player_write"] is False and [r[0] for r in data]==list(cases),
            "different input receipt")
    seen, observations, entries = set(), [], {}
    for i,actions,address in data:
        require(type(i) is int and type(actions) is list and actions==[4] and type(actions[0]) is int,
                "different input ordinal or action")
        ref,state,scan=cases[i]
        before=lab.previous._post(state)
        key=(ref["script"],serialize(before))
        require(key not in seen and ref["header"]==scan[2] and scan[2:]==[[0,4,231],"return",None]
                and ref["selected"] == [scan[0][-1],scan[1][-1]]
                and digest([ref,before,scan,actions])==address, "different action, actor or selection")
        seen.add(key)
        observations.append(dict(index=i,script=ref["script"],before=before,selected=ref["selected"],
                                 section=ref["section"],positions=ref["positions"],replies=actions,trace=address))
        for pos in ref["positions"]:
            require(type(pos) is int and 0<=pos<len(original), "invalid condition position")
            r = original[pos]
            require(pos not in entries and r["script"]==ref["script"] and r["selected"]==ref["selected"]
                    and r["header"]==scan[2], "foreign or repeated condition")
            intended = [r["ordinal"],r["group"]]
            if r["status"]=="selected":
                require(r["reason"] is None and intended==ref["selected"] and r["section"]==ref["section"], "wrong selected owner")
                status="acknowledged"
            else:
                expected="other_section" if r["ordinal"]!=ref["selected"][0] else "other_group"
                require(r["status"]=="redirected" and r["reason"]==expected and intended!=ref["selected"],
                        "wrong redirect")
                status="redirected"
            entries[pos]=dict(index=pos,script=r["script"],intended=intended,section=r["section"],
                              status=status,reason=r["reason"],actual_input=i)
    require(sorted(entries)==list(range(len(original))), "missing group reference")
    return observations,[entries[i] for i in sorted(entries)]


def _coverage(basic, extended):
    _,table=lab.previous.index.collect()
    catalogue={(r["script"],r["ordinal"],j+1):(r["section"],r["group"]) for r in table
               for j in range(len(r["group_sizes"]))}
    require(len(catalogue)==1979,"changed message denominator")
    counts=Counter()
    for tag,rows in (("ordinary",basic),("long",extended)):
        for row in rows:
            key=(row["script"],row["ordinal"],row["group"]) if tag=="ordinary" else (row["script"],*row["intended"])
            require(key in catalogue and catalogue.pop(key)==(row["section"],"no_item_operation"),
                    "repeated or unrelated target")
            counts[row["status"]]+=1
    outside=Counter(kind for _,kind in catalogue.values())
    require(sum(counts.values())+sum(outside.values())==1979, "unbalanced coverage")
    return dict(groups=1979,reviewed=sum(counts.values()),results=dict(counts),other_groups=dict(outside),
                outside=sum(outside.values()),
                outside_targets=digest([[*k,s,c] for k,(s,c) in sorted(catalogue.items())]))


def report():
    doc=_load(NAME,PIN)
    _,original=lab.previous.collect()
    observed,entries=_bind(doc,lab.targets(),original)
    first=ordinary.report()
    coverage=_coverage(first["entries"],entries)
    counts=Counter(len(r["positions"]) for r in observed)
    stats=dict(inputs=len(observed),conditions=len(entries),results=dict(Counter(r["status"] for r in entries)),
               multiplicity={str(k):v for k,v in counts.items()},redirects=dict(Counter(
                   r["reason"] for r in entries if r["status"]=="redirected")))
    return dict(schema="stoneage.quest.long-reply-evidence.r1",entries=entries,observations=observed,
                sources=dict(ordinary=first["sha256"],long=lab.previous.BLOB,receipt=PIN),
                summary=stats,coverage=coverage,sha256=digest([observed,entries]),
                limits=dict(all_messages=False,natural_route=False,service_return=False,player_write=False))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--position",type=int)
    args=parser.parse_args()
    doc=report()
    rows=doc.pop("entries")
    observed=doc.pop("observations")
    if args.position is not None:
        if not 0<=args.position<len(rows):
            parser.error("no long message group at this position")
        doc["condition"]=rows[args.position]
        doc["actual"]=observed[doc["condition"]["actual_input"]]
    print(serialize(doc))
