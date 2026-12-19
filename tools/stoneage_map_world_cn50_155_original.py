"""Reacquire pinned CN50 carrier; audit 155 residual map aliases.

No original files retained, no cross-version runtime admission or palette claim.
"""
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from tools.stoneage_cn50_original_resource_catalog import (
    qualify_sources, verify_four, load_root, find_entry, EXPECTED_SIZE,
    iso_file_slice, checked_layout, download_cab, extracted_inventory)
from tools.stoneage_map_world_residual_alias_catalog import ROOT,PINS,inspect_catalog
from tools.stoneage_item06_mixed25_item_pixels import resolve_aliases
from tools.stoneage_rd_codec import decode_rd_block,RDDecodeError
from tools.stoneage_pet11_tw10_capture_sprite_source import rd_indices

from tools.stoneage_map_world_tw85_155_pixels import CAT,CAT_BLOB
from tools.stoneage_map_world_missing_floor_audit import pinned

LATE="research/recovered/STONEAGE-MAP-WORLD-TW85-155-PIXELS-CI-20261219.json"

def source_refs():
    catalog=json.loads(pinned(ROOT/CAT,CAT_BLOB))["result"]
    rows={r["alias"]:r for r in catalog["catalogs"]["CN50"]}
    require(len(rows)==155 and set(rows)==set(catalog["requested"]),"155 catalog scope")
    late=json.loads((ROOT/LATE).read_bytes())
    require(late["checks_passed"]==5 and late["job_id"]==155775964311,"late actual source receipt")
    actual={r["alias"]:r["candidates"][0] for r in late["result"]["rows"] if r["unique_strict_later_pixel_candidate"]}
    require(set(actual)==set(rows),"late actual scope")
    return rows,actual

def compare_candidate(row,later):
    return (row.get("status")=="STRICT_INDEXED_PIXELS" and
            row.get("attr_sha256")==later["attr_sha256"] and
            row.get("rd_sha256")==later["rd_sha256"] and
            row.get("indices_sha256")==later["indices_sha256"])


def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def reference_checks(index,record,raw,reference):
    """Catalogue attr_sha256 covers bytes 28:80, not the entire ADRN row."""
    bitmap,start,size,xoff,yoff,width,height=struct.unpack_from("<IIIiiii",record)
    observed=dict(index=index,bitmapno=bitmap,adder=start,size=size,xoff=xoff,yoff=yoff,
                  width=width,height=height,attr_sha256=digest(record[28:]),
                  rd_block_sha256=digest(raw))
    return {k:observed[k]==reference[k] for k in observed}

def inspect(adrn,real,real_size,refs):
    require(len(adrn)%80==0,"ADRN record extent")
    matches=resolve_aliases(adrn,set(refs))
    out=[]
    for alias in sorted(refs):
        candidates=[]
        reference=refs[alias].get("adrn_record")
        for index,record in matches.get(alias,[]):
            bitmap,start,size,xoff,yoff,width,height=struct.unpack_from("<IIIiiii",record)
            row=dict(index=index,bitmap=bitmap,width=width,height=height,xoff=xoff,yoff=yoff,
                     record_sha256=digest(record),nonstorage_record_sha256=digest(record[12:]),
                     attr_sha256=digest(record[28:]),atari_x=record[28],atari_y=record[29],
                     hit_raw=struct.unpack_from("<H",record,30)[0],height_flag=struct.unpack_from("<h",record,32)[0])
            candidates.append(row)
            if not (16<=size<=2000000 and start+size<=real_size and 0<width<=1024 and 0<height<=1024):
                row["status"]="OUTSIDE_BOUNDED_RD_EXTENT";continue
            real.seek(start);raw=real.read(size)
            require(len(raw)==size,"short original RD")
            row["rd_sha256"]=digest(raw)
            checks=reference_checks(index,record,raw,reference) if reference else {}
            row["saved_effective_reference_match"]=bool(checks and all(checks.values()))
            if reference and index==reference["index"]:
                row["effective_reference_field_checks"]=checks
            try:
                header,pixels=decode_rd_block(raw)
                w,h,other,_,strict=rd_indices(raw)
            except (RDDecodeError,ValueError):
                row["status"]="STRICT_DECODE_UNRESOLVED";continue
            require(strict and pixels==other and (w,h)==(width,height)==
                    (header["width_s"],header["height_s"]),"independent indexed-pixel decoder conflict")
            row.update(status="STRICT_INDEXED_PIXELS",indices_sha256=digest(pixels))
        if reference is not None:
            require(sum(c.get("saved_effective_reference_match",False) for c in candidates)==1,
                    f"saved effective record not verified against original: alias {alias}; "
                    f"checks {[c.get('effective_reference_field_checks') for c in candidates]}")
        out.append(dict(alias=alias,full_ADRN_match_count=len(candidates),candidates=candidates,
                        saved_effective_reference_status=refs[alias]["status"]))
    return out

