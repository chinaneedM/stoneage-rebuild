"""Check residual map alias numbers in pinned original PC client metadata.

The saved collision catalog contains only the effective last record per alias.
A match is a cross-version candidate, never proof of the correct pixel or
authority to change collision. No proprietary image bytes are used.
"""
import csv
import gzip
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
WANTED=(8326,8327,8328,10651,10681,15402,15404,15999)
PINS={
    "TW10":("tw10-resource-metadata",
             (8238749,"c8669789de1cc6e3575c2412ed86354a49c2b3e90cd2854c1e7b2fc71b0fe9ea"),
             (60889,"d26b318ea73833bd7cc68abc8b5798a81b76ef9309cc91b137f7a55c6c8275dc"),125996,9286),
    "CN50":("cn50-resource-metadata",
             (19745873,"e24afc513d28c7f25bd26bde9c69ddc0de4000147a2b11f50b5176655d8558fd"),
             (90010,"4417afac7caffee86bf64ca36d9bfdff06fef61b9e3af200bf59b153280dc8df"),303197,13529)
}
def require(ok,why):
    if not ok:raise ValueError(why)

def verified_rows(path,pin,expected_columns):
    raw=path.read_bytes()
    require((len(raw),hashlib.sha256(raw).hexdigest())==pin,"metadata pin mismatch")
    with gzip.open(path,"rt",encoding="utf-8",newline="") as stream:
        reader=csv.DictReader(stream,delimiter="\t")
        require(tuple(reader.fieldnames or ())==expected_columns,"metadata column mismatch")
        yield from reader

def inspect_catalog(directory,adrn_pin,collision_pin,adrn_count,alias_count,wanted):
    aliases={}
    total=0
    seen=set()
    for row in verified_rows(directory/"COLLISION-ATTR-R1.tsv.gz",collision_pin,
            ("map_number","adrn_index","bitmapno","atari_x","atari_y","hit_raw",
             "hit_flag","priority_type","height_flag")):
        alias=int(row["map_number"])
        require(alias not in seen and alias>0,"collision map alias identity drift")
        seen.add(alias)
        total+=1
        if alias in wanted:
            aliases[alias]={k:int(v) for k,v in row.items()}
    require(total==alias_count,"collision map alias count mismatch")
    indices={row["adrn_index"] for row in aliases.values()}
    joined={}
    count=0
    for row in verified_rows(directory/"ADRN-R1.tsv.gz",adrn_pin,
            ("index","bitmapno","adder","size","xoff","yoff","width","height","rd_flag",
             "rd_width","rd_height","rd_size_field","attr_sha256","rd_block_sha256")):
        index=int(row["index"])
        require(index==count,"ADRN order drift")
        count+=1
        if index in indices:
            joined[index]={k:(v if k.endswith("sha256") else int(v)) for k,v in row.items()}
    require(count==adrn_count and set(joined)==indices,"ADRN count or index join drift")
    rows=[]
    for alias in sorted(wanted):
        if alias not in aliases:
            rows.append(dict(alias=alias,status="ABSENT_FROM_SAVED_EFFECTIVE_ALIAS_INDEX"))
            continue
        meta=aliases[alias];rd=joined[meta["adrn_index"]]
        require(meta["bitmapno"]==rd["bitmapno"],"effective alias bitmap join drift")
        rows.append(dict(alias=alias,status="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE",
                         effective_collision_record=meta,adrn_record=rd))
    return rows

def main():
    report={}
    for version,(dirname,ap,cp,ac,cc) in PINS.items():
        report[version]=inspect_catalog(ROOT/"research/recovered"/dirname,ap,cp,ac,cc,WANTED)
    print(json.dumps(dict(schema="stoneage.map-world.residual-alias-catalog.r1",
        versions=report,requested=list(WANTED),duplicate_candidates_not_retained_by_effective_catalog=True,
        native_selector_verified=False,actual_pixels_redecoded=False,admitted_new_aliases=0,
        cross_version_equivalence_verified=False),sort_keys=True))
if __name__=="__main__":main()
