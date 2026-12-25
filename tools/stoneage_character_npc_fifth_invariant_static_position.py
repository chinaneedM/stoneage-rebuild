"""Qualify the fifth direction-independent original static image at its exact cell.

Preserve raw direction 46. No native orientation, callbacks or production claims.
"""
import argparse,json,struct
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from collections import defaultdict,Counter
from dataclasses import replace
from unittest.mock import patch
from tools.stoneage_character_npc_unified_reference import (
    facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack,
)
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_visual_layer import (
    exact,require,SPAWN_BYTES,SPAWN_SHA,ASSETS,source_pin,initial_rgb,render_bitmap,pixel,digest,
)
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_world_census import ROOT,PINS,read
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_direction_parser_replay import originals
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

REPORT_BYTES=5308
REPORT_SHA="2edc081210dd877106bebb87cbf73aeba5ece8b9f3930d5ce24c9a15f1a0267f"
KEY=("genout/ruri.create",53)

def select(report):
    require(report["strict_invariant_rows"]==5 and report["strict_invariant_out_of_range"]==1 and report["probed_pairs"]==32,"exact accepted invariant scope")
    rows=[r for r in report["rows"] if tuple(r["key"])==KEY]
    require(len(rows)==1,"exact fifth source")
    r=rows[0]
    require((r["floor"],r["graphic"],r["raw_direction"],r["accepted_parser_value"],r["static_index"],r["status"])==(21009,10063,46,46,4767,"DIRECTION_INDEPENDENT_STATIC"),"preserve original direction46 and static image")
    return r

def seed_gate(eligible,position_matches,exact_unique,reserved,active_warp):
    flags=dict(spawn_integrity_eligible=eligible,position_matches=position_matches,exact_unique_occupant=exact_unique,reserved=reserved,active_warp=active_warp)
    blockers=[name for name in ('spawn_integrity_eligible','position_matches','exact_unique_occupant') if not flags[name]]
    blockers.extend(name for name in ('reserved','active_warp') if flags[name])
    return flags,blockers

def visual_only_eligible(issues,flags,occupants,seed_present):
    # Keep the general spawn quarantine intact. The only special fixture
    # supported here is an original static appearance with direction as the
    # sole spawn-integrity issue, an exact empty source cell and no warp.
    return (tuple(issues)==("NON_OCTANT_RAW_DIRECTION",) and not flags["spawn_integrity_eligible"]
            and flags["position_matches"] and not flags["exact_unique_occupant"]
            and not flags["reserved"] and not flags["active_warp"]
            and not occupants and not seed_present)

def fixed_cell(row):
    r=row["birth_rect"]
    return (row["floor"],r[0],r[1]) if r is not None and len(r)==4 and r[:2]==r[2:] else None

def material(report,adrn,real,palette):
    for p,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(p),ASSETS[name])
    require(set(report["images"])=={"4766","4767"},"exact strict original image scope")
    rgb=initial_rgb(Path(palette).read_bytes());out={}
    with Path(adrn).open("rb") as a,Path(real).open("rb") as f:
        for key,row in report["images"].items():
            i=int(key);a.seek(80*i);rec=a.read(80)
            require(len(rec)==80 and digest(rec)==row["adrn_sha256"],"exact ADRN")
            bmp,start,n,x,y,w,h=struct.unpack_from("<IIIiiii",rec)
            require(bmp==row["bitmap"] and [x,y]==row["offset"] and [w,h]==row["size"] and 16<=n<=1000000 and start+n<=ASSETS["real_15.bin"][0],"exact RD extent")
            f.seek(start);rd=f.read(n);require(len(rd)==n and digest(rd)==row["rd_sha256"],"exact RD")
            status,_,indices,png=render_bitmap(rd,w,h,rgb)
            require(status=="strict" and digest(indices)==row["indices_sha256"],"strict original indices")
            out[i]=pixel(png,row)
    return out

