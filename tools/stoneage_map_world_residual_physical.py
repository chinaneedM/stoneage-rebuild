"""Bounded real-source audit of all eight residual map aliases, not admission."""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
from tools.stoneage_item06_mixed25_item_pixels import ASSETS, source_pin, resolve_aliases, render_bitmap
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_map_world_residual_alias_catalog import ROOT, WANTED, PINS, inspect_catalog

def require(ok, why):
    if not ok: raise ValueError(why)

def digest(raw):
    return sha256(raw).hexdigest()

def relation(rows):
    if not rows:
        return "ABSENT_FROM_THIS_SOURCE"
    if any(r["status"]!="strict" for r in rows):
        return "DECODER_OR_EXTENT_UNRESOLVED"
    if len(rows)==1:
        return "UNEXPECTED_UNIQUE_RECORD"
    keys=("width","height","xoff","yoff","indices_sha256","nonstorage_record_sha256")
    signatures={tuple(r[k] for k in keys) for r in rows}
    if len(signatures)==1:
        return "PIXELS_AND_NONSTORAGE_FIELDS_EQUIVALENT"
    visual={tuple(r[k] for k in keys[:-1]) for r in rows}
    if len(visual)==1:
        return "PIXELS_EQUIVALENT_ATTRIBUTES_DIFFER"
    return "DISTINCT_VISUAL_CANDIDATES"

def match_reference(candidate, reference):
    return (candidate.get("rd_sha256")==reference["rd_block_sha256"] and
            all(candidate.get(k)==reference[k] for k in ("width","height","xoff","yoff")))

def audit(adrn_path,real_path,palette_path,emit_png=None):
    for path,name in ((adrn_path,"adrn_15.bin"),(real_path,"real_15.bin"),(palette_path,"Palet_1.sap")):
        source_pin(path,ASSETS[name])
    palette=initial_rgb(palette_path.read_bytes())
    matches=resolve_aliases(adrn_path.read_bytes(),set(WANTED))
    refs={version:{r["alias"]:r for r in inspect_catalog(ROOT/"research/recovered"/dirname,ap,cp,ac,cc,WANTED)}
          for version,(dirname,ap,cp,ac,cc) in PINS.items()}
    expected={8326:2,8327:2,8328:2,10651:0,10681:0,15402:0,15404:0,15999:2}
    out=[]
    with real_path.open("rb") as real:
        for alias in WANTED:
            candidates=[]
            candidate_pngs=[]
            require(len(matches.get(alias,[]))==expected[alias],"residual alias multiplicity drift")
            for index,record in matches.get(alias,[]):
                bitmap,start,size,xoff,yoff,width,height=struct.unpack_from("<IIIiiii",record)
                row=dict(index=index,bitmap=bitmap,width=width,height=height,xoff=xoff,yoff=yoff,
                         record_sha256=digest(record),nonstorage_record_sha256=digest(record[12:]))
                candidates.append(row)
                if not (16<=size<=1_000_000 and start+size<=ASSETS["real_15.bin"][0] and 0<width<=1024 and 0<height<=1024):
                    row["status"]="OUTSIDE_BOUNDED_RD_EXTENT"
                    continue
                real.seek(start)
                raw=real.read(size)
                require(len(raw)==size,"short RD block")
                status,error,indices,png=render_bitmap(raw,width,height,palette)
                row.update(status=status,rd_sha256=digest(raw))
                if indices is not None and png is not None:
                    row.update(indices_sha256=digest(indices),candidate_png_sha256=digest(png))
                    candidate_pngs.append(png)
                row["exact_RD_geometry_reference_matches"]=[
                    v for v,records in refs.items()
                    if "adrn_record" in records[alias] and match_reference(row,records[alias]["adrn_record"])]
            equivalence=relation(candidates)
            if equivalence=="PIXELS_AND_NONSTORAGE_FIELDS_EQUIVALENT":
                require(len(candidate_pngs)==len(candidates)==2 and candidate_pngs[0]==candidate_pngs[1],
                        "equivalent PNG bytes differ")
                require(len({r["rd_sha256"] for r in candidates})==1,"equivalent RD bytes differ")
                if emit_png is not None:emit_png(alias,candidate_pngs[0])
            out.append(dict(alias=alias,relation=equivalence,candidates=candidates,
                            cross_version_reference_status={v:rs[alias]["status"] for v,rs in refs.items()}))
    return dict(schema="stoneage.map-world.residual-physical-identity.r1",rows=out,
                source_pins_verified=True,admitted_new_aliases=0,native_selector_verified=False,
                cross_version_equivalence_verified=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("adrn","real","palette"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.adrn,a.real,a.palette),sort_keys=True))

if __name__=="__main__":main()
