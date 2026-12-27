"""Recheck selected ACCEPT groups up to the last observed service boundary.

Only the pinned input carrier can produce new observations. No service
executes or returns. An interrupted inventory is not a successor state.
"""
import argparse
import re
import json
from functools import cache
from types import MappingProxyType
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_message_openings as ordinary
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob
from tools.stoneage_quest_request_probe import digest, sources, symbols

from collections import Counter

from tools import stoneage_quest_request_accept_coverage as coverage
from tools import stoneage_quest_request_keyword_endpoints as endpoints
from tools import stoneage_quest_request_uncertain as regional
from tools import stoneage_quest_request_roster as pets
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start

NAME = "STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json"
BLOB = "dd110114ec810447b541d713a0fba389a13abc53"
TEAM = "_NPC_PetLvCheckType2"
RANDOM = "_NPC_RandItemGet"
PET = "_NPC_EventAddPet"
OFFER = [0,12,235]
FINAL = [0,1,430]

paired, other = coverage.paired, coverage.other
minus, team = coverage.ordinary, coverage.roster
SECTION = 'source_section_decoded_cp950_normalized_UTF8_sha256'


def _start(before):
    slots, now, end, level, f17 = before
    state = Start(tuple(item for _,item in slots),tuple(now),tuple(end),level,f17)
    require(_post(state)==before, "invalid item slots")
    return state


def _offers(table):
    targets = paired._targets(table)
    doc = paired.collect()
    for (p,i,j,state), (selected, header, checks, values) in zip(
            paired._vectors(targets, doc['inputs']), doc['openings'], strict=True):
        if targets[p,i]['number'] != 28:
            require(selected==[i,j] and selected==[checks[-1],values[-1]], "paired owner")
            yield (p,i,j), state, (), header, "paired", False, selected
    previous = pets.load_report()["observations"]
    for n,level,end,code,bound in pets.CASES:
        p,i = paired.ROSTER[n]
        trial = previous[str(n)]["offers"]["above"]
        state = Start(now=(n,),end=end,level=level)
        require(trial["post"]==_post(state) and trial["section"]==[i,1], "roster status")
        yield (p,i,1),state,pets._rosters(code,bound)["above"],trial["header"],"paired_roster",False,[i,1]
    p,i = paired.ROSTER[35]
    trial = regional.load_report()["observations"]["offers35"]["221"]["both"]
    require(trial["selected"]==[i,1] and trial["declined"], "regional comparison")
    yield (p,i,1),_start(trial["post"]),regional._rosters(221)["both"],trial["header"],"regional_pair",False,[i,1]

    doc = other.collect()
    conditions = other._terms_for(other._targets(table),doc['supplements'])
    for (p,tag,state,roster),(path,i,j,name),row in zip(other._cases(conditions),doc["cases"],
                                                        doc["observations"],strict=True):
        if tag=="full":
            require((p,tag)==(path,name) and row['selected']==[i,j] and row['declined'], "other offer")
            yield (p,i,j),state,roster,row['headers'][0],"other_number",False,row['selected']

    doc = minus.collect()
    targets = minus._targets()
    trials = minus._entries(targets,doc["inputs"],doc["scans"])
    for (key,tag,state,word),r in zip(minus._cases(minus._keys(targets),doc["inputs"]),trials,strict=True):
        if tag=="standard" and r["status"]=="selected":
            require(r["selected"]==list(key[1:]) and r["keyword"]==word, "ordinary group")
            yield key,state,(),r["header"],"ordinary",word,r["physical_selected"]

    for r in team.load_report()["entries"]:
        if r["status"]=="selected":
            key = r["script"],r["ordinal"],r["group"]
            require(r["selected"]==list(key[1:]) and r["stop"]=="return", "roster input")
            yield key,_start(r["input"]),tuple(map(tuple,r["roster"])),r["header"],"roster",False,r["physical_selected"]


