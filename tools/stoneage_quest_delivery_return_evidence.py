"""Distinguish a returned confirmation from observed funds, items and task effects."""
import argparse
from collections import Counter

from tools import stoneage_quest_currency_returns as currency
from tools import stoneage_quest_ordinary_evidence as ordinary
from tools import stoneage_quest_redirect_evidence as current
from tools import stoneage_quest_remaining_evidence as quotes
from tools import stoneage_quest_request_minus_evidence as minus
from tools import stoneage_quest_request_other_cancellations as other
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _key(r):
    return r["script"],r["ordinal"],r["group"]


def _paired(inputs):
    states=[x["status"] for x in inputs]
    require(len(inputs) in (1,3) and len({x["index"] for x in inputs})==len(inputs)
            and set(states)<={"inserted","changed","unchanged","missing_item"},
            "invalid numbered input set")
    return dict(outcome=states[0] if len(set(states))==1 else "varies_by_input",positions=[
        dict(index=x["index"],outcome=x["status"],trace=x["trace"]) for x in inputs])


def _money(family,row):
    funds=row["funds"]
    delta=funds["change"]
    require(funds["initial"]==99 and funds["final"]==99+delta,"not the original balance")
    if family=="credit":
        require(delta==row["declared"] and delta>0,"missing credit")
        outcome="credit"
        items=len(row["effects"]["added"])
    else:
        if family=="fixed":
            require(row["case"]=="baseline" and row["index"]==321 and not row["fault"]
                    and row["option"]==4, "a fault or comparison is not the baseline")
            items=len(row["inserted"])
        else:
            require(family=="quote","unexpected charge")
            items=len(row["effects"]["added"])
        price=row["price"]
        require(type(price) is int and price>0,"invalid quote")
        if price>99:
            require(delta==0 and items==0 and funds["written_at"] is None,"unexpected shortfall effect")
            outcome="insufficient"
        else:
            require(delta==-price and items==1,"incomplete baseline payment")
            outcome="charged_and_inserted"
    return dict(outcome=outcome,wallet_change=delta,insertions=items)


def _ordinary(effects):
    added=len(effects["added"])
    missing=len(effects["unfilled"])
    require(added+missing==len(effects["requested"]),"different requested and received counts")
    if missing:
        outcome="partial" if added else "missing_item"
    elif added:
        outcome="inserted"
    else:
        outcome="changed" if effects["changed"] else "unchanged"
    return dict(outcome=outcome,insertions=added,unfilled=missing,removals=len(effects["removed"]))


def _sources():
    credits,_=currency._credits(_load(currency.CREDITS,currency.CREDIT_PIN))
    fees=currency._fees(_load(currency.FEES,currency.FEE_PIN))
    fixed,=[dict(r,prior="charge_preview") for r in fees if r["index"]==321 and r["case"]=="baseline"]
    return dict(credit=credits,fixed=[fixed],quote=quotes._quotes(_load(quotes.QUOTES,quotes.QUOTE_PIN)),
                ordinary=[r for r in ordinary.report()["entries"] if r["status"]=="returned"],
                keyword=[r for r in minus.report()["entries"] if r["case"]=="standard"
                         and r["evidence_status"]=="returned_debit"],
                other=[r for r in other.report()["entries"] if r["case"]=="full" and r["status"]=="returned"])


def _detail(family,row,g):
    trace=digest(row)
    if family in ("credit","fixed","quote"):
        link=g["response" if family=="quote" else "settlement"]
        require(link["index"]==row["index"] and link["trace"]==trace
                and (family!="quote" or link["source"]=="quote"),"foreign money result")
        result=_money(family,row)
    elif family=="ordinary":
        require(g["ordinary_scan"]==row["index"] and g["evidence"]==trace,"wrong ordinary input")
        result=_ordinary(row["effects"])
    elif family=="keyword":
        trial=row["trial"]
        require(row["category"]=="keyword_competing" and trial["returned"] and trial["cleared"]
                and not trial["inserted"] and "post" in trial,"incomplete keyword evidence")
        result=dict(outcome="removed_no_insertion",removals=len(trial["cleared"]))
    else:
        require(family=="other" and row["case"]=="full" and row["status"]=="returned",
                "unexpected other-number outcome")
        result=dict(outcome="other_number_return")
    return dict(result,index=row["index"],trace=trace)


def _bind(owners,sources):
    pending={}
    for family,rows in sources.items():
        for r in rows:
            k=_key(r)
            require(k not in pending,"multiple effects assigned to one target")
            pending[k]=(family,r)
    entries=[]
    for owner in owners:
        if owner["role"]!="ACCEPT":
            continue
        for g in owner["groups"]:
            if g["status"]!="returned":
                continue
            k=owner["script"],owner["ordinal"],g["group"]
            if g["inputs"]:
                require(k not in pending and owner["number"]>0,"overlapping paired outcome")
                family,details="paired",_paired(g["inputs"])
            else:
                require(k in pending,"no evidence for returned group")
                family,row=pending.pop(k)
                require(row["section"]==owner["section"], "foreign section")
                details=_detail(family,row,g)
            entries.append(dict(script=k[0],ordinal=k[1],group=k[2],section=owner["section"],
                                family=family,**details))
    require(not pending and len({_key(r) for r in entries})==len(entries),"unused or repeated returns")
    return entries


def report():
    actual=current.report()
    rows=_bind(actual["groups"],_sources())
    require(len(rows)==actual["coverage"]["ACCEPT"]["current"]["returned"]==367,"different denominator")
    families=Counter(r["family"] for r in rows)
    summary=dict(groups=len(rows),families=dict(families),
                 outcomes={name:dict(Counter(r["outcome"] for r in rows if r["family"]==name))
                           for name in sorted(families)},
                 paired_inputs=dict(Counter(p["outcome"] for r in rows for p in r.get("positions",[]))),
                 partial=[r["index"] for r in rows if r["outcome"]=="partial"],
                 insufficient=[r["index"] for r in rows if r["outcome"]=="insufficient"])
    return dict(schema="stoneage.quest.delivery-return-evidence.r1",coverage=actual["coverage_sha256"],
                entries=rows,sha256=digest(rows),summary=summary,
                limits=dict(natural_route=False,quest_completion=False,player_write=False,live_wallet=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family",choices=("paired","other","ordinary","credit","fixed","quote","keyword"))
    args=parser.parse_args()
    doc=report()
    entries=doc.pop("entries")
    if args.family:
        doc["entries"]=[r for r in entries if r["family"]==args.family]
    print(serialize(doc))
