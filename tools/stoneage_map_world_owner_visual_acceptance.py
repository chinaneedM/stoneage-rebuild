"""Owner-local all-floor visual acceptance. No save or player relocation.

Uses the exact canonical region provider and the existing game viewport, with
no original game execution or original asset publication. Full image-key
inventory is checked, and bounded sample frames are drawn for each floor.
This is NOT a full pixel rendering or gameplay traversal of the world.
"""
import argparse
import hashlib
import json
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from tools.stoneage_local_runtime_core import WorldRegionRequest
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE,SERVER_LS2MAP_TWO_PLANE
from tools.stoneage_map_world_bundle import resolve_bundle
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_map_world_viewport import SourceMapViewport

ROOT=Path(__file__).resolve().parents[1]
LATE_IDS={10651,10681,15402,15404}

def require(ok,why):
    if not ok:raise ValueError(why)

def sample_positions(w,h,tile,obj):
    """One center, one nonempty visual cell, plus each present late alias."""
    require(w>0 and h>0 and len(tile)==len(obj)==w*h,"floor geometry/plane extent")
    positions={(w//2,h//2)}
    nonempty=None;late={}
    keys=set()
    for plane in (tile,obj):
        for i,k in enumerate(plane):
            if k<=99:continue
            keys.add(k)
            if nonempty is None:nonempty=(i%w,i//w)
            if k in LATE_IDS and k not in late:late[k]=(i%w,i//w)
    if nonempty is not None:positions.add(nonempty)
    positions.update(late.values())
    return sorted(keys),sorted(positions),late

def audit_floor(provider,definition,viewport,floor,profile,loaded,*,radius=8,size=(640,480)):
    w,h,tile,obj,event,digest,kind,event_status=provider._full_payload(floor)
    require(definition.provenance is not None and
            (w,h,digest)==(definition.width,definition.height,definition.provenance.payload_sha256),
            "canonical floor identity drift")
    require(kind in (CLIENT_DAT_THREE_PLANE,SERVER_LS2MAP_TWO_PLANE),"canonical floor kind drift")
    keys,positions,late=sample_positions(w,h,tile,obj)
    bridge=getattr(viewport,"expansion",None)
    if bridge is not None and bridge.has_floor(floor):
        key=bridge.layout_key(floor)
        layout=bridge.layouts[key]
        require(layout["source_sha256"]==digest and layout["geometry"]==[w,h]
                and set(layout["aliases"])==set(keys),"expanded layout identity")
        require(bridge.original(key)==(w,h,tuple(tile),tuple(obj),None if event is None else tuple(event)),
                "expanded full payload differs from original")
        pack=bridge.first if key in bridge.first.layouts else bridge.residual
        scope="first-174" if pack is bridge.first else "residual-69"
        read=lambda batch:pack.load(key,batch)
    else:
        source=viewport.map09
        missing=sorted(set(keys)-source.qualified_image_keys())
        require(not missing,"unqualified image aliases: "+str(missing))
        scope="base"
        read=source.load
    # Equal numeric aliases from different packs are independently read.
    pending=sorted(k for k in keys if (scope,k) not in loaded)
    for off in range(0,len(pending),32):
        batch=set(pending[off:off+32])
        result=read(batch)
        images,records=result[:2]
        require(set(images)==set(records)==batch,"partial qualified image read")
        loaded.update((scope,k) for k in batch)
    frames=[]
    try:
        for x,y in positions:
            request=WorldRegionRequest(floor,max(0,x-radius),max(0,y-radius),
                       min(w-1,x+radius),min(h-1,y+radius),profile)
            region=provider.materialize_region(request)
            frame,receipt=viewport.frame(region,MapPosition(floor,x,y),size=size)
            require(frame.size==size and receipt["floor"]==floor and receipt["payload_sha256"]==digest and
                    receipt["rectangle"]==(request.x1,request.y1,request.x2,request.y2),
                    "sample frame identity drift")
            require(receipt["exact_runtime_DAT_planes_verified"] is (kind==CLIENT_DAT_THREE_PLANE) and
                    receipt["exact_runtime_LS2MAP_planes_verified"] is (kind==SERVER_LS2MAP_TWO_PLANE),
                    "sample frame source verification drift")
            frames.append(dict(center=[x,y],rectangle=list(receipt["rectangle"]),
                drawn_positions=receipt["drawn_positions"],frame_sha256=hashlib.sha256(frame.tobytes()).hexdigest(),
                later_candidate_aliases_present=sorted(k for k,v in late.items() if v==(x,y))))
    finally:
        viewport.images.clear();viewport.records.clear()
    return dict(floor_id=floor,geometry=[w,h],payload_sha256=digest,source_kind=kind,
                image_alias_count=len(keys),image_source_scope=scope,full_image_inventory_verified=True,
                sample_frames=frames,full_floor_rendered=False,actual_player_walk_verified=False)

def sweep(provider,topology,viewport,profile,*,floors=None,progress=None):
    requested=sorted(topology.maps) if floors is None else sorted(set(floors))
    require(bool(requested) and set(requested)<=set(topology.maps),"floor selection outside canonical topology")
    loaded=set();passed=[];failed=[]
    for i,floor in enumerate(requested,1):
        try:
            passed.append(audit_floor(provider,topology.maps[floor],viewport,floor,profile,loaded))
        except Exception as exc:
            failed.append(dict(floor_id=floor,error_type=type(exc).__name__,reason=str(exc)[:300]))
        if progress:progress(i,len(requested),floor)
    return dict(schema="stoneage.map-world.owner-visual-acceptance.r1",
                requested_floor_count=len(requested),passed_floor_count=len(passed),
                failed_floor_count=len(failed),unique_images_read_verified=len(loaded),
                unique_numeric_aliases_read_verified=len({k for _,k in loaded}),
                image_identity_scope="source_pack_and_numeric_alias",
                sample_frame_count=sum(len(r["sample_frames"]) for r in passed),
                all_canonical_floors_sampled=len(requested)==len(topology.maps) and not failed,
                passed=passed,failed=failed,full_world_rendered=False,
                all_floor_walkability_verified=False,original_renderer_verified=False,
                player_state_or_saves_modified=False,raw_assets_published=False)

def run(bundle,output,floors=None,*,expansion_1067=False):
    output=Path(output).resolve()
    require(not output.exists() and output!=ROOT and ROOT not in output.parents,
            "new local report outside repository required")
    args=resolve_bundle(bundle)
    if expansion_1067:
        from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
        args.update(resolve_expansion_bundle(bundle))
    with tempfile.TemporaryDirectory(prefix="stoneage-visual-sweep-") as d, ExitStack() as resources:
        a=SimpleNamespace(**args,saves=Path(d),priority_ingress=False,expansion_1067=expansion_1067)
        bridge=None
        if expansion_1067:
            from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge
            bridge=resources.enter_context(ExpansionAssetBridge(a.expansion_first,a.expansion_residual,
                                                                 a.client_dat_dir,a.server_map_root))
        facade=make_facade(a)
        stack=facade.coordinator.stack
        graph=stack.world_adapter.topology
        require(len(graph.maps)==(1067 if expansion_1067 else 826),"selected runtime floor count")
        if expansion_1067:
            require(set(bridge.by_floor)-{147}<=graph.maps.keys() and len(set(bridge.by_floor)-{147})==241
                    and 147 not in graph.maps and len(graph.legacy_warps)==2814,
                    "expanded runtime or held layout scope")
        viewport=SourceMapViewport(expansion=bridge,map09=a.map09,actor_preview=a.actor_preview,
            village_exit=a.village_exit_preview,village1000=a.village1000_preview,
            village3000=a.village3000_preview,village_all=a.village_all_preview,
            server_map_root=a.server_map_root,world_gap=a.world_gap_preview,client_dat_dir=a.client_dat_dir)
        try:
            report=sweep(stack.region_provider,graph,viewport,
                        facade.coordinator.profile.runtime_world_profile,floors=floors,
                        progress=lambda i,n,f:print(f"{i}/{n} floor {f}",flush=True) if i%25==0 or i==n else None)
        finally:viewport.close()
        report.update(runtime_mode="isolated_1067" if expansion_1067 else "base_826",
                      runtime_floor_count=len(graph.maps),runtime_warp_count=len(graph.legacy_warps),
                      held_147_default_selected=False,actual_player_walk_verified=False)
    with output.open("x",encoding="utf-8") as stream:json.dump(report,stream,sort_keys=True,indent=2)
    print(json.dumps({k:v for k,v in report.items() if k not in ("passed","failed")},sort_keys=True))
    return 0 if not report["failed"] else 2

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--floor",type=int,action="append",help="optional focused subset; default all canonical floors")
    p.add_argument("--expansion-1067",action="store_true",help="verify the explicit isolated 1067-map runtime")
    a=p.parse_args()
    return run(a.bundle,a.output,a.floor,expansion_1067=a.expansion_1067)
if __name__=="__main__":raise SystemExit(main())
