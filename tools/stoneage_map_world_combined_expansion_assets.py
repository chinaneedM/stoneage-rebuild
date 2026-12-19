"""Unified read-only viewport asset bridge for the 241 isolated expansion floors.

Both pinned private packs are mandatory. Full source planes are independently
checked before rendering any engine-neutral region. Floor 147 is held outside
ordinary floor resolution; its two layouts can only be explicitly inspected.
"""
import argparse
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import struct
import tempfile
from tools.stoneage_map_world_inventory_audit import require, unique
from tools.stoneage_map_world_first_174_assets import First174Assets, accepted_rows, export as export_first
from tools.stoneage_map_world_residual_private_assets import (
    ResidualPrivateAssets, export as export_residual, digest, VISUAL, VISUAL_BLOB, ROOT,
)
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_twenty_visual_candidate import plane_slice
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_recovered25_region_payload import (
    EngineNeutralMapRegion, CLIENT_DAT_THREE_PLANE, SERVER_LS2MAP_TWO_PLANE,
    EVENT_PLANE_PRESENT, EVENT_PLANE_SEPARATE,
)
from tools.stoneage_adrn129_real_pair import CARRIER, acquire_tw85


def join_records(first,second):
    common=first.keys()&second.keys()
    require(all(first[k]==second[k] for k in common),"cross-pack image identity conflict")
    return first|second,common


def select_layout(by_floor,layouts,floor,explicit=None):
    options=by_floor.get(floor,())
    if explicit is not None:
        require(explicit in options and layouts[explicit]["floor"]==floor,
                "explicit layout outside floor scope")
        return explicit
    require(floor!=147 and len(options)==1,"no default layout for floor")
    return options[0]


