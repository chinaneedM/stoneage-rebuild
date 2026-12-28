"""Resolve marked and unmarked tour withdrawal references by original input.

Four starts and 48 carried keyword stages already exist. This joins their
144 alternative ACCEPT records without running a new callback. Marked
alternatives have digest-bound reconstructed phases; unmarked alternatives
reference their archived raw phases. Never turn either into a continuous
withdrawal/reissue, random reward or player save.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_cleanup_reissue as cleanup
from tools import stoneage_quest_request_keyword_competing as competing
from tools import stoneage_quest_request_keyword_forks as forks
from tools import stoneage_quest_request_keyword_paths as paths
from tools import stoneage_quest_request_minus_keywords as minus
from tools import stoneage_quest_request_unnumbered_deliveries as deliveries
from tools import stoneage_quest_request_unnumbered_post_matches as posts
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

ADDR = ("source","blob","position","trace")
OWNER = ("script","ordinal","group","section")
STARTS = {"jaruga/event/oev_0":(2552,2), "sainasu/event/oev_0cd":(2575,17)}


def _key(row):
    return tuple(row[k] for k in OWNER)


def _receipt_map(doc):
    return {_key(r)[:3]:r for r in doc["entries"]}


def _bind(record, i, row, detail, marked):
    require(_same([record[k] for k in OWNER],[row[k] for k in OWNER])
            and _same(record["cleared"],[5]) and not record["observed_slots"],"different fork identity")
    evidence = row["carried"] if marked else row["replay"]
    require(_same(evidence["record_index"],i) and _same(evidence["start"],record["start"])
            and _same(evidence["step"],record["step"])
            and evidence["observation_sha256"]==record["observation_sha256"],"different fork reference")
    raw = detail["trials"][row["trial"]["index"]]
    require(digest(raw)==row["trial"]["trace"]
            and _same(detail["keys"][row["trial"]["index"]],list(_key(row))),"foreign raw trial")
    before=record["before"]
    require(len(before[0])==1 and _same(before[0],[[5,row["item"]]])
            and _same([*before[:2],*before[3:]],[*row["before"][:2],*row["before"][3:]]),
            "different fork actor")
    state=Start((row["item"],),tuple(before[1]),tuple(before[2]),before[3],before[4])
    reconstructed=forks._expected(raw,state)
    require(digest(reconstructed)==record["observation_sha256"],"changed phase projection")
    if marked:
        require(_same(evidence["before"],before) and evidence["differences"]==["end"]
                and evidence["source"]==forks.NAME and evidence["blob"]==forks.BLOB,
                "unbound marked digest")
        ref=dict(source=evidence["source"],blob=evidence["blob"],position=evidence["position"],
                 observation_sha256=evidence["observation_sha256"],level="marked_digest")
    else:
        require(_same(row["before"],before) and _same(evidence["reuses_trial"],row["trial"]["index"])
                and _same(raw,reconstructed),"different baseline replay")
        ref=dict(**{k:row["trial"][k] for k in ("source","blob","position")},
                 observation_sha256=row["trial"]["trace"],level="raw_trial")
    final=reconstructed["final"]
    returned=record["completed_callback"]
    require(returned is (record["status"]=="debit_only") and
            final["stop"]==record["stop"]==("return" if returned else competing.RANDOM)
            and _same(final["cleared"],[5]) and _same(final["post"],[[],*before[1:]])
            and not final["credit"] and not final["inserted"]
            and _same(final["outer"],1 if returned else None),"unverified return or stop")
    return dict(**ref,record_index=i,script=row["script"],ordinal=row["ordinal"],group=row["group"],
                section=row["section"],before=before,stop=record["stop"],returned=returned,cleared=[5],
                **({"post":final["post"]} if returned else {"partial_snapshot":final["post"]}))


def _join_histories(histories, records, parent, detail):
    by_owner={_key(r):r for r in parent}
    by_step=defaultdict(list)
    for i,r in enumerate(records):
        by_step[tuple(r["start"]),r["step"]].append((i,r))
    require(len(by_owner)==72 and len(by_step)==48 and len(records)==144,"changed alternative population")
    result=[]
    used=set()
    for h in histories:
        start=tuple(h["start"])
        p,o,g=start
        item,flag=STARTS[p]
        require(o in (5,6) and g==1 and len(h["steps"])==12,"wrong tour start")
        marked=o==5
        expected=[[],[],[flag] if marked else [],1,20]
        state=h["initial"]
        require(_same(h["before"],expected) and _same(state,[[[5,item]],*expected[1:]]),
                "different carried starting state")
        steps=[]
        for n,step in enumerate(h["steps"],1):
            require(_same(state,step["before"]) and _same(state[0],[[5,item+n-1]])
                    and _same(step["post"],[[[5,item+n]],*state[1:]]),"different carried stage")
            selected=[r for r in step["choices"] if r["status"]=="selected"]
            require(selected and all(_same(r["post"],step["post"]) for r in selected),
                    "different keyword successor")
            candidates=by_step.pop((start,n))
            require(len(candidates)==3,"wrong competing choices")
            alternatives=[]
            for i,r in candidates:
                require(i not in used and _same(r["before"],state),"wrong step or actor")
                used.add(i)
                alternatives.append(_bind(r,i,by_owner[_key(r)],detail,marked))
            steps.append(dict(step=n,before=state,post=step["post"],
                              keyword_selected=[dict(script=r["script"],ordinal=r["ordinal"],group=r["group"],
                                                     section=r["section"]) for r in selected],
                              alternatives=alternatives))
            state=step["post"]
        terminal=h["terminal"]
        require(_same(terminal["before"],state) and terminal["status"]=="service_stop"
                and terminal["stop"]=="_NPC_EventAddPet" and "post" not in terminal,
                "unverified terminal reward")
        result.append(dict(start=list(start),section=h["start_section"],before=h["before"],
                           initial=h["initial"],marked=marked,steps=steps,terminal=terminal))
    require(not by_step and len(used)==144 and len(result)==4,"unattached fork")
    return result


def _withdrawal(history, compare, post_match):
    start=history["start"]
    require(_same([compare[k] for k in ("script","ordinal","group")],start)
            and _same(compare["before"],history["before"])
            and _same(compare["post"],history["initial"])
            and compare["section"]==history["section"] and
            all(_same(compare[k],post_match[k]) for k in (*OWNER,*ADDR,"before","post","index")),
            "different anonymous request receipt")
    choices=[r for r in history["steps"][0]["alternatives"] if r["script"]==start[0]]
    row,=choices
    require(row["returned"] is True and _same(row["post"],history["before"]),
            "first withdrawal does not return initial actor")
    candidates=[c for c in compare["comparisons"] if c["kind"]=="minus" and
                _same([c[k] for k in OWNER],[row[k] for k in OWNER]) and "fork" in c]
    c,=candidates
    fork=c["fork"]
    marked=history["marked"]
    require(_same(c["differences"],["end"] if marked else [])
            and fork["reference"]==("marked_digest" if marked else "reused_trial")
            and _same(fork["end"],history["initial"][2])
            and _same([fork[k] for k in ("source","blob","position","observation_sha256")],
                      [row[k] for k in ("source","blob","position","observation_sha256")]),
            "different withdrawal evidence address")
    # The old exact-standard-opening table excludes marked cases. Preserve
    # its classification rather than claiming a new standard MINUS return.
    require(post_match["result"]==("unmatched" if marked else "confirmed_remove"),
            "changed independent standard scope")
    return dict(start=start,request_index=compare["index"],request_ref={k:compare[k] for k in ADDR},
                independent_standard_result=post_match["result"],standard_differences=c["differences"],
                withdrawal=row,returns_initial_fields=True,continuous=False,reissued=False)


def _cleanup_links(doc, histories, withdrawals):
    starts={tuple(r["start"]):r for r in histories}
    exits={tuple(r["start"]):r for r in withdrawals}
    result=[]
    for r in doc["states"]:
        for reply in r["independent_tour_replies"]:
            key=("jaruga/event/oev_0",reply["ordinal"],1)
            h=starts[key]
            w=exits[key]
            require(r["flag"]==2 and _same(r["post"],h["before"]) and _same(reply["post"],h["initial"])
                    and all(_same(reply[k],w["request_ref"][k]) for k in ADDR),
                    "unrelated CLEAN/request input")
            result.append(dict(clean_index=r["clean_index"],stored=r["stored"],field30=r["field30"],
                               start=list(key),request_ref=w["request_ref"],
                               withdrawal_level=w["withdrawal"]["level"],same_input_only=True))
    return result


def _summary(histories, withdrawals, links):
    alternatives=[r for h in histories for s in h["steps"] for r in s["alternatives"]]
    addresses={(r["blob"],tuple(r["position"])) for r in alternatives}
    require(len(addresses)==len(alternatives)==144,"duplicate physical fork reference")
    return dict(starts=len(histories),carried_steps=sum(len(h["steps"]) for h in histories),
                existing_alternatives=len(alternatives),
                evidence_levels=dict(Counter(r["level"] for r in alternatives)),
                returned=sum(r["returned"] for r in alternatives),
                stopped=sum(not r["returned"] for r in alternatives),
                withdrawal_levels=dict(Counter(r["withdrawal"]["level"] for r in withdrawals)),
                old_standard_matches=sum(r["independent_standard_result"]=="confirmed_remove" for r in withdrawals),
                marked_digest_comparisons=sum(r["withdrawal"]["level"]=="marked_digest" for r in withdrawals),
                terminal_stops=len(histories),cleanup_request_links=len(links),
                continuous_withdrawal_reissues=0,new_callbacks=0)


@cache
def _public():
    path_doc,histories=paths.collect()
    fork_doc,records=forks.collect()
    parent=minus.report()
    detail=_load(competing.NAME,competing.BLOB)
    require(digest(histories)==path_doc["entries_sha256"] and digest(records)==fork_doc["entries_sha256"]
            and digest(parent["entries"])==parent["sha256"],"wrong history/fork sources")
    joined=_join_histories(histories,records,parent["entries"],detail)
    d,p=deliveries.report(),posts.report()
    compare,old=_receipt_map(d),_receipt_map(p)
    require(len(compare)==len(old)==30,"wrong anonymous input scope")
    withdrawal=[_withdrawal(h,compare[tuple(h["start"])],old[tuple(h["start"])]) for h in joined]
    clean_doc=cleanup.report()
    links=_cleanup_links(clean_doc,joined,withdrawal)
    summary=_summary(joined,withdrawal,links)
    require(summary["returned"]==60 and summary["stopped"]==84 and summary["carried_steps"]==48
            and summary["evidence_levels"]=={"raw_trial":72,"marked_digest":72}
            and summary["withdrawal_levels"]=={"raw_trial":2,"marked_digest":2},"changed fork result scope")
    return serialize(dict(schema="stoneage.quest.request-tour-exit-links.r1",
                          sources=dict(paths=paths.BLOB,forks=forks.BLOB,raw=competing.BLOB,
                                       parent=parent["sha256"],deliveries=d["sha256"],
                                       posts=p["sha256"],cleanup=clean_doc["sha256"]),
                          histories=joined,withdrawals=withdrawal,cleanup_links=links,summary=summary,
                          sha256=digest([joined,withdrawal,links]),
                          limits=dict(marked_raw_phases=False,random_result=False,terminal_reward=False,
                                      movement=False,continuous_reissue=False,player_write=False,gameplay=False)))


def report():
    return json.loads(_public())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details",action="store_true")
    d=report()
    print(serialize(d if parser.parse_args().details else {k:d[k] for k in ("summary","sha256")}))
