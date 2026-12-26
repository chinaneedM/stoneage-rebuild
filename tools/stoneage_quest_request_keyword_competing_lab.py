"""Disposable save checks for competing keyword-path ACCEPT observations.

Never save a debit with no evidenced award. The state at a stopped service
describes only a partial callback and is never a new starting fixture.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_keyword_competing as audit
from tools import stoneage_quest_request_keyword_endpoints as endpoints
from tools import stoneage_quest_request_keyword_paths_lab as fixtures
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize

SLOT = fixtures.SLOT
FIELDS = ("script","ordinal","group","section","width","before","selected","header")


@cache
def _inputs():
    offers = endpoints.offers
    scripts = {prefix+s for _,prefix,start,_,ends,_,_ in endpoints.FAMILIES for s in (start,*ends)}
    targets = offers._targets()
    cases = offers._cases(offers._keys(targets),offers.collect()["inputs"])
    states = {}
    for (p,i,j),tag,state,word in cases:
        if p not in scripts:
            continue
        ref = targets[p,i]
        owner = p,i,j,ref["section"]
        require(tag=="standard" and not word and owner not in states and len(state.ids)==1,
                "ambiguous prior opening")
        states[owner] = state,len(ref["group_sizes"])
    require(len(states)==72,"prior opening coverage")
    return MappingProxyType(states)


def _classify(record,state):
    require(serialize(record["before"])==serialize(_post(state))
            and record["selected"]==[record["ordinal"],record["group"]]
            and record["header"]==[0,12,235],"unverified selection")
    row = record["outcome"]
    if record["branch"]=="decline":
        require(row["reply"]==8 and row["stop"]=="return" and row["header"] is None and not row["ops"]
                and serialize(row["post"])==serialize(record["before"]),"changed cancellation")
        return "cancelled"
    require(record["branch"]=="confirm" and row["confirmation"]==[0,1,430] and row["replies"]==[4,1]
            and row["ops"]==[["remove"]] and row["cleared"]==[5]
            and type(row["debit"]) is int and row["debit"]==1
            and not row["credit"] and not row["inserted"] and row["grant"] is None
            and serialize(row["post"])==serialize([[],*record["before"][1:]]),"unexpected debit effect")
    scans = [[i,j] for i,j in zip(row["checks"],row["groups"],strict=True) if j>0]
    require(serialize(scans)==serialize([record["selected"]]*2),"changed confirmation selection")
    if record["width"]==7:
        require(row["status"]=="service_stop" and row["stop"]=="_NPC_RandItemGet"
                and row["outer"] is None,"invented service return")
        return "service_refused"
    require(record["width"] in (1,4) and row["status"]=="debit_only" and row["stop"]=="return"
            and type(row["outer"]) is int and row["outer"]==1,"unverified return")
    return "debit_refused"


def _build(entries):
    inputs = _inputs()
    plans,owners = {},set()
    for i,row in enumerate(entries):
        owner = row["script"],row["ordinal"],row["group"],row["section"]
        require(type(row["ordinal"]) is type(row["group"]) is int
                and owner in inputs and owner not in owners,"missing or duplicated owner")
        owners.add(owner)
        state,width = inputs[owner]
        require(type(row["width"]) is int and row["width"]==width,"group count changed")
        identity = {k:row[k] for k in FIELDS}
        confirm = {k:v for k,v in row.items() if k not in FIELDS and k!="decline"}
        for branch,outcome in (("decline",row["decline"]),("confirm",confirm)):
            record = dict(identity,branch=branch,outcome=outcome)
            goal = _classify(record,state)
            plans[f"{i}-{branch}"] = state,((serialize(record),goal),)
    require(set(inputs)==owners and len(plans)==144,"missing competing input")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(audit.report()["entries"])


class _Trial(fixtures._Trial):
    prefix = "competing-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def _records():
    return {name:json.loads(plan[0][0]) for name,(_,plan) in _plans().items()}


def _peers(name,records):
    # Each replacement shares some visible properties with the genuine
    # record. No individual property suffices to bind a callback.
    row = records[name]
    found = {}
    for other in records.values():
        same_owner = row["script"]==other["script"] and row["ordinal"]==other["ordinal"]
        if row["branch"]!=other["branch"]:
            if same_owner and row["group"]==other["group"]:
                found["opposite_reply"] = other
        elif same_owner and row["group"]!=other["group"]:
            found["sibling_group"] = other
        elif row["script"]!=other["script"]:
            if row["selected"]==other["selected"]:
                found["same_selection"] = other
            if row["section"]==other["section"]:
                found["same_section_digest"] = other
    return found


def report():
    records = _records()
    counts,rejected = Counter(),Counter()
    for name,record in records.items():
        with _Trial(name) as trial:
            before = trial.store.load(SLOT).encode("utf-8")
            trial.reopen()
            for reason,foreign in _peers(name,records).items():
                require(trial.apply(foreign)=="unexpected" and trial.index==0,"foreign callback accepted")
                rejected[reason] += 1
            counts[trial.apply(record)] += 1
            trial.reopen()
            require(trial.store.load(SLOT).encode("utf-8")==before and trial.apply(record)=="closed",
                    "competing result written or reused")
    require(counts==dict(cancelled=72,service_refused=42,debit_refused=30)
            and rejected==dict(opposite_reply=144,sibling_group=132,same_selection=130,same_section_digest=36),
            "competing save coverage")
    return dict(schema="stoneage.quest.request-keyword-competing-lab.r1",source=audit.BLOB,
                previous=endpoints.offers.BLOB,sections=18,groups=72,profiles=len(records),counts=dict(counts),
                substitutions_rejected=dict(rejected),limits=dict(player_write=False,service_result=False,
                native_rollback=False,partial_debit_saved=False,gameplay_enabled=False))


if __name__=="__main__":
    print(serialize(report()))
