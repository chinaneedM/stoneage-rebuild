"""Mixed PC source visual replay: 50 DAT, 17 LS2MAP, two independent 147 layouts.

Earlier source pixels take precedence. Only physical absence permits later
fallback. No imported collision attributes, synthetic events or active routes.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
from PIL import Image
from tools.stoneage_map_world_inventory_audit import dat_inventory,server_hashes,require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_twenty_visual_candidate import region
from tools.stoneage_map_world_server_residual_visual import server_region
from tools.stoneage_map_world_owner_visual_acceptance import sample_positions
from tools.stoneage_map_world_real_start_smoke import verify_missing_images
from tools.stoneage_map_world_gap_assets import verify_equivalent
from tools.stoneage_map_world_floor40_qualification import collision_signatures
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_world_tw85_155_pixels import scan
from tools.stoneage_map_world_tw85_residual_pixels import file_identity
from tools.stoneage_adrn129_real_pair import CARRIER,acquire_tw85
from tools.stoneage_tw10_palette import initial_rgb

ROOT=Path(__file__).resolve().parents[1]
SEED="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-69-VISUAL-SOURCE-SEED-20261219.json"
SEED_BLOB="d42b5b94542345cf62070d53563da1ebd82e1ddf"


def load_seed():
    q=json.loads(pinned(ROOT/SEED,SEED_BLOB))
    require(q["source_jobs"]==dict(tw85_2518=155834449601,residual_catalog=155833227419,floor147=155835457517),
            "source jobs")
    require(len(q["client_rows"])==50 and len(q["server_rows"])==17 and len(q["variants"])==2,
            "map source scope")
    rows={r["alias"]:{k:v for k,v in r.items() if k!="alias"} for r in q["late_rows"]}
    wanted=set().union(*(set(r["missing_pixels"]) for r in q["client_rows"]+q["server_rows"]+q["variants"]))
    require(len(rows)==len(q["late_rows"])==2524 and rows.keys()==wanted,
            "exact residual late visual scope")
    require(len(q["source_2518_aliases"])==2518 and set(q["source_2518_aliases"])<=wanted,
            "prior 2518 identity")
    require(all(r["exact_repair_native_match"] and r["decode_status"]=="strict"
                and r["indexed_png_readback"] for r in rows.values()),"strict physical reference")
    return q,rows


def select_pixels(wanted,early,strict,equivalent,later):
    absent={r["alias"] for r in early if r["status"]=="ABSENT"}
    require(not strict & equivalent,"strict/equivalent overlap")
    missing=wanted-strict-equivalent
    require(missing<=absent and missing<=later,"late source cannot replace existing or ambiguous pixels")
    return missing


def replay_later(refs,emit,*,client_root=None):
    def scan_root(root):
        data=Path(root)/"data"
        adrn=data/"adrn_158.bin";real=data/"real_158.bin";palette=data/"pal/PALET_1.SAP"
        for path,pin in ((adrn,(33297600,"16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681")),
                         (real,(1607321502,"e0f9c0d20fd3d9daae0701d8a872c9842e27d3da1be4d449d558c9c76d1c5f5b")),
                         (palette,(708,"32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"))):
            require(file_identity(path)==pin,"original TW85 source identity")
        with real.open("rb") as stream:
            return scan(adrn.read_bytes(),stream,1607321502,
                        {k:dict(v,native_index=v["index"]) for k,v in refs.items()},
                        initial_rgb(palette.read_bytes()),emit_png=emit)
    if client_root is not None:
        rows=scan_root(client_root)
    else:
        expected=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        old={r["path"]:(r["size"],r["sha256"]) for r in expected}
        with tempfile.TemporaryDirectory(prefix="stoneage-tw85-2524-") as tmp:
            work=Path(tmp);report=work/"acquisition.json"
            acquire_tw85(work,report)
            obs=json.loads(report.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
            require(len(old)==len(obs)==557 and {r["path"]:(r["size"],r["sha256"]) for r in obs}==old,
                    "557 original file identities")
            rows=scan_root(work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險")
    require(len(rows)==len(refs) and all(r["unique_strict_later_pixel_candidate"] and
                r["candidates"]==[refs[r["alias"]]] for r in rows),"prior actual pixel replay")
    return {r["alias"]:dict(r["candidates"][0],candidate_png_sha256=r["candidates"][0]["png_sha256"])
            for r in rows}


def sources(q,client,server,adrn):
    dat,_,_,_=dat_inventory()
    hashes=server_hashes()
    files={p.name.casefold():p for p in client.iterdir() if p.is_file()}
    result=[]
    for r in q["client_rows"]:
        f=r["floor"];path=files[f"{f}.dat"];raw=path.read_bytes()
        size,digest,_,geometry=dat[f]
        require((len(raw),sha256(raw).hexdigest())==(size,digest) and digest==r["source_sha256"],
                "client original identity")
        w,h,t,p,e=parse_dat(path)
        require([w,h]==geometry==r["geometry"] and len(t)==len(p)==len(e)==w*h,"DAT geometry")
        t,p,e=tuple(t),tuple(p),tuple(e)
        relevant={v for v in set(t)|set(p) if v>99 or 60<=v<=79}
        hits,_=collision_signatures(adrn,relevant)
        require(sorted(relevant-hits.keys())==r["missing_collision_aliases"] and
                sorted(k for k in relevant if len(hits.get(k,()))>1)==r["conflicting_collision_aliases"],
                "original collision evidence replay")
        result.append((f"DAT/{f}",r,w,h,t,p,e,None,digest))
    for r in q["server_rows"]+q["variants"]:
        digest=r["source_sha256"]
        names=[name for name,value in hashes.items() if value==digest]
        require(len(names)==1,"server original identity multiplicity")
        name=names[0]
        require(r.get("path",name)==name,"server variant path")
        m=parse_ls2map((server/name).read_bytes())
        require(m.payload_sha256==digest and m.floor_id==r.get("floor",147),"server original identity")
        result.append((f"LS2MAP/{name}",r,m.width,m.height,m.tile_ids,m.object_ids,None,m,digest))
    require(len({x[0] for x in result})==69,"distinct source layouts")
    return result


def run(client,server,adrn,real,palette,*,tw85_client_root=None,emit_assets=None):
    q,refs=load_seed()
    floors=sources(q,client,server,adrn.read_bytes())
    scans={}
    for key,r,w,h,t,p,e,m,digest in floors:
        aliases,positions,_=sample_positions(w,h,t,p)
        gap=set(r["missing_pixels"])
        hit=next((i for plane in (t,p) for i,k in enumerate(plane) if k in gap),None)
        require(hit is not None and gap<=set(aliases),"fallback location")
        scans[key]=(set(aliases),sorted(set(positions)|{(hit%w,hit//w)}))
    wanted=set().union(*(a for a,_ in scans.values()))
    pngs={}
    # Unique request index rather than conflating two floor 147 variants.
    requests=[dict(floor_id=i,missing_image_aliases=sorted(a),client_crosswalk_required=False)
              for i,(a,_) in enumerate(scans.values())]
    early=verify_missing_images(dict(missing_distinct_aliases=len(wanted),visual_gap_details=requests),
        adrn,real,palette,emit_png=lambda k,p:pngs.__setitem__(k,p))
    records={r["alias"]:r for r in early["records"] if r["status"]=="strict"}
    extras={}
    eq=verify_equivalent(adrn,real,palette,emit_png=lambda k,p:extras.__setitem__(k,p))
    equivalent=wanted&set(eq)
    missing=select_pixels(wanted,early["records"],set(records),equivalent,set(refs))
    require(missing==set(refs),"exact late fallback union")
    for key,r,*_ in floors:
        require(scans[key][0]&missing==set(r["missing_pixels"]),"per-layout prior gap changed")
    for k in equivalent:
        records[k]=eq[k];pngs[k]=extras[k]
    records.update(replay_later(refs,lambda k,p:pngs.__setitem__(k,p),client_root=tw85_client_root))
    require(set(records)==set(pngs)==wanted,"complete source images")
    out=[]
    for key,r,w,h,t,p,e,m,digest in floors:
        aliases,positions=scans[key];frames=[]
        f=m.floor_id if m is not None else r["floor"]
        for x,y in positions:
            view=server_region(m,x,y) if m is not None else region(f,w,h,t,p,e,digest,x,y)
            rows=placements(view);used={row["image_key"] for row in rows};images={}
            for k in used:
                row=records[k];raw=pngs[k]
                require(sha256(raw).hexdigest()==row["candidate_png_sha256"],"PNG identity")
                with Image.open(BytesIO(raw)) as im:
                    require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                        sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==row["indices_sha256"],
                        "pixel readback")
                    images[k]=im.convert("RGBA")
            frame=render(images,records,rows,False,True,False,[320-(x+y)*32,240-(y-x)*24],(640,480))
            require(frame.size==(640,480),"frame dimensions")
            frames.append(dict(center=[x,y],drawn_positions=len(rows),late_aliases=sorted(used&missing),
                               frame_sha256=sha256(frame.tobytes()).hexdigest()))
        require(any(row["late_aliases"] for row in frames),"late image not witnessed")
        out.append(dict(layout=key,floor=f,source_sha256=digest,geometry=[w,h],visual_aliases=len(aliases),
                        late_visual_aliases=sorted(aliases&missing),source_kind="LS2MAP" if m is not None else "DAT",
                        event_plane_absent=e is None,sample_frames=frames))
    if emit_assets is not None:
        emit_assets(records,pngs,scans,out,missing)
    return dict(schema="stoneage.map-world.residual-69-visual.r1",rows=out,layout_count=len(out),
                distinct_floor_ids=len({r["floor"] for r in out}),late_aliases_used=len(missing),
                early_strict_aliases=early["status_counts"].get("strict",0),
                early_equivalent_aliases=sorted(equivalent),floor147_selected_variant=None,
                early_collision_changed=False,cross_version_equivalence_verified=False,
                original_renderer_verified=False,production_topology_changed=False,actual_arrivals=[],
                raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("client","server","adrn","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.client,a.server,a.adrn,a.real,a.palette),sort_keys=True))
