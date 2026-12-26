"""Separate predicate containment from new empty-keyword opening controls.

Keep the prior long-group denominator intact. Compare only the literal
positive conjunctions in the cross-section cases. For the sibling groups
use unit inventory controls and stop at the first window, without a reply.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_index as accept
from tools import stoneage_quest_request_message_long as long
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-PRIORITY-20261226.json"
BLOB = "d838da6d3135ade045b8c4612ff162a6bdee470b"
BAIT = ("jaruga/event/bait_01",22)


def _relations(entries,table,prior):
    hit = {(e["script"],e["ordinal"]) for e in entries if e["status"]=="selected"}
    missing = {(e["script"],e["ordinal"]) for e in entries}-hit
    require(len(entries)==786 and len(missing)==20,"prior coverage")
    relations,siblings = [],[]
    for row in entries:
        if row["status"]!="redirected":
            continue
        p,i,j = row["script"],row["ordinal"],row["group"]
        k,g = row["selected"]
        target,earlier = table[p,i],table[p,k]
        require(row["section"]==target["section"] and target["group"]==earlier["group"]=="no_item_operation"
                and not target["keyword"] and not earlier["keyword"] and (k,g)<(i,j),
                "invalid priority references")
        if k==i:
            require((p,i)==BAIT and 5<=j<=12 and g==(j-1)%4+1,"unexpected sibling")
            siblings.append(j)
            continue
        clauses = []
        for ordinal,group,owner in ((i,j,target),(k,g,earlier)):
            expr = prior[p,ordinal][1]
            require(sha256(expr.encode("ascii")).hexdigest()==owner["condition"]
                    and 1<=group<=len(owner["group_sizes"]),"unverified group")
            terms = _terms(expr)[group-1]
            require(all((key,op) in (("ITEM","="),("LV",">"),("ENDEV","="))
                        and low is count is None for key,op,n,low,count in terms),
                    "nonpositive or counted operand")
            clauses.append(terms)
        goal,pre = clauses
        kind = "identical"
        if pre!=goal:
            remaining = list(goal)
            remaining.remove(["ENDEV","=",2,None,None])
            require(remaining==pre,"earlier predicates not contained")
            kind = "additional_end"
        relations.append(dict(script=p,ordinal=i,group=j,section=target["section"],
                              selected=[k,g],earlier_section=earlier["section"],relation=kind,
                              no_prior_hit=(p,i) in missing))
    require(siblings==list(range(5,13)) and len(relations)==307
            and Counter((r["script"],r["ordinal"]) for r in relations if r["no_prior_hit"])
                =={key:13 for key in missing},"priority coverage")
    return relations


def _groups(prior):
    groups = _terms(prior[BAIT][1])
    require(len(groups)==12 and all(len(g)==3 and Counter((k,op) for k,op,*_ in g)
            =={("ITEM","="):2,("ITEM","!="):1} and all(x is count is None for _,_,_,x,count in g)
            for g in groups),"unreviewed sibling condition")
    return groups


def _cases(groups):
    for j in range(1,5):
        base,bits = long.qa._input(groups[j-1])
        siblings = [j,j+4,j+8]
        require(not bits and [k for k,g in enumerate(groups,1) if all(long.qa._truth(g,base,0))]==siblings,
                "ambiguous primary input")
        excludes = [next(n for _,op,n,_,_ in groups[k-1] if op=="!=") for k in siblings]
        require(len(set(excludes))==3,"repeated exclusion")
        for mask in range(4):
            extra = tuple(sorted(excludes[k] for k in (0,1) if mask & (1<<k)))
            state = replace(base,ids=base.ids+extra)
            matches = [k for k,g in enumerate(groups,1) if all(long.qa._truth(g,state,0))]
            require(matches==[k for idx,k in enumerate(siblings) if not mask & (1<<idx)],
                    "incorrect exclusion input")
            yield j,mask,state,matches


def _measure(root,groups):
    raw,scripts = sources(root,[BAIT[0]])
    probe = long.index.debits._Opening(raw,symbols(raw))
    require(probe.word==b"","keyword input")
    observations = []
    for j,mask,state,matches in _cases(groups):
        bag,work = probe.start(state)
        row,post,_ = probe.step(scripts[BAIT[0]],bag,work,None,None,None)
        require(not row["writes"] and not row["prices"] and probe.gold==probe.fixture_gold
                and not probe.ops and post==bag and probe.state(post)==long._post(state)
                and row["stop"]=="return","unexpected effect")
        observations.append([row["checks"],row["returns"]["ExChangeManEventCheck"],row["header"]])
    return observations


def _accept_terms(table):
    _,prior = accept._sources(frozen_catalogue())
    result = {}
    for r in table:
        if r["script"]!=BAIT[0]:
            continue
        i = r["ordinal"]
        expr = prior[BAIT[0],i][1]
        require(r["number"]==-1 and r["group_sizes"]==[2]
                and sha256(expr.encode("ascii")).hexdigest()==r["condition"],"accept section")
        terms, = _terms(expr)
        require(all(k=="ITEM" and op=="=" and x is None and (c is None or 1<=c<=4)
                    for k,op,n,x,c in terms),"unreviewed quantity")
        result[i] = terms,r["section"]
    require(sorted(result)==list(range(21)),"competing sections")
    return result


def _controls(groups,observations,prior,accepts,target):
    cases = list(_cases(groups))
    require(len(observations)==len(cases)==16,"missing controls")
    records = []
    for (j,mask,state,matches),row in zip(cases,observations,strict=True):
        # Every supplied item occurs once. No quantity comparison for larger
        # stacks or repeated identical units is inferred from this control.
        require(len(set(state.ids))==len(state.ids),"non-unit input")
        candidates = [i for i,(terms,_) in sorted(accepts.items())
                      if all(n in state.ids and c in (None,1) for _,_,n,_,c in terms)]
        if mask:
            require(candidates,"missing competing offer")
            ordinal,group,header = candidates[0],1,[0,12,235]
            section = accepts[ordinal][1]
        else:
            require(not candidates and prior[j]["selected"]==[22,j]
                    and prior[j]["header"]==[0,4,231],"baseline mismatch")
            ordinal,group,header = 22,j,[0,4,231]
            section = target["section"]
        expected = [list(range(ordinal+1))*2,([-1]*ordinal+[group])*2,header]
        require(serialize(row)==serialize(expected),"unexpected checks or window")
        records.append(dict(script=BAIT[0],ordinal=22,group=matches[0],section=target["section"],
                            base_group=j,mask=mask,matching_groups=matches,
                            status="redirected" if mask else "selected",selected=[ordinal,group],
                            selected_section=section,header=header))
    return records


def _package(observations):
    _,long_entries = long.collect()
    _,messages = long.index.collect()
    _,offers = accept.collect()
    table = {(r["script"],r["ordinal"]):r for r in messages}
    _,prior = long.index._sources(frozen_catalogue())
    relations = _relations(long_entries,table,prior)
    groups = _groups(prior)
    base = {e["group"]:e for e in long_entries if (e["script"],e["ordinal"])==BAIT}
    controls = _controls(groups,observations,base,_accept_terms(offers),table[BAIT])
    no_hit = Counter(r["relation"] for r in relations if r["no_prior_hit"])
    partial = Counter(r["relation"] for r in relations if not r["no_prior_hit"])
    require(no_hit==dict(identical=239,additional_end=21)
            and partial==dict(identical=35,additional_end=12),"priority partition")
    require([r["group"] for r in controls if r["mask"] in (1,3)]==[5,9,6,10,7,11,8,12],
            "missing alternate")
    summary = dict(no_prior_hit=dict(no_hit),partial_prior_hit=dict(partial),relations=len(relations),
                   controls=len(controls),baseline=sum(r["mask"]==0 for r in controls),
                   earlier_accepts=sum(r["selected"][0]<22 for r in controls),
                   sibling_targets=sum(r["mask"] in (1,3) for r in controls))
    result = dict(schema="stoneage.quest.request-message-priority.r1",carrier_sha256=CARRIER,
                  long_blob=long.BLOB,message_index_blob=long.index.BLOB,accept_index_blob=accept.BLOB,
                  relations_sha256=digest(relations),controls_sha256=digest(controls),
                  inputs_sha256=digest([[j,m,long._post(s),matches] for j,m,s,matches in _cases(groups)]),
                  observations=observations,summary=summary,
                  limits=dict(all_inputs=False,unreachable=False,quantity_semantics=False,
                              replies=False,service_result=False,player_write=False,runtime_enabled=False))
    return result,relations,controls


def collect(root=None):
    if root is None:
        doc = _load(NAME,BLOB)
        result,relations,controls = _package(doc["observations"])
        require(serialize(result)==serialize(doc),"changed priority receipt")
    else:
        root = Path(root).resolve()
        long.index.collect(root)
        accept.collect(root)
        _,prior = long.index._sources(frozen_catalogue())
        result,relations,controls = _package(_measure(root,_groups(prior)))
    require(git_blob((serialize(result)+"\n").encode())==BLOB,"priority receipt")
    return result,relations,controls


def report(root=None):
    receipt,relations,controls = collect(root)
    return dict(receipt,relations=relations,controls=controls)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    print(serialize(collect(parser.parse_args().root)[0]))