def _case_inputs():
    _, table = coverage.index.collect()
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]
              if b["raw_type"]=="ACCEPT" and set(b["source_operations"]) & {"GetPet","GetRandItem"}}
    prior = {prefix+s for _,prefix,start,_,ends,*_ in endpoints.FAMILIES for s in (start,*ends)}
    covered = {key for key,b in blocks.items() if key[0] in prior and "GetRandItem" in b["source_operations"]}
    exclusions = {("jaruga/event/kikukuev",0),("sainasu/event/genou_2",0)}
    require(len(blocks)==67 and len(covered)==6 and exclusions<=blocks.keys(), "scope")
    allowed = blocks.keys()-covered-exclusions
    refs = {(r['script'],r['ordinal']):r for r in table if (r['script'],r['ordinal']) in allowed}
    targets = {(p,i,j) for (p,i),r in refs.items() for j in range(1,len(r["group_sizes"])+1)}
    result = {}
    for key,state,roster,header,source,word,selected in _offers(table):
        if key not in targets:
            continue
        b = blocks[key[:2]]
        p,i,j = key
        require(key not in result and refs[p,i]["section"]==b[SECTION] and header, "identity")
        result[key] = dict(script=p, ordinal=i, group=j, section=b[SECTION], state=state, roster=roster,
                           header=header, source=source, keyword=word, physical_selected=selected,
                           display=minus.DISPLAY.get((p,i)), number=b['event_number'],
                           service='GetPet' if 'GetPet' in b['source_operations'] else 'GetRandItem')
    require(len(allowed)==len(refs)==59 and len(result)==63 and set(result)==targets, "missing offer")
    require(all(not r["keyword"] and not r["display"] and r["physical_selected"] == list(k[1:])
                for k,r in result.items()), "unreviewed opening")
    return [result[k] for k in sorted(result)]


def _key(row):
    require(type(row) is dict, "invalid service record")
    key = tuple(row.get(k) for k in ("script", "ordinal", "group"))
    require(type(key[0]) is str and type(key[1]) is type(key[2]) is int, "invalid service position")
    return key


@cache
def _anchors():
    """Match immutable source inputs to the archived raw trials by their pinned order."""
    raw = _load(NAME, BLOB)
    anchors = {}
    for case, trial in zip(_case_inputs(), raw["trials"], strict=True):
        state, roster = case.pop("state"), case.pop("roster")
        anchors[_key(case)] = serialize(_post(state)), roster, serialize(case), serialize(trial)
    require(len(anchors) == 63, "missing service anchor")
    return MappingProxyType(anchors)


def cases():
    return [dict(json.loads(meta), state=_start(json.loads(before)), roster=roster)
            for before, roster, meta, _ in _anchors().values()]


def _match_anchor(case, trial, block):
    key = _key(case)
    require(key in _anchors(), "unknown service position")
    before, roster, meta, observed = _anchors()[key]
    state = case.get("state")
    require(type(state) is Start and all(type(v) is tuple for v in (state.ids, state.now, state.end))
            and type(case.get("roster")) is tuple and all(type(p) is tuple for p in case["roster"])
            and _same(_post(state), json.loads(before))
            and _same([list(r) for r in case["roster"]], [list(r) for r in roster])
            and _same({k:v for k,v in case.items() if k not in ("state","roster")}, json.loads(meta))
            and _same(trial, json.loads(observed)), "different service input or raw trial")
    require(_same([block["script_path"], block["script_block_ordinal"], block["event_number"], block["raw_type"]],
                  [*key[:2], case["number"], "ACCEPT"]), "unrelated service block")


def _stage(probe, script, bag, work, header, reply):
    try:
        row, post, carry = probe.stage(script, bag, work, header, reply)
        require(not row["ops"] and post == bag and row["stop"] == "return" and reply != 1,
                "unreviewed transition")
        result = [reply,row["checks"],row["returns"],row["header"],row["stop"],[],[],[]]
    except ValueError as ex:
        stop = probe.names.get(probe.cpu.reg_read(probe.ip))
        if stop not in (PET,RANDOM,TEAM) or not str(ex).startswith("unsupported call "+stop+" at "):
            raise
        require(header == FINAL and reply == 1 and stop not in probe.native_functions
                and probe.hooks[stop] == 1 and list(probe.pending.values()) == ["_NPC_AcceptDel"]
                and not probe.windows and probe.boundary is None, "wrong service interruption")
        values = {k[5:]:v for k,v in probe.results.items() if v}
        result = [reply,probe.checked,values,None,stop,probe.ops,probe.removed,probe.ended]
        post = carry = None
    require(not any((probe.prices,probe.writes,probe.added,probe.requested)) and probe.gold == probe.fixture_gold,
            "unexpected wallet or credit")
    return result, post, carry, [probe.flag_reads,probe.reads_pet]


