"""Public numeric QA for 16 unnumbered redirects and 23 masked event-28 groups.

This check does not execute a carrier. It distinguishes literal containment,
recorded unit-item counts, and the earlier with-item contrast. All source
reconstructions are temporary condition metadata checked against the fixed
catalogue. No source text is emitted.
"""
from collections import Counter
from dataclasses import replace
from hashlib import sha256

from tools import stoneage_quest_request_accept_openings as paired
from tools import stoneage_quest_request_minus_openings as offers
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_relay import serialize

SINK = {"giiru/event/sink/sink044"+suffix for suffix in "abc"}


def _groups(key,blocks,prior,standard):
    p,i = key
    b = blocks[key]
    if key in prior:
        expr = prior[key][1]
    else:
        # The two relevant sink clauses share the same level and positive
        # item shape. Use only the catalogue and the existing published
        # input vectors. Bind the entire ordered expression by its hash.
        require(p in SINK and i in (1,3),"unknown missing condition")
        ids = b["item_numeric_refs"]["predicate_ITEM"]
        require(len(ids)==(1 if i==1 else 8) and b["condition_keywords"]==dict(LV=len(ids),ITEM=len(ids)),
                "unexpected sink condition")
        states = [standard[p,i,g][1] for g in range(1,len(ids)+1)]
        require(all(s.ids==(n,) and not s.now and not s.end and s.level==1
                    for n,s in zip(ids,states,strict=True)),"sink input changed")
        expr = ",".join(f"LV>{s.level-1}&ITEM={n}" for n,s in zip(ids,states,strict=True))
    require(sha256(expr.encode("ascii")).hexdigest()==b["condition_expression_decoded_cp950_UTF8_sha256"],
            "unverified expression")
    return offers._terms(expr)


def _review(key,record,blocks,prior,standard,controls):
    p,i,j = key
    row,state = record
    k,g = row["selected"]
    require(type(k) is type(g) is int and k>=0 and g>0,"invalid selected group")
    require((k,g)<(i,j) and row["physical_selected"]==[k,g] and row["case"]=="standard"
            and row["status"]=="redirected" and not row["keyword"],"not an earlier selected group")
    other,baseline = standard[p,k,g]
    for idx,entry in ((i,row),(k,other)):
        block = blocks[p,idx]
        require(block["event_number"]==-1 and block["raw_type"]=="ACCEPT"
                and entry["section"]==block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                "wrong section")
    goal = _groups((p,i),blocks,prior,standard)[j-1]
    first = _groups((p,k),blocks,prior,standard)[g-1]
    require(offers._vector(goal)==[list(state.ids),list(state.now),list(state.end),state.level],
            "wrong target state")
    require(other["status"]=="selected" and other["selected"]==[k,g]
            and other["header"]==row["header"] and len(row["header"])==3,"missing baseline")
    a,b = Counter(map(tuple,goal)),Counter(map(tuple,first))
    extra = {}
    if a==b:
        kind = "same_order" if goal==first else "same_terms"
    elif not b-a:
        require(a-b==Counter({("NOWEV","=",29,None,None):1}),"unexpected strict inclusion")
        kind = "extra_active_29"
    elif key==offers.WITH_ITEM:
        alt,changed = controls[key,"with2769"]
        require(b-a==Counter({("ITEM","!=",2769,None,None):1}) and not a-b
                and changed==replace(state,ids=(2769,)) and alt["selected"]==[0,1]
                and alt["physical_selected"]==[0,1] and alt["status"]=="redirected"
                and alt["header"]==[0,12,235],"item contrast changed")
        takeover = _groups((p,0),blocks,prior,standard)[0]
        require(blocks[p,0]["event_number"]==46 and Counter(map(tuple,takeover))==
                a+Counter({("ITEM","=",2769,None,None):1}),"wrong competing predicate")
        kind = "item_contrast"
        extra = dict(control_selected=[0,1],control_section=blocks[p,0]["source_section_decoded_cp950_normalized_UTF8_sha256"])
    else:
        require(i==k and len(goal)==len(first)==1 and goal[0][:4]==first[0][:4]
                and goal[0][:2]==["ITEM","="],"not the same quantity test")
        item,high,low = goal[0][2],goal[0][4],first[0][4]
        require(item in (2469,2470,2471) and (low,high) in ((11,12),(11,13),(9,10))
                and state.ids==(item,)*high and baseline.ids==(item,)*low
                and state==replace(baseline,ids=state.ids),"unverified unit counts")
        kind = "observed_counts"
        extra = dict(baseline_units=low,target_units=high)
    return dict(script=p,ordinal=i,group=j,section=row["section"],status=row["status"],
                selected=[k,g],selected_section=other["section"],header=row["header"],
                reason=kind,**extra)


