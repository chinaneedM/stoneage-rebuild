"""Draw only the two floor500 source-qualified local animated references.

Reproduce the accepted full-map discrepancy and locally exact windows.
Use separate pristine NPC packs for each disposable display fixture.
Global map mismatch, original source direction and native generation
uncertainty are preserved. No warp action or production entity.
"""
import argparse,json
from pathlib import Path
from tools.stoneage_character_npc_raw8_fallback_complete_visual import prepare
from tools.stoneage_character_npc_raw8_floor500_local_plane_diff import audit as diff_audit,CLIENT_SHA,SERVER_SHA
from tools.stoneage_character_npc_raw8_poru_isolated_animation import draw_at
from tools.stoneage_character_npc_unified_reference import stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_world_census import require

EXPECTED=((("genout/500npc_m.create",19),(500,410,622),100401,19,16),
          (("genout/500npc_m.create",36),(500,225,430),100406,74,32))

def choose(report):
    require(report["client_sha256"]==CLIENT_SHA and report["runtime_sha256"]==SERVER_SHA
            and report["total_cells"]==640000 and report["different_cells"]==513578
            and report["object_differences"]==45 and report["global_map_equivalence"] is False,"exact accepted global difference")
    require(len(report["local"])==2,"exact source scope")
    for row,(key,cell,graphic,dist,radius) in zip(report["local"],EXPECTED):
        require(tuple(row["key"])==key and tuple(row["cell"])==cell[1:] and row["graphic"]==graphic and row["raw_direction"]==8
                and row["local_gate"]=="QUALIFIED_TEMPORARY_ADDITION" and row["disposition"]=="LOCAL_9X9_STATIC_REFERENCE_REVIEW"
                and row["nearest_difference"]["chebyshev_distance"]==dist,"exact accepted source and nearest difference")
        windows=[w for w in row["windows"] if w["radius"]==radius]
        require(len(windows)==1 and windows[0]["different_cells"]==0 and windows[0]["cells"]==(2*radius+1)**2,"exact accepted local window")
    return EXPECTED

def audit(stack,a,materials):
    gate_pack=NpcVisualPack(a.pack)
    try:rows=choose(diff_audit(stack,gate_pack,a))
    finally:gate_pack.close()
    out=[]
    for key,cell,graphic,dist,radius in rows:
        pack=NpcVisualPack(a.pack)
        try:
            frames=draw_at(stack,pack,a,materials,key,cell,graphic,"WarpMan","RECOVERED25_RAW8_FLOOR500_LOCAL_REFERENCE_GLOBAL_MAP_DIFFERENCE_RETAINED")
            out.append(dict(key=list(key),cell=list(cell),graphic=graphic,raw_direction=8,selected_direction=0,
                            actual_map_animation_frames=frames,nearest_difference=dist,exact_local_radius=radius))
        finally:pack.close()
    require(len(out)==2 and sum(x["actual_map_animation_frames"] for x in out)==52,"complete two map animation fixtures")
    return dict(schema="stoneage.character-npc.raw8-floor500-isolated-animation.r1",rows=out,actual_map_animation_frames=52,
                actual_preview_wraps=2,actual_removal_checks=4,baseline_objects=4312,global_map_equivalence=False,
                original_quarantine_retained=True,native_final_direction_verified=False,original_native_generation_verified=False,
                new_runtime_admissions=0,new_interactions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","real","palette","spr-index","spr"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();materials=prepare(a.client.parent,a.npc,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,include_five=True,include_server=True,
        include_residual_server=True,include_residual_client=True,owner_direct=True,floor40_ingress=True,
        regional_floor40_ingress=True,floor40_pair=True,inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),a,materials))
    print(json.dumps(result["runtime_viewport"],sort_keys=True))
if __name__=="__main__":main()
