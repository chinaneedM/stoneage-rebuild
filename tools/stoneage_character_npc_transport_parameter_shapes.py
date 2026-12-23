"""Exact original transport numeric fields and per-line encoding evidence.

Do not execute transport, replace undecodable bytes, or interpret event effects.
"""
import argparse,json,re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_character_npc_template_interaction_sources import inspect_argument

def digest(raw):return sha256(raw).hexdigest()

def fields(raw):
    result=[]
    for i,line in enumerate(raw.splitlines()):
        if not line.strip():continue
        key,sep,value=line.partition(b":")
        k=key.strip()
        if not sep or not re.fullmatch(rb"[A-Za-z][A-Za-z0-9_]{0,63}",k):continue
        token=value.strip()
        try:token.decode("cp950","strict");status="CP950_STRICT"
        except UnicodeDecodeError:status="ENCODING_HELD"
        numeric=int(token) if re.fullmatch(rb"[+-]?[0-9]{1,12}",token) else None
        result.append(dict(line=i,key=k.decode("ascii"),value_bytes=len(token),value_sha256=digest(token),encoding_status=status,numeric=numeric))
    return result

def run(npc):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-SOURCE-CI-20261223.json","c3c3f1e0cc7e92e23837310d0e87de7de01f4466")
    accepted=proof["result"]
    require(proof["run_id"]==51336768265 and proof["job_id"]==158597554205 and accepted["source_rows"]==13,"accepted source scope")
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();out=[]
    for r in accepted["rows"]:
        key=tuple(r["key"]);s=src[key];arg=r["argument_ref"];sha=r["argument_sha256"]
        require(s[4]==r["block_sha256"] and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",sha]],"exact original argument assignment")
        raw=owner_path(npc,arg).read_bytes();f=files[arg]
        require((len(raw),digest(raw))==(f[1],f[2])==(r["argument_bytes"],sha),"exact original parameter")
        detail=inspect_argument(raw)
        require(all(r[k]==v for k,v in detail.items()),"same accepted source structure")
        parsed=fields(raw)
        selected=[x for x in parsed if x["key"].lower() in ("needstone","waittime","routenum","oneway","routeto1","denieditem","pickupitem","seflg")]
        out.append(dict(key=list(key),role=r["role"],argument_ref=arg,argument_sha256=sha,
                        whole_file_status=r["parse_status"],field_encoding_counts=dict(Counter(x["encoding_status"] for x in parsed)),
                        encoding_held_fields=[x for x in parsed if x["encoding_status"]=="ENCODING_HELD"],
                        transport_numeric_candidates=selected))
    return dict(schema="stoneage.character-npc.transport-parameter-shapes.r1",source_rows=len(out),
                role_counts=dict(Counter(r["role"] for r in out)),rows=out,
                original_route_execution_verified=False,new_runtime_admissions=0,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--npc",type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc),sort_keys=True))
