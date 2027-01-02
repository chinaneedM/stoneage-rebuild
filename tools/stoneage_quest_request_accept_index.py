"""Source identity and condition audit for ACCEPT sections in the PC catalogue.

A rule digest is not a key. Join on script and ordinal, retain separate
creation references, and never treat a lexical match as a runtime result.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import re

from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, bindings, classify_block, frozen_catalogue, git_blob, read, require,
)
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _conditions, _key, _terms, request_index
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-ACCEPT-INDEX-20261226.json"
BLOB = "84d4da0def5fe3374d273b095d1534cb2d57dfd9"
DR_KEYS = {("chatroom/ticket"+s,0) for s in ("110","1000","2000","3000","4000")}
DAMAGED = ("sainasu/event/genou_2",0)
DAMAGED_SHA256 = "bd0d6f9211d0682bf29cd73fb7c10cb623a1931495aa02ef60afc565790599f2"


def _sources(catalogue):
    scripts = {r["path"]: r["original_sha256"] for r in catalogue["source_scripts"]}
    blocks = {_key(b):b for b in catalogue["source_event_blocks"]}
    require(len(blocks) == len(catalogue["source_event_blocks"]) == 1349
            and len(scripts) == 295, "wrong catalogue")
    rows = {k:v for k,v in sorted(blocks.items()) if v["raw_type"] == "ACCEPT"}
    require(len(rows)==494 and len({p for p,_ in rows})==191, "accept denominator")
    for (path,ordinal),b in rows.items():
        n = b["event_number"]
        require(type(ordinal) is int and ordinal >= 0 and b["source_file_sha"] == scripts[path]
                and b["source_End_found"] is True and b["condition_present"] is True
                and type(n) is int and (n > 0 or n == -1) and b["event_number_literals"] == [n],
                "invalid source section")
    prior = _conditions(blocks,scripts)
    return rows,{k:v for k,v in prior.items() if k in rows}


def _shape(key,expr):
    # Return counts only. Do not interpret clock or DR values, or repair the
    # two malformed boundaries in the one known irregular expression.
    if key == DAMAGED:
        require(sha256(expr.encode("ascii")).hexdigest() == DAMAGED_SHA256 and ",&" in expr
                and re.search(r"ITEM=\d+LV>",expr), "irregular expression changed")
        return ["malformed",[]]
    if "TIME" in expr:
        require(re.fullmatch(r"LV>\d+&ITEM=\d+\*\d+&ITEM=\d+\*\d+&TIME!=\d+",expr),
                "unknown time syntax")
        return ["time",[]]
    if "DR" in expr:
        require(re.fullmatch(r"LV<\d+,DR<\d+,DR=\d+,DR=\d+",expr), "unknown DR syntax")
        return ["dr",[]]
    return ["parsed",[len(g) for g in _terms(expr)]]


def _read(root,catalogue,rows):
    pins = {s["path"]:(s["original_size"],s["original_sha256"])
            for s in catalogue["source_scripts"]}
    inputs, shapes = {}, []
    for key,b in rows.items():
        p,i = key
        if p not in inputs:
            data = checked(root,"data/npc/"+p,pins[p])
            inputs[p] = [line for line in data.splitlines() if line.strip().startswith((b"TYPE:",b"EVENT:"))]
        kind,event = inputs[p][2*i:2*i+2]
        require(kind == b"TYPE:ACCEPT" and event.startswith(b"EVENT:") and sha256(event[6:]).hexdigest()
                == b["condition_expression_decoded_cp950_UTF8_sha256"], "source condition identity")
        shapes.append(_shape(key,event[6:].decode("ascii")))
    return shapes


def _check_groups(rows,groups):
    request_numbers, keys = set(), set()
    for g in groups:
        n = g["event_number"]
        require(type(n) is int and n > 0 and n not in request_numbers, "duplicate request number")
        request_numbers.add(n)
        for p,i in g["accept_keys"]:
            require(type(i) is int and (p,i) in rows and (p,i) not in keys
                    and rows[p,i]["event_number"] == n, "wrong accept owner")
            keys.add((p,i))
    expected = {b["event_number"] for b in frozen_catalogue()["source_event_blocks"]
                if b["raw_type"] == "REQUEST" and b["event_number"] > 0}
    require(request_numbers==expected and len(request_numbers)==52 and len(keys)==134 and keys ==
            {k for k,b in rows.items() if b["event_number"] in request_numbers}, "unmatched accept keys")
    return keys


def _table(catalogue,rows,prior,groups,shapes):
    require(len(rows)==len(shapes)==494 and len(prior)==221, "coverage inputs: rows=" + str(len(rows)) + " shapes=" + str(len(shapes)) + " prior=" + str(len(prior)))
    paired = _check_groups(rows,groups)
    sites,_,_ = bindings(catalogue,read(NPC))
    refs = defaultdict(list)
    for r in catalogue["source_creation_references"]:
        refs[r["original_script_path"]].append([r["create_source_path"],r["create_brace_ordinal"]])
    hashes = Counter(b["condition_expression_decoded_cp950_UTF8_sha256"] for b in rows.values())
    table = []
    for (key,b),shape in zip(rows.items(),shapes,strict=True):
        p,i = key
        n = b["event_number"]
        kind,widths = shape
        rule = b["condition_expression_decoded_cp950_UTF8_sha256"]
        require(kind in ("parsed","time","dr","malformed") and (kind=="parsed")==bool(widths)
                and isinstance(widths,list) and all(type(w) is int and w > 0 for w in widths),
                "unverified condition class")
        require((kind=="malformed") == (key==DAMAGED) and (kind=="time") == ("TIME" in b["condition_keywords"])
                and (kind=="dr") == (key in DR_KEYS), "exception ownership")
        if kind == "parsed":
            require(sum(widths)==sum(b["condition_keywords"].values()), "condition size")
        if key in prior:
            _,expr = prior[key]
            require(shape == _shape(key,expr) and sha256(expr.encode("ascii")).hexdigest()==rule,
                    "previous detail changed")
        group = "minus_one" if n == -1 else ("paired" if key in paired else "other_number")
        table.append(dict(script=p,ordinal=i,number=n,group=group,
                          section=b["source_section_decoded_cp950_normalized_UTF8_sha256"],
                          condition=rule,same_condition=hashes[rule],syntax=kind,group_sizes=widths,
                          prior=prior[key][0] if key in prior else None,classification=classify_block(b),
                          declared_debit="DelItem" in b["source_operations"],
                          numeric_debit=bool(b["item_numeric_refs"].get("DelItem")),
                          noninteger=list(b["has_noninteger_operation_arguments"]),
                          owners=sorted(refs[p]),fixed=[asdict(site) for site in sites[p]]))
    return table


def _receipt(rows,shapes):
    categories, collisions = {}, defaultdict(list)
    for r in rows:
        collisions[r["condition"]].append(r["script"])
    for name in ("paired","minus_one","other_number"):
        part = [r for r in rows if r["group"] == name]
        categories[name] = dict(count=len(part),numbers=len({r["number"] for r in part}),
                                declared_debit=sum(r["declared_debit"] for r in part),
                                numeric_debit=sum(r["numeric_debit"] for r in part),
                                parsed=sum(r["syntax"]=="parsed" for r in part),
                                parsed_groups=sum(len(r["group_sizes"]) for r in part),
                                prior=sum(r["prior"] is not None for r in part))
    repeated = [v for v in collisions.values() if len(v)>1]
    links = Counter((len(r["owners"]),len(r["fixed"])) for r in rows)
    require(all(not r["numeric_debit"] or r["declared_debit"] for r in rows)
            and sum(r["declared_debit"] and not r["numeric_debit"] for r in rows)==6, "debit metadata")
    require(links == {(1,1):414,(1,0):42,(2,2):38}, "owner counts")
    require(Counter(r["syntax"] for r in rows)==dict(parsed=479,time=9,dr=5,malformed=1),
            "syntax counts")
    return dict(schema="stoneage.quest.request-accept-index.r1",catalogue_blob=CATALOGUE_BLOB,
                carrier_sha256=CARRIER,table_sha256=digest(rows),summary=categories,shapes=shapes,
                distinct_conditions=len(collisions),repeated_conditions=len(repeated),
                repeated_rows=sum(map(len,repeated)),cross_script=sum(len(set(v))>1 for v in repeated),
                fixed=dict(unresolved=links[1,0],single=links[1,1],multiple=links[2,2]),
                limits=dict(all_flags_interpreted=False,corrected_input=False,natural_route=False,
                            opening=False,reply=False,transaction=False,player_write=False))


def collect(root=None):
    catalogue = frozen_catalogue()
    rows,prior = _sources(catalogue)
    doc = None if root is not None else _load(NAME,BLOB)
    shapes = doc["shapes"] if doc is not None else _read(Path(root).resolve(),catalogue,rows)
    table = _table(catalogue,rows,prior,request_index()["groups"],shapes)
    result = _receipt(table,shapes)
    require((doc is None or serialize(doc)==serialize(result)) and
            git_blob((serialize(result)+"\n").encode()) == BLOB, "accept receipt")
    return result,table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--number",type=int,help="List every matching section, retaining distinct owners")
    args = parser.parse_args()
    receipt,details = collect(args.root)
    print(serialize(receipt if args.number is None else [r for r in details if r["number"]==args.number]))
