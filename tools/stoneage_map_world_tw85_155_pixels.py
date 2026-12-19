"""Batch inspect original TW85 pixels for 155 absent recovered25 aliases.

The later-client pixels remain candidates; no early-geometry/collision change.
All native records for each alias are retained, including native-only duplicates.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import tempfile
from PIL import Image
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_tw85_residual_pixels import file_identity
from tools.stoneage_adrn129_real_pair import CARRIER, acquire_tw85
from tools.stoneage_item06_mixed25_item_pixels import resolve_aliases, render_bitmap
from tools.stoneage_tw10_palette import initial_rgb

ROOT=Path(__file__).resolve().parents[1]
CAT="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-155-CATALOG-CI-20261219.json"
CAT_BLOB="823b5205e3819d1212105552b4e7a90a51bcf6b7"
SRC="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-102-VISUAL-CI-20261219.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def references(receipt):
    q=receipt["result"]
    require(receipt["checks_passed"]==5 and receipt["run_id"]==50484641842 and
            receipt["job_id"]==155773951293,"catalog receipt identity")
    rows=q["tw85_patch_join"]["rows"]
    require(len(rows)==len({r["alias"] for r in rows})==155 and
            {r["alias"] for r in rows}==set(q["requested"]) and
            all(len(r["candidates"])==1 for r in rows),"reference scope")
    return {r["alias"]:r["candidates"][0] for r in rows}


def readback(png,pixels,width,height):
    with Image.open(BytesIO(png)) as im:
        require(im.mode=="P" and im.size==(width,height),"indexed PNG shape")
        require(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()==pixels,
                "indexed PNG readback mismatch")


def scan(adrn,real,real_size,refs,palette,record_count=416220,*,emit_png=None):
    require(len(adrn)==80*record_count,"complete native ADRN extent")
    matches=resolve_aliases(adrn,set(refs))
    out=[]
    for alias,ref in sorted(refs.items()):
        candidates=[]
        exact_png=None
        for index,record in matches.get(alias,[]):
            bitmap,start,size,xoff,yoff,w,h=struct.unpack_from("<IIIiiii",record)
            row=dict(index=index,bitmapno=bitmap,width=w,height=h,xoff=xoff,yoff=yoff,
                     record_sha256=digest(record),attr_sha256=digest(record[28:]))
            candidates.append(row)
            row["exact_repair_native_match"]=False
            if not (16<=size<=2000000 and start+size<=real_size and 0<w<=1024 and 0<h<=1024):
                row["decode_status"]="OUTSIDE_BOUNDED_RD_EXTENT"
                continue
            real.seek(start)
            raw=real.read(size)
            require(len(raw)==size,"short exact RD")
            row["rd_sha256"]=digest(raw)
            row["exact_repair_native_match"]=(index==ref["native_index"] and all(
                row[k]==ref[k] for k in ("bitmapno","width","height","xoff","yoff",
                    "record_sha256","attr_sha256","rd_sha256")))
            status,error,pixels,png=render_bitmap(raw,w,h,palette)
            row["decode_status"]=status
            if error is not None: row["decode_error"]=error
            if pixels is not None and png is not None:
                row.update(indices_sha256=digest(pixels),png_sha256=digest(png))
                if status=="strict":
                    readback(png,pixels,w,h)
                    row["indexed_png_readback"]=True
                    if row["exact_repair_native_match"]:
                        exact_png=png
        exact=[c for c in candidates if c["exact_repair_native_match"]]
        require(len(exact)==1,"pinned patch/native identity drift: "+str(alias))
        qualified=(len(candidates)==1 and exact[0]["decode_status"]=="strict" and
                   exact[0].get("indexed_png_readback",False))
        if qualified and emit_png is not None:
            require(exact_png is not None,"qualified candidate PNG absent")
            emit_png(alias,exact_png)
        out.append(dict(alias=alias,physical_match_count=len(candidates),candidates=candidates,
                        unique_strict_later_pixel_candidate=qualified))
    return out


def run(*,emit_png=None):
    refs=references(json.loads(pinned(ROOT/CAT,CAT_BLOB)))
    expected=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
    old={r["path"]:(r["size"],r["sha256"]) for r in expected}
    with tempfile.TemporaryDirectory(prefix="stoneage-tw85-155-") as tmp:
        work=Path(tmp)
        report=work/"acquisition.json"
        acquire_tw85(work,report)
        obs=json.loads(report.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        require(len(old)==len(obs)==557 and {r["path"]:(r["size"],r["sha256"]) for r in obs}==old,
                "557 client file identities drift")
        data=work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險/data"
        adrn=data/"adrn_158.bin"
        real=data/"real_158.bin"
        palette=data/"pal/PALET_1.SAP"
        for path,pin in (
            (adrn,(33297600,"16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681")),
            (real,(1607321502,"e0f9c0d20fd3d9daae0701d8a872c9842e27d3da1be4d449d558c9c76d1c5f5b")),
            (palette,(708,"32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"))):
            require(file_identity(path)==pin,"original file identity: "+path.name)
        with real.open("rb") as stream:
            rows=scan(adrn.read_bytes(),stream,1607321502,refs,initial_rgb(palette.read_bytes()),emit_png=emit_png)
    qualified={r["alias"] for r in rows if r["unique_strict_later_pixel_candidate"]}
    prior=json.loads((ROOT/SRC).read_bytes())["result"]
    require({k for r in prior["rows"] for k in r["remaining_unqualified"]}==set(refs),"floor gap scope")
    return dict(schema="stoneage.map-world.tw85-155-pixels.r1",
        catalog_blob=CAT_BLOB,source_557_files_rehashed=True,full_ADRN_records=416220,
        requested=len(refs),unique_strict_later_pixel_candidates=len(qualified),
        candidate_complete_floors=[r["floor"] for r in prior["rows"] if r["remaining_unqualified"]
            and set(r["remaining_unqualified"])<=qualified],rows=rows,
        cross_version_equivalence_verified=False,native_selector_verified=False,
        original_collision_changed=False,active_topology_changed=False,raw_assets_published=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
