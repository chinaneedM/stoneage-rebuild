"""Reconcile floor500 raw8 WarpMan sources with the actual recovered25 map.

The older stable-world NPC seed traversal excludes changed map lineages.
Check that exclusion, original create/argument identities, actual map
payload provenance, same-bundle client/server planes and local cell gates.
No native generation, warp activation, object insertion or save mutation.
"""
import argparse,json
from pathlib import Path
from hashlib import sha256,sha1
from tools.stoneage_character_npc_raw8_fallback_position_gate import audit as position_audit
from tools.stoneage_character_npc_raw8_role_init_callback import source_rows
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_character_npc_generation_source import scalar_shape
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_character_npc_unified_reference import stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_npc_world_graph_probe import iter_blocks,collect_server_map_ids
from tools.stoneage_world_map_library import LINEAGE_REPORT_REF,parse_stable_later_map_manifest
from tools.stoneage_map_world_sixteen_stack_extension import parse_dat,WorldRegionRequest
from tools.stoneage_server_static_map import parse_ls2map

LINEAGE_BLOB="33ef2ff668c9e85b7519fd5889deaeea8130691e"
HISTORICAL_SHA=("19888b5456d4124bd03eddbc30cf30b050286a8761d1477c324fb3435ef4b09c","c96e76e146820bd0b6f2cf9381b04c3836f75d7a38aa80bd1da3b410e585a336")
KEYS=(("genout/500npc_m.create",19),("genout/500npc_m.create",36))
CELLS=((410,622),(225,430))
def digest(b):return sha256(b).hexdigest()

def map_status(client_sha,payload_sha,server_same):
    if client_sha==payload_sha:return "SAME_CARRIER_CLIENT_DAT"
    if server_same:return "SAME_CARRIER_SERVER_CLIENT_PLANES"
    return "CARRIER_PLANE_CORRESPONDENCE_HELD"

def audit(stack,pack,a):
    gate=position_audit(stack,pack,a)
    require(gate["baseline_objects"]==4312 and gate["registry_unchanged"],"unchanged formal baseline")
    line=(Path(ROOT).parents[1]/LINEAGE_REPORT_REF).read_bytes()
    require(sha1(b"blob %d\0"%len(line)+line).hexdigest()==LINEAGE_BLOB,"exact historical map lineage")
    manifest=parse_stable_later_map_manifest(line.decode("utf-8"))
    stable={r.floor_id for r in manifest.candidates}
    require(500 not in stable and 5533 in stable,"exact historical stable seed scope")
    historical=[x for x in line.decode("utf-8").splitlines() if x.startswith("CHANGED|path=500.dat|")]
    require(len(historical)==1 and all(h in historical[0] for h in HISTORICAL_SHA),"exact changed floor500 lineage")
    source=source_rows(a.npc);idx=read(next(iter(PINS)));ix=indexed(idx["create_rows"]);files={r[0]:r for r in idx["source_files"]}
    server_ids,_=collect_server_map_ids(a.server)
    dat=[p for p in a.client.iterdir() if p.is_file() and p.name.casefold()=="500.dat"]
    require(len(dat)==1,"exact original carrier floor500 DAT")
    raw=dat[0].read_bytes();client_sha=digest(raw);w,h,t,o,e=parse_dat(dat[0])
    require((w,h)==(800,800),"original floor500 dimensions")
    full=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=500,x1=0,y1=0,x2=w-1,y2=h-1,world_profile="recovered25"))
    provenance=dict(full.provenance);payload=full.payload
    equal_planes=(payload.tile_ids==tuple(t) and payload.object_ids==tuple(o))
    selected=stack.collision_provider.floors[500].selected_source
    server=None;server_same=False
    if selected is not None:
        b=selected.path.read_bytes();parsed=parse_ls2map(b)
        server_same=(parsed.floor_id==500 and (parsed.width,parsed.height)==(w,h) and parsed.tile_ids==tuple(t) and parsed.object_ids==tuple(o))
        server=dict(sha256=digest(b),static_planes_equal=server_same)
    status=map_status(client_sha,provenance["payload_sha256"],server_same and equal_planes)
    route=stack.collision_router.route_for_floor(500)
    rows=[]
    for key,(x,y) in zip(KEYS,CELLS):
        r=ix[key];ref,ordinal=key
        p=owner_path(Path(a.npc).resolve(),ref);b=p.read_bytes();pin=files[ref]
        require((len(b),digest(b))==(pin[1],pin[2]) and digest(b[r[2]:r[3]])==r[4],"exact create identity")
        entries=list(iter_blocks(p))[ordinal]
        time_status,time_value=scalar_shape(entries,b"time");cap_status,cap=scalar_shape(entries,b"createnum")
        require(time_status in ("ZERO","POSITIVE") and cap_status=="POSITIVE" and cap==1,"literal source generation inputs")
        enemy,=[v for k,v in entries if k==b"enemy"]
        template,sep,argument=enemy.partition(b"|file:")
        require(template.lower()==b"npcgen_warpman" and sep and argument,"exact argument assignment")
        arg=argument.decode("ascii");argraw=owner_path(Path(a.npc).resolve(),arg).read_bytes();ap=files[arg]
        require((len(argraw),digest(argraw))==(ap[1],ap[2]) and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",ap[2]] in r[15],"original argument identity")
        sr,=[s for s in source if tuple(s["key"])==key]
        gr,=[z for z in gate["rows"] if tuple(z["key"])==key]
        require(sr["role"]=="WarpMan" and sr["raw_direction"]==8 and gr["cell"]==[500,x,y] and gr["source_issues"]==["DIRECTION_UNRESOLVED"] and gr["seed_evidence"] is None and gr["local_qualification"]=="QUALIFIED_TEMPORARY_ADDITION","exact source and old seed exclusion")
        i=y*w+x
        rows.append(dict(key=list(key),cell=[500,x,y],graphic=sr["graphic"],role=sr["role"],raw_direction=8,block_sha256=r[4],
                         original_time_status=time_status,original_time=time_value,population_cap=cap,argument_path=arg,argument_sha256=ap[2],
                         client_cell=[t[i],o[i],e[i]],runtime_cell=[payload.tile_ids[i],payload.object_ids[i]],local_gate=gr["local_qualification"],
                         old_seed_exclusion="OUTSIDE_HISTORICAL_STABLE_MAP_SCOPE",
                         disposition="ISOLATED_REFERENCE_REVIEW" if status!="CARRIER_PLANE_CORRESPONDENCE_HELD" and equal_planes else "CARRIER_HELD"))
    return dict(schema="stoneage.character-npc.raw8-floor500-carrier.r1",source_rows=rows,client_sha256=client_sha,client_matches_historical_variant=client_sha in HISTORICAL_SHA,
                runtime_provenance=provenance,client_runtime_static_planes_equal=equal_planes,server=server,server_map_index_contains_500=500 in server_ids,
                collision_provider=route.provider_kind,collision_evidence=route.evidence_class,map_status=status,old_seed_stable_scope_excludes_500=True,
                original_quarantine_retained=True,original_native_generation_verified=False,new_runtime_admissions=0,new_interactions=0,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
