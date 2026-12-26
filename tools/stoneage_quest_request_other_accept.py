"""Offline opening and cancellation checks for ACCEPTs without a matching REQUEST.

Separate owner, numeric event and completion operand. Supply controlled input
only, never confirm the exchange or invent a random or pet service result.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_condition_coverage as qa
from tools import stoneage_quest_request_divergent as divergent
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_unpaired as unpaired
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-OTHER-ACCEPT-20261226.json"
BLOB = "b5a2f900028e7fd94cc1ba5aa1839dfca645b68e"
MATERIAL = "giiru/event/sikkoku05"
QUIZ = "quiz/equiz_04"
CROSS = {"poru/mary04":66,"poru/mary06":67,"poru/mary05":68}
TEAM = {"poru/team01":55,"poru/team02":56,"poru/team03":57}
EXPECTED = {quartet.PATHS[12]:(0,12), divergent.PATHS[4]:(1,22), MATERIAL:(0,53), QUIZ:(1,47),
            **{p:(4,n-11) for p,n in CROSS.items()},
            **{p:(5 if n==55 else 3,n) for p,n in TEAM.items()}}


def _targets(table):
    rows = [r for r in table if r["group"]=="other_number"]
    keyed = {r["script"]:r for r in rows}
    require(len(rows)==len(keyed)==10 and set(keyed)==set(EXPECTED), "other ACCEPT scope")
    for path,r in keyed.items():
        require(type(r["ordinal"]) is type(r["number"]) is int
                and (r["ordinal"],r["number"])==EXPECTED[path] and len(r["group_sizes"])==1
                and len(r["owners"])==1 and len(r["fixed"])==int(path not in CROSS and path not in TEAM),
                "wrong section or owner")
    return keyed


def _supplements(root,targets):
    pins = {r["path"]:(r["original_size"],r["original_sha256"]) for r in frozen_catalogue()["source_scripts"]}
    result = {}
    for p in (MATERIAL,QUIZ):
        raw = checked(root,"data/npc/"+p,pins[p])
        i = targets[p]["ordinal"]
        lines = [v for v in raw.splitlines() if v.strip().startswith((b"TYPE:",b"EVENT:"))]
        kind,event = lines[2*i:2*i+2]
        require(kind==b"TYPE:ACCEPT" and event.startswith(b"EVENT:")
                and sha256(event[6:]).hexdigest()==targets[p]["condition"],"source order")
        result[p], = _terms(event[6:].decode("ascii"))
    return result


def _terms_for(targets,supplements):
    blocks, prior = index._sources(frozen_catalogue())
    require(set(supplements)=={MATERIAL,QUIZ}, "missing or extra predicates")
    conditions = {}
    for p,r in targets.items():
        key = p,r["ordinal"]
        if p in supplements:
            require(key not in prior,"unexpected override")
            parts = supplements[p]
            require(all(op in ("=","!=") and k in ("ITEM","NOWEV","ENDEV") or k=="LV" and op==">"
                        for k,op,*_ in parts) and all(type(v) is int and v>=0 and f is n is None
                        for _,_,v,f,n in parts), "term shape")
            expr = "&".join(k+op+str(v) for k,op,v,_,_ in parts)
        else:
            _,expr = prior[key]
        require(sha256(expr.encode()).hexdigest()==r["condition"], "condition digest")
        conditions[p], = _terms(expr)
        block = blocks[key]
        expected = CROSS.get(p,r["number"])
        require(block["end_set_flags"]==([] if expected==12 else [expected]),"different completion target")
        if p==MATERIAL:
            refs = block["item_numeric_refs"]
            require(refs["DelItem"]==[2701,2702,2703,2704] and refs["predicate_ITEM"]==[2701,2707,2735,2770],
                    "material mismatch changed")
    return conditions


def _case(terms, path, omit=None):
    state,_ = qa._input(terms,omit)
    pets = tuple((code,0,level) for i,(key,op,level,code,n) in enumerate(terms)
                 if key=="PET" and i!=omit)
    if path==quartet.PATHS[12]:
        state = replace(state,end=(4,),level=30)
    if path in CROSS:
        n = CROSS[path]
        state = replace(state,now=tuple(sorted((64,*state.now))),end=(65 if n==66 else 55,))
    return state,pets


def _cases(conditions):
    for p in sorted(conditions):
        terms = conditions[p]
        state,pets = _case(terms,p)
        yield p,"full",state,pets
        for i in range(len(terms)):
            yield p,f"miss-{i}",*_case(terms,p,i)
        if p in TEAM:
            (code,_,lv), = pets
            wrong = (code+1,0,lv)
            for tag,entries in (("below",((code,0,lv-1),)), ("above",((code,0,lv+1),)),
                                ("opaque",((code,1,lv),)), ("different",(wrong,)),
                                ("fifth",(wrong,)*4+pets)):
                yield p,tag,state,entries
        if p==MATERIAL:
            yield p,"declared",replace(state,ids=(2701,2702,2703,2704)),pets
            yield p,"union",replace(state,ids=tuple(sorted(set(state.ids)|{2701,2702,2703,2704}))),pets


class _Probe(roster._ReadOnlyProbe):
    allowed_flags = frozenset((4,9,10,11,12,20,21,22,41,42,44,47,48,49,50,51,52,53,55,56,57,64,65,66,67,68))


def _measure(root,conditions):
    raw,scripts = sources(root,conditions.keys())
    probe = _Probe(raw,symbols(raw))
    rows = []
    for p,tag,state,pets in _cases(conditions):
        probe.roster = tuple({53:code,67:opaque,8:level} for code,opaque,level in pets)
        try:
            row,bag,work = probe.stage(scripts[p],*probe.start(state))
        except ValueError as exc:
            # Keep the observer's early-write guard terminal. Even an attempt
            # to set an already active flag is not a clean opening or miss.
            if (str(exc)!="unexpected early mutation" or p not in TEAM or tag!="below"
                    or probe.ops!=[["take",TEAM[p]]] or TEAM[p] not in state.now
                    or probe.now!=set(state.now) or probe.end!=set(state.end)):
                raise
            rows.append(dict(stop="early_write_guard",ops=probe.ops,reads=probe.reads_pet))
            probe = _Probe(raw,symbols(raw))
            continue
        require(not row["ops"] and row["state"]==_post(state),"opening mutated state")
        selected = _selected(row)
        result = dict(selected=selected,checks=row["checks"],groups=row["returns"].get("ExChangeManEventCheck",[]),
                      stop=row["stop"],headers=[row["header"]],reads=probe.reads_pet,declined=False)
        if selected==[EXPECTED[p][0],1]:
            require(row["header"]==[0,12,235],"unsafe prompt")
            end,_,_ = probe.stage(scripts[p],bag,work,row["header"],8)
            require(not end["ops"] and end["state"]==_post(state) and end["stop"]=="return"
                    and end["header"] is None,"decline changed state or failed to close")
            result["declined"] = True
        rows.append(result)
    return rows


def _previous(full):
    # Compare only the overlapping input and first window. In particular the
    # random handoff in the earlier trace did not yield a reward observation.
    routes = quartet.load_report()["observations"]["routes"]
    state,row = full[quartet.PATHS[12]]
    for key in ("10","11"):
        route = routes[key]
        step = route[3]
        require(route[2]["post"]==_post(state) and step["selected"][0]==row["selected"]
                and step["decline"] and [0,*step["headers"][0]]==row["headers"][0]
                and step["requested"]==[2419,2420] and 12 not in step["post"][2]
                and 12 in route[5]["post"][2],"quartet handoff")
    initial = divergent.load_report()["observations"]["initial"]
    state,row = full[divergent.PATHS[4]]
    require(initial[-2]["post"]==_post(state) and initial[-1]["headers"][:1]==row["headers"]
            and initial[-1]["stop"]=="_NPC_RandItemGet" and not initial[-1]["calls"],
            "random boundary")
    writers = unpaired.load_report()["observations"]["writers"]
    for p,n in CROSS.items():
        state,row = full[p]
        old = writers[f"{n}/4"]
        require(unpaired.WRITERS[n,4][:2]==(p,n-11) and old["post"]==_post(state)
                and old["decline"] and old["headers"]==row["headers"]
                and [old["section"],1]==row["selected"],"cross-number offer")


def _outcome(p,tag):
    if tag=="below":
        return "early_write_guard"
    if tag in ("full","fifth","union"):
        return "declined"
    if p==MATERIAL:
        return "unmatched" if tag=="miss-0" else "redirect"
    if p==divergent.PATHS[4] and tag=="miss-1":
        return "redirect"
    return "_rand"


def _read_order(p,tag):
    if p not in TEAM or tag in ("miss-0","miss-1","miss-2"):
        return []
    slot = 4 if tag=="fifth" else 0
    fields = {"different":[53],"opaque":[53,67]}.get(tag,[53,67,8])
    sequence = [[i,53] for i in range(slot)] + [[slot,f] for f in fields]
    return sequence*(4 if tag=="below" else 2)


def _check(p,tag,row):
    outcome = _outcome(p,tag)
    reads = _read_order(p,tag)
    ordinal = EXPECTED[p][0]
    if outcome=="early_write_guard":
        expected = dict(stop=outcome,ops=[["take",TEAM[p]]],reads=reads)
    else:
        matched = outcome in ("declined","redirect")
        stop = "_rand" if outcome=="_rand" else "return"
        # A match is checked twice. The event-22 script skips its first
        # section when the preceding end flag is present.
        last = {MATERIAL:7,divergent.PATHS[4]:5,quartet.PATHS[12]:4}.get(p,ordinal+3 if p in TEAM else ordinal)
        start = int(p==divergent.PATHS[4] and matched)
        end = ordinal if outcome=="declined" else last
        checks = list(range(start,end+1))
        groups = [-1]*len(checks)
        header = None
        if matched:
            groups[-1] = 1
            checks,groups = checks*2,groups*2
            if outcome=="declined":
                header = [0,12,235]
            elif p==MATERIAL:
                header = [0,4,231]
        expected = dict(selected=[end,1] if matched else [-1,-1], checks=checks, groups=groups,
                        headers=[header],stop=stop,declined=outcome=="declined",reads=reads)
    require(serialize(row)==serialize(expected),"changed opening, boundary or field order")
    return outcome


def _package(targets,supplements,observations):
    terms = _terms_for(targets,supplements)
    cases = list(_cases(terms))
    require(len(observations)==len(cases)==57 and all(targets[p]["group_sizes"]==[len(v)]
            for p,v in terms.items()), "incomplete cases")
    full,counts = {},Counter()
    for (p,tag,s,_),row in zip(cases,observations,strict=True):
        counts[_check(p,tag,row)] += 1
        if tag=="full":
            full[p] = s,row
    require(set(full)==set(EXPECTED) and counts==dict(declined=14,redirect=6,unmatched=1,
            _rand=33,early_write_guard=3),"incomplete outcomes")
    _previous(full)
    return dict(schema="stoneage.quest.request-other-accept.r1",carrier_sha256=CARRIER,
                index_blob=index.BLOB,prior_blobs=[quartet.BLOB,divergent.BLOB,unpaired.BLOB],
                targets_sha256=digest([targets[p] for p in sorted(targets)]),supplements=supplements,
                inputs_sha256=digest([[p,tag,_post(s),pets] for p,tag,s,pets in cases]),
                cases=[[p,targets[p]["ordinal"],1,tag] for p,tag,_,_ in cases],observations=observations,
                summary=dict(numbers=len({v["number"] for v in targets.values()}),sections=len(targets),
                             groups=len(terms),opened=len(full),prior_overlap=5,cases=len(cases),
                             inversions=sum(map(len,terms.values())),outcomes=dict(counts)),
                limits=dict(natural_inputs=False,travel=False,confirmed=False,material_debit=False,
                            random_reward=False,pet_transfer=False,field67_meaning=False,
                            guarded_opening_known=False,player_write=False,runtime_enabled=False))


def collect(root=None):
    _,table = index.collect(root)
    targets = _targets(table)
    if root is not None:
        root = Path(root).resolve()
        supplements = _supplements(root,targets)
        result = _package(targets,supplements,_measure(root,_terms_for(targets,supplements)))
    else:
        doc = _load(NAME,BLOB)
        result = _package(targets,doc["supplements"],doc["observations"])
        require(serialize(doc)==serialize(result),"changed other ACCEPT scope")
    require(git_blob((serialize(result)+"\n").encode())==BLOB,"other ACCEPT receipt")
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    print(serialize(collect(parser.parse_args().root)))
