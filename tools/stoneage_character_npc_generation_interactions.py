"""Exact interaction source audit for 54 integrated generation references.
Do not publish original dialogue/arguments or execute callbacks.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,read,PINS,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_unified_visual import accepted_receipt
from tools.stoneage_character_npc_text_reference import expanded_text,owner_path,choose_text
from tools.stoneage_character_npc_service_reference import parameter_summary
from tools.stoneage_npc_world_graph_probe import iter_blocks

def digest(raw):return sha256(raw).hexdigest()

def inspect_argument(role,data,name):
    if role=="TownPeople":
        status,pair=expanded_text(data,name,role,boards=True)
        if pair is not None:
            for i,option in enumerate(pair[1]):
                require(choose_text({"text":pair[1][0],"options":pair[1]},choose=lambda values,i=i:values[i])==option,"exact original alternative")
        return dict(disposition=status,options=len(pair[1]) if pair else 0)
    fields,opaque,status=parameter_summary(data)
    return dict(disposition=status,field_keys=dict(Counter(k for k,_ in fields)),
                numeric_fields=sum(v is not None for _,v in fields),opaque_tokens=opaque,
                options=0,callback_execution_verified=False)

def audit(npc):
    proof=accepted_receipt(pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-REUSE-CI-20261223.json","c18392f8b546aafe109137b964a8807af3cfb503"))
    rows=[r for r in proof["rows"] if r["status"] in ("REUSED_EXISTING_SEED","QUALIFIED_TEMPORARY_ADDITION")]
    require(len(rows)==54 and Counter(r["role"] for r in rows)=={"TownPeople":9,"NPCEnemy":20,"ExChangeMan":22,"ItemShop":2,"WarpMan":1},"exact integrated role denominator")
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={r[0]:r for r in index["source_files"]}
    npc=Path(npc).resolve();cache={};out=[]
    for row in rows:
        key=tuple(row["key"]);ref,ordinal=key;s=source[key]
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"exact original create file")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref];entries=blocks[ordinal]
        require(digest(raw[s[2]:s[3]])==s[4] and s[5]==row["floor"],"exact create block")
        refs=[v for k,v in entries if k==b"enemy"]
        require(len(refs)==1,"exact template parameter")
        payload=refs[0].partition(b"|")[2]
        require(payload.startswith(b"file:") and b"|" not in payload and len(s[15])==1,"exact file argument")
        arg=payload[5:].decode("ascii")
        require(arg in files and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",files[arg][2]]],"exact original parameter assignment")
        data=owner_path(npc,arg).read_bytes()
        require((len(data),digest(data))==(files[arg][1],files[arg][2]),"exact parameter file")
        result=inspect_argument(row["role"],data,dict(entries).get(b"name",b""))
        out.append(dict(key=list(key),floor=row["floor"],role=row["role"],block_sha256=s[4],
                        argument_ref=arg,argument_sha256=digest(data),**result))
    return dict(schema="stoneage.character-npc.generation-interactions.r1",rows=out,
                source_rows=len(out),exact_file_rows=len(out),role_counts=dict(Counter(r["role"] for r in out)),
                disposition_counts=dict(Counter(r["role"]+"/"+r["disposition"] for r in out)),
                qualified_texts=sum(r["role"]=="TownPeople" and r["options"]>0 for r in out),
                new_live_interactions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--npc",type=Path,required=True)
    print(json.dumps(audit(p.parse_args().npc),sort_keys=True))

def bind_generation_texts(npc,visual_rows):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-INTERACTIONS-CI-20261223.json","1cda642e8413ed5d3b0b7a635514aa1827e26ab9")
    require(proof["run_id"]==51302131177 and proof["job_id"]==158479592242,"accepted original interaction receipt")
    result=audit(npc)
    require(result==proof["result"] and result["qualified_texts"]==9,"accepted source audit unchanged")
    visuals={tuple(r["key"]):r for r in visual_rows}
    require(len(visuals)==len(visual_rows)==54,"exact generation visual extent")
    index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={r[0]:r for r in index["source_files"]}
    root=Path(npc).resolve();texts={}
    for row in result["rows"]:
        if row["role"]!="TownPeople":continue
        key=tuple(row["key"]);v=visuals[key];ref,ordinal=key;s=source[key]
        require(v["role"]=="TownPeople" and v["floor"]==row["floor"]==s[5] and v["graphic"]==s[6],"exact live dialogue identity")
        p=owner_path(root,ref);raw=p.read_bytes();f=files[ref]
        require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==row["block_sha256"],"exact live create file")
        entries=list(iter_blocks(p))[ordinal]
        refs=[value for field,value in entries if field==b"enemy"]
        arg=row["argument_ref"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),"exact live argument")
        data=owner_path(root,arg).read_bytes()
        require(digest(data)==row["argument_sha256"],"exact live dialogue file")
        status,pair=expanded_text(data,dict(entries).get(b"name",b""),"TownPeople",boards=True)
        require(status==row["disposition"]=="qualified" and pair is not None and len(pair[1])==row["options"],"exact original alternatives")
        texts[key]=dict(v,name=pair[0],text=pair[1][0],options=pair[1])
    require(len(texts)==9 and sum(len(r["options"]) for r in texts.values())==22,"exact 9/22 original dialogue scope")
    return texts,dict(added_live_texts=9,original_alternatives=22,remaining_generation_visual_only=45,
                      native_callback_verified=False,quest_unlocked=False)
