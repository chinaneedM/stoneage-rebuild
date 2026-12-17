"""Actual four residual map graphics from hash-pinned preserved TW85 carrier.

One acquisition; complete physical alias inventory, exact repair/native record
identity and independent indexed-pixel PNG decode. Never admit cross-version
collision or claim early-build equivalence. No proprietary files published.
"""
import json
import struct
import tempfile
from pathlib import Path
from hashlib import sha256
from tools.stoneage_map_world_late_alias_metadata import ROOT,BASE,PINS,PATCH,FIELDS,PAIR_FIELDS,NATIVE_FIELDS,WANTED,inspect,verified_rows,require
from tools.stoneage_adrn129_real_pair import CARRIER,acquire_tw85
from tools.stoneage_item06_mixed25_item_pixels import resolve_aliases,render_bitmap
from tools.stoneage_tw10_palette import initial_rgb

def digest(raw):return sha256(raw).hexdigest()

def scan(adrn,real,real_size,refs,palette,*,record_count=416220):
    require(len(adrn)==80*record_count,"TW85 physical extent drift")
    matches=resolve_aliases(adrn,set(WANTED))
    out=[]
    for alias in WANTED:
        ref=refs[alias]
        require(len(ref)==1,"repair candidate multiplicity drift")
        ref=ref[0]
        rows=[]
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
            if error:row["decode_error"]=error
        require(sum(r["exact_repair_native_match"] for r in rows)==1,"exact repair/native record not reproduced")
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

def run():
    meta=inspect(verified_rows(ROOT/PATCH,PINS["patch"],FIELDS),
                 verified_rows(BASE/"PAIRS-R1.tsv.gz",PINS["pairs"],PAIR_FIELDS),
                 verified_rows(BASE/"NATIVE-R1.tsv.gz",PINS["native"],NATIVE_FIELDS))
    refs={r["alias"]:r["candidates"] for r in meta["rows"]}
    require(all(len(refs[k])==1 for k in WANTED),"repair source candidate drift")
    expected=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
    old={r["path"]:(r["size"],r["sha256"]) for r in expected}
    with tempfile.TemporaryDirectory(prefix="stoneage-tw85-residual-") as d:
        work=Path(d);report=work/"acquisition.json"
        acquire_tw85(work,report)
        observed=json.loads(report.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        require(len(old)==len(observed)==557 and
                {r["path"]:(r["size"],r["sha256"]) for r in observed}==old,"557 client file identities drift")
        root=work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險/data"
        later_map_context=map_context(root.parent)
        palette=(root/"pal/PALET_1.SAP").read_bytes()
        require(len(palette)==708 and digest(palette)=="32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0",
                "shared palette identity drift")
        adrn=(root/"adrn_158.bin").read_bytes()
        require(digest(adrn)=="16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681","ADRN original drift")
        real_path=root/"real_158.bin"
        require(real_path.stat().st_size==1607321502,"REAL size drift")
        with real_path.open("rb") as real:
            rows=scan(adrn,real,1607321502,refs,initial_rgb(palette))
    return dict(schema="stoneage.map-world.tw85-residual-pixels.r1",source_557_files_rehashed=True,
                full_ADRN_records=416220,shared_palette_sha256=digest(palette),rows=rows,
                later_same_path_map_context=later_map_context,early_map_geometry_replaced=False,
                cross_version_equivalence_verified=False,native_selector_verified=False,
                original_renderer_verified=False,admitted_new_aliases=0,raw_assets_published=False)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
