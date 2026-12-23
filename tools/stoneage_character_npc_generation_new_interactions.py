"""Audit the original parameters of 63 integrated optional-pack visual sources.

Keep exact file, inline and empty parameters separate. Never publish text,
invent behavior, execute native callbacks, or unlock quest/battle/transport.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,read,PINS,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_new_unified import accepted
from tools.stoneage_character_npc_generation_interactions import inspect_argument
from tools.stoneage_character_npc_text_reference import owner_path,expanded_text
from tools.stoneage_npc_world_graph_probe import iter_blocks

ROLES={"NPCEnemy":7,"WindowHealer":3,"ExChangeMan":16,"TownPeople":31,
       "ItemShop":1,"SavePoint":1,"WarpMan":4}

def digest(raw):return sha256(raw).hexdigest()

def parameter_kind(payload,index_refs):
    if not index_refs:
        require(not payload.lower().startswith(b"file:"),"unindexed file parameter")
        return "INLINE" if payload else "EMPTY"
    require(len(index_refs)==1 and payload.startswith(b"file:") and b"|" not in payload,
            "exact original file parameter")
    return "EXACT_FILE"

def audit(npc):
    proof=accepted(pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json","e4d8d14162cb7f267d5a8520cb50fa66ef696bc4"))
    rows=[r for r in proof["rows"] if r["status"] in ("REUSED_EXISTING_SEED","QUALIFIED_TEMPORARY_ADDITION")]
    require(len(rows)==63 and Counter(r["role"] for r in rows)==ROLES,"exact new integrated source extent")
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={r[0]:r for r in index["source_files"]}
    npc=Path(npc).resolve();cache={};out=[]
    for row in rows:
        key=tuple(row["key"]);ref,ordinal=key;s=source[key]
        if ref not in cache:
            raw=owner_path(npc,ref).read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"exact original create file")
            cache[ref]=(raw,list(iter_blocks(owner_path(npc,ref))))
        raw,blocks=cache[ref];entries=blocks[ordinal]
        require(digest(raw[s[2]:s[3]])==s[4] and s[5]==row["floor"],"exact create block")
        refs=[v for k,v in entries if k==b"enemy"]
        require(len(refs)==1,"exact original template parameter")
        payload=refs[0].partition(b"|")[2]
        kind=parameter_kind(payload,s[15]);arg=None
        if kind=="EXACT_FILE":
            arg=payload[5:].decode("ascii")
            require(arg in files and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",files[arg][2]]],"original argument assignment")
            data=owner_path(npc,arg).read_bytes()
            require((len(data),digest(data))==(files[arg][1],files[arg][2]),"exact parameter file")
        else:
            require(row["role"]=="WindowHealer","unexpected nonfile role")
            data=payload
        result=inspect_argument(row["role"],data,dict(entries).get(b"name",b""))
        out.append(dict(key=list(key),floor=row["floor"],role=row["role"],block_sha256=s[4],
                        argument_kind=kind,argument_ref=arg,argument_sha256=digest(data),
                        argument_bytes=len(data),**result))
    kinds=Counter(r["argument_kind"] for r in out)
    require(kinds["EXACT_FILE"]==60 and kinds["INLINE"]+kinds["EMPTY"]==3,"exact argument partition")
    return dict(schema="stoneage.character-npc.generation-new-interactions.r1",rows=out,
                source_rows=len(out),argument_kind_counts=dict(kinds),role_counts=dict(ROLES),
                disposition_counts=dict(Counter(r["role"]+"/"+r["disposition"] for r in out)),
                qualified_texts=sum(r["role"]=="TownPeople" and r["options"]>0 for r in out),
                original_alternatives=sum(r["options"] for r in out),
                new_live_interactions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--npc",type=Path,required=True)
    print(json.dumps(audit(p.parse_args().npc),sort_keys=True))

def bind_new_generation_texts(npc,visual_rows):
    if not visual_rows:
        return {},dict(added_live_texts=0,original_alternatives=0,private_extension_present=False,quest_unlocked=False)
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json","c8128e0e80fc9fd571d8c73fa942d82c90c710bb")
    require(proof["run_id"]==51306734181 and proof["job_id"]==158495206185,"accepted original interaction receipt")
    result=audit(npc)
    require(result==proof["result"] and result["qualified_texts"]==31 and result["original_alternatives"]==56,
            "accepted 63 exact source audit")
    visuals={tuple(r["key"]):r for r in visual_rows}
    require(len(visuals)==len(visual_rows)==63 and set(visuals)=={tuple(r["key"]) for r in result["rows"]},"exact expanded visual extent")
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={r[0]:r for r in index["source_files"]}
    root=Path(npc).resolve();texts={}
    for row in result["rows"]:
        if row["role"]!="TownPeople":continue
        key=tuple(row["key"]);v=visuals[key];ref,ordinal=key;s=source[key]
        require(v["role"]=="TownPeople" and v["floor"]==row["floor"]==s[5] and v["graphic"]==s[6],"exact original dialogue identity")
        p=owner_path(root,ref);raw=p.read_bytes();f=files[ref]
        require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==row["block_sha256"],"exact original create file")
        entries=list(iter_blocks(p))[ordinal]
        refs=[value for field,value in entries if field==b"enemy"]
        arg=row["argument_ref"]
        require(row["argument_kind"]=="EXACT_FILE" and len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),"exact original argument")
        data=owner_path(root,arg).read_bytes()
        require(digest(data)==row["argument_sha256"],"exact live dialogue file")
        status,pair=expanded_text(data,dict(entries).get(b"name",b""),"TownPeople",boards=True)
        require(status==row["disposition"]=="qualified" and pair is not None and len(pair[1])==row["options"],"exact original alternatives")
        texts[key]=dict(v,name=pair[0],text=pair[1][0],options=pair[1])
    require(len(texts)==31 and sum(len(r["options"]) for r in texts.values())==56,"exact 31/56 dialogue scope")
    return texts,dict(added_live_texts=31,original_alternatives=56,private_extension_present=True,
                      remaining_new_generation_visual_only=32,native_callback_verified=False,quest_unlocked=False)
