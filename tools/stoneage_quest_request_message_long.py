"""Offline coverage of long MESSAGE alternatives with an empty keyword.

Read the existing opening observer's two condition passes directly. Keep the
ordinary selection helper's domain unchanged. No replies or service results.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_condition_coverage as qa
from tools import stoneage_quest_request_message_index as index
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-LONG-20261226.json"
BLOB = "723509d2e77d2fb88c4d7c8361c2a179472322a7"
SINK = ("giiru/event/sink/sink02",7)


def _targets(table):
    targets = {(r["script"],r["ordinal"]):r for r in table if len(r["group_sizes"])>10}
    require(len(targets)==62 and len({p for p,i in targets})==50
            and all(r["group"]=="no_item_operation" and not r["keyword"] and r["syntax"]=="parsed"
                    for r in targets.values())
            and Counter(len(r["group_sizes"]) for r in targets.values())=={11:8,12:5,13:48,14:1},
            "long section coverage")
    return targets


def _supplement(root,targets):
    cat = frozen_catalogue()
    blocks,_ = index._sources(cat)
    p,i = SINK
    ref, = [r for r in cat["source_scripts"] if r["path"]==p]
    raw = checked(root,"data/npc/"+p,(ref["original_size"],ref["original_sha256"]))
    b = blocks[p,i]
    lines = raw.splitlines()
    loc = b["source_type_line"]-1
    require(lines[loc]==b"TYPE:MESSAGE" and lines[loc+1].startswith(b"EVENT:")
            and sha256(lines[loc+1][6:]).hexdigest()==targets[SINK]["condition"],"supplement source")
    return _terms(lines[loc+1][6:].decode("ascii"))


def _vectors(targets,supplement):
    _,prior = index._sources(frozen_catalogue())
    require(set(targets)-set(prior)=={SINK},"missing alternate source")
    for key,r in targets.items():
        if key==SINK:
            require(all((k,op) in (("LV",">"),("ITEM","="),("ENDEV","=")) and type(n) is int
                        and extra is count is None for g in supplement for k,op,n,extra,count in g),
                    "invalid supplement")
            expr = ",".join("&".join(k+op+str(n) for k,op,n,_,_ in g) for g in supplement)
        else:
            _,expr = prior[key]
        groups = _terms(expr)
        require(sha256(expr.encode("ascii")).hexdigest()==r["condition"]
                and list(map(len,groups))==r["group_sizes"],"alternate identity")
        for j,group in enumerate(groups,1):
            state,bits = qa._input(group)
            matched = [k for k,g in enumerate(groups,1) if all(qa._truth(g,state,bits))]
            require(not bits and j in matched,"missing controlled group")
            yield *key,j,state,matched


def _batch(job):
    raw,script,states = job
    probe = index.debits._Opening(raw,symbols(raw))
    require(probe.word==b"","unexpected keyword")
    results = []
    for state in states:
        row,bag,_ = probe.step(script,*probe.start(state),None,None,None)
        require(not row["writes"] and not row["prices"] and probe.gold==probe.fixture_gold,
                "unexpected balance effect")
        delta = None
        if probe.ops or probe.state(bag)!=_post(state):
            delta = [probe.ops,row["cleared"],row["requested"],row["inserted"],probe.state(bag)]
        results.append([row["checks"],row["returns"].get("ExChangeManEventCheck",[]),
                        row["header"],row["stop"],delta])
    return results


def _unique(vectors):
    # Only the empty keyword is supplied. Deduplicate within a script, never
    # by section hash. Keep separate denominator rows for overlapping groups.
    return list(dict.fromkeys((p,state) for p,i,j,state,matched in vectors))


def _measure(root,vectors):
    unique = _unique(vectors)
    raw,scripts = sources(root,[p for p,s in unique])
    states = defaultdict(list)
    for p,state in unique:
        states[p].append(state)
    require(unique==[(p,s) for p,group in states.items() for s in group],"input ordering")
    jobs = [(raw,scripts[p],group) for p,group in states.items()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        return [row for batch in pool.map(_batch,jobs) for row in batch]


def _compress(observations):
    patterns,indices,lookup = [],[],{}
    for row in observations:
        key = serialize(row)
        if key not in lookup:
            lookup[key] = len(patterns)
            patterns.append(row)
        indices.append(lookup[key])
    return patterns,indices


def _expand(doc):
    patterns = doc["patterns"]
    require(all(type(k) is int and 0<=k<len(patterns) for k in doc["indices"]),"invalid pattern index")
    return [patterns[k] for k in doc["indices"]]


def _classify(row,ordinal,j):
    checks,groups,header,stop,delta = row
    require(checks and len(checks)==len(groups) and all(type(v) is int and v>=0 for v in checks)
            and all(type(v) is int and (v==-1 or 1<=v<=14) for v in groups),"condition checks")
    selected = [checks[-1],groups[-1]] if groups[-1]>0 else [-1,-1]
    if delta is not None:
        return selected,"held","opening_effect"
    if selected==[-1,-1]:
        require(header is None and stop in ("return","_rand") and set(groups)=={-1},"unreviewed stop")
        return selected,"no_match",stop
    n = len(checks)//2
    require(n>0 and checks[:n]==checks[n:] and groups[:n]==groups[n:] and groups[:n-1]==[-1]*(n-1)
            and stop=="return","condition recheck")
    if selected==[ordinal,j]:
        require(header==[0,4,231],"unexpected selected window")
        return selected,"selected",None
    return selected,"redirected","other_section" if selected[0]!=ordinal else "other_group"


def _package(targets,supplement,observations):
    vectors = list(_vectors(targets,supplement))
    unique = _unique(vectors)
    require(len(vectors)==786 and len(observations)==len(unique)==722,"incomplete witnesses")
    patterns,indices = _compress(observations)
    data = dict(zip(unique,observations,strict=True))
    blocks,prior = index._sources(frozen_catalogue())
    entries = []
    for p,i,j,state,matched in vectors:
        row = data[p,state]
        selected,status,reason = _classify(row,i,j)
        require(status in ("selected","redirected") and serialize(row[2])=="[0,4,231]",
                "unexpected opening or side effect")
        owner,group = selected
        if owner!=i:
            # Verify the selected section's own digest and predicates, even
            # when it is shorter than the sections in this denominator.
            require(owner<i and (p,owner) in prior,"unknown earlier section")
            expr = prior[p,owner][1]
            index._shape((p,owner),blocks[p,owner],expr)
            matched = [k for k,g in enumerate(_terms(expr),1) if all(qa._truth(g,state,0))]
        require(matched and group==matched[0],"unverified selected group")
        entries.append(dict(script=p,ordinal=i,group=j,section=targets[p,i]["section"],
                            status=status,selected=selected,header=row[2],reason=reason))
    summary = dict(sections=len(targets),groups=len(entries),inputs=len(unique),
                   overlapping=sum(len(m)>1 for p,i,j,s,m in vectors),
                   statuses=dict(Counter(e["status"] for e in entries)),
                   reasons=dict(Counter(e["reason"] for e in entries if e["reason"])),
                   by_group={str(j):dict(Counter(e["status"] for e in entries if e["group"]==j))
                             for j in range(1,15)},
                   last_group=dict(Counter(e["status"] for e in entries
                             if e["group"]==len(targets[e["script"],e["ordinal"]]["group_sizes"]))))
    receipt = dict(schema="stoneage.quest.request-message-long.r1",carrier_sha256=CARRIER,
                   previous_blob=index.BLOB,summary=summary,supplement=supplement,
                   vectors_sha256=digest([[p,i,j,_post(s),m] for p,i,j,s,m in vectors]),
                   entries_sha256=digest(entries),patterns=patterns,indices=indices,
                   columns=["checks","groups","header","stop","delta"],
                   limits=dict(keyword_supplied=False,all_possible_inputs=False,global_group_limit=False,
                               unreachable=False,service_result=False,replies=False,player_write=False,
                               runtime_enabled=False))
    return receipt,entries


def collect(root=None):
    _,table = index.collect(root)
    targets = _targets(table)
    if root is None:
        doc = _load(NAME,BLOB)
        receipt,entries = _package(targets,doc["supplement"],_expand(doc))
        require(serialize(receipt)==serialize(doc),"changed long group evidence")
    else:
        root = Path(root).resolve()
        supplement = _supplement(root,targets)
        receipt,entries = _package(targets,supplement,_measure(root,list(_vectors(targets,supplement))))
    raw = (serialize(receipt)+"\n").encode()
    require(len(raw)<90000 and git_blob(raw)==BLOB,"long group receipt")
    return receipt,entries


def report(root=None):
    receipt,entries = collect(root)
    return dict(receipt,entries=entries)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    print(serialize(collect(parser.parse_args().root)[0]))