def _trial(probe,script,case):
    probe.roster = tuple({53:c,67:f,8:lv} for c,f,lv in case["roster"])
    state = case["state"]
    bag,work = probe.start(state)
    scans,reads = [],[]
    header = reply = None
    try:
        for _ in range(7):
            if header == OFFER:
                decline, _, _, trace = _stage(probe,script,bag,work,header,8)
                require(decline[3] is None and probe.state(bag) == _post(state),"changed decline")
                scans.append(decline)
                reads.append(trace)
            phase,bag,work,trace = _stage(probe,script,bag,work,header,reply)
            scans.append(phase)
            reads.append(trace)
            header = phase[3]
            if header is None:
                break
            require(header in (OFFER,FINAL,[0,32,235],[0,32,430]) and probe.state(bag)==_post(state),
                    "unexpected confirmation path")
            reply = 4 if header == OFFER else header[1]
        require(scans[-1][4] in (PET,RANDOM,TEAM), "service not reached")
        return [scans,digest(reads)]
    finally:
        probe.roster = ()


def _batch(job):
    raw, scripts, inputs, flags = job
    probe = pets._ReadOnlyProbe(raw,symbols(raw))
    probe.allowed_flags = flags
    return [_trial(probe,scripts[r["script"]],r) for r in inputs]


