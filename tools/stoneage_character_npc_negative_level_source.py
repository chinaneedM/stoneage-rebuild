"""Batch original-instruction boundary replay for 19 still-held WarpMan sources.

Reuse the exact 10202 instruction harness without changing its receipt scope.
All actors/connection/work state are synthetic. Stop at the first effect
boundary; no NPC activation, money debit, item deletion, or actual warp.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tools.stoneage_character_npc_world_census import PINS,read,indexed
from tools.stoneage_map_world_regional_transport_frontier import WARP,pinned_json
from tools.stoneage_map_world_original_117_fee_probe import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly
from tools.stoneage_map_world_10202_predicate import inventory
from tools.stoneage_map_world_10202_gate_replay import replay
from tools.stoneage_map_world_priority_warpman import key_fields,require
from tools.stoneage_transport_usage_probe import merge_file,iter_blocks
def owner_path(root,ref):
    # Match the existing source containment check without importing the
    # graphics/pet archive stack into the instruction-only workflow.
    p=(root/ref).resolve()
    require(p.is_relative_to(root),"source path outside NPC root")
    return p

def gather(npc):
    npc=Path(npc).resolve()
    archive=pinned_json(WARP)
    source=indexed(read(next(iter(PINS)))["create_rows"])
    segments=defaultdict(list)
    for seg in archive["source_control_segments"]:
        segments[seg["script_path"]].append(seg)
    cases=[];pins=[];counts=Counter();keys=set()
    for row in archive["source_create_references"]:
        arg=row["original_source_script_path"];ss=segments[arg]
        if len(ss)!=1:continue
        seg=ss[0];points=seg["source_warp_coordinate_triples"]
        if (seg["source_header_marker"]!="PLAIN" or len(points)!=1 or points[0][0]<=0
                or set(seg["source_condition_keywords"])!={"LV"}
                or set(seg["source_key_occurrences"])-{"FREE","MONEY","WARP","nomal_msg","warp_msg"}
                or seg["source_misc_numeric_fields"].get("MONEY")!=-1):continue
        key=(row["source_create_path"],row["source_create_brace_ordinal"])
        if key==("genout/event04n.create",0):continue
        require(key not in keys,"duplicate pending source");keys.add(key)
        target=tuple(points[0]);src=source[key]
        p=owner_path(npc,key[0]);raw=p.read_bytes()
        require(sha256(raw).hexdigest()==row["source_create_sha256"]
                and sha256(raw[src[2]:src[3]]).hexdigest()==src[4]
                and src[5]==row["floor_id"] and src[6]==row["graphic_alias_numeric"]
                and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",row["original_source_script_sha256"]] in src[15],
                "pending original create identity")
        block=list(iter_blocks(p))[key[1]]
        refs=[v for k,v in block if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),
                "pending original assignment")
        script_path=owner_path(npc,arg)
        require(sha256(script_path.read_bytes()).hexdigest()==row["original_source_script_sha256"],
                "pending argument identity")
        script=merge_file(script_path);fields=key_fields(script)
        require(fields.get(b"money")==[b"-1"] and fields.get(b"warp")==[b",".join(str(n).encode() for n in target)]
                and len(fields.get(b"freemsg",[]))==1
                and not set(fields)-{b"free",b"money",b"warp",b"freemsg",b"paymsg",b"moneymsg",
                                    b"partymsg",b"nomalmsg",b"nomal_msg",b"warp_msg",b"<unrecognized>"}
                and all(len(v)==1 for k,v in fields.items() if k!=b"<unrecognized>"),
                "pending exact simple fields: "+str(key))
        condition=fields.get(b"free")
        require(condition in ([b"LV>0"],[b"LV>4"],[b"LV>49"]),"pending exact level predicate")
        threshold=int(condition[0][3:])
        if threshold:
            require(len(fields.get(b"paymsg",[]))==1,"pending refusal message")
        rect=src[7] if src[7] is not None else src[8]
        require(rect is not None and (len(rect)==2 or (len(rect)==4 and rect[:2]==rect[2:])),
                "pending fixed location")
        site=[src[5],*rect[:2]]
        counts[threshold]+=1
        cases.append((key,site,script,target,threshold))
        pins.append(dict(key=list(key),site=site,script=arg,script_sha256=row["original_source_script_sha256"],
                         create_sha256=row["source_create_sha256"],block_sha256=src[4]))
    require(len(cases)==19 and counts=={0:17,4:1,49:1},"pending source extent")
    return cases,pins

def verify(exe,npc):
    raw=exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"exact PC executable identity")
    dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                text=True,errors="replace",timeout=60)
    functions=parse_disassembly(dis);inventory(functions)
    cases,pins=gather(npc)
    results=replay(raw,functions,[],negative_level_cases=cases)
    return dict(schema="stoneage.character-npc.negative-level-source.r1",
                exe_sha256=EXE_EXPECTED_SHA,pins=pins,rows=results,
                selector_cases=sum(len(row["selector"]) for row in results),
                response_cases=2*len(results),synthetic_actors=True,native_process=False,
                actual_warp=False,actual_gold_debit=False,actual_item_mutation=False,
                new_active_edges=0,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--npc-dir",type=Path,required=True)
    a=p.parse_args();print(json.dumps(verify(a.exe,a.npc_dir),sort_keys=True))
