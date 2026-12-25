"""Read-only literal courier condition contract and private source audit.

A positive literal match is NOT selection by the original WarpMan callback.
No original dialogue, raw source, save, inventory or reward mutations.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
SOURCE="STONEAGE-QUEST06-FOUR-VILLAGE-MAMMOTH-COURIER-SOURCE-R1.json"
WARP="STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json"
PINS={SOURCE:"4590822c125c070a443fd710ce87a2c3a0854d72",WARP:"006f47a7aed7a565a643d6bf0d1f477a584d63db"}
MARKERS=("NOFREE",)+tuple("TALKEVENT"+str(n) for n in range(1,7))
FIELDS=("FREE","DelItem","AddGold","AddExps","DelPet")

def require(ok,why):
    if not ok:raise ValueError(why)

def pinned(root,name):
    raw=(Path(root)/name).read_bytes()
    oid=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(oid==PINS[name],"source metadata blob mismatch")
    return json.loads(raw)

def contract(root=ROOT):
    base=pinned(root,SOURCE);warp=pinned(root,WARP)
    scripts={}
    for row in base["source_village_scripts"]:
        ref=row["original_source_script_file"]; sha=row["original_source_script_sha256"]
        require(ref not in scripts,"duplicate script")
        sections=[v for v in warp["source_control_segments"] if v["script_path"]==ref]
        require([v["source_header_marker"] for v in sections]==list(MARKERS) and
                all(v["original_file_sha256"]==sha and v["original_FREE_line_count"]==1 and
                    v["source_closing_OVER_count"]==1 for v in sections),"source section identity")
        stages=row["source_quest_stages"]
        require(len(stages)==3 and [v["talkevent"] for v in stages]==[4,5,6] and
                [v["source_level_literal_range"] for v in stages]==[[1,9],[10,19],[20,29]],"source stage partition")
        for v in stages:
            section=sections[v["talkevent"]];lo,hi=v["source_level_literal_range"];n=hi-lo+1
            item="source_required_ITEM" in v
            key="ITEM" if item else "PET"
            require(section["source_condition_keywords"]=={"LV":n,"TRANS":n,key:n} and
                    section["source_key_occurrences"]==dict({"FREE":1,"AddGold":1,"AddExps":1},**({"DelItem":1} if item else {})),
                    "stage condition/action shape")
            if item:
                iid=v["source_required_ITEM"]
                require(section["source_item_numbers_by_operation"]=={"condition_ITEM":[iid],"DelItem":[iid]} and
                        v["source_DelItem_literal"] in (str(iid),str(iid)+"*1"),"exact item deletion literal")
            else:
                require(v["source_DelPet_command_present"] is False,"pet deletion not admitted")
        scripts[ref]=dict(sha256=sha,sections=sections,stages=stages)
    require(len(scripts)==4,"four source scripts required")
    return scripts

def literal_item_preview(script,level,trans,item_ids):
    """Source-stage comparison, not original predicate or completion.
    Never assumes quantity, inventory capacity, repeatability or reward semantics.
    """
    require(type(level) is int and level>0 and type(trans) is int and trans>=0,"invalid actor reference")
    require(all(type(x) is int and x>0 for x in item_ids),"invalid item identity")
    if level==30:return {"status":"HELD_LEVEL_30_GAP"}
    if level>30:return {"status":"OUTSIDE_NEWCOMER_LITERAL"}
    if trans!=0:return {"status":"TRANS_LITERAL_MISMATCH"}
    stage=next(x for x in script["stages"] if x["source_level_literal_range"][0]<=level<=x["source_level_literal_range"][1])
    n=stage["talkevent"]
    if "source_required_ITEM" not in stage:
        return {"status":"HELD_PET_SEMANTICS","stage":n}
    if stage["source_required_ITEM"] not in item_ids:
        return {"status":"ITEM_LITERAL_MISMATCH","stage":n}
    return {"status":"LITERAL_ITEM_MATCH_ONLY","stage":n,
            "item_id":stage["source_required_ITEM"],"source_delitem":stage["source_DelItem_literal"],
            "source_gold":stage["AddGold_literal"],"source_exp":stage["AddExps_literal"],"execution_enabled":False}

def parse_sections(raw):
    """Parse only known control fields from strict CP950 source; suppress messages."""
    text=raw.decode("cp950","strict")
    result=[];current=None
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith(("#","//",";")):continue
        # Original parameter loader uses pipe-delimited fields and physical lines.
        for token in line.split("|"):
            token=token.strip()
            if not token:continue
            marker=token.rstrip(":").strip()
            if marker in MARKERS:
                require(current is None,"unclosed source section")
                current={"marker":marker,"fields":{}}
                continue
            if marker=="OVER":
                require(current is not None,"unexpected source closure")
                result.append(current);current=None;continue
            if current is None:continue
            k,sep,v=token.partition(":")
            if sep and k.strip() in FIELDS:
                key=k.strip()
                require(key not in current["fields"],"duplicate control field")
                current["fields"][key]=v.strip()
    require(current is None and [v["marker"] for v in result]==list(MARKERS),"source marker/closure mismatch")
    return result

def prove_stage(fields,stage):
    """Require complete per-level clauses, exact TRANS, and item/pet operands.
    Reject unknown atoms, extra clauses, missing levels, duplicate keys.
    No interpretation of the opaque pet literal is performed.
    """
    lo,hi=stage["source_level_literal_range"]
    key="ITEM" if "source_required_ITEM" in stage else "PET"
    operand=str(stage["source_required_ITEM"]) if key=="ITEM" else stage["source_required_PET_literal"]
    seen=set()
    for clause in fields["FREE"].split(","):
        atoms={}
        for atom in clause.split("&"):
            m=re.fullmatch(r"\s*(LV|TRANS|ITEM|PET)\s*=\s*([0-9]+(?:-[0-9]+)?)\s*",atom)
            require(m is not None,"unsupported reward clause grammar")
            k,v=m.groups();require(k not in atoms,"duplicate clause atom");atoms[k]=v
        require(set(atoms)=={"LV","TRANS",key} and atoms["TRANS"]=="0" and atoms[key]==operand,
                "literal clause mismatch")
        require(atoms["LV"].isdigit(),"invalid level operand")
        level=int(atoms["LV"]);require(level not in seen,"duplicate level alternative");seen.add(level)
    require(seen==set(range(lo,hi+1)),"incomplete level alternatives")
    require(fields.get("AddGold")==str(stage["AddGold_literal"]) and
            fields.get("AddExps")==str(stage["AddExps_literal"]),"reward literal drift")
    if key=="ITEM":
        require(set(fields)=={"FREE","AddGold","AddExps","DelItem"} and
                fields["DelItem"]==stage["source_DelItem_literal"],"item action mismatch")
    else:
        require(set(fields)=={"FREE","AddGold","AddExps"},"unexpected pet action")
    return len(seen)

def audit_private(npc_root,root=ROOT):
    root_path=Path(npc_root).resolve();scripts=contract(root)
    total=Counter()
    for ref,s in scripts.items():
        path=(root_path/ref).resolve()
        require(path.is_relative_to(root_path) and path.is_file(),"private script missing")
        raw=path.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==s["sha256"],"private script SHA mismatch")
        sections=parse_sections(raw)
        for section,evidence in zip(sections,s["sections"],strict=True):
            require(set(section["fields"])==set(evidence["source_key_occurrences"]),"control key shape mismatch")
        require(sections[0]["fields"]["FREE"]=="LV>30","NOFREE literal drift")
        for stage in s["stages"]:
            n=stage["talkevent"]
            total["level_alternatives"]+=prove_stage(sections[n]["fields"],stage)
            total["reward_stages"]+=1
        total["scripts"]+=1;total["sections"]+=len(sections)
    require(dict(total)=={"level_alternatives":116,"reward_stages":12,"scripts":4,"sections":28},"audit extent")
    return dict(schema="stoneage.quest.courier.literal-private-audit.r1",**total,
                native_branch_selection=False,pet_condition_executed=False,rewards_executed=False,save_modified=False,raw_source_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--npc-dir",type=Path,required=True)
    args=p.parse_args();print(json.dumps(audit_private(args.npc_dir),sort_keys=True))
