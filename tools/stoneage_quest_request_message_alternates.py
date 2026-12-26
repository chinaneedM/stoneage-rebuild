"""Independent opening controls for the ordinary MESSAGE redirects.

Each logical target keeps its initial result. Use only competing literals to
vary inputs, and keep the extra physical section outside the catalogue.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_index as accept
from tools import stoneage_quest_request_message_openings as first
from tools import stoneage_quest_request_poru as poru
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _conditions, _key, _terms
from tools.stoneage_quest_request_probe import digest, sources
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-ALTERNATES-20261226.json"
BLOB = "7149974d6491b8dd07f386149f9a283adfc63701"
TEAM = ("poru/team01",4)
THREE = ("sainasu/event/event03_2",2)
SEVEN = ("jaruga/event/event07_1",3)


def _original():
    doc = first.collect()
    targets = first._targets()
    entries = first._entries(targets,doc["inputs"],first.long._expand(doc))
    vectors = first._vectors(first._keys(targets),doc["inputs"])
    base = {key:(row,s) for row,(key,s) in zip(entries,vectors,strict=True) if row["status"]=="redirected"}
    require(len(base)==52 and sum(r["selected"] is None for r,s in base.values())==1,
            "ordinary redirect count")
    return targets,base


def _sources(base):
    cat = frozen_catalogue()
    blocks = {_key(b):b for b in cat["source_event_blocks"]}
    prior = _conditions(blocks,{s["path"]:s["original_sha256"] for s in cat["source_scripts"]})
    keys = {k[:2] for k in base}
    keys.update((p,row["selected"][0]) for (p,i,j),(row,s) in base.items() if row["selected"] is not None)
    keys.add((TEAM[0],3))
    missing = sorted(keys-set(prior))
    require(len(missing)==24 and accept.DR_KEYS<=set(missing),"alternate sources")
    return blocks,prior,missing


def _read(base,targets,scripts):
    blocks,_,missing = _sources(base)
    supplements = []
    for key in missing:
        p,i = key
        fields = scripts[p].split(b"EventEnd")[i].split(b"|")
        event, = [v[6:] for v in fields if v.startswith(b"EVENT:")]
        require(sha256(event).hexdigest()==blocks[key]["condition_expression_decoded_cp950_UTF8_sha256"],
                "supplement identity")
        expr = event.decode("ascii")
        if key in accept.DR_KEYS:
            require(accept._shape(key,expr)==["dr",[]],"unexpected DR syntax")
            # Only use the literal level boundary of the observed first group.
            expr = expr.split(",")[0]
        supplements.append(_terms(expr))
    p,i = first.EXTRA
    list(first._inputs(scripts,{first.EXTRA:targets[first.EXTRA]}))
    physical = scripts[p].split(b"EventEnd")[i]
    raw, = [v[7:] for v in physical.split(b"|") if v.find(b"EVENT:")==1]
    require(sha256(raw).hexdigest()==targets[first.EXTRA]["condition"],"different physical predicate")
    return supplements,sha256(physical).hexdigest()


def _resolve(base,supplements):
    blocks,prior,missing = _sources(base)
    require(len(missing)==len(supplements),"supplement count")
    more = dict(zip(missing,supplements,strict=True))
    def groups(key):
        if key in more:
            parts = more[key]
            require(all(k in ("ITEM","LV","ENDEV") and op in ("=","<",">") and type(n) is int
                        and a is b is None for g in parts for k,op,n,a,b in g),"unverified term")
            if key in accept.DR_KEYS:
                require(parts==[[["LV","<",11,None,None]]],"level boundary")
                return parts
            expr = ",".join("&".join(k+op+str(n) for k,op,n,_,_ in g) for g in parts)
        else:
            expr = prior[key][1]
        require(sha256(expr.encode("ascii")).hexdigest()
                ==blocks[key]["condition_expression_decoded_cp950_UTF8_sha256"],"source condition changed")
        return _terms(expr)
    return blocks,groups


def _cases(base,supplements):
    blocks,groups = _resolve(base,supplements)
    for key,(row,s) in base.items():
        p,i,j = key
        goal = groups((p,i))[j-1]
        require(first._vector(goal)==[list(s.ids),list(s.now),list(s.end),s.level],"initial state drift")
        if (p,i)==first.EXTRA:
            require(row["selected"] is None and row["physical_selected"]==[2,1]
                    and s==poru.INITIAL[64] and poru.load_report()["observations"]["64"]["request"]["post"]
                    ==first._post(poru.ACTIVE[64]),"missing physical control")
            yield key,"active64",poru.ACTIVE[64]
            continue
        k,g = row["selected"]
        previous = groups((p,k))
        before = previous[g-1]
        if all(term in goal for term in before):
            require(blocks[p,k]["event_number"]==-1,"unreviewed previous number")
            yield key,"contained",None
            continue
        if (p,i)==SEVEN:
            require(blocks[p,k]["event_number"]==7 and not s.end,"wrong prior request")
            yield key,"end7",replace(s,end=(7,))
            continue
        if (p,i)==THREE:
            require(blocks[p,k]["event_number"]==3 and s.end==(5,),"wrong alternate request")
            yield key,"end3",replace(s,end=(3,5))
        if (p,k) in accept.DR_KEYS:
            require(g==1 and before==[["LV","<",11,None,None]],"non-level source")
            yield key,"level11",replace(s,level=11)
        elif ["LV",">",0,None,None] in before and not any(t[0]=="LV" for t in goal):
            yield key,"level0",replace(s,level=0)
        elif ["ENDEV","!=",160,None,None] in before:
            require(160 not in s.now+s.end,"conflicting flag")
            yield key,"end160",replace(s,end=(*s.end,160))
        else:
            alternatives = previous[:j-1] if i==k else [before]
            if (p,i)==TEAM:
                alternatives += groups((p,3))
            extra = tuple(sorted({n for group in alternatives for field,op,n,_,_ in group
                                  if (field,op)==("ITEM","!=")}))
            require(extra and not set(extra)&set(s.ids),"no new exclusion")
            state = replace(s,ids=s.ids+extra)
            require(all(first.long.qa._truth(goal,state,0)),"lost target condition")
            yield key,"exclusion",state


def _measure(base,scripts,raw,supplements):
    combined = defaultdict(list)
    for key,tag,state in _cases(base,supplements):
        if state is not None:
            combined[key[0]].append(state)
    return [r for p,states in combined.items() for r in first._batch((raw,p,scripts[p],states))]


def _package(targets,base,supplements,physical_sha,observations):
    cases = list(_cases(base,supplements))
    measured = [(k,tag,s) for k,tag,s in cases if s is not None]
    require(len(measured)==len(observations)==49 and len(cases)==53,"control denominator")
    require(physical_sha=="01e3b604dd972878e8ade2d37fbe95db3244263eccaf5ee218878b155a43e13d",
            "extra physical block changed")
    controls = defaultdict(list)
    _,conditions = _resolve(base,supplements)
    for (key,tag,state),row in zip(measured,observations,strict=True):
        goal = conditions(key[:2])[key[2]-1]
        require(all(first.long.qa._truth(goal,state,0)) and not set(state.now)&set(state.end),
                "control violates target predicate")
        result = first._entry(targets,key,state,row)
        if tag=="active64":
            require(result["selected"] is None and result["physical_selected"]==[2,1]
                    and result["status"]=="redirected","physical block reassigned")
        elif tag=="end3":
            require(result["status"]=="redirected" and result["selected"]==[2,1],"wrong sibling")
        else:
            require(result["status"]=="selected","changed controlled selection")
        controls[key].append(dict(result,control=tag))
    entries = []
    for key,(old,initial) in base.items():
        trials = controls.get(key,[])
        if trials:
            # Preserve the completed-3 control even when only level zero can
            # distinguish the second group in the observed comparison.
            require(len(trials)==1+int(key[:2]==THREE),"ambiguous supplemental input")
            chosen = trials[-1]
        else:
            chosen = dict(old,control="contained")
        entries.append(dict(chosen,supplemented=bool(trials),previous_selected=old["selected"],
                            previous_physical=old["physical_selected"],previous_header=old["header"],
                            previous_effect=old["effect"],other_controls=trials[:-1]))
    summary = dict(groups=len(entries),inputs=len(measured),supplemented=len(controls),
                   controls=dict(Counter(tag for _,tag,_ in cases)),
                   outcomes=dict(Counter(r["status"] for r in entries)),
                   zero_level_selected=sum(r["control"]=="level0" and r["status"]=="selected" for r in entries),
                   selected_without_header=sum(r["status"]=="selected" and r["header"] is None for r in entries))
    patterns,indices = first.long._compress(observations)
    receipt = dict(schema="stoneage.quest.request-message-alternates.r1",carrier_sha256=CARRIER,
                   previous_blob=first.BLOB,accept_blob=accept.BLOB,poru_blob=poru.BLOB,
                   extra_physical_sha256=physical_sha,supplements=supplements,summary=summary,
                   patterns=patterns,indices=indices,entries_sha256=digest(entries),
                   vectors_sha256=digest([[k,tag,first._post(s) if s is not None else None] for k,tag,s in cases]),
                   limits=dict(player_level_zero_established=False,dr_semantics=False,natural_route=False,
                               extra_is_catalogue_row=False,unreachable=False,replies=False,
                               service_result=False,player_write=False,runtime_enabled=False))
    return receipt,entries


def collect(root=None):
    targets,base = _original()
    if root is None:
        doc = _load(NAME,BLOB)
        receipt,entries = _package(targets,base,doc["supplements"],doc["extra_physical_sha256"],
                                   first.long._expand(doc))
        require(serialize(doc)==serialize(receipt),"changed alternate scope")
    else:
        root = Path(root).resolve()
        first.index.collect(root)
        accept.collect(root)
        raw,scripts = sources(root,[p for p,i,j in base])
        supplements,physical_sha = _read(base,targets,scripts)
        receipt,entries = _package(targets,base,supplements,physical_sha,_measure(base,scripts,raw,supplements))
    require(git_blob((serialize(receipt)+"\n").encode())==BLOB,"alternate receipt")
    return receipt,entries


def report(root=None):
    receipt,entries = collect(root)
    return dict(receipt,entries=entries)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    print(serialize(collect(parser.parse_args().root)[0]))