def _measure(root, inputs):
    raw,scripts = sources(Path(root).resolve(),[r["script"] for r in inputs])
    flags = frozenset(n for c in inputs for n in c['state'].now+c['state'].end)
    flags |= ordinary.FLAGS | {9,12,18,37,38,105,123,160,173,177,180}
    jobs = [(raw,scripts,inputs[i:i+21],flags) for i in range(0,len(inputs),21)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        return [trial for chunk in pool.map(_batch,jobs) for trial in chunk]


def _entry(case, trial, block):
    _match_anchor(case, trial, block)
    scans, reads = trial
    require(re.fullmatch("[a-f0-9]{64}",reads) and 4 <= len(scans) <= 7, "missing checks")
    p, i, j = case["script"], case["ordinal"], case["group"]
    require(case["section"] == block[SECTION] and case["service"] in block["source_operations"]
            and case["header"] in (OFFER,[0,32,235]), "service or header")
    stop = TEAM if case["roster"] else (PET if case["service"] == "GetPet" else RANDOM)
    require(bool(case["roster"]) == ("DelPet" in block["source_operations"]), "roster guard")
    first = scans[0][1]
    checks = first[:len(first)//2]
    require(checks and all(type(n) is int and n>=0 for n in checks)
            and checks == sorted(set(checks)) and checks[-1] == i, "wrong opening scan")
    values = [-1]*(len(checks)-1)+[j]
    key = "ExChangeManEventCheck"
    expected = [[None, checks*2, {key:values*2},case["header"],"return",[],[],[]]]
    if case["header"] != OFFER:
        expected.append([32,[],{},OFFER,"return",[],[],[]])
    expected.append([8,[],{},None,"return",[],[],[]])
    pages = {("king/event69_1",2):1,("king/event69_7",12):2,("poru/boy04",1):3}.get((p,i),0)
    for index in range(pages+1):
        header = FINAL if index == pages else [0,32,430]
        expected.append([4 if not index else 32,checks,{key:values},header,"return",[],[],[]])
    calls = {key:values*2, "ItemFullCheck":[1], "EventFile":[j]}
    ops, cleared, retired, debit = [], [], [], "not_entered"
    if stop == RANDOM and "DelItem" in block["source_operations"]:
        calls["EventDelItem"] = [1]
        if p == "giiru/event/nev1_5" or (p == "king/event69_7" and i in range(7,11)):
            debit = "returned_without_clear"
        else:
            require(case["state"].ids and case["state"].ids[0] in block["item_numeric_refs"]["DelItem"],
                    "unrelated item")
            ops, cleared, retired, debit = [["remove"]],[5],[1005],"slot_cleared"
    expected.append([1,checks*2,calls,None,stop,ops,cleared,retired])
    require(serialize(scans)==serialize(expected), "selection or pre-service effect changed")
    return dict(script=p,ordinal=i,group=j,section=case["section"],before=_post(case["state"]),
                roster=[list(v) for v in case["roster"]],header=case["header"],service=case["service"],
                source=case["source"],scans=scans,reads_sha256=reads,stop=stop,debit=debit,
                status="team_stop" if stop == TEAM else "service_stop")


def _package(inputs, trials):
    require([_key(c) for c in inputs] == list(_anchors()), "changed service trial order")
    refs = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    entries = [_entry(r,x,refs[r["script"],r["ordinal"]]) for r,x in zip(inputs,trials,strict=True)]
    sections = {(r["script"],r["ordinal"]) for r in entries}
    groups = {(r["script"],r["ordinal"],r["group"]) for r in entries}
    stops = Counter(r["stop"] for r in entries)
    debits = Counter(r["debit"] for r in entries)
    require(len(groups)==len(entries)==63 and len(sections)==59 and stops=={TEAM:12,PET:17,RANDOM:34}
            and debits==dict(not_entered=32,returned_without_clear=5,slot_cleared=26), "scope changed")
    by_stop = Counter({stop:len({(r["script"],r["ordinal"]) for r in entries if r["stop"] == stop})
                       for stop in stops})
    require(sum(by_stop.values()) == len(sections), "overlapping stop categories")
    summary = dict(sections=len(sections), groups=len(entries), declined=len(entries),
                   phases=sum(len(r["scans"]) for r in entries), stops=dict(stops), section_stops=dict(by_stop),
                   debits=dict(debits), verified_returns=0)
    return dict(schema="stoneage.quest.request-service-decisions.r1",carrier=CARRIER,summary=summary,
                prior=[paired.BLOB,other.BLOB,minus.BLOB,team.BLOB,pets.BLOB,regional.BLOB],
                columns=["reply","checks","returns","header","stop","ops","cleared","retired"],
                entries_sha256=digest(entries), trials=trials,
                limits=dict(service_return=False,award=False,team_transfer=False,completion=False,
                            rollback=False,native_inventory=False,player_write=False,gameplay_enabled=False)),entries


@cache
def _verified_rows():
    # Bind the derived metadata as well as the raw trace. The digest belongs
    # to the archived file, not to a caller-supplied report or lab plan.
    doc = _load(NAME, BLOB)
    _, rows = _package(cases(), doc["trials"])
    require(digest(rows) == doc["entries_sha256"], "different decision evidence")
    return MappingProxyType({_key(r): serialize(r) for r in rows})


def verified_row(record):
    key = _key(record)
    require(key in _verified_rows(), "unknown decision")
    return json.loads(_verified_rows()[key])


def check_observation(row, *, position=None):
    """Require the whole decision before projecting it to a narrower report."""
    require(_same(row, verified_row(row)), "different service observation")
    if position is not None:
        order = tuple(_verified_rows())
        require(type(position) is int and 0 <= position < len(order) and order[position] == _key(row),
                "different service trial position")


def collect(root=None):
    inputs = cases()
    doc = _load(NAME,BLOB)
    trials = doc["trials"] if root is None else _measure(root,inputs)
    rebuilt, entries = _package(inputs,trials)
    require(serialize(rebuilt)==serialize(doc) and git_blob((serialize(rebuilt)+"\n").encode())==BLOB,
            "decision receipt changed")
    return doc,entries


def report(root=None):
    doc, entries = collect(root)
    return dict(summary=doc["summary"],entries=entries,limits=doc["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    result,_ = collect(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
