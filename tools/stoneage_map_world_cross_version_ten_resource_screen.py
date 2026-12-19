"""Physical graphic and collision-attribute screen for ten original PC maps.

TW85 uses its own complete authenticated ADRN/REAL/palette. December2003
uses TW85/TW1 only as compatibility comparisons. Plane interpretation and
the hit-map algorithm are explicitly descendant reference semantics.
Never choose duplicate aliases or replace map bytes; publish metadata only.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from io import BytesIO
from pathlib import Path
import struct
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_cross_version_original_ten import LATER,DEC,DEC_SHA
from tools.stoneage_map_world_tw85_residual_pixels import file_identity
from tools.stoneage_item06_mixed25_item_pixels import resolve_aliases,render_bitmap
from tools.stoneage_tw10_resource_metadata import parse_adrn_record
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_tw10_hit_map_model import load_taiwan_v10_collision_profile
from tools.stoneage_client_hitmap_core import ClientCollisionAttr,ClientCollisionProfile,build_client_hit_map

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-CROSS-VERSION-ORIGINAL-TEN-CI-20261220.json"
PINS={
    1214:("c79f115baee4f5ebc8cc2be0308ef590132b16eec6902360d0ff1dca4ec61ebd",[50,50]),
    1215:("b1037d54c9d71da34a4eaf00b8ab0f8d86abb7d6b0a8b087b9444518a481d364",[25,25]),
    7503:("e0b9f8b072e2477f27dd89d5cea380309ca5128624fdad5101ee663261fbaafb",[30,30]),
    8216:("56015369364f5f39140c08df21e7422f4c11218320b7b03a44ad179d7476b0d8",[40,40]),
    9000:("7750791b2b1c82dc90c7ee413865ecc224970e81896d886aa2b89483c0292677",[90,90]),
    61000:("15bba75a455f8b778be53b8eac38973f1e34664570ae14e113a56c41c422a202",[400,400]),
    61100:("f8f6bafb4f08ea7dbf67ef720d1f23d4911e0d8c35733367ce7a7298937eced6",[600,600]),
    8008:("a38fe519d463be0622bae82e2fe6b9a01bb97002a9e78c456bf14b74a843ba0f",[40,40]),
    8100:("7b851a6e4ed64d45b7f25a829d60b720d6e514d277f3b5c972658fa079e98668",[60,60]),
    8101:("be5166945f34a9e9421011eb93c902e8e1f9c0e80713dc32e144a0c64dba10e6",[60,60]),
}
RESOURCE_PINS={
    "adrn_158.bin":(33297600,"16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681"),
    "real_158.bin":(1607321502,"e0f9c0d20fd3d9daae0701d8a872c9842e27d3da1be4d449d558c9c76d1c5f5b"),
    "pal/PALET_1.SAP":(708,"32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"),
}

def map_planes(raw):
    require(len(raw)>=8,"short DAT")
    w,h=struct.unpack_from("<II",raw);n=w*h
    require(0<n<=4_000_000 and len(raw)==8+6*n,"exact DAT shape")
    planes=[struct.unpack_from("<"+"H"*n,raw,8+i*2*n) for i in range(3)]
    return w,h,planes

def alias_scope(planes):
    visual={x for p in planes[:2] for x in p if x>99}
    collision=visual|{x for p in planes[:2] for x in p if 60<=x<=79}
    return visual,collision

def selected_tokens(scope):
    require(scope in ("all","tw85","dec2003"),"explicit source scope")
    return LATER|DEC if scope=="all" else LATER if scope=="tw85" else DEC


def sample_centers(w,h,planes):
    centers={(0,0),(w//2,h//2),(w-1,h-1)}
    # Use actual graphic placements, not synthetic fill. Prefer a position
    # near the center to avoid repeatedly sampling map-cache blank margins.
    for plane in planes[:2]:
        best=min(((abs(i%w-w//2)+abs(i//w-h//2),i) for i,v in enumerate(plane) if v>99),
                 default=None)
        if best is not None:
            i=best[1];centers.add((i%w,i//w))
    return sorted(centers)


def equivalent_duplicate(real,found,alias,palette,real_size):
    """All physical candidates must agree, including native nonstorage fields."""
    candidates=[];pictures=[]
    for i,raw in found:
        a=parse_adrn_record(raw)
        require(a["map_number"]==alias,"duplicate alias mismatch")
        row=dict(index=i,record_sha256=sha256(raw).hexdigest(),
                 nonstorage_record_sha256=sha256(raw[12:]).hexdigest())
        candidates.append(row)
        start,size,w,h=a["adder"],a["size"],a["width"],a["height"]
        if not (16<=size<=2_000_000 and start+size<=real_size and 0<w<=1024 and 0<h<=1024):
            row["status"]="UNQUALIFIED_RD_EXTENT";continue
        real.seek(start);block=real.read(size)
        require(len(block)==size,"short duplicate RD")
        row["rd_sha256"]=sha256(block).hexdigest()
        try:
            status,err,pixels,png=render_bitmap(block,w,h,palette)
        except ValueError:
            row["status"]="DECODE_OR_GEOMETRY_CONFLICT";continue
        row["status"]=status
        if status=="strict":
            row.update(indices_sha256=sha256(pixels).hexdigest(),png_sha256=sha256(png).hexdigest())
            pictures.append((pixels,png))
    keys=("nonstorage_record_sha256","rd_sha256","indices_sha256","png_sha256")
    equal=len(candidates)>1 and all(r["status"]=="strict" for r in candidates) and all(
        candidates[0][k]==r[k] for r in candidates for k in keys)
    if equal:
        require(len(pictures)==len(candidates) and all(x==pictures[0] for x in pictures),"duplicate actual pixels differ")
    return candidates,equal


def sample_frames(w,h,planes,images,offsets):
    """Bounded independent scene windows, never allocate an entire giant map."""
    from PIL import Image
    out=[]
    points=sample_centers(w,h,planes)
    for cx,cy in points:
        x1,x2=max(0,cx-4),min(w-1,cx+4)
        y1,y2=max(0,cy-4),min(h-1,cy+4)
        coords=sorted(((x,y) for y in range(y1,y2+1) for x in range(x1,x2+1)),
                      key=lambda p:(p[0]-p[1],-p[0]))
        placements=[(v,x,y) for plane in planes[:2] for x,y in coords
                    for v in (plane[y*w+x],) if v>99]
        missing=sorted({v for v,_,_ in placements}-images.keys())
        row=dict(rect=[x1,y1,x2,y2],placement_count=len(placements),missing_aliases=missing)
        if missing:
            row["status"]="HELD_MISSING_VISUAL_ALIAS";out.append(row);continue
        if not placements:
            row["status"]="NO_GRAPHIC_PLACEMENTS";out.append(row);continue
        rects=[]
        for v,x,y in placements:
            dx,dy=offsets[v];im=images[v]
            px=(x-x1+y-y1)*32+dx;py=(y-y1-x+x1)*24+dy
            rects.append((v,px,py,im.width,im.height))
        left=min(q[1] for q in rects)-16;top=min(q[2] for q in rects)-16
        right=max(q[1]+q[3] for q in rects)+16;bottom=max(q[2]+q[4] for q in rects)+16
        require(0<right-left<=4096 and 0<bottom-top<=4096,"bounded reference scene")
        canvas=Image.new("RGBA",(right-left,bottom-top),(17,35,42,255))
        for v,x,y,_,_ in rects:canvas.alpha_composite(images[v],(x-left,y-top))
        pixels=canvas.tobytes();buffer=BytesIO();canvas.save(buffer,format="PNG")
        with Image.open(BytesIO(buffer.getvalue())) as replay:
            require(replay.convert("RGBA").tobytes()==pixels,"scene PNG readback")
        row.update(status="REFERENCE_FRAME_RENDERED",geometry=list(canvas.size),
                   rgba_sha256=sha256(pixels).hexdigest(),png_sha256=sha256(buffer.getvalue()).hexdigest())
        out.append(row)
    return out


def inspect(tw85,dec_root=None,dec_carrier=None,*,scope="all",observe=None):
    selected=selected_tokens(scope)
    if selected&DEC:
        require(dec_root is not None and dec_carrier is not None and
                file_identity(dec_carrier)[1]==DEC_SHA,"December archive identity")
    receipt=json.loads(RECEIPT.read_bytes())
    require(receipt["job_id"]==155874663459 and receipt["checks_passed"]==5 and
            {r["numeric_token"]:(r["sha256"],r["geometry"]) for r in receipt["result"]["rows"]}==PINS,
            "original map receipt scope")
    data=tw85/"data"
    for name,pin in RESOURCE_PINS.items():
        require(file_identity(data/name)==pin,"TW85 original resource identity "+name)
    maps={}
    for number in sorted(selected):
        paths=[tw85/"map"/f"{number}.dat"] if number in LATER else [
            p for p in dec_root.rglob("*") if p.is_file() and p.name.casefold()==f"{number}.dat"]
        require(len(paths)==1,"unique source file")
        raw=paths[0].read_bytes()
        w,h,planes=map_planes(raw)
        require((sha256(raw).hexdigest(),[w,h])==PINS[number],"original DAT identity")
        maps[number]=(w,h,planes,*alias_scope(planes))
    wanted=set().union(*(x[4] for x in maps.values()))
    visuals=set().union(*(x[3] for x in maps.values()))
    adrn=(data/"adrn_158.bin").read_bytes()
    require(len(adrn)==416220*80,"complete ADRN")
    matches=resolve_aliases(adrn,wanted)
    palette=initial_rgb((data/"pal/PALET_1.SAP").read_bytes())
    attrs={};qualified=set();records=[];images={};offsets={}
    with (data/"real_158.bin").open("rb") as real:
        for alias in sorted(wanted):
            found=matches.get(alias,[])
            summary=dict(alias=alias,physical_matches=len(found),
                         candidate_record_sha256=[sha256(raw).hexdigest() for _,raw in found])
            records.append(summary)
            if not found:
                summary["status"]="MISSING";continue
            if len(found)>1:
                candidates,equal=equivalent_duplicate(real,found,alias,palette,RESOURCE_PINS["real_158.bin"][0])
                summary["duplicate_candidates"]=candidates
                summary["duplicate_equivalence_verified"]=equal
                if not equal:
                    summary["status"]="AMBIGUOUS";continue
                # A shared value only, not a native selector precedence claim.
            i,raw=found[0];a=parse_adrn_record(raw)
            require(a["map_number"]==alias,"alias mismatch")
            fields={k:a[k] for k in ("bitmapno","atari_x","atari_y","hit_raw","height_flag")}
            summary.update(index=i,attributes=fields,attr_sha256=a["attr_sha256"])
            if fields["atari_x"]>=0 and fields["atari_y"]>=0:
                attrs[alias]=ClientCollisionAttr(map_number=alias,**fields)
            if alias not in visuals:
                summary["status"]="COLLISION_ATTRIBUTE_ONLY";continue
            start,size,w,h=a["adder"],a["size"],a["width"],a["height"]
            if not (16<=size<=2_000_000 and start+size<=RESOURCE_PINS["real_158.bin"][0] and 0<w<=1024 and 0<h<=1024):
                summary["status"]="UNQUALIFIED_RD_EXTENT";continue
            real.seek(start);block=real.read(size)
            require(len(block)==size,"short original RD")
            summary["rd_sha256"]=sha256(block).hexdigest()
            try:
                status,err,pixels,png=render_bitmap(block,w,h,palette)
            except ValueError as exc:
                summary.update(status="DECODE_OR_GEOMETRY_CONFLICT",error=str(exc));continue
            summary["status"]=status
            if status=="strict":
                require(pixels is not None and png is not None,"strict decode missing")
                from PIL import Image
                with Image.open(BytesIO(png)) as image:
                    images[alias]=image.convert("RGBA")
                offsets[alias]=(a["xoff"],a["yoff"])
                qualified.add(alias)
                summary.update(indices_sha256=sha256(pixels).hexdigest(),png_sha256=sha256(png).hexdigest())
                if len(found)>1:summary["status"]="STRICT_EQUIVALENT_DUPLICATE"
    tw1=load_taiwan_v10_collision_profile(ROOT/"research/recovered/tw10-resource-metadata/COLLISION-ATTR-R1.tsv.gz")
    rows=[]
    for number,(w,h,planes,visual,collision) in sorted(maps.items()):
        missing=sorted(visual-qualified);missing_attrs=sorted(collision-attrs.keys())
        row=dict(numeric_token=number,geometry=[w,h],original_sha256=PINS[number][0],
                 source_scope="TW85_SAME_CARRIER" if number in LATER else "DEC2003_CROSS_VERSION_CANDIDATE_ONLY",
                 required_visual_aliases=len(visual),strict_visual_aliases=len(visual)-len(missing),
                 missing_or_unqualified_visual_aliases=missing,
                 required_collision_aliases=len(collision),missing_collision_aliases=missing_attrs,
                 tw1_missing_collision_aliases=sorted(collision-tw1.by_map_number.keys()),
                 native_collision_verified=False,plane_semantics_proven=False,
                 event_plane_preserved_sha256=sha256(struct.pack("<"+"H"*(w*h),*planes[2])).hexdigest())
        if not missing_attrs:
            hit=build_client_hit_map(width=w,height=h,tile=planes[0],parts=planes[1],event=planes[2],
                                    profile=ClientCollisionProfile({a:attrs[a] for a in collision}))
            row["descendant_reference_hit_counts"]=dict(Counter(hit.cells))
            row["descendant_reference_hit_sha256"]=sha256(bytes(hit.cells)).hexdigest()
        row["reference_scene_samples"]=sample_frames(w,h,planes,images,offsets)
        row["visual_source_complete"]=not missing and number in LATER
        row["descendant_collision_reference_complete"]=not missing_attrs
        rows.append(row)
    runtime_reference=observe(maps,attrs,images,offsets,rows) if observe is not None else None
    return dict(schema="stoneage.map-world.cross-version-ten-resource-screen.r1",
                runtime_reference=runtime_reference,
                rows=rows,source_scope=scope,original_map_files=len(maps),physical_adrn_records=416220,
                reference_frames_rendered=sum(s['status']=='REFERENCE_FRAME_RENDERED' for r in rows for s in r['reference_scene_samples']),
                required_distinct_aliases=len(wanted),strict_visual_aliases=len(qualified),
                alias_status_counts=dict(Counter(r["status"] for r in records)),alias_rows=records,
                same_carrier_visual_complete=sum(r["visual_source_complete"] for r in rows),
                native_collision_verified=False,native_duplicate_selector_verified=False,raw_assets_published=False,
                new_runtime_maps=0,new_active_edges=0,actual_arrivals=[])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tw85",type=Path,required=True)
    for k in ("dec-root","dec-carrier"):p.add_argument("--"+k,type=Path)
    p.add_argument("--scope",choices=("all","tw85","dec2003"),default="all")
    a=p.parse_args()
    print(json.dumps(inspect(a.tw85,a.dec_root,a.dec_carrier,scope=a.scope),sort_keys=True))
