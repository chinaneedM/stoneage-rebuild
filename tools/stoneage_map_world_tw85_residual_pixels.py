"""Actual four residual map graphics from hash-pinned preserved TW85 carrier.

One acquisition; complete physical alias inventory, exact repair/native record
identity and independent indexed-pixel PNG decode. Never admit cross-version
collision or claim early-build equivalence. No proprietary files published.
"""
import argparse
import io
import json
import zipfile
import struct
import tempfile
from pathlib import Path
from hashlib import sha256
from tools.stoneage_map_world_late_alias_metadata import ROOT,BASE,PINS,PATCH,FIELDS,PAIR_FIELDS,NATIVE_FIELDS,WANTED,inspect,verified_rows,require
from tools.stoneage_adrn129_real_pair import CARRIER,acquire_tw85
from tools.stoneage_item06_mixed25_item_pixels import resolve_aliases,render_bitmap
from tools.stoneage_tw10_palette import initial_rgb

def digest(raw):return sha256(raw).hexdigest()

def scan(adrn,real,real_size,refs,palette,*,record_count=416220,emit_png=None):
    require(len(adrn)==80*record_count,"TW85 physical extent drift")
    matches=resolve_aliases(adrn,set(WANTED))
    out=[]
    for alias in WANTED:
        ref=refs[alias]
        require(len(ref)==1,"repair candidate multiplicity drift")
        ref=ref[0]
        rows=[];exact_png=None
        for index,record in matches.get(alias,()):
            bitmap,start,size,xoff,yoff,w,h=struct.unpack_from("<IIIiiii",record)
            row=dict(index=index,bitmapno=bitmap,width=w,height=h,xoff=xoff,yoff=yoff,
                     record_sha256=digest(record),attr_sha256=digest(record[28:]))
            rows.append(row)
            require(16<=size<=2000000 and start+size<=real_size and 0<w<=1024 and 0<h<=1024,
                    "TW85 residual extent not qualified")
            real.seek(start);raw=real.read(size)
            require(len(raw)==size,"short TW85 RD block")
            row["rd_sha256"]=digest(raw)
            row["exact_repair_native_match"]=(index==ref["native_index"] and
                all(row[k]==ref[k] for k in ("bitmapno","width","height","xoff","yoff",
                    "record_sha256","attr_sha256","rd_sha256")))
            status,error,pixels,png=render_bitmap(raw,w,h,palette)
            row["decode_status"]=status
            if pixels is not None:
                row.update(indices_sha256=digest(pixels),png_sha256=digest(png))
            if row["exact_repair_native_match"] and status=="strict":exact_png=png
            if error:row["decode_error"]=error
        require(sum(r["exact_repair_native_match"] for r in rows)==1,"exact repair/native record not reproduced")
        if emit_png is not None:
            require(len(rows)==1 and exact_png is not None,"private candidate export requires unique strict original")
            emit_png(alias,exact_png)
        out.append(dict(alias=alias,physical_match_count=len(rows),candidates=rows))
    return out

def map_context(root):
    """Record actual later-map usage; do not replace earlier geometry or collision."""
    pins={100:(800,800,"f207f578a80514e301930f18044e825a531925c7a56e2c11d78f1dc2b9ed17ba"),
          200:(800,1200,"6638ed342adf087077b2fc97d481ae3b0579489bf2dc4b9c781544366911c807")}
    result=[]
    for floor,(w,h,sha) in pins.items():
        raw=(root/"map"/f"{floor}.dat").read_bytes()
        require(digest(raw)==sha and len(raw)==8+6*w*h and struct.unpack_from("<II",raw)==(w,h),
                "TW85 same-path original map identity drift")
        planes=[]
        for ordinal in range(3):
            block=raw[8+2*w*h*ordinal:8+2*w*h*(ordinal+1)]
            counts={k:0 for k in WANTED}
            for (v,) in struct.iter_unpack("<H",block):
                if v in counts:counts[v]+=1
            planes.append(dict(ordinal=ordinal+1,sha256=digest(block),alias_occurrences=counts))
        result.append(dict(floor_id=floor,width=w,height=h,map_sha256=sha,planes=planes))
    return result

def pinned_refs():
    meta=inspect(verified_rows(ROOT/PATCH,PINS["patch"],FIELDS),
                 verified_rows(BASE/"PAIRS-R1.tsv.gz",PINS["pairs"],PAIR_FIELDS),
                 verified_rows(BASE/"NATIVE-R1.tsv.gz",PINS["native"],NATIVE_FIELDS))
    refs={r["alias"]:r["candidates"] for r in meta["rows"]}
    require(all(len(refs[k])==1 for k in WANTED),"repair source candidate drift")
    return refs

