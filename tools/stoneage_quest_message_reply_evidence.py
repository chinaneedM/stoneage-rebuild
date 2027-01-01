"""Reconcile reply addresses, silent returns and still unselected MESSAGE groups."""
import argparse
from collections import Counter

from tools import stoneage_quest_station_message_replies as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-MESSAGE-REPLIES-20270101.json"
PIN = "045e23fbdec125b9b3c33f40e03950cefd714dbc"


def _reply(target, actions, identity, counts):
    ref, state, original = target
    before = lab.ordinary._post(state)
    if original[2] == [0,32,231]:
        require(original[:2]==[[0],[1]] and len(counts)==len(actions)+1 and counts[0]==1
                and all(type(n) is int and 0<=n<=2 for n in counts)
                and all(n==0 or k==32 for k,n in zip(actions,counts[1:],strict=True)), "different page checks")
    else:
        require(not counts and actions==[4],"different ordinary reply")
    require(actions and all(type(k) is int for k in actions) and actions[:-1]==[32]*(len(actions)-1)
            and actions[-1] in (1,4,32)
            and ref["header"] == original[2] == [0,actions[0],231] and ref["effect"] is None
            and original[3:] == ["return",None] and ref["status"] == "selected"
            and ref["selected"] == [ref["ordinal"],ref["group"]]
            and ref["physical_selected"] == [original[0][-1],original[1][-1]]
            and digest([ref,before,original,actions,counts]) == identity,"different actor, selection or page order")
    return dict(script=ref["script"],ordinal=ref["ordinal"],group=ref["group"],section=ref["section"],
                before=before,physical=ref["physical_selected"],replies=actions,identity=identity,page_checks=counts)


def _records(doc):
    targets, silent = lab.targets()
    rows = doc["records"]
    require(doc["schema"]=="stoneage.quest.message-replies.r1" and doc["base"] == lab.ordinary.BLOB
            and doc["alternate"] == lab.alternate.BLOB and doc["silent"]==digest(silent)
            and doc["repeat"]==2 and doc["player_write"] is False and doc["service_return"] is False
            and doc["rows"]==len(rows)==len(targets) and doc["sha256"]==digest(rows)
            and [(r[0],r[1]) for r in rows] == list(targets), "different message batch")
    require([p[:2] for p in doc["page_checks"]]==[["base",716],["base",717]],"different page windows")
    pages = {(k,i):counts for k,i,counts in doc["page_checks"]}
    bound = {}
    for kind,i,actions,identity in rows:
        r = _reply(targets[kind,i],actions,identity,pages.get((kind,i),[]))
        bound[kind,i] = dict(r,source=kind,index=i)
    return bound,set(silent)


def _positions():
    targets, redirects = lab.alternate._original()
    doc = lab.ordinary.collect()
    added,_ = lab.alternate.collect()
    vectors = lab.ordinary._vectors(lab.ordinary._keys(targets),doc["inputs"])
    cases = [(key,state) for key,tag,state in lab.alternate._cases(redirects,added["supplements"]) if state is not None]
    for kind,inputs,data in (("base",vectors,doc),("alternate",cases,added)):
        for i,((key,state),raw) in enumerate(zip(inputs,lab.ordinary.long._expand(data),strict=True)):
            ref = lab.ordinary._entry(targets,key,state,raw)
            yield kind,i,key,ref,state


def _bind(records,silent):
    groups = {}
    for kind,i,key,ref,state in _positions():
        if kind == "base":
            require(key not in groups,"repeated base group")
            groups[key] = dict(script=key[0],ordinal=key[1],group=key[2],section=ref["section"],
                               status=ref["status"],positions=[])
        owner = groups[key]
        require(ref["section"]==owner["section"] and (kind=="base" or owner["status"]=="redirected"),
                "different target section or invalid alternate")
        slot = dict(source=kind,index=i,before=lab.ordinary._post(state),physical=ref["physical_selected"],
                    selected=ref["selected"],header=ref["header"],status=ref["status"])
        if ref["status"]=="selected":
            if ref["header"] is None:
                require((kind,i) in silent and (kind,i) not in records,"reply on silent return")
                silent.remove((kind,i))
                slot["status"]="silent"
            else:
                item = records.pop((kind,i))
                require(item["section"] == ref["section"] and item["before"] == slot["before"]
                        and item["physical"] == slot["physical"] and item["group"]==key[2],
                        "reply belongs to a different position")
                slot.update(status="acknowledged",replies=item["replies"],identity=item["identity"],page_checks=item["page_checks"])
            owner["status"] = slot["status"]
        owner["positions"].append(slot)
    require(not records and not silent and len(groups)==1046, "unbound response")
    return list(groups.values())


def report():
    archive = _load(NAME,PIN)
    records,silent = _records(archive)
    rows = _bind(records,silent)
    all_positions = [p for row in rows for p in row["positions"]]
    counts = Counter(r["status"] for r in rows)
    by_source = {kind:dict(Counter(p["status"] for p in all_positions if p["source"]==kind))
                 for kind in ("base","alternate")}
    summary = dict(groups=len(rows),outcomes=dict(counts),positions=len(all_positions),sources=by_source,
                   scripts=len({r["script"] for r in rows}),sections=len({(r["script"],r["ordinal"]) for r in rows}),
                   lengths=dict(Counter(str(len(p["replies"])) for p in all_positions if "replies" in p)))
    return dict(schema="stoneage.quest.message-reply-evidence.r1",summary=summary,entries=rows,
                sources=dict(replies=PIN,base=archive["base"],alternate=archive["alternate"]),sha256=digest(rows),
                limits=dict(gameplay=False,player_write=False,natural_route=False,service_return=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",choices=("base","alternate"),default="base")
    parser.add_argument("--index",type=int)
    args = parser.parse_args()
    doc = report()
    entries = doc.pop("entries")
    if args.index is not None:
        doc["entry"] = next((r for r in entries if any((p["source"],p["index"]) ==
                            (args.source,args.index) for p in r["positions"])),None)
        if doc["entry"] is None:
            parser.error("no message at this address")
    print(serialize(doc))
