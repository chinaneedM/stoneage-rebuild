"""Bounded five-missing-NPC-graphic cross-version metadata search.

A same-number alias is a retrieval lead, NOT identity or same-deployment
proof. Keep the five source rows isolated. Never substitute bitmap number,
map resource number, and sprite group number for one another.
"""
from collections import defaultdict
import csv
import gzip
from hashlib import sha1,sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require,PINS,read,indexed

GAP_PIN="858984adefb2f066a4adb958f1c6dfd89cb89df5"
IDS={1440,13052,16139,16170,16171}
TABLES=("ADRN-R1.tsv.gz","COLLISION-ATTR-R1.tsv.gz","SPR-GROUP-R1.tsv.gz")
LANES={
    "TW10":dict(folder="tw10-resource-metadata",manifest="MANIFEST-R1.txt",
                blob="6154dcf806163b82cb96af344e6a644143d15f56",
                counts=(125996,9286,464),collision_duplicate_resource_numbers=3,
                hashes=("c8669789de1cc6e3575c2412ed86354a49c2b3e90cd2854c1e7b2fc71b0fe9ea",
                        "d26b318ea73833bd7cc68abc8b5798a81b76ef9309cc91b137f7a55c6c8275dc",
                        "4db7809de4197eb90cca6dc04bda8550025e022c8232e2ebb902db0e9faf0175")),
    "CN50":dict(folder="cn50-resource-metadata",manifest="MANIFEST-R1.json",
                blob="5063cf2fade4e0739ac35c38a90dfff1a43db960",
                counts=(303197,13529,1185),collision_duplicate_resource_numbers=585,
                hashes=("e24afc513d28c7f25bd26bde9c69ddc0de4000147a2b11f50b5176655d8558fd",
                        "4417afac7caffee86bf64ca36d9bfdff06fef61b9e3af200bf59b153280dc8df",
                        "67660d3d8ba5e05293f61f60ab3e1bfe736d7b6bdc4159ed96fcb59f5acfa228")),
}

def blob(raw):return sha1(b"blob %d\0"%len(raw)+raw).hexdigest()

def sha(path):
    h=sha256()
    with path.open("rb") as f:
        while data:=f.read(1048576):h.update(data)
    return h.hexdigest()

def tsv(path):
    with gzip.open(path,"rt",encoding="utf-8",newline="") as f:
        yield from csv.DictReader(f,delimiter="\t")

def query(adrn,aliases,sprites,ids):
    """Alias table has source duplicates collapsed; its rows are not uniqueness proof."""
    aliases_by_id=defaultdict(list);bitmap_numbers=set(ids);counts=[0,0,0]
    for row in aliases:
        counts[1]+=1;number=int(row["map_number"])
        if number in ids:
            entry=dict(resource_number=number,bitmap=int(row["bitmapno"]),adrn_index=int(row["adrn_index"]))
            aliases_by_id[number].append(entry);bitmap_numbers.add(entry["bitmap"])
    bitmap=defaultdict(list)
    for row in adrn:
        counts[0]+=1;number=int(row["bitmapno"])
        if number in bitmap_numbers:
            bitmap[number].append(dict(bitmap=number,index=int(row["index"]),
                geometry=[int(row[k]) for k in ("xoff","yoff","width","height")],
                rd_sha256=row["rd_block_sha256"],attr_sha256=row["attr_sha256"]))
    groups=defaultdict(list)
    for row in sprites:
        counts[2]+=1;number=int(row["spr_no"])
        if number in ids:
            groups[number].append(dict(sprite_group=number,index=int(row["index"]),
                animation_count=int(row["anim_count"]),segment_sha256=row["segment_sha256"]))
    out={}
    for number in sorted(ids):
        alias_hits=[]
        for row in aliases_by_id[number]:
            matches=[v for v in bitmap[row["bitmap"]] if v["index"]==row["adrn_index"]]
            require(len(matches)==1,"alias-to-ADRN exact metadata join")
            alias_hits.append(dict(**row,rd=matches[0]))
        out[str(number)]=dict(resource_alias_candidates=alias_hits,
            sprite_group_candidates=groups[number],numeric_bitmap_only=bitmap[number],
            alias_uniqueness_proven=False,npc_identity_proven=False,
            same_deployment_proven=False,production_admitted=False)
    return out,tuple(counts)

def run():
    raw=(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json").read_bytes()
    require(blob(raw)==GAP_PIN,"accepted source gap receipt changed")
    receipt=json.loads(raw)
    require(receipt["run_id"]==51282385859 and receipt["job_id"]==158412972584,"source receipt identity")
    gaps=[x for x in receipt["result"]["rows"] if x["reason"]=="GRAPHIC_NOT_QUALIFIED"]
    require(len(gaps)==5 and {x["graphic"] for x in gaps}==IDS,"exact five missing graphics")
    source=indexed(read(next(iter(PINS)))["create_rows"])
    for x in gaps:
        s=source[tuple(x["key"])]
        require(s[4]==x["block_sha256"] and s[5]==x["floor"] and s[6]==x["graphic"],
                "exact original NPC source row")
    lanes={}
    for lane,pin in LANES.items():
        folder=ROOT/pin["folder"]
        require(blob((folder/pin["manifest"]).read_bytes())==pin["blob"],"manifest identity "+lane)
        for name,digest in zip(TABLES,pin["hashes"]):
            require(sha(folder/name)==digest,"metadata identity "+lane+"/"+name)
        rows,counts=query(*(tsv(folder/name) for name in TABLES),IDS)
        require(counts==pin["counts"],"full table denominator "+lane)
        lanes[lane]=dict(table_counts=list(counts),collision_duplicate_resource_numbers=pin["collision_duplicate_resource_numbers"],
                         rows=rows)
    return dict(schema="stoneage.character-npc.missing-graphic-catalog.r1",source_rows=gaps,
                lanes=lanes,exact_same_carrier_graphics_recovered=0,new_runtime_admissions=0,
                original_pixels_published=False,quest_unlocked=False)

if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
