"""Qualify both original floor 147 variants independently, never choose one.

Same numeric floor ID is not evidence that the two coordinate systems align.
Original LS2MAP has no client event plane. No synthetic arrivals or topology.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from PIL import Image

from tools.stoneage_map_world_inventory_audit import ci_result, server_hashes, require
from tools.stoneage_server_static_map import parse_ls2map, parse_mapset_collision_profile, summarize_static_collision
from tools.stoneage_map_world_server_residual_visual import server_region
from tools.stoneage_map_world_owner_visual_acceptance import sample_positions
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_map_world_gap_assets import verify_equivalent
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology

VARIANTS={
    "extra/147":((30,30),"39c6ed9dfb0a22b2b87075831790f701d5e3f36e7e79f8f906c14b84ac349971"),
    "family/147":((180,180),"54d9fd437b6414a39f9cff2bd03efb53dd461c5eda28008a1052a3eb2b65ac13"),
}


def compare_at_literal_origin(a,b):
    """A diagnostic, not a geometric alignment or same-map claim."""
    w,h=min(a.width,b.width),min(a.height,b.height)
    counts=[]
    for left,right in ((a.tile_ids,b.tile_ids),(a.object_ids,b.object_ids)):
        counts.append(sum(left[y*a.width+x]!=right[y*b.width+x] for y in range(h) for x in range(w)))
    return dict(literal_common_rectangle=[w,h],tile_diff_cells=counts[0],
                object_diff_cells=counts[1],alignment_verified=False)


def load_variants(server):
    hashes=server_hashes()
    expected=next(r for r in ci_result("SOURCE-CENSUS")["outside_server_only"] if r["floor"]==147)
    require(len(expected["copies"])==2 and expected["local_create_count"]==0,"147 census scope")
    items={}
    for name,(geometry,digest) in VARIANTS.items():
        require(hashes[name]==digest,"147 archive identity")
        raw=(server/name).read_bytes()
        m=parse_ls2map(raw)
        require(m.floor_id==147 and (m.width,m.height)==geometry and m.payload_sha256==digest,
                "147 payload identity")
        items[name]=m
    require(sorted((tuple(c["geometry"]),c["sha256"]) for c in expected["copies"])==
            sorted(VARIANTS.values()),"147 prior identity")
    # Confirm full physical set, not just two convenient filenames.
    actual=set()
    for p in server.rglob("*"):
        if not p.is_file():continue
        with p.open("rb") as stream:head=stream.read(8)
        if head!=b"LS2MAP"+(147).to_bytes(2,"big"):continue
        try:m=parse_ls2map(p.read_bytes())
        except ValueError:continue
        actual.add(p.relative_to(server).as_posix().casefold())
    require(actual==set(VARIANTS),"147 physical variant membership")
    return items


def run(server,adrn,real,palette,*,observe=None):
    items=load_variants(server)
    raw=(server/"mapset.txt").read_bytes()
    require(sha256(raw).hexdigest()==server_hashes()["mapset.txt"],"mapset identity")
    mapset=parse_mapset_collision_profile(raw)
    samples={k:sample_positions(m.width,m.height,m.tile_ids,m.object_ids) for k,m in items.items()}
    wanted=set().union(*(set(r[0]) for r in samples.values()))
    pngs={}
    # Use one union request because the same numeric floor ID names two different layouts.
    req=dict(missing_distinct_aliases=len(wanted),visual_gap_details=[
        dict(floor_id=147,missing_image_aliases=sorted(wanted),client_crosswalk_required=False)])
    q=verify_missing_images(req,adrn,real,palette,emit_png=lambda k,p:pngs.__setitem__(k,p))
    records={r["alias"]:r for r in q["records"] if r["status"]=="strict"}
    extras={}
    eq=verify_equivalent(adrn,real,palette,emit_png=lambda k,p:extras.__setitem__(k,p))
    for k in wanted&set(eq):
        require(k not in records,"duplicate strict overlap")
        records[k]=eq[k];pngs[k]=extras[k]
    require(set(records)==set(pngs),"pixel identity inventory")
    out=[]
    for name,m in items.items():
        keys,positions,_=samples[name]
        missing=sorted(set(keys)-records.keys())
        summary=summarize_static_collision(m,mapset)
        require(not summary.missing_image_ids and summary.ordinary_walkable_cells is not None,
                "147 mapset coverage")
        frames=[]
        if not missing:
            for x,y in positions:
                region=server_region(m,x,y)
                require(region.event_ids is None,"server event plane fabricated")
                rows=placements(region);images={}
                for k in {r["image_key"] for r in rows}:
                    row=records[k];raw=pngs[k]
                    require(sha256(raw).hexdigest()==row["candidate_png_sha256"],"PNG identity")
                    with Image.open(BytesIO(raw)) as im:
                        require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                            sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==
                            row["indices_sha256"],"indexed image identity")
                        images[k]=im.convert("RGBA")
                frame=render(images,records,rows,False,True,False,
                             [320-(x+y)*32,240-(y-x)*24],(640,480))
                require(frame.size==(640,480),"frame dimensions")
                frames.append(dict(center=[x,y],drawn_positions=len(rows),frame_sha256=sha256(frame.tobytes()).hexdigest()))
        out.append(dict(path=name,source_sha256=m.payload_sha256,geometry=[m.width,m.height],
                        cell_count=m.width*m.height,ordinary_walkable_cells=summary.ordinary_walkable_cells,
                        flying_walkable_cells=summary.flying_walkable_cells,visual_aliases=len(keys),
                        missing_pixels=missing,sample_frames=frames,event_plane_absent=True))
    index=char_index()
    local=[r for r in index["create_rows"] if r[5]==147 and not r[0].startswith("my/")]
    require(not local,"147 indexed local creation scope changed")
    topo=load_ordered_materializable_runtime_topology()
    require(147 not in topo.topology.maps and not any(
        147 in (e.source.floor_id,e.destination.floor_id) for e in topo.topology.legacy_warps),
        "147 production topology changed")
    quarantined=[r for r in topo.base.quarantined_warps if 147 in (r.source_floor,r.destination.floor_id)]
    a,b=items.values()
    observation=observe(items,mapset,records,pngs,out) if observe is not None else None
    return dict(schema="stoneage.map-world.floor147-variants.r1",floor=147,variants=out,
                desktop_observation=observation,
                comparison=compare_at_literal_origin(a,b),
                shared_visual_alias_count=len(set(samples["extra/147"][0])&set(samples["family/147"][0])),
                local_indexed_create_count=len(local),quarantined_warp_records=len(quarantined),
                selected_variant=None,actual_arrivals=[],new_active_edges=0,
                original_renderer_verified=False,production_topology_changed=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("server","adrn","real","palette"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.server,a.adrn,a.real,a.palette),sort_keys=True))
