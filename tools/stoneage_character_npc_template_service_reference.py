"""Two already visible original template service references; no execution."""
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_character_npc_template_placement_preflight import source_shape
from tools.stoneage_character_npc_template_interaction_sources import inspect_argument
from tools.stoneage_character_npc_service_reference import parameter_summary
from tools.stoneage_recovered25_enemybase_runtime import consensus_enemybase_name

def digest(raw):return sha256(raw).hexdigest()

def prepare(npc,template_rows):
    if not template_rows:return {},dict(added_readonly_services=0,quest_unlocked=False)
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-INTERACTION-SOURCES-CI-20261223.json","1bc7f1931f54cbbf20925316d0e55364b17aa057")
    accepted=proof["result"]
    require(proof["run_id"]==51333065394 and proof["job_id"]==158584961544 and
            accepted["source_rows"]==30 and accepted["parse_counts"]=={"CP950_STRICT":30}
            and accepted["new_interactions"]==0,"exact accepted original source audit")
    wanted=[r for r in accepted["rows"] if r["visual_disposition"]=="EXISTING_VISUAL"]
    require({tuple(r["key"]) for r in wanted}=={("genout/quizman.create",21),("giiru/event/sikkoku/sikkoku.create",5)},"exact existing visible role scope")
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();out={}
    for r in wanted:
        key=tuple(r["key"]);ref,ordinal=key;s=src[key];v=template_rows[key]
        require((v["floor"],v["graphic"],v["direction"])==(s[5],s[6],s[10]) and s[4]==r["block_sha256"],"exact original visual geometry")
        p=owner_path(npc,ref);raw=p.read_bytes();f=files[ref]
        require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==s[4],"exact original create")
        entries=list(iter_blocks(p))[ordinal];fields=dict(entries);shape=source_shape(entries)
        require(shape["template_token"]==v["role"] and shape["argument_shape"]=="FILE" and not shape["direct_callback_keys"],"exact source argument shape")
        arg=r["argument_ref"];sha=r["argument_sha256"]
        payload=[val for k,val in entries if k==b"enemy"][0].partition(b"|")[2]
        require(payload==b"file:"+arg.encode("ascii") and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",sha]],"exact original parameter binding")
        data=owner_path(npc,arg).read_bytes();f=files[arg]
        require((len(data),digest(data))==(f[1],f[2])==(r["argument_bytes"],sha),"exact original argument")
        detail=inspect_argument(data);require(all(r[k]==x for k,x in detail.items()),"same accepted source structure")
        name_raw=fields.get(b"name",b"");name=consensus_enemybase_name(name_raw)
        name_status="EMPTY" if not name_raw.strip() else "ENCODING_HELD" if name is None else "CONSENSUS"
        parsed,opaque,status=parameter_summary(data)
        out[key]=dict(v,role=r["role"],name=name,name_status=name_status,argument_status="EXACT_FILE",
                      fields=parsed,opaque_tokens=opaque,parse_status=status,model=None,
                      mp_recovery_config=None,record_config=None,record_disposition="template_readonly_held",
                      template_readonly=True,source_parameter_reference=detail)
    require(len(out)==2,"exact new read-only template windows")
    return out,dict(added_readonly_services=2,quiz_execution_enabled=False,
                    transmigration_enabled=False,quest_unlocked=False)
