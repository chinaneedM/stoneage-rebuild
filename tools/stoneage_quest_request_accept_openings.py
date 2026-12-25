"""Isolated first-window coverage for same-number ACCEPT sections.

No confirm input is sent. Preserve masked alternative groups in the denominator.
Use existing read-only roster evidence for the three pet-dependent offers.
"""
import argparse
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_accept_index as index
from tools import stoneage_quest_request_condition_coverage as qa
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_uncertain as region
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json"
BLOB = "4b936e3e242d983300d0ee7b0a23f649c6ecaab7"
ROSTER = {15:(roster.MAIN,0),16:(roster.MAIN,1),35:(region.PET,0)}


def _targets(table):
    targets = {(r["script"],r["ordinal"]):r for r in table if r["group"] == "paired"}
    require(len(targets)==134 and len({r["number"] for r in targets.values()})==41
            and sum(len(r["group_sizes"]) for r in targets.values())==158, "same-number scope")
    return targets


def _ordinary(keys):
    for (path,ordinal),r in keys.items():
        if r["number"] == 28 or r["number"] in ROSTER:
            continue
        for j in range(1,len(r["group_sizes"])+1):
            yield path,ordinal,j


def _inputs(root,targets):
    pins = {s["path"]:(s["original_size"],s["original_sha256"])
            for s in frozen_catalogue()["source_scripts"]}
    states = []
    for p,i,j in _ordinary(targets):
        raw = checked(root,"data/npc/"+p,pins[p])
        lines = [v for v in raw.splitlines() if v.strip().startswith((b"TYPE:",b"EVENT:"))]
        kind, line = lines[2*i:2*i+2]
        require(kind == b"TYPE:ACCEPT" and line.startswith(b"EVENT:")
                and sha256(line[6:]).hexdigest() == targets[p,i]["condition"], "wrong opening")
        terms = _terms(line[6:].decode("ascii"))[j-1]
        require(all(k in ("ITEM","NOWEV","ENDEV","LV") and interval is None and
                    (count is None or (k,op)==("ITEM","=")) for k,op,n,interval,count in terms),
                "unreviewed condition")
        s,bits = qa._input(terms)
        ids = tuple(n for k,op,n,_,count in terms if k=="ITEM" and op=="=" for _ in range(count or 1))
        s = replace(s,ids=ids)
        require(not bits and all(qa._truth(terms,s,bits)), "incomplete input")
        states.append([list(s.ids),list(s.now),list(s.end),s.level])
    return states


def _vectors(targets,states):
    require(len(states)==62,"input count")
    for (p,i,j), (ids,now,end,level) in zip(_ordinary(targets),states,strict=True):
        require(len(ids)<=15 and all(type(n) is int and n>0 for n in [*ids,*now,*end,level])
                and now==sorted(set(now)) and end==sorted(set(end)) and not set(now)&set(end),
                "invalid controlled input")
        yield p,i,j,Start(tuple(ids),tuple(now),tuple(end),level)
    for k in range(1,24):
        odd,_ = stations._material(k)
        even = odd+1
        for ids in ((),(odd,),(even,),(odd,even),(even,odd)):
            yield stations.PATHS[k], (0 if odd in ids else 1 if even in ids else 2), 1, Start(ids,(28,),level=31)
    yield stations.PATHS[24],0,1,Start(stations.REQUIRED,(28,),level=31)


def _measure(root,vectors,targets):
    raw,scripts = sources(root,[p for p,*_ in vectors])
    probe = qa.sp.BranchProbe(raw,symbols(raw))
    flags = {n for _,_,_,s in vectors for n in s.now+s.end}
    previous = {r["event_number"] for r in qa.request_index()["requests"] if r["event_number"]>0}
    probe.allowed_flags = frozenset(flags|previous|{12,22,47,55,56,57,71,105,165,172,177,180})
    openings = []
    for p,i,j,s in vectors:
        probe.field30 = 2 if targets[p,i]["number"]==2 else None
        row,_,_ = probe.stage(scripts[p],*probe.start(s))
        require(not row["ops"] and row["state"]==_post(s) and row["stop"]=="return",
                "opening changed state or stopped")
        openings.append([_selected(row),row["header"],row["checks"],row["returns"]["ExChangeManEventCheck"]])
    return openings


