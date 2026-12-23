"""Exact parameter audit for 30 role-bearing template configurations.

Read original files and field shapes only, preserving original source identity.
Do not execute quiz, transmigration, travel, rewards, or quest logic.
"""
import argparse,json,re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_template_placement_preflight import source_shape
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks,DIRECT_FUNC_KEYS
from tools.stoneage_character_npc_template_frontier import template_shape
from tools.stoneage_character_npc_spawn_qualification import inventory
from tools.stoneage_character_npc_service_reference import parameter_summary

ROLES={"npcgen_quiz":"Quiz","npc_transmigration":"Transmigration","transman":"TranserMan"}
COUNTS={"Quiz":22,"Transmigration":1,"TranserMan":7}
def digest(raw):return sha256(raw).hexdigest()

def inspect_argument(raw):
    fields,opaque,status=parameter_summary(raw)
    try:text=raw.decode("cp950","strict")
    except UnicodeDecodeError:return dict(parse_status=status,field_counts={},numeric_field_counts={},opaque_tokens=0,nonempty_lines=0,pipe_count=0)
    return dict(parse_status=status,field_counts=dict(Counter(k for k,v in fields)),
                numeric_field_counts=dict(Counter(k for k,v in fields if v is not None)),
                opaque_tokens=opaque,nonempty_lines=sum(bool(x.strip()) for x in text.splitlines()),pipe_count=text.count("|"))

def run(npc,placement,registration):
    source_report=exact(Path(placement).read_bytes(),91403,"af140588982f6fd9ab942e4f3e145cabcde4056ca45fdadd8e6a14732856be78")
    register=exact(Path(registration).read_bytes(),45470,"200ecfc77a27ed12e34ca7cb1175b27f45bc60c7e3502ad1d7d7ac8b2b4f7858")
    require(all(register["exact_shape_matches"].get(role)==1 for role in COUNTS),"exact original role registrations")
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-ADDITIVE-CI-20261223.json","4634e978eda12a1813e2e30850fb5490c8f41b9c")
    added=proof["result"]
    require(proof["run_id"]==51330718850 and proof["job_id"]==158576933123 and added["candidate_visuals"]==29 and added["production_admissions"]==0,"exact accepted provisional geometry evidence")
    source=indexed(read(next(iter(PINS)))["create_rows"]);ix=read(next(iter(PINS)));files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();cache={};out=[]
    actual,kinds=inventory(npc,ix)
    require(len(actual)==2205 and kinds=={"create":187,"template":49},"complete original template inventory")
    template_proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-FRONTIER-CI-20261223.json","caf1b8744c803b6f92081ddaee3753595f51fd94")
    accepted=template_proof["result"]["templates"]
    from tools.stoneage_npc_world_graph_probe import magic_kind
    variants_by_token={k:[] for k in ROLES}
    for ref,p in sorted(actual.items()):
        if magic_kind(p)!="template":continue
        for ordinal,entries in enumerate(iter_blocks(p)):
            name=dict(entries).get(b"templatename",b"").lower().decode("ascii","replace")
            if name in variants_by_token:
                variants_by_token[name].append(dict(key=[ref,ordinal],file_sha256=files[ref][2],**template_shape(entries)))
    require(all(variants_by_token[k]==accepted[k]["variants"] for k in ROLES),"exact global magic template variants")
    rows=[r for r in source_report["rows"] if r["template_token"] in ROLES]
    require(len(rows)==30 and Counter(ROLES[r["template_token"]] for r in rows)==COUNTS,"exact role-bearing source partition")
    live={tuple(r["key"]) for r in source_report["seed_visual_candidate"]["rows"] if r["status"]=="EXACT_SEED_VISUAL_CANDIDATE"}
    temporary={tuple(r["key"]) for r in added["rows"] if r["status"]=="QUALIFIED_TEMPORARY_ADDITION"}
    require(len(live)==86 and len(temporary)==29 and not live&temporary,"disjoint accepted visual evidence")
    def rawfile(ref):
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();f=files[ref]
            require((len(raw),digest(raw))==(f[1],f[2]),"exact original file")
            cache[ref]=(p,raw)
        return cache[ref]
    for row in rows:
        key=tuple(row["key"]);ref,ordinal=key;s=source[key]
        p,raw=rawfile(ref)
        require(digest(raw[s[2]:s[3]])==s[4]==row["block_sha256"],"exact source block")
        entries=list(iter_blocks(p))[ordinal];shape=source_shape(entries)
        require(all(row[k]==v for k,v in shape.items()) and shape["argument_shape"]=="FILE" and not shape["direct_callback_keys"],"exact original parameter assignment")
        vals=[v for k,v in entries if k==b"enemy"];payload=vals[0].partition(b"|")[2]
        require(len(s[15])==1,"exact indexed source argument")
        arg,kind,sha=s[15][0]
        require(kind=="EXACT_SAME_NPC_SUBTREE_PATH" and payload==b"file:"+arg.encode("ascii"),"original parameter identity")
        _,data=rawfile(arg);require(digest(data)==sha,"exact original parameter SHA")
        role=ROLES[row["template_token"]];variants=variants_by_token[row["template_token"]]
        require(len(variants) in (2,3,4) and {tuple(k) for k in s[13]}<={tuple(v["key"]) for v in variants}
                and len({v["parsed_fields_sha256"] for v in variants})==1,"exact global variants and indexed subset")
        require(all(v["functionset"].lower()==role.lower() and not v["direct_callback_hashes"] for v in variants),"exact registered role and absent direct overrides")
        status="EXISTING_VISUAL" if key in live else "TEMPORARY_VISUAL_ONLY" if key in temporary else "OUTSIDE_TOPOLOGY"
        out.append(dict(key=list(key),floor=row["floor"],role=role,block_sha256=s[4],argument_ref=arg,
                        argument_sha256=sha,argument_bytes=len(data),visual_disposition=status,**inspect_argument(data)))
    require(len({r["argument_ref"] for r in out})==26 and Counter(r["visual_disposition"] for r in out)==
            {"EXISTING_VISUAL":2,"TEMPORARY_VISUAL_ONLY":27,"OUTSIDE_TOPOLOGY":1},"exact functional source coverage")
    return dict(schema="stoneage.character-npc.template-interaction-sources.r1",source_rows=30,unique_original_argument_files=26,
                role_counts=dict(Counter(r["role"] for r in out)),visual_dispositions=dict(Counter(r["visual_disposition"] for r in out)),
                parse_counts=dict(Counter(r["parse_status"] for r in out)),rows=out,
                new_interactions=0,quiz_execution_enabled=False,transmigration_enabled=False,transport_execution_enabled=False,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","placement","registration"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.placement,a.registration),sort_keys=True))
