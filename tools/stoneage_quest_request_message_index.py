"""Source-only inventory of MESSAGE sections on the fixed PC carrier.

Keep event-number risk separate from item and service declarations. Prior
opening evidence is local to its script, section, group and input control.
No service, program entry, response or save is run by this index.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_message_debits as debits
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, bindings, frozen_catalogue, git_blob, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _conditions, _key, _terms
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-INDEX-20261226.json"
BLOB = "d186e8f02370a034a4c67654ec9191fa29ef7148"
MISSING = ("giiru/event/garunaev6",3)
TIME = ("sainasu/event/nevent01_1",3)
MALFORMED = {("giiru/event/event30_1",2),("giiru/event/garunaev3",9),
             ("king/event69_7",1),("poru/samugiru04",0)}
NO_OWN_TEST = {("jaruga/event/event07_10",0),("quiz/equiz_02",2)}
OPERATIONS = {("GetItem",):"credit", ("DelItem",):"debit", ("DelItem","GetItem"):"debit_credit",
              ("DelItem","GetPet","GetRandItem"):"debit_services"}
GROUPS = dict(no_item_operation=649,missing_number=1,number_only=34,credit=28,debit=3,
              debit_credit=50,debit_services=4)
META = {"TYPE","EVENT","EventNo"}
# Only field names enter this scan. No message value is retained.
DISPLAY = {"NomalMsg","NomalWindowMsg","ItemFullMsg","PetFullMsg","KeyWord","EndStopMsg","NomalWinodowMsg"}


def _sources(catalogue):
    scripts = {s["path"]:s["original_sha256"] for s in catalogue["source_scripts"]}
    blocks = {_key(b):b for b in catalogue["source_event_blocks"]}
    require(len(blocks)==len(catalogue["source_event_blocks"])==1349
            and len(scripts)==len(catalogue["source_scripts"])==295,"wrong catalogue")
    rows = {k:v for k,v in sorted(blocks.items()) if v["raw_type"]=="MESSAGE"}
    require(len(rows)==769 and len({p for p,i in rows})==248,"message denominator")
    for key,b in rows.items():
        p,i = key
        n,ops = b["event_number"],b["source_operations"]
        require(type(i) is int and i>=0 and b["source_file_sha"]==scripts[p]
                and b["source_End_found"] is True and b["condition_present"] is True
                and not b["end_set_flags"] and not b["has_noninteger_operation_arguments"]
                and all(type(x) is int and x==1 for x in ops.values())
                and {"TYPE","EVENT"}<=set(ops),"message source metadata")
        if key==MISSING:
            require(n is None and b["source_eventno_line"] is None and not b["event_number_literals"]
                    and "EventNo" not in ops,"missing number repaired")
        else:
            require(type(n) is int and (n==-1 or n>0) and b["event_number_literals"]==[n]
                    and b["source_eventno_line"]==b["source_type_line"]-1 and "EventNo" in ops,
                    "ambiguous message number")
        actions = tuple(sorted(set(ops)-META))
        refs = b["item_numeric_refs"]
        require((not actions or actions in OPERATIONS)
                and set(refs)=={"predicate_ITEM"}|(set(actions)-{"GetPet"})
                and all(refs[k] and all(type(v) is int for v in refs[k])
                        for k in refs if k!="predicate_ITEM"),"unreviewed operation")
    prior = _conditions(blocks,scripts)
    return rows,{k:v for k,v in prior.items() if k in rows}


def _shape(key,b,expr):
    require(sha256(expr.encode("ascii")).hexdigest()==b["condition_expression_decoded_cp950_UTF8_sha256"],
            "condition identity")
    if key in MALFORMED:
        # Preserve the four pinned exceptions without repairing any token.
        try:
            _terms(expr)
        except ValueError:
            return ["malformed",[],False]
        raise ValueError("formerly irregular condition parsed")
    if key==TIME:
        require(re.fullmatch(r"LV>\d+&TIME!=\d+",expr),"unrecognized clock syntax")
        return ["time",[],False]
    groups = _terms(expr)
    keywords = Counter(k for group in groups for k,*_ in group)
    require(keywords==b["condition_keywords"],"condition keyword counts")
    own = any((k,op,v)==("NOWEV","=",b["event_number"]) for group in groups for k,op,v,_,_ in group)
    return ["parsed",list(map(len,groups)),own]


def _fields(key,b,lines,loc):
    found = Counter()
    for raw in lines[loc+2:]:
        line = raw.strip()
        if not line:
            continue
        if line.startswith(b"EventEnd"):
            require((line!=b"EventEnd")==(key==("jaruga/event/event20_2",5)),"unexpected end suffix")
            break
        match = re.fullmatch(rb"([A-Za-z_]+)([0-9]*):.*",line)
        if match is None:
            require(key==("sainasu/event/oev_4d",5) and line.startswith(b"NomalWindowMsg"),
                    "unrecognized field")
            found["undelimited"] += 1
            continue
        field = match[1].decode("ascii")
        require(field in DISPLAY or field in set(b["source_operations"])-META,"unknown field")
        require(not match[2] or field=="NomalWindowMsg","unreviewed indexed field")
        found[field] += 1
    else:
        raise ValueError("missing section end")
    actions = {k:v for k,v in found.items() if k not in DISPLAY and k!="undelimited"}
    require(actions=={k:v for k,v in b["source_operations"].items() if k not in META},
            "undeclared action or missing field")
    return found


def _read(root,catalogue,rows):
    pins = {s["path"]:(s["original_size"],s["original_sha256"]) for s in catalogue["source_scripts"]}
    inputs,shapes,fields = {},[],[]
    for key,b in rows.items():
        p,i = key
        if p not in inputs:
            lines = checked(root,"data/npc/"+p,pins[p]).splitlines()
            inputs[p] = lines,[j for j,line in enumerate(lines) if line.strip().startswith(b"TYPE:")]
        lines,ordinals = inputs[p]
        loc = b["source_type_line"]-1
        require(i<len(ordinals) and ordinals[i]==loc and 0<=loc<len(lines)-1
                and lines[loc]==b"TYPE:MESSAGE" and lines[loc+1].startswith(b"EVENT:"),"source location")
        if key==MISSING:
            require(not loc or not lines[loc-1].startswith(b"EventNo:"),"unexpected event number")
        else:
            require(loc>0 and lines[loc-1]==b"EventNo:"+str(b["event_number"]).encode("ascii"),
                    "event number differs")
        shapes.append(_shape(key,b,lines[loc+1][6:].decode("ascii")))
        fields.append(_fields(key,b,lines,loc))
    totals = sum(fields,Counter())
    require(totals==dict(NomalMsg=62,NomalWindowMsg=723,ItemFullMsg=82,PetFullMsg=3,
                         NomalWinodowMsg=1,EndStopMsg=1,undelimited=1,KeyWord=48,
                         GetItem=78,DelItem=57,GetRandItem=4,GetPet=4),"message field counts")
    return shapes,[i for i,f in enumerate(fields) if f["KeyWord"]],digest(fields)


def _evidence(rows):
    doc = debits.load_report()
    blocks = debits._catalogue()
    cases = debits._cases(blocks,doc["conditions"])
    evidence = defaultdict(list)
    for (label,j,tag,state),row in zip(cases,doc["openings"],strict=True):
        block = blocks[label]
        key = _key(block)
        require(block==rows.get(key),"debit owner mismatch")
        kind = debits._verify_opening(block,label,j,tag,state,row)
        evidence[key].append([j,tag,kind,row["checks"][-1],row["groups"][-1]])
    require(set(evidence)=={key for key,b in rows.items() if "DelItem" in b["source_operations"]}
            and len(evidence)==57 and sum(map(len,evidence.values()))==95,"missing debit trace")
    return evidence


def _table(catalogue,rows,prior,shapes,keywords):
    require(len(shapes)==len(rows)==769 and len(prior)==633 and len(keywords)==48
            and all(type(i) is int and 0<=i<len(rows) for i in keywords)
            and keywords==sorted(set(keywords)),"message inputs")
    sites,_,_ = bindings(catalogue,read(NPC))
    refs = defaultdict(list)
    for r in catalogue["source_creation_references"]:
        refs[r["original_script_path"]].append([r["create_source_path"],r["create_brace_ordinal"]])
    hashes = Counter(b["condition_expression_decoded_cp950_UTF8_sha256"] for b in rows.values())
    evidence = _evidence(rows)
    table = []
    for idx,((key,b),shape) in enumerate(zip(rows.items(),shapes,strict=True)):
        p,i = key
        n = b["event_number"]
        positive = n is not None and n>0
        kind,widths,own = shape
        syntax = "malformed" if key in MALFORMED else ("time" if key==TIME else "parsed")
        require(kind==syntax and isinstance(widths,list) and bool(widths)==(kind=="parsed")
                and all(type(w) is int and w>0 for w in widths)
                and own is (positive and key not in NO_OWN_TEST),"unverified condition class")
        if kind=="parsed":
            require(sum(widths)==sum(b["condition_keywords"].values()),"wrong term count")
        if key in prior:
            require(shape==_shape(key,b,prior[key][1]),"prior detail changed")
        traces = evidence.get(key,[])
        if traces:
            require([a[0] for a in traces if a[1]=="primary"]==list(range(1,len(widths)+1)),
                    "group evidence mismatch")
        actions = tuple(sorted(set(b["source_operations"])-META))
        group = OPERATIONS[actions] if actions else ("missing_number" if n is None else
                                                     "number_only" if positive else "no_item_operation")
        require(idx not in keywords or group=="debit_credit","keyword owner")
        rule = b["condition_expression_decoded_cp950_UTF8_sha256"]
        table.append(dict(script=p,ordinal=i,number=n,group=group,script_sha256=b["source_file_sha"],
                          section=b["source_section_decoded_cp950_normalized_UTF8_sha256"],
                          condition=rule,same_condition=hashes[rule],syntax=kind,group_sizes=widths,
                          prior=prior[key][0] if key in prior else None,keyword=idx in keywords,
                          positive_number=positive,tests_own_active=own,operations=list(actions),
                          declared_debit="DelItem" in actions,declared_credit="GetItem" in actions,
                          debit_evidence=traces,owners=sorted(refs[p]),fixed=[asdict(s) for s in sites[p]]))
    return table


def _receipt(table,shapes,keywords,fields_sha):
    require(Counter(r["group"] for r in table)==GROUPS,"message action groups")
    require(Counter(r["syntax"] for r in table)==dict(parsed=764,time=1,malformed=4)
            and sum(len(r["group_sizes"]) for r in table)==1979,"message syntax counts")
    links = Counter((len(r["owners"]),len(r["fixed"])) for r in table)
    require(links=={(1,1):610,(1,0):130,(2,2):27,(4,0):2},"placement references")
    summary,collisions = {},defaultdict(list)
    for group in GROUPS:
        part = [r for r in table if r["group"]==group]
        summary[group] = dict(count=len(part),positive=sum(r["positive_number"] for r in part),
                              parsed=sum(r["syntax"]=="parsed" for r in part),
                              parsed_groups=sum(len(r["group_sizes"]) for r in part),
                              prior=sum(r["prior"] is not None for r in part),
                              fixed=sum(bool(r["fixed"]) for r in part),
                              debit_cases=sum(len(r["debit_evidence"]) for r in part))
    for r in table:
        collisions[r["condition"]].append(r["script"])
    repeated = [v for v in collisions.values() if len(v)>1]
    numbers = [r["number"] for r in table if r["positive_number"]]
    require(len(numbers)==43 and len(set(numbers))==23 and sum(r["tests_own_active"] for r in table)==41
            and sum(r["number"]==-1 for r in table)==725,"event number scope")
    return dict(schema="stoneage.quest.request-message-index.r1",carrier_sha256=CARRIER,
                catalogue_blob=CATALOGUE_BLOB,debit_blob=debits.BLOB,table_sha256=digest(table),
                shapes=shapes,keywords=keywords,fields_sha256=fields_sha,summary=summary,
                sections=len(table),scripts=len({r["script"] for r in table}),
                operations=dict(Counter(k for r in table for k in r["operations"])),
                positive_numbers=len(set(numbers)),own_active_tests=41,
                distinct_conditions=len(collisions),repeated_conditions=len(repeated),
                repeated_rows=sum(map(len,repeated)),cross_script=sum(len(set(v))>1 for v in repeated),
                fixed=dict(single=links[1,1],multiple=links[2,2],unresolved=links[1,0]+links[4,0]),
                limits=dict(all_openings=False,implicit_effects_known=False,positive_number_implies_write=False,
                            service_result=False,repaired_syntax=False,travel=False,transaction=False,
                            player_write=False,runtime_enabled=False))


def collect(root=None):
    catalogue = frozen_catalogue()
    rows,prior = _sources(catalogue)
    doc = _load(NAME,BLOB) if root is None else None
    if doc is None:
        shapes,keywords,fields_sha = _read(Path(root).resolve(),catalogue,rows)
    else:
        shapes,keywords,fields_sha = doc["shapes"],doc["keywords"],doc["fields_sha256"]
    table = _table(catalogue,rows,prior,shapes,keywords)
    result = _receipt(table,shapes,keywords,fields_sha)
    require((doc is None or serialize(doc)==serialize(result)) and
            git_blob((serialize(result)+"\n").encode())==BLOB,"message receipt")
    return result,table


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--group",choices=GROUPS)
    parser.add_argument("--number",type=int)
    args = parser.parse_args()
    receipt,table = collect(args.root)
    if args.group is not None or args.number is not None:
        print(serialize([r for r in table if (args.group is None or r["group"]==args.group)
                         and (args.number is None or r["number"]==args.number)]))
    else:
        print(serialize(receipt))
