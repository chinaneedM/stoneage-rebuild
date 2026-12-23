"""Classify seven exact held text files, without inventing dialogue or effects."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json,re
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned

def shapes(raw,role):
    try:s=raw.decode("cp950","strict")
    except UnicodeDecodeError:return dict(decode="HELD",bytes=len(raw))
    t=s.rstrip("\r\n")
    manor=re.findall(r"%manorid:([0-9]{1,3})%",t)
    residue=re.sub(r"%manorid:[0-9]{1,3}%","",t)
    parts=t.split(",") if role=="TownPeople" else [t]
    return dict(decode="CP950_STRICT",bytes=len(raw),empty_text=not t,
                physical_breaks=t.count("\n")+t.count("\r"),
                escaped_newlines=t.count("\\n"),other_backslashes=t.replace("\\n","").count("\\"),
                remaining_percent=residue.count("%"),pipe_count=t.count("|"),
                style_marker_count=t.count("[style "),manor_ids=[int(x) for x in manor],
                control_count=sum(ord(ch)<32 or ord(ch)==127 for ch in t),
                segment_count=len(parts),empty_segments=sum(not x.strip() for x in parts),
                longest_segment_bytes=max(len(x.encode("cp950")) for x in parts))

def run(npc):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-REMAINING-TEXT-CI-20261223.json","d26fe50eb6e8ddbc63dedba942b2acf6199b4d41")
    require(proof["run_id"]==51281880422 and proof["job_id"]==158411289498,"accepted text gap receipt")
    held=[r for r in proof["result"]["rows"] if not r["qualified_direct"]]
    require(len(held)==27 and Counter(r["source_kind"] for r in held)=={"EXACT_FILE":7,"MISSING_FILE":15,"NO_ARGUMENT":5},"held scope")
    source=read(next(iter(PINS)));rows=indexed(source["create_rows"]);files={r[0]:r for r in source["source_files"]}
    npc=Path(npc).resolve();out=[]
    for r in held:
        key=tuple(r["key"]);src=rows[key]
        require(src[4]==r["block_sha256"] and src[5]==r["floor"],"exact source block")
        kind=r["source_kind"];entry=dict(key=list(key),floor=r["floor"],role=r["role"],source_kind=kind)
        if kind=="NO_ARGUMENT":
            require(not src[15],"empty source file references")
        else:
            require(len(src[15])==1,"exact single source file reference")
            arg,status,h=src[15][0];p=(npc/arg).resolve()
            require(p.is_relative_to(npc),"argument outside NPC root")
            entry["argument_ref"]=arg
            if kind=="MISSING_FILE":
                require(status=="NO_EXACT_SAME_NPC_SUBTREE_PATH" and arg not in files and not p.exists(),"missing source identity")
                hits=[ref for ref in files if Path(ref).name.casefold()==Path(arg).name.casefold()]
                entry["same_basename_candidates"]=hits
            else:
                require(status=="EXACT_SAME_NPC_SUBTREE_PATH","exact argument reference")
                raw=p.read_bytes()
                require((len(raw),sha256(raw).hexdigest())==(files[arg][1],h)==(files[arg][1],files[arg][2]),"original argument hash")
                entry.update(argument_sha256=h,shape=shapes(raw,r["role"]))
        out.append(entry)
    return dict(schema="stoneage.character-npc.held-text-shapes.r1",rows=out,
                missing_files=15,empty_arguments=5,exact_files_analyzed=7,
                original_dialogue_published=False,new_live_bindings=0,dynamic_manor_execution=False,
                quest_unlocked=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--npc",type=Path,required=True)
    print(json.dumps(run(p.parse_args().npc),sort_keys=True))