def audit(stack,pack,a):
    import tkinter as tk
    report=exact(a.direction_report.read_bytes(),REPORT_BYTES,REPORT_SHA)
    wanted=select(report)
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    require((proof["run_id"],proof["job_id"])==(51334278692,158589086743),"exact source receipt")
    originals(a.npc,proof["result"])
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    rows=spawn["candidates"]+spawn["held"]
    ix={(r["source_ref"],r["ordinal"]):r for r in rows}
    require(len(ix)==4985,"complete source position scope")
    peers=defaultdict(list)
    for k,r in ix.items():
        if (c:=fixed_cell(r)) is not None:peers[c].append(k)
    pixels=material(report,a.adrn,a.real,a.palette)
    for k,m in report["images"].items():
        if k in pack.images:require(m==pack.images[k] and pack.image(int(k)).tobytes()==pixels[int(k)].tobytes(),"existing image identity")
    with TemporaryDirectory(prefix="stoneage-conditional-direction-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1)
        registry=facade.coordinator.occupancy_registry;before=dict(registry.objects)
        require(len(before)==4312,"exact formal baseline")
        gate=pack.live_gate;old_add=dict(gate.additions);old_images=pack.images
        old_method=pack.image
        joins=replay_source_keys(a.npc,a.server,stack.npc_initial_occupancy,read(next(iter(PINS))))
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
        known={tuple(r["key"]) for r in pack.rows}
        result=[];root=tk.Tk();root.withdraw();canvas=tk.Canvas(root,width=960,height=640)
        pack.images={**old_images,**report["images"]}
        try:
            with patch.object(pack,"image",side_effect=lambda i:pixels[i].copy() if i in pixels else old_method(i)):
                for r in (wanted,):
                    k=tuple(r["key"]);s=ix[k];cell=fixed_cell(s)
                    require((r["floor"],r["graphic"],r["raw_direction"])==(s["floor"],s["graphic"],s["direction"]) and k not in known and k not in gate.additions and k not in gate.seeds,"disjoint original source")
                    status="NOT_FIXED";obj=None;v=None;new=False;seed_evidence=None
                    if cell is not None:
                        p=MapPosition(*cell)
                        if len(peers[cell])!=1:status="SOURCE_CELL_OVERLAP"
                        elif s["role"] not in stack.npc_initial_occupancy.overability_profile.rules:status="ROLE_NOT_CLOSED"
                        else:
                            i=r["static_index"]
                            v=dict(key=k,floor=p.floor_id,x=p.x,y=p.y,graphic=r["graphic"],direction=r["raw_direction"],role=s["role"],kind="STATIC_ADRN",index=i,offset=pack.images[str(i)]["offset"],direction_independent_static=True)
                            if k in joins:
                                seed=joins[k];candidate=expected_object(seed)
                                occupants=registry.query(p).objects
                                warp=facade.coordinator.topology.active_warp_at(p)
                                flags,blockers=seed_gate(seed.spawn_integrity_eligible,candidate.position==p,occupants==(candidate,),p in reserved,warp is not None)
                                reverse={v.placement_id:list(key) for key,v in joins.items()}
                                manifest=stack.npc_initial_occupancy
                                peers_by_id={v.object_id:v for v in manifest.rows}
                                seed_evidence=dict(placement_id=seed.placement_id,seed_position=[candidate.position.floor_id,candidate.position.x,candidate.position.y],
                                                   seed_role=seed.functionset,flags=flags,blockers=blockers,
                                                   seed_present=registry.objects.get(candidate.object_id)==candidate,
                                                   occupants=[dict(object_id=o.object_id,overable=o.overable,kind=o.kind,
                                                                   source_key=reverse.get(peers_by_id[o.object_id].placement_id) if o.object_id in peers_by_id else None)
                                                              for o in occupants],
                                                   warp_target=[warp.target.floor_id,warp.target.x,warp.target.y] if warp is not None and hasattr(warp,"target") and isinstance(warp.target,MapPosition) else None)
                                intent=manifest.projection.by_placement[seed.placement_id]
                                issues=tuple(intent.spawn_integrity_issues)
                                seed_evidence["spawn_integrity_issues"]=list(issues)
                                seed_evidence["intent_raw_direction"]=intent.raw_direction
                                if not blockers:
                                    status="EXISTING_EXACT_SEED";obj=candidate
                                elif visual_only_eligible(issues,flags,occupants,seed_evidence["seed_present"]):
                                    require((seed.placement_id,intent.raw_direction,seed.functionset)==(2566,46,"SignBoard"),"exact isolated exceptional source")
                                    outcome,qualified=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,manifest.overability_profile)
                                    seed_evidence["isolated_local_qualification"]=outcome
                                    if qualified is not None:
                                        require(qualified.object_id!=candidate.object_id and qualified.object_id not in registry.objects,"separate temporary visual identity")
                                        status="QUALIFIED_ISOLATED_STATIC_REFERENCE";obj=qualified;new=True
                                    else:status="EXISTING_SEED_HELD"
                                else:status="EXISTING_SEED_HELD"
                            else:
                                status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,stack.npc_initial_occupancy.overability_profile)
                                new=obj is not None
                    if obj is not None:
                        if new:
                            obj=replace(obj,provenance="INVARIANT_STATIC_IMAGE_FIXTURE_NOT_NATIVE_DIRECTION")
                            registry.upsert(obj)
                        gate.additions[k]=obj;pack.by_floor[p.floor_id].append(v);rect=(p.x,p.y,p.x,p.y)
                        try:
                            canvas.delete("all")
                            require(pack.draw(canvas,p,rect,(960,640))==[k],"actual original conditional image")
                            items=canvas.find_withtag("npc_original_visual_reference")
                            require(len(items)==1 and canvas.gettags(items[0])==("npc_original_visual_reference",),"noninteractive fixture")
                            registry.remove(obj.object_id);canvas.delete("all")
                            require(not pack.source_present(k) and not pack.draw(canvas,p,rect,(960,640)),"removed source rejects image")
                            registry.upsert(obj)
                        finally:
                            gate.additions.pop(k,None);pack.by_floor[p.floor_id].remove(v)
                            if new:registry.remove(obj.object_id)
                            else:registry.upsert(obj)
                            canvas.delete("all")
                    require(registry.objects==before and gate.additions==old_add,"restored exact formal registry")
                    result.append(dict(key=list(k),cell=list(cell) if cell else None,role=s["role"],source_issues=s["issues"],
                                       peer_count=len(peers[cell]) if cell else 0,disposition=status,actual_fixture_draw=obj is not None,seed_evidence=seed_evidence))
        finally:
            pack.images=old_images;root.destroy()
        return dict(schema="stoneage.character-npc.fifth-invariant-static-position.r1",source_rows=1,rows=result,
                    dispositions=dict(Counter(r["disposition"] for r in result)),
                    actual_invariant_visuals=sum(r["actual_fixture_draw"] for r in result),raw_direction_preserved=46,
                    native_final_direction_verified=False,original_quarantine_retained=True,new_runtime_admissions=0,new_interactions=0,
                    raw_assets_published=False,quest_unlocked=False,combat_enabled=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","direction-report","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
