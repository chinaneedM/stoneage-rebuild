"""Locate the five irregular condition boundaries without fixing or running them.

The private pass reads only the five verified text files. Public input is
a numeric defect projection tied to the original section and condition.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_accept_index as accept
from tools import stoneage_quest_request_message_index as messages
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _key, _terms
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CONDITION-EXCEPTIONS-20261226.json"
BLOB = "15bc26d8a3267b4b0a6a79111cce10c14a863ffd"
TARGETS = messages.MALFORMED | {accept.DAMAGED}
CONDITION = "condition_expression_decoded_cp950_UTF8_sha256"
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _defect(term):
    try:
        _terms(term)
        return None
    except ValueError:
        pass
    if not term:
        return "empty"
    if term.isdigit():
        return "number_only"
    if re.fullmatch(r"ITEM\d+",term):
        return "missing_comparator"
    if re.fullmatch(r"(?:NOEEV|NOW)=\d+",term):
        return "unknown_field"
    if re.fullmatch(r"(?:ENDEV=\d+ENDEV=\d+|ITEM=\d+LV>\d+)",term):
        return "joined"
    raise ValueError("unreviewed condition token")


def _read(root, row, file):
    path, ordinal = _key(row)
    raw = checked(root,"data/npc/"+path,(file["original_size"],file["original_sha256"]))
    script = b""
    for line in raw.splitlines():
        if script and not script.endswith(b"|"):
            script += b"|"
        script += line
    blocks = script.split(b"EventEnd")
    require(ordinal < len(blocks)-1, "missing physical terminator")
    fields = [s.strip() for s in blocks[ordinal].split(b"|")]
    kind, = [i for i,f in enumerate(fields) if f.startswith(b"TYPE:")]
    event, = [i for i,f in enumerate(fields) if f.startswith(b"EVENT:")]
    expr = fields[event][6:]
    require(fields[kind] == b"TYPE:"+row["raw_type"].encode("ascii") and event == kind+1
            and sha256(expr).hexdigest() == row[CONDITION], "physical condition binding")
    findings = []
    for g,group in enumerate(expr.decode("ascii").split(","),1):
        for j,term in enumerate(group.split("&"),1):
            defect = _defect(term)
            if defect is not None:
                findings.append([g,j,defect])
    require(findings, "no irregular term")
    return dict(script=path, ordinal=ordinal, section=row[SECTION], condition=row[CONDITION],
                kind=row["raw_type"], bytes=len(expr), defects=findings)


def _scope():
    cat = frozen_catalogue()
    rows = cat["source_event_blocks"]
    refs = {_key(r):r for r in rows if _key(r) in TARGETS}
    counts = Counter(r[CONDITION] for r in rows)
    files = {r["path"]:r for r in cat["source_scripts"]}
    require(len(rows) == 1349 and len(TARGETS) == len(refs) == 5, "irregular section scope")
    for key,r in refs.items():
        require(r["source_file_sha"] == files[key[0]]["original_sha256"] and r["source_End_found"]
                and counts[r[CONDITION]] == 1 and r["raw_type"] ==
                ("MESSAGE" if key in messages.MALFORMED else "ACCEPT"), "boundary or duplicate changed")
    return refs,files


def _package(refs,entries):
    for key,row in zip(sorted(refs),entries,strict=True):
        ref = refs[key]
        require((row["script"],row["ordinal"]) == key and row["condition"] == ref[CONDITION]
                and row["section"] == ref[SECTION] and row["kind"] == ref["raw_type"]
                and row["defects"], "changed condition evidence")
    counts = Counter(d[2] for r in entries for d in r["defects"])
    require(counts == dict(joined=2,unknown_field=2,missing_comparator=1,number_only=2,empty=1),
            "unexpected condition defects")
    return dict(schema="stoneage.quest.request-condition-exceptions.r1",carrier=CARRIER,
                catalogue=CATALOGUE_BLOB, entries=entries, columns=["comma_part","ampersand_part","defect"],
                summary=dict(sections=len(entries),terminators=len(entries),duplicate_expressions=0,
                             defects=dict(counts), added_groups=0),
                limits=dict(repaired=False,expression_evaluated=False,alternate_sources=False,
                            original_intent=False,player_write=False))


def report(root=None):
    refs,files = _scope()
    pinned = _load(NAME,BLOB)
    entries = (pinned["entries"] if root is None else
               [_read(Path(root).resolve(),refs[k],files[k[0]]) for k in sorted(refs)])
    doc = _package(refs,entries)
    require(serialize(doc)==serialize(pinned) and git_blob((serialize(doc)+"\n").encode())==BLOB,
            "changed condition projection")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path)
    parser.add_argument("--details",action="store_true")
    args = parser.parse_args()
    doc = report(args.root)
    print(serialize(doc if args.details or args.root else doc["summary"]))