def _ordinary():
    doc = offers.collect()
    targets = offers._targets()
    rows = offers._entries(targets,doc["inputs"],doc["scans"])
    cases = offers._cases(offers._keys(targets),doc["inputs"])
    blocks,prior = offers.index._sources(frozen_catalogue())
    standard,controls = {},{}
    for (key,tag,state,_),row in zip(cases,rows,strict=True):
        require(key==(row["script"],row["ordinal"],row["group"]),"misaligned inputs")
        if tag=="standard":
            require(key not in standard,"duplicate group")
            standard[key] = row,state
        else:
            controls[key,tag] = row,state
    require(len(standard)==411 and len(controls)==6,"opening denominator")
    entries = [_review(key,record,blocks,prior,standard,controls)
               for key,record in standard.items() if record[0]["status"]=="redirected"]
    counts = Counter(r["reason"] for r in entries)
    require(counts==dict(same_order=4,same_terms=1,extra_active_29=1,item_contrast=1,
                         observed_counts=9),"redirect coverage")
    return entries,dict(counts)


def _station_rows(doc,targets,sites):
    paths = stations.PATHS[1:24]
    require(sorted(map(tuple,doc["masked"]))==sorted((p,2,2) for p in paths),"wrong masked groups")
    sections = {(k,i):sha for k,i,*_,sha in sites["sections"]}
    matrix = {(k,i):ids for k,i,ids,*_ in sites["observations"]["matrix"]}
    vectors = paired._vectors(targets,doc["inputs"])
    witnesses = {}
    for (p,i,j,state),row in zip(vectors,doc["openings"],strict=True):
        if p not in paths:
            continue
        key = p,state.ids
        require(key not in witnesses and state==offers.Start(state.ids,(28,),level=31)
                and row[0]==[i,j],"wrong or repeated station input")
        witnesses[key] = row
    require(len(witnesses)==115,"missing station controls")
    results = []
    for site,p in enumerate(paths,1):
        rules = list(stations._rules(site))
        for i,(_,_,expr,*_) in enumerate(rules):
            target = targets[p,i]
            require(target["section"]==sections[site,i] and target["number"]==28
                    and target["owners"]==[[stations.CREATE,site]]
                    and target["condition"]==sha256(expr.encode("ascii")).hexdigest(),"station identity")
        # The fifth station lists the two absent items in the opposite order.
        # The earlier material sections keep the same order at all 23 sites.
        odd,_ = stations._material(site)
        earlier = int(site==5)
        groups = offers._terms(rules[2][2])
        selected = []
        for ordinal,ids,expected in ((2,(),[1,2]),(earlier,(odd+earlier,),[2])):
            state = offers.Start(ids,(28,),level=31)
            matched = [j for j,g in enumerate(groups,1) if all(paired.qa._truth(g,state,0))]
            require(matched==expected and matrix[site,ordinal]==list(ids),"alternate input identity")
            row = witnesses.get((p,ids))
            expected_row = [[ordinal,1],[0,12,235],list(range(ordinal+1))*2,([-1]*ordinal+[1])*2]
            require(serialize(row)==serialize(expected_row),"wrong paired selection or recheck")
            selected.append(row[0])
        results.append(dict(script=p,ordinal=2,group=2,section=targets[p,2]["section"],
                            reason="dual_priority",station=site,same_selected=selected[0],
                            earlier_selected=selected[1],earlier_section=targets[p,earlier]["section"],
                            same_items=[],earlier_items=[odd+earlier]))
    return results


def report():
    entries,counts = _ordinary()
    _,table = paired.index.collect()
    masked = _station_rows(paired.collect(),paired._targets(table),stations.load_report())
    return dict(schema="stoneage.quest.request-accept-redirects.r1",source=offers.BLOB,
                paired_blob=paired.BLOB,stations_blob=stations.BLOB,counts=counts,entries=entries,
                stations=masked,station_controls=2*len(masked),
                limits=dict(additional_selections=False,universal_quantity_rule=False,unreachable=False,
                            carrier_execution=False,player_write=False))


if __name__=="__main__":
    print(serialize(report()))
