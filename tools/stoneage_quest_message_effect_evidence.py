"""Keep targeted MESSAGE effects separate from acknowledgements and alternate selections."""
import argparse
from collections import Counter, defaultdict

from tools import stoneage_quest_request_message_index as index
from tools import stoneage_quest_request_message_special as special
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_debit_groups as debits
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _key(r):
    return r["script"],r["ordinal"],r["group"]


def _target(r):
    return [r["ordinal"], r["group"]]


def _flag(rows):
    trials={r["case"]:r for r in rows}
    require(len(trials)==len(rows) and "base" in trials, "duplicate or missing flag case")
    hits=[]
    for r in rows:
        effect=r["effect"]
        selected=r["selected"]==_target(r)
        require(effect in ("activated","reasserted","redirect_credit","redirect","random_stop")
                and selected==(effect in ("activated","reasserted"))
                and (r["stop"]=="_rand")== (effect=="random_stop"), "flag belongs to a different target")
        if selected:
            require(r["stop"]=="return", "stopped flag write")
            hits.append(r)
    base=trials["base"]
    if not hits:
        require(len(rows)==1 and base["effect"]=="random_stop"
                and _key(base)[:2]==index.MISSING, "missing flag evidence")
        return dict(status="missing_number",chosen=None,primary=base["effect"],cases=1)
    chosen=base if base in hits else hits[0]
    return dict(status=chosen["effect"],primary=base["effect"],chosen=chosen["case"],
                silent=chosen["header"] is None,cases=len(rows),matched=len(hits))


def _credit(r):
    target=_target(r)
    redirect=r["status"]=="redirected"
    require(redirect==(r["preloaded"] is not None), "wrong preloaded coverage")
    def capacity(row, own):
        result=[]
        for obs in (row,row["one_free"],row["full"]):
            require(obs["status"]==("selected" if own else "redirected")
                    and obs["stop"]=="return" and obs["selected"]==row["selected"]
                    and (obs["selected"]==target)==own, "different credit selection")
            result.append(len(obs["inserted"]))
        require(result[2]==0 and result[1]<=1,"capacity violation")
        return result
    baseline=capacity(r,not redirect)
    chosen=capacity(r["preloaded"],True) if redirect else baseline
    return dict(status="inserted" if chosen[0] else "no_insertion",
                chosen="preloaded" if redirect else "primary",slots=chosen,
                redirected_slots=baseline if redirect else None)


def _debit(r):
    primary=r["baseline"]
    status=r["result"]
    if r["family"]=="keyword":
        k=r["keyword_primary"]
        require(primary["result"]=="skipped" and k["target"] is True and k["selected"]==_target(r)
                and status=="removed_and_inserted" and len(k["removed"])==len(k["added"])==1,
                "keyword is not the empty input")
        return dict(status=status,chosen="keyword",removed=1,inserted=1)
    require(primary["selected"]==_target(r) and primary["result"]==status, "different debit selection")
    removed,inserted=primary["removed"],primary["inserted"]
    if status=="service":
        require(primary["stop"]!="return" and removed is inserted is primary["requested"] is None,
                "unknown callback cannot supply slot counts")
    else:
        require(status in ("retained","reasserted","removed","removed_and_inserted")
                and primary["stop"]=="return" and type(removed) is type(inserted) is int
                and (removed>0)==(status in ("removed","removed_and_inserted"))
                and (inserted>0)==(status in ("retained","removed_and_inserted")),
                "different recorded debit effect")
        if status=="retained":
            status="retained_and_inserted"
    return dict(status=status,chosen="primary",removed=removed,inserted=inserted)


def _special(r):
    if r["group"] is None:
        require((r["status"],r["reason"]) in (("held","malformed_preserved"),
                ("service_stop","before_clock_conversion")), "unverified exception")
    else:
        require(r["stop"]=="return" and r["status"] in ("selected","redirected")
                and (r["status"]=="selected")== (r["selected"]==_target(r)), "wrong special owner")
        if r["status"]=="selected":
            require(r["reason"]==("message_window" if r["header"] else "selection_without_window"),
                    "unexpected special window")
        else:
            require(r["reason"]=="earlier_accept", "unexpected redirect")
    return dict(status=r["reason"])


def _scope(table,blocks):
    extra=special._targets(table,blocks)
    groups,exceptions={},{}
    for r in table:
        p,i=r["script"],r["ordinal"]
        if (p,i) in extra:
            family="special"
        elif r["group"] in ("missing_number","number_only"):
            family="flags"
        elif r["group"]=="credit":
            family="credit"
        elif r["declared_debit"]:
            family="debit"
        else:
            require(r["group"]=="no_item_operation" and r["group_sizes"],"unclassified section")
            continue
        if r["group_sizes"]:
            for j in range(1,len(r["group_sizes"])+1):
                groups[p,i,j]=(family,r["section"],r["group"])
        else:
            require(family=="special","unexpected exception family")
            exceptions[p,i,None]=(family,r["section"],r["group"])
    require(len(groups)==147 and len(exceptions)==5, "changed effect scope")
    return groups,exceptions


def _bind(groups,exceptions,sources):
    by_target=defaultdict(list)
    for family,rows in sources.items():
        for offset,r in enumerate(rows):
            k=_key(r)
            scope=groups if k[2] is not None else exceptions
            require(type(k[1]) is int and (k[2] is None or type(k[2]) is int)
                    and k in scope and scope[k][:2]==(family,r["section"]), "wrong family or section")
            by_target[k].append((offset,r))
    require(by_target.keys()==groups.keys()|exceptions.keys(), "unbound effect target")
    result,holds=[],[]
    for scope,dest in ((groups,result),(exceptions,holds)):
        for k,(family,section,category) in sorted(scope.items()):
            offsets,rows=zip(*by_target[k])
            if family=="flags":
                observed=_flag(rows)
            else:
                require(len(rows)==1,"duplicate effect owner")
                observed={"credit":_credit,"debit":_debit,"special":_special}[family](rows[0])
            dest.append(dict(script=k[0],ordinal=k[1],group=k[2],section=section,
                             category=category,family=family,offsets=list(offsets),
                             trace=digest(list(rows)),**observed))
    return result,holds


def report():
    _,table=index.collect()
    blocks={(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    groups,exceptions=_scope(table,blocks)
    sources=dict(special=special.report()["entries"],flags=flags.report()["entries"],
                 credit=credits.load_report()["entries"],debit=debits.report()["entries"])
    entries,holds=_bind(groups,exceptions,sources)
    outcomes={kind:dict(Counter(e["status"] for e in entries if e["family"]==kind)) for kind in sources}
    return dict(schema="stoneage.quest.message-effect-evidence.r1",entries=entries,exceptions=holds,
                summary=dict(groups=len(entries),outcomes=outcomes,exceptions=len(holds)),
                targets=digest([[*k,s,c] for k,(_,s,c) in sorted(groups.items())]),
                sources={kind:digest(rows) for kind,rows in sources.items()},
                sha256=digest([entries,holds]),
                limits=dict(replies=False,service_return=False,player_write=False,natural_route=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family",choices=("flags","special","credit","debit","exceptions"))
    args=parser.parse_args()
    doc=report()
    entries=doc.pop("entries")
    exceptions=doc.pop("exceptions")
    if args.family:
        doc["rows"]=exceptions if args.family=="exceptions" else [r for r in entries if r["family"]==args.family]
    print(serialize(doc))
