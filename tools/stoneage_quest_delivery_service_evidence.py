"""Reconcile recorded service boundaries on ACCEPT confirmations by target group."""
import argparse
from collections import Counter

from tools import stoneage_quest_redirect_evidence as latest
from tools import stoneage_quest_remaining_evidence as remaining
from tools import stoneage_quest_request_accept_group_outcomes as archive
from tools import stoneage_quest_request_service_decisions as services
from tools import stoneage_quest_transfer_evidence as transfers
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

KINDS = {services.TEAM:"roster_check",services.PET:"add_pet",services.RANDOM:"random_item",
         transfers.inputs.SERVICE:"transfer"}


def _key(r):
    return r["script"],r["ordinal"],r["group"]


def _stops(source,row,doc):
    if source=="outcomes":
        return [w["stop"] for w in row["witnesses"] if w["status"]=="service_stop"]
    if source=="rosters":
        w=row["reply_reference"]
        require(w and w["scope"]=="confirmation_stop","not a confirmed roster offer")
        return [w["stop"]]
    if source=="nonpairs":
        found=[]
        for v in row["comparisons"]:
            if v["changed"] or v["differences"] or v["fault"]:
                continue
            witness=doc["evidence"][v["evidence_index"]]
            if witness["kind"]=="service_stop":
                found.append(witness["stop"])
        return found
    if source=="minus":
        require(row["case"]=="standard" and row["evidence_status"]=="service_stop",
                "a control cannot own a standard result")
        if row["category"]=="keyword_competing":
            require(row["trial"]["returned"] is False,"keyword reply returned")
            return [row["trial"]["stop"]]
        require(row["category"]=="service_decisions" and row["service_return_observed"] is False,
                "unsupported service evidence")
    elif source=="others":
        return [w["stop"] for w in row["witnesses"] if w["verdict"]=="stopped"]
    else:
        require(source=="supplements","unsupported outcome source")
    return [row["stop"]]


def _prior(r,docs):
    calls=[]
    for ref in r["references"]:
        if ref["result"]!="service_stop":
            continue
        source=ref["source"]
        doc=docs[source]
        raw=doc["entries"][ref["offset"]]
        require(_key(raw)==_key(r) and raw["section"]==r["section"] and digest(raw)==ref["trace"],
                "moved opening observation")
        stops=_stops(source,raw,doc)
        require(stops and all(stop in KINDS for stop in stops),"missing confirmation stop")
        calls.append(dict(source=source,offset=ref["offset"],stops=stops,trace=ref["trace"]))
    require(calls and len({s for c in calls for s in c["stops"]})==1,"different earlier services")
    return calls


def _newer(group,key,section,pending):
    links=[field for field in ("response","alternative","transfer") if field in group]
    require(len(links)<=1,"competing current sources")
    if not links:
        return None
    name=links[0]
    link=group[name]
    require(name!="response" or link["source"]=="roster","price is not a service")
    token=(name,link["index"])
    require(token in pending,"reused or unverified current observation")
    witness=pending.pop(token)
    require(_key(witness)==key and witness["section"]==section and digest(witness)==link["trace"],
            "different current target")
    expected=transfers.inputs.SERVICE if name=="transfer" else services.TEAM
    require(witness["stop"]==expected,"changed service input")
    return dict(source=name,index=link["index"],stops=[witness["stop"]],trace=link["trace"])


def _bind(current,earlier,docs,new):
    pending={(source,r["index"]):r for source,records in new.items() for r in records}
    require(len(pending)==sum(map(len,new.values())),"duplicate observation index")
    historical={_key(r):r for r in earlier}
    require(len(historical)==len(earlier),"duplicate original group")
    entries=[]
    for owner in current:
        if owner["role"]!="ACCEPT":
            continue
        for g in owner["groups"]:
            key=owner["script"],owner["ordinal"],g["group"]
            require(key in historical,"unknown or repeated group")
            original=historical.pop(key)
            require(original["section"]==owner["section"] and original["result"]==g["earlier"],
                    "different group history")
            if g["status"]!="service_stop":
                require(original["result"]!="service_stop","lost earlier service")
                continue
            calls=_prior(original,docs) if original["result"]=="service_stop" else []
            extra=_newer(g,key,owner["section"],pending)
            if extra:
                calls.append(extra)
            stops={stop for c in calls for stop in c["stops"]}
            require(len(stops)==1,"missing stop or incompatible services")
            entries.append(dict(script=key[0],ordinal=key[1],group=key[2],section=owner["section"],
                                category=original["source"],prior=original["result"],
                                service=KINDS[stops.pop()],observations=calls))
    require(not historical and not pending,"unconsumed service references")
    return entries


def report():
    latest_doc=latest.report()
    initial=archive.report()
    docs=archive._sources()
    targets=transfers.inputs.targets()[0]
    data=transfers._bind(_load(transfers.NAME,transfers.PIN),targets,frozen_catalogue()["source_event_blocks"])
    team=remaining._rosters(_load(remaining.ROSTERS,remaining.ROSTER_PIN))
    sources=dict(transfer=data,response=[r for r in team if r["status"]=="service_stop"],
                 alternative=latest_doc["teams"])
    entries=_bind(latest_doc["groups"],initial["entries"],docs,sources)
    stats=dict(groups=len(entries),services=dict(Counter(r["service"] for r in entries)),
               sections=len({_key(r)[:2] for r in entries}),scripts=len({r["script"] for r in entries}),
               sources=dict(Counter(r["observations"][-1]["source"] for r in entries)),
               by_category={kind:dict(Counter(r["service"] for r in entries if r["category"]==kind))
                            for kind in sorted({r["category"] for r in entries})},
               earlier=sum(r["prior"]=="service_stop" for r in entries),
               repeated=sum(r["prior"]=="service_stop" and r["observations"][-1]["source"] in sources
                            for r in entries))
    require(stats["groups"]==latest_doc["coverage"]["ACCEPT"]["current"]["service_stop"]==241,
            "unexpected confirmation scope")
    return dict(schema="stoneage.quest.delivery-service-evidence.r1",entries=entries,summary=stats,
                sources=dict(original=initial["sha256"],current=latest_doc["coverage_sha256"]),
                sha256=digest(entries),limits=dict(service_return=False,settlement=False,
                                                player_write=False,natural_route=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service",choices=sorted(KINDS.values()))
    args=parser.parse_args()
    doc=report()
    rows=doc.pop("entries")
    if args.service:
        doc["entries"]=[r for r in rows if r["service"]==args.service]
    print(serialize(doc))