class ExpansionAssetBridge:
    def __init__(self,first_zip,residual_zip,client,server):
        self.stack=ExitStack()
        try:
            self.first=self.stack.enter_context(First174Assets(first_zip))
            self.residual=self.stack.enter_context(ResidualPrivateAssets(residual_zip))
            self.records,self.shared_aliases=join_records(self.first.records,self.residual.records)
            require(not self.first.layouts.keys()&self.residual.layouts.keys(),"duplicate layout")
            self.layouts=self.first.layouts|self.residual.layouts
            self.by_floor={}
            for k,r in self.layouts.items():
                self.by_floor.setdefault(r["floor"],[]).append(k)
            require(len(self.layouts)==243 and len(self.by_floor)==242 and
                    len(self.by_floor[147])==2 and
                    all(len(v)==1 for k,v in self.by_floor.items() if k!=147),"combined layout scope")
            self.client=unique((p.name.casefold(),p) for p in Path(client).iterdir() if p.is_file())
            self.server=unique((p.relative_to(server).as_posix().casefold(),p)
                               for p in Path(server).rglob("*") if p.is_file())
            self._cached=None
        except BaseException:
            self.stack.close()
            raise

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):
        self._cached=None
        self.stack.close()

    def has_floor(self,floor):
        return floor in self.by_floor

    def layout_key(self,floor,explicit=None):
        return select_layout(self.by_floor,self.layouts,floor,explicit)

    def original(self,key):
        # Only one exact full layout retained; no numeric-ID-only cache.
        if self._cached is not None and self._cached[0]==key:
            return self._cached[1]
        r=self.layouts[key];kind,name=key.split("/",1)
        if kind=="DAT":
            raw=self.client[name+".dat"].read_bytes()
            require(digest(raw)==r["source_sha256"],"DAT byte identity")
            w,h=struct.unpack_from("<II",raw);n=w*h
            require(len(raw)==8+6*n,"DAT extent")
            values=struct.unpack_from("<"+str(3*n)+"H",raw,8)
            t,p,e=values[:n],values[n:2*n],values[2*n:]
            require(r["source_kind"]=="DAT" and int(name)==r["floor"],"DAT layout identity")
        else:
            require(kind=="LS2MAP","unknown layout kind")
            raw=self.server[name].read_bytes()
            require(digest(raw)==r["source_sha256"],"LS2MAP byte identity")
            m=parse_ls2map(raw)
            require(m.floor_id==r["floor"] and r["source_kind"]=="LS2MAP","LS2MAP layout identity")
            w,h,t,p,e=m.width,m.height,tuple(m.tile_ids),tuple(m.object_ids),None
        require([w,h]==r["geometry"] and (e is None)==r["event_plane_absent"] and
                {k for k in set(t)|set(p) if k>99}==set(r["aliases"]),"original layout extent")
        value=(w,h,t,p,e)
        self._cached=(key,value)
        return value

    def original_region(self,key,x1,y1,x2,y2):
        r=self.layouts[key]
        w,h,t,p,e=self.original(key)
        require(0<=x1<=x2<w and 0<=y1<=y2<h,"region outside original layout")
        cut=lambda values:plane_slice(values,w,x1,y1,x2,y2)
        return EngineNeutralMapRegion(floor_id=r["floor"],map_width=w,map_height=h,
            x1=x1,y1=y1,x2=x2,y2=y2,tile_ids=cut(t),object_ids=cut(p),
            event_ids=None if e is None else cut(e),
            source_kind=SERVER_LS2MAP_TWO_PLANE if e is None else CLIENT_DAT_THREE_PLANE,
            event_plane_status=EVENT_PLANE_SEPARATE if e is None else EVENT_PLANE_PRESENT,
            payload_sha256=r["source_sha256"])

    def render_region(self,p,x,y,*,size=(960,640),explicit_layout=None):
        require(isinstance(p,EngineNeutralMapRegion),"engine-neutral region required")
        key=self.layout_key(p.floor_id,explicit_layout)
        require(p==self.original_region(key,p.x1,p.y1,p.x2,p.y2),"original region plane or identity drift")
        require(p.x1<=x<=p.x2 and p.y1<=y<=p.y2,"position outside viewport")
        require(len(size)==2 and all(type(v) is int and 1<=v<=2048 for v in size),"bounded canvas")
        rows=placements(p);wanted={r["image_key"] for r in rows}
        pack=self.first if key in self.first.layouts else self.residual
        images,records=pack.load(key,wanted)
        require(set(images)==set(records)==wanted,"partial admitted images")
        origin=[size[0]//2-(x+y)*32,size[1]//2-(y-x)*24]
        frame=render(images,records,rows,False,True,False,origin,size)
        return frame,dict(layout=key,floor=p.floor_id,payload_sha256=p.payload_sha256,
            rectangle=(p.x1,p.y1,p.x2,p.y2),drawn_positions=len(rows),
            later_PC_visual_fallback_aliases=sorted(k for k in wanted if records[k]["later_PC_fallback"]),
            low_nonzero_not_drawn=sum(0<v<=99 for v in p.tile_ids+p.object_ids),
            exact_runtime_DAT_planes_verified=p.event_ids is not None,
            exact_runtime_LS2MAP_planes_verified=p.event_ids is None,
            server_layout_reference=p.event_ids is None,
            full_server_floor_image_inventory_qualified=p.event_ids is None,
            historical_client_DAT_equivalence_verified=False,partial_floor_viewport_only=False,
            original_renderer_verified=False,official_same_deployment_verified=False,
            isolated_expansion_candidate=True)


    def render_runtime_frame(self,materialized,position,*,size=(960,640)):
        """Only the actual provider region, not a reconstructed observation."""
        p=materialized.payload
        request=materialized.request
        require(isinstance(p,EngineNeutralMapRegion),"engine-neutral runtime region required")
        require((request.floor_id,request.x1,request.y1,request.x2,request.y2)==
                (p.floor_id,p.x1,p.y1,p.x2,p.y2),"runtime rectangle mismatch")
        require(materialized.provenance.get("payload_sha256")==p.payload_sha256 and
                materialized.provenance.get("payload_kind")==p.source_kind and
                materialized.provenance.get("event_plane_status")==p.event_plane_status and
                request.world_profile==materialized.provenance.get("world_profile")=="recovered25",
                "runtime region provenance mismatch")
        require(position.floor_id==p.floor_id,"runtime position floor mismatch")
        return self.render_region(p,position.x,position.y,size=size)


def replay(bridge,*,stack=None):
    first,_=accepted_rows()
    q=json.loads(pinned(ROOT/VISUAL,VISUAL_BLOB))
    require(q["checks_passed"]==5 and q["job_id"]==155836835426,"residual receipt identity")
    rows=[(f"LS2MAP/{r['server_path']}" if "server_path" in r else f"DAT/{r['floor']}",r) for r in first]
    rows.extend((r["layout"],r) for r in q["result"]["rows"])
    require({key for key,_ in rows}==bridge.layouts.keys() and len(rows)==243,"replay layout membership")
    frames=runtime_frames=0
    runtime_floors=set()
    if stack is not None:
        from tools.stoneage_map_world_sixteen_stack_extension import WorldRegionRequest, MapPosition
        ordinary=set(bridge.by_floor)-{147}
        topology=set(stack.world_adapter.topology.maps)
        require(len(topology)==1067 and ordinary<=topology and len(topology-ordinary)==826
                and 147 not in topology,"runtime expansion scope")
    for key,r in rows:
        f=r["floor"];w,h=r["geometry"]
        for sample in r["sample_frames"]:
            x,y=sample["center"]
            rect=(max(0,x-8),max(0,y-8),min(w-1,x+8),min(h-1,y+8))
            if stack is not None and f!=147:
                materialized=stack.region_provider.materialize_region(WorldRegionRequest(
                    floor_id=f,x1=rect[0],y1=rect[1],x2=rect[2],y2=rect[3],world_profile="recovered25"))
                frame,v=bridge.render_runtime_frame(materialized,MapPosition(f,x,y),size=(640,480))
                runtime_frames+=1
                runtime_floors.add(f)
            else:
                p=bridge.original_region(key,*rect)
                frame,v=bridge.render_region(p,x,y,size=(640,480),explicit_layout=key if f==147 else None)
            require(frame.size==(640,480) and v["layout"]==key and
                    v["drawn_positions"]==sample["drawn_positions"] and
                    digest(frame.tobytes())==sample["frame_sha256"],"combined accepted frame replay")
            require(v["later_PC_visual_fallback_aliases"]==sample.get("late_aliases",[]),"fallback frame scope")
            frames+=1
    require(frames==660,"combined frame count")
    result=dict(schema="stoneage.map-world.combined-expansion-assets-check.r1",
        layout_count=len(rows),distinct_floor_ids=len(bridge.by_floor),ordinary_candidate_floor_count=241,
        common_aliases=len(bridge.shared_aliases),distinct_aliases=len(bridge.records),
        later_aliases=sum(r["later_PC_fallback"] for r in bridge.records.values()),
        all_common_alias_records_equal=True,all_original_layouts_verified=True,
        sample_frames_replayed=frames,selected_floor147_variant=None,
        production_topology_changed=False,actual_arrivals=[],raw_assets_published=False)
    if stack is not None:
        require(runtime_floors==ordinary and runtime_frames==654,"runtime frame coverage")
        result.update(runtime_provider_floors=len(runtime_floors),runtime_provider_frames=runtime_frames,
                      explicit_147_reference_frames=frames-runtime_frames,actual_runtime_region_replay=True)
    return result


@contextmanager
def open_bridge(client,server,adrn,real,palette,*,tw85_client_root=None):
    with tempfile.TemporaryDirectory(prefix="stoneage-combined-assets-") as temp:
        work=Path(temp)
        if tw85_client_root is None:
            old={r["path"]:(r["size"],r["sha256"]) for r in
                 json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]}
            report=work/"acquisition.json"
            acquire_tw85(work,report)
            obs=json.loads(report.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
            require(len(old)==len(obs)==557 and {r["path"]:(r["size"],r["sha256"]) for r in obs}==old,
                    "557 original file identities")
            tw85_client_root=work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險"
        a,b=work/"first.zip",work/"residual.zip"
        export_first(client,server,adrn,real,palette,a,tw85_client_root=tw85_client_root)
        export_residual(client,server,adrn,real,palette,b,tw85_client_root=tw85_client_root)
        with ExpansionAssetBridge(a,b,client,server) as bridge:
            yield bridge


def run(client,server,adrn,real,palette,*,tw85_client_root=None):
    with open_bridge(client,server,adrn,real,palette,tw85_client_root=tw85_client_root) as bridge:
        return replay(bridge)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("client","server","adrn","real","palette"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.client,a.server,a.adrn,a.real,a.palette,tw85_client_root=a.tw85_client_root),sort_keys=True))