def _roster_cases(targets):
    previous = roster.load_report()["observations"]
    other = region.load_report()["observations"]["offers35"]["221"]
    for n,(p,i) in ROSTER.items():
        require(targets[p,i]["number"]==n and len(targets[p,i]["group_sizes"])==1, "roster owner")
        if n == 35:
            for tag in ("both","reverse"):
                row = other[tag]
                require(row["selected"] == [i,1] and row["declined"] and row["header"]==[0,12,235]
                        and row["post"][1]==[n], "regional offer")
        else:
            for tag in ("above","fifth"):
                row = previous[str(n)]["offers"][tag]
                require(row["section"]==[i,1] and row["declined_header"] is None
                        and row["header"]==[0,12,235] and row["post"][1]==[n], "roster offer")
        yield p,i,1


def _priority(targets,vectors,openings):
    data = stations.load_report()["observations"]
    earlier = {(stations.PATHS[k],i,1) for k,i,*_ in data["matrix"]}
    require(data["chain"][6]["selected"][0]==[0,1], "wrong last section")
    earlier.add((stations.PATHS[24],0,1))
    measured = set()
    counts = Counter()
    for (p,i,j,s),(sel,header,checks,groups) in zip(vectors,openings,strict=True):
        if targets[p,i]["number"] != 28:
            continue
        measured.add((p,i,j))
        site = stations.PATHS.index(p)
        if site==24:
            require(s.ids==stations.REQUIRED, "last input")
            continue
        expr = list(stations._rules(site))[2][2]
        require(sha256(expr.encode("ascii")).hexdigest() == targets[p,2]["condition"],
                "alternative owner")
        terms = _terms(expr)
        matched = [k for k,g in enumerate(terms,1) if all(qa._truth(g,s,0))]
        if matched == [2]:
            require(i in (0,1) and 2 not in checks,"missed priority")
            counts["second_only"] += 1
        elif matched == [1,2]:
            require(i == 2 and sel == [2,1],"first group was not preferred")
            counts["both"] += 1
        elif matched == [1]:
            require(i in (0,1) and 2 not in checks,"first only")
            counts["first_only"] += 1
        else:
            require(not matched and i==0 and 2 not in checks,"two items")
            counts["neither"] += 1
    require(counts==dict(second_only=23,both=23,first_only=23,neither=46)
            and len(measured)==70 and earlier==measured, "station coverage")
    return dict(counts)


def _package(targets,states,openings):
    vectors = list(_vectors(targets,states))
    require(len(openings)==len(vectors)==178,"opening count")
    observed = set(_roster_cases(targets))
    universe = {(p,i,j) for (p,i),r in targets.items() for j in range(1,len(r["group_sizes"])+1)}
    for (p,i,j,s), (selected,header,checks,groups) in zip(vectors,openings,strict=True):
        require(checks and len(checks)==len(groups) and all(type(n) is int for n in checks+groups+selected)
                and [checks[-1],groups[-1]]==selected==[i,j] and header in ([0,12,235],[0,32,235]),
                "opening selection")
        observed.add((p,i,j))
    masked = universe-observed
    require(observed <= universe and len(observed)==135 and {(p,i) for p,i,j in observed}==set(targets)
            and masked == {(stations.PATHS[k],2,2) for k in range(1,24)}, "missing or promoted group")
    priority = _priority(targets,vectors,openings)
    return dict(schema="stoneage.quest.request-accept-openings.r1",carrier_sha256=CARRIER,
                index_blob=index.BLOB,prior_blobs=[stations.BLOB,roster.BLOB,region.BLOB],
                inputs=states,vector_sha256=digest([[p,i,j,_post(s)] for p,i,j,s in vectors]),
                columns=["selected","first_header","check_order","check_groups"],openings=openings,
                groups_sha256=digest(sorted(observed)),masked=sorted(masked),priority=priority,
                summary=dict(sections=len(targets),numbers=41,groups=len(universe),observed=len(observed),
                             ordinary=62,roster=3,stations=70),
                limits=dict(all_groups=False,impossible_for_all_inputs=False,travel=False,
                            all_confirmed=False,all_rewards=False,pet_transfer=False,
                            player_write=False,runtime_enabled=False))


def collect(root=None):
    _,table = index.collect(root)
    targets = _targets(table)
    if root is not None:
        root = Path(root).resolve()
        states = _inputs(root,targets)
        result = _package(targets,states,_measure(root,list(_vectors(targets,states)),targets))
    else:
        doc = _load(NAME,BLOB)
        result = _package(targets,doc["inputs"],doc["openings"])
        require(serialize(doc)==serialize(result),"changed scope")
    require(git_blob((serialize(result)+"\n").encode())==BLOB,"opening receipt")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    print(serialize(collect(parser.parse_args().root)))