def run():
    expected_refs,later=source_refs()
    source,_,lookup=qualify_sources(ROOT)
    meta,cue_name,cue,track,carrier,url,volume,entries=load_root()
    cab=find_entry(entries,"DATA1.CAB")
    require(cab and int(cab["size"])==EXPECTED_SIZE,"CN50 source cabinet")
    prefix,status,_=iso_file_slice(url,cab,track,0,65536)
    require(status==206,"source range not honored")
    _,expected=checked_layout(prefix)
    with tempfile.TemporaryDirectory(prefix="stoneage-cn50-map-residual-") as d:
        root=Path(d);file=root/"DATA1.CAB"
        sha=download_cab(url,cab,track,int(carrier["size"]),file)
        require(sha==source["source"]["cab_sha256"],"CN50 original cabinet SHA")
        with file.open("rb") as f:require(f.read(len(prefix))==prefix,"cabinet prefix drift")
        expanded=root/"contents";expanded.mkdir()
        result=subprocess.run(["cabextract","-q","-d",str(expanded),str(file)],
                              capture_output=True,text=True,timeout=1500)
        require(result.returncode==0,"static CAB extraction failed")
        rows=extracted_inventory(expanded,expected)
        require(len(rows)==413 and all(lookup.get(x["name"])==(x["size"],x["sha256"]) for x in rows),
                "413 originals identity drift")
        pins=verify_four(expanded,lookup)
        dirname,ap,cp,ac,cc=PINS["CN50"]
        refs={r["alias"]:r for r in inspect_catalog(ROOT/"research/recovered"/dirname,ap,cp,ac,cc,set(expected_refs))}
        require(refs==expected_refs,"effective catalog exact replay drift")
        adrn=(expanded/"adrn_31.bin").read_bytes()
        require(len(adrn)//80==ac,"full original ADRN count drift")
        with (expanded/"real_31.bin").open("rb") as real:
            result=inspect(adrn,real,pins["real"]["bytes"],refs)
    for row in result:
        row["all_physical_candidates_match_later_pixels_and_attrs"]=bool(row["candidates"]) and all(compare_candidate(c,later[row["alias"]]) for c in row["candidates"])
    qualified=[r["alias"] for r in result if r["all_physical_candidates_match_later_pixels_and_attrs"]]
    return dict(schema="stoneage.map-world.cn50-155-original.r1",cab_sha256=sha,
                qualified_dual_source_aliases=qualified,
                absent_from_full_cn50=[r["alias"] for r in result if r["full_ADRN_match_count"]==0],
                duplicates=[r["alias"] for r in result if r["full_ADRN_match_count"]>1],
                source_413_files_rehashed=True,source_pins=pins,full_ADRN_records=ac,rows=result,
                native_palette_verified=False,cross_version_equivalence_verified=False,
                admitted_new_aliases=0,raw_assets_published=False)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
