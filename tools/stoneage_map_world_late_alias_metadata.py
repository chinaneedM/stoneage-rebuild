"""Residual logical map aliases in the pinned Wayi repair index and TW85 join.

Full repair-index scan, not a full TW85 logical alias scan (the native metadata
does not retain map_number for the 26522 native-only records).
No pixels or cross-version runtime admission.
"""
import json
from tools.stoneage_map_world_residual_alias_catalog import ROOT,verified_rows,require
from tools.stoneage_adrn129_real_pair import PATCH,NATIVE_FIELDS,PAIR_FIELDS
from tools.stoneage_wayi_adrn129_payload import FIELDS

WANTED=(10651,10681,15402,15404)
BASE=ROOT/"research/recovered/adrn129-tw85-real-pair"
PINS={
    "patch":(23924728,"d8049cb6ce74a2c048372aa51fc81b6921a995b6fa45b03dd5511a93509958ca"),
    "native":(43825625,"495928a0a44d7c81bf1d6ef7b06d26decfc5096803fbd60b9e8e0aa9752a45ce"),
    "pairs":(33542797,"ee41e4266b3bbab162d9271c1b86cceaa85354e60ff3e389fffccd68010b1314"),
}

def inspect(patch,pairs,native,*,patch_count=389698,native_count=416220,wanted=WANTED):
    from itertools import zip_longest
    candidates={k:[] for k in wanted}
    indices={}
    seen=set()
    total=0
    for i,(p,pair) in enumerate(zip_longest(patch,pairs)):
        require(p is not None and pair is not None,"patch/pair count drift")
        require(int(p["index"])==int(pair["patch_index"])==i,"patch physical order drift")
        require(p["bitmapno"]==pair["bitmapno"] and p["record_sha256"]==pair["patch_record_sha256"],
                "patch/pair identity drift")
        ns=pair["native_exact_indices"].split(",")
        require(len(ns)==1 and ns[0].isdigit(),"native exact match multiplicity drift")
        n=int(ns[0])
        require(0<=n<native_count and n not in seen,"native physical match inventory drift")
        seen.add(n);total+=1
        alias=int(p["map_number"])
        if alias in candidates:
            row=dict(alias=alias,patch_index=i,native_index=n,bitmapno=int(p["bitmapno"]),
                     record_sha256=p["record_sha256"],attr_sha256=p["attr_sha256"],
                     rd_sha256=pair["rd_sha256"],rd_status=pair["rd_status"],
                     width=int(p["width"]),height=int(p["height"]),xoff=int(p["xoff"]),yoff=int(p["yoff"]),
                     hit_raw=int(p["hit_raw"]),atari_x=int(p["atari_x"]),atari_y=int(p["atari_y"]))
            candidates[alias].append(row)
            indices[n]=row
    require(total==patch_count==len(seen),"complete patch inventory drift")
    checked=set();count=0
    for i,n in enumerate(native):
        require(int(n["index"])==i,"native physical order drift")
        count+=1
        if i not in indices:continue
        p=indices[i]
        for k in ("bitmapno","width","height","xoff","yoff"):
            require(int(n[k])==p[k],"native geometry/bitmap drift")
        for k in ("record_sha256","attr_sha256","rd_sha256","rd_status"):
            require(n[k]==p[k],"native identity drift")
        checked.add(i)
    require(count==native_count and checked==set(indices),"complete native index join drift")
    return dict(patch_records=total,native_records=count,native_only_records=count-total,
                rows=[dict(alias=k,patch_physical_match_count=len(rows),candidates=rows,
                           status="EXACT_PATCH_TO_NATIVE_RECORD_CANDIDATES" if rows else
                                  "ABSENT_FROM_FULL_PATCH_INDEX_NOT_FULL_NATIVE")
                      for k,rows in sorted(candidates.items())])

def main():
    result=inspect(verified_rows(ROOT/PATCH,PINS["patch"],FIELDS),
                   verified_rows(BASE/"PAIRS-R1.tsv.gz",PINS["pairs"],PAIR_FIELDS),
                   verified_rows(BASE/"NATIVE-R1.tsv.gz",PINS["native"],NATIVE_FIELDS))
    print(json.dumps(dict(schema="stoneage.map-world.late-alias-metadata.r1",**result,
                          native_only_aliases_scanned=False,pixels_redecoded=False,
                          cross_version_equivalence_verified=False,admitted_new_aliases=0,
                          raw_assets_published=False),sort_keys=True))
if __name__=="__main__":main()