def file_identity(path):
    h=sha256();size=0
    with path.open("rb") as stream:
        while chunk:=stream.read(1<<20):
            h.update(chunk);size+=len(chunk)
    return size,h.hexdigest()

def verify_client(root,refs,*,emit_png=None):
    root=Path(root)
    data=root/"data"
    required={
        data/"adrn_158.bin":(33297600,"16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681"),
        data/"real_158.bin":(1607321502,"e0f9c0d20fd3d9daae0701d8a872c9842e27d3da1be4d449d558c9c76d1c5f5b"),
        data/"pal/PALET_1.SAP":(708,"32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"),
    }
    for path,pin in required.items():
        require(file_identity(path)==pin,"original file identity drift: "+path.name)
    palette=(data/"pal/PALET_1.SAP").read_bytes()
    with (data/"real_158.bin").open("rb") as real:
        rows=scan((data/"adrn_158.bin").read_bytes(),real,1607321502,refs,initial_rgb(palette),emit_png=emit_png)
    return dict(schema="stoneage.map-world.tw85-residual-pixels.r1",source_557_files_rehashed=False,
                source_required_graphics_files_rehashed=True,full_ADRN_records=416220,
                shared_palette_sha256=digest(palette),rows=rows,
                later_same_path_map_context=map_context(root),early_map_geometry_replaced=False,
                cross_version_equivalence_verified=False,native_selector_verified=False,
                original_renderer_verified=False,admitted_new_aliases=0,raw_assets_published=False)

def verify_private_archive(path,report):
    from PIL import Image
    rows={}
    for r in report["rows"]:
        require(r["physical_match_count"]==1 and len(r["candidates"])==1,"private candidate multiplicity")
        row=r["candidates"][0]
        require(row["exact_repair_native_match"] and row["decode_status"]=="strict","private candidate decode scope")
        rows[r["alias"]]=row
    require(set(rows)==set(WANTED),"private candidate alias scope")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        require(len(names)==len(set(names))==5 and set(names)=={"candidate-report.json",*(f"tiles/{k}.png" for k in WANTED)},
                "private candidate archive inventory")
        require(json.loads(z.read("candidate-report.json"))==json.loads(json.dumps(report,sort_keys=True)),"private candidate report mismatch")
        for alias,row in rows.items():
            raw=z.read(f"tiles/{alias}.png")
            require(digest(raw)==row["png_sha256"],"private candidate PNG mismatch")
            with Image.open(io.BytesIO(raw)) as im:
                require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                        digest(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())==row["indices_sha256"],
                        "private candidate pixel mismatch")

def export_private(root,output,refs):
    """Separate candidate-only ZIP; not accepted by existing GapAssets."""
    output=Path(output).resolve()
    require(not output.exists() and output!=ROOT and ROOT not in output.parents,
            "new private output outside repository required")
    created=False
    try:
        with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as z:
            created=True
            report=verify_client(root,refs,emit_png=lambda k,png:z.writestr(f"tiles/{k}.png",png))
            z.writestr("candidate-report.json",json.dumps(report,sort_keys=True))
        verify_private_archive(output,report)
    except BaseException:
        if created:output.unlink(missing_ok=True)
        raise
    return report

def run():
    refs=pinned_refs()
    expected=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
    old={r["path"]:(r["size"],r["sha256"]) for r in expected}
    with tempfile.TemporaryDirectory(prefix="stoneage-tw85-residual-") as d:
        work=Path(d);report=work/"acquisition.json"
        acquire_tw85(work,report)
        observed=json.loads(report.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        require(len(old)==len(observed)==557 and
                {r["path"]:(r["size"],r["sha256"]) for r in observed}==old,"557 client file identities drift")
        root=work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險"
        result=verify_client(root,refs)
        result["source_557_files_rehashed"]=True
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-root",type=Path,help="existing owner-local extracted TW85 client directory")
    parser.add_argument("--output",type=Path,help="new private candidate ZIP outside repository; local mode only")
    a=parser.parse_args()
    require(a.output is None or a.client_root is not None,"private export requires owner-local client")
    result=(run() if a.client_root is None else
            export_private(a.client_root,a.output,pinned_refs()) if a.output else
            verify_client(a.client_root,pinned_refs()))
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
