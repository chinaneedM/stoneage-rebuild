"""Bind 39 now-visible original template and transport read-only references.
The undecodable transport file retains only verified numeric fields.
No quiz, reward, travel, charging, rebirth or story callbacks.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_character_npc_template_placement_preflight import source_shape
from tools.stoneage_character_npc_template_interaction_sources import inspect_argument
from tools.stoneage_character_npc_service_reference import parameter_summary
from tools.stoneage_character_npc_transport_parameter_shapes import fields as transport_fields
from tools.stoneage_recovered25_enemybase_runtime import consensus_enemybase_name

ROLE_COUNTS={"Quiz":21,"TranserMan":6,"Airplane":5,"Bus":7}
NUMERIC_KEYS={"needstone","waittime","routenum","oneway","routeto1","denieditem","pickupitem","seflg"}

def digest(raw):return sha256(raw).hexdigest()

def held_numeric_fields(raw,proof):
    parsed=transport_fields(raw)
    require(dict(Counter(x["encoding_status"] for x in parsed))==proof["field_encoding_counts"]
            and [x for x in parsed if x["encoding_status"]=="ENCODING_HELD"]==proof["encoding_held_fields"],"exact held text field evidence")
    selected=[x for x in parsed if x["key"].lower() in NUMERIC_KEYS]
    require(selected==proof["transport_numeric_candidates"],"same accepted original numeric field records")
    return [(x["key"],str(x["numeric"])) for x in selected if x["encoding_status"]=="CP950_STRICT" and x["numeric"] is not None]

def prepare(npc,visuals):
    if not visuals:return {},dict(added_readonly_services=0,quest_unlocked=False)
    require(len(visuals)==41,"exact additive visuals")
    tp=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-INTERACTION-SOURCES-CI-20261223.json","1bc7f1931f54cbbf20925316d0e55364b17aa057")["result"]
    tr=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-SOURCE-CI-20261223.json","c3c3f1e0cc7e92e23837310d0e87de7de01f4466")["result"]
    pr=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TRANSPORT-PARAMETER-SHAPES-CI-20261223.json","7791269d5049fad3728806fd1c5381062cf49649")
    require(pr["run_id"]==51337337815 and pr["job_id"]==158599496951 and pr["result"]["source_rows"]==13,"accepted transport fields")
    fields_proof={tuple(r["key"]):r for r in pr["result"]["rows"]}
    wanted=[r for r in tp["rows"] if r["visual_disposition"]=="TEMPORARY_VISUAL_ONLY"]+[r for r in tr["rows"] if r["role"] in ("Bus","Airplane")]
    require(len(wanted)==39 and Counter(r["role"] for r in wanted)==ROLE_COUNTS and
            {tuple(r["key"]) for r in wanted}<=set(visuals),"exact visible functional source partition")
    require(len(set(visuals)-{tuple(r["key"]) for r in wanted})==2 and all(visuals[k]["role"]=="npcgen_mugon" for k in set(visuals)-{tuple(r["key"]) for r in wanted}),"nameless-role records stay display only")
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();out={};held=0
    for r in wanted:
        key=tuple(r["key"]);ref,ordinal=key;s=src[key];v=visuals[key]
        require((v["floor"],v["graphic"],v["direction"])==(s[5],s[6],s[10]) and s[4]==r["block_sha256"],"exact original visual source")
        p=owner_path(npc,ref);raw=p.read_bytes();f=files[ref]
        require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==s[4],"exact original create")
        entries=list(iter_blocks(p))[ordinal];source_fields=dict(entries);shape=source_shape(entries)
        require(shape["template_token"]==s[11].lower() and shape["argument_shape"]=="FILE" and not shape["direct_callback_keys"],"exact original template assignment")
        arg=r["argument_ref"];sha=r["argument_sha256"]
        payload=[val for k,val in entries if k==b"enemy"][0].partition(b"|")[2]
        require(payload==b"file:"+arg.encode("ascii") and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",sha]],"exact original parameter assignment")
        data=owner_path(npc,arg).read_bytes();f=files[arg]
        require((len(data),digest(data))==(f[1],f[2])==(r["argument_bytes"],sha),"exact argument identity")
        detail=inspect_argument(data);require(all(r[k]==x for k,x in detail.items()),"same accepted argument shape")
        parsed,opaque,status=parameter_summary(data)
        if status=="ENCODING_HELD":
            require(key==("chatroom/bus.create",3) and len(fields_proof[key]["encoding_held_fields"])==8,"one known held transport file")
            parsed=held_numeric_fields(data,fields_proof[key]);require(bool(parsed),"verified numeric reference available");held+=1
        else:require(status=="CP950_STRICT","original parameter decoding")
        name_raw=source_fields.get(b"name",b"");name=consensus_enemybase_name(name_raw)
        name_status="EMPTY" if not name_raw.strip() else "ENCODING_HELD" if name is None else "CONSENSUS"
        out[key]=dict(v,role=r["role"],name=name,name_status=name_status,argument_status="EXACT_FILE",
                      fields=parsed,opaque_tokens=opaque,parse_status=status,model=None,
                      mp_recovery_config=None,record_config=None,record_disposition="additive_readonly_held",
                      template_readonly=True,source_parameter_reference=detail)
    require(len(out)==39 and held==1,"exact read-only service coverage")
    return out,dict(added_readonly_services=39,template_services=27,transport_services=12,
                    partial_numeric_only=held,quiz_execution_enabled=False,transport_execution_enabled=False,quest_unlocked=False)
