"""Exact remaining live TownPeople/SignBoard dialogue source frontier.

Keep the accepted 511 text bindings unchanged. Qualify only plain direct
TownPeople arguments using the existing conservative comma-alternative
reader. No original dialogue exported, no new live binding, no quest effects.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_shop_reference import ACTIVITY_BYTES,ACTIVITY_SHA
from tools.stoneage_character_npc_text_reference import load_texts,expanded_text,choose_text,owner_path,require
from tools.stoneage_npc_world_graph_probe import iter_blocks

def digest(raw):return sha256(raw).hexdigest()

def direct_text(payload,name):
    try:text=payload.decode("cp950","strict")
    except UnicodeDecodeError:return "decode_held",None
    # Never interpret file references, a second parameter, apparent control
    # field syntax, or placeholder notation as ordinary speech.
    if "file:" in text.lower() or "|" in text or re.search(r"(?:^|,)\s*[A-Za-z_][A-Za-z0-9_]*\s*[:=]",text):
        return "complex_or_file_held",None
    if any(marker in text for marker in ("[","]","{","}","<",">","%","\\")):
        return "control_shape_held",None
    if len(payload)>=4096:return "long_inline_held",None
    return expanded_text(payload,name,"TownPeople",boards=True)

def audit(npc,visual_rows,activity):
    npc=Path(npc).resolve()
    source_index=read(next(iter(PINS)));source=indexed(source_index["create_rows"])
    files={r[0]:r for r in source_index["source_files"]}
    cat=exact(Path(activity).read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    admitted={tuple(r[:2]) for r in cat["function_rows"]}
    require(len(admitted)==1742,"exact activity source keys")
    visuals={tuple(r["key"]):r for r in visual_rows}
    require(admitted<=visuals.keys(),"activity/visual identity")
    texts,_=load_texts(npc,visual_rows,expanded=True,boards=True)
    existing=set(texts)&admitted
    require(len(existing)==511,"prior text scope unchanged")
    text_rows={tuple(r[:2]):r for r in cat["function_rows"] if r[3] in ("TownPeople","SignBoard")}
    require(len(text_rows)==572 and existing<=text_rows.keys(),"text role denominator")
    gaps={k:r for k,r in text_rows.items() if k not in existing}
    require(len(gaps)==61,"live visual-only text denominator")
    require(Counter(r[5] for r in gaps.values())=={"INLINE_OR_COMPLEX":34,"MISSING_FILE":15,
                "NO_ARGUMENT":5,"EXACT_FILE":7},"remaining text argument partition")
    cache={};ready={};records_out=[]
    for key,r in sorted(gaps.items()):
        ref,ordinal,floor,role,area,arg_status,arg,arg_hash,tref,ti=r
        v=visuals[key];s=source[key]
        require(v["role"]==role and v["floor"]==floor and s[5]==floor and s[6]==v["graphic"],
                "remaining text source identity")
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"exact create file")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref]
        require(digest(raw[s[2]:s[3]])==s[4],"exact create block")
        block=blocks[ordinal];fields=dict(block)
        refs=[value for k,value in block if k==b"enemy"]
        require(len(refs)==1,"exact template argument")
        payload=refs[0].partition(b"|")[2];name=fields.get(b"name",b"")
        status="held";pair=None
        if arg_status=="INLINE_OR_COMPLEX":
            require(role=="TownPeople" and arg is None and arg_hash is None and payload,
                    "inline source extent")
            status,pair=direct_text(payload,name)
            if pair is not None:
                ready[key]=dict(v,name=pair[0],text=pair[1][0],options=pair[1])
                for i,option in enumerate(pair[1]):
                    require(choose_text(ready[key],choose=lambda values,i=i:values[i])==option,
                            "direct original alternative selection")
        elif arg_status=="EXACT_FILE":
            require(payload==b"file:"+arg.encode("ascii") and
                    [arg,"EXACT_SAME_NPC_SUBTREE_PATH",arg_hash] in s[15],"held file assignment")
            data=owner_path(npc,arg).read_bytes();pin=files[arg]
            require((len(data),digest(data))==(pin[1],pin[2]) and pin[2]==arg_hash,"held file identity")
            status,pair=expanded_text(data,name,role,boards=True)
            require(pair is None,"previous accepted text denominator differs")
        elif arg_status=="MISSING_FILE":
            require(payload==b"file:"+arg.encode("ascii") and arg not in files
                    and not owner_path(npc,arg).exists(),"missing original file not invented")
            status="missing_original_file"
        elif arg_status=="NO_ARGUMENT":
            require(not payload and arg is None and arg_hash is None,"original empty argument")
            status="empty_original_argument"
        else:raise ValueError("unexpected original text argument")
        records_out.append(dict(key=list(key),floor=floor,role=role,source_kind=arg_status,
                                block_sha256=s[4],argument_sha256=digest(payload),
                                disposition=status,qualified_direct=key in ready,
                                options=len(ready[key]["options"]) if key in ready else 0))
    require(set(ready)<=gaps.keys() and len(records_out)==61,"remaining source partition")
    return ready,dict(schema="stoneage.character-npc.remaining-text-source.r1",
                      prior_live_texts=len(existing),live_text_role_rows=len(text_rows),remaining_rows=len(gaps),
                      gap_role_counts=dict(Counter(r["role"] for r in records_out)),
                      source_kind_counts=dict(Counter(r["source_kind"] for r in records_out)),
                      disposition_counts=dict(Counter(r["disposition"] for r in records_out)),
                      qualified_direct_rows=len(ready),qualified_direct_options=sum(len(r["options"]) for r in ready.values()),
                      remaining_held=len(gaps)-len(ready),rows=records_out,
                      native_callback_verified=False,new_live_bindings=0,quest_unlocked=False,raw_assets_published=False)

def bind_direct_texts(npc,visual_rows,activity,admitted,texts):
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-REMAINING-TEXT-CI-20261223.json","d26fe50eb6e8ddbc63dedba942b2acf6199b4d41")
    require(proof["run_id"]==51281880422 and proof["job_id"]==158411289498,"accepted dialogue receipt")
    ready,result=audit(npc,visual_rows,activity)
    require(result==proof["result"] and len(ready)==34 and result["remaining_held"]==27,
            "accepted original inline dialogue source differs")
    require(len(set(texts)&set(admitted))==511 and not set(ready)&set(texts)
            and set(ready)<=set(admitted),"exact additive text admission")
    return {**texts,**ready},dict(added_live_texts=34,original_inline_options=34,
                                 remaining_held=27,native_callback_verified=False,quest_unlocked=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","spawn","graphics","activity"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    visual=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),
                   exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    _,result=audit(a.npc,visual,a.activity)
    print(json.dumps(result,sort_keys=True))
