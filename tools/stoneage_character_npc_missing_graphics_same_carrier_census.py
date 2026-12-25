"""Seven missing NPC graphic numbers: exact same preservation carrier census.

The original source keys are pinned independently. Recheck complete original
ADRN and SPR namespaces, distinguish literal bitmap numbers, and inventory all
alternate index/real/palette candidates in this carrier. No cross-version
substitution, inferred resource identity, or original pixel publication.
"""
import argparse,json,re,struct
from pathlib import Path
from collections import Counter
from hashlib import sha256
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_missing_graphic_catalog import GAP_PIN,IDS as FIXED_IDS
from tools.stoneage_character_npc_generation_missing_graphic_catalog import RECEIPTS,select,IDS as GEN_IDS
from tools.stoneage_character_npc_graphic_qualification import decode_pairs,index_adrn
from tools.stoneage_character_npc_text_reference import owner_path

IDS=FIXED_IDS|GEN_IDS
def sha(path):
    h=sha256()
    with path.open("rb") as f:
        while b:=f.read(1048576):h.update(b)
    return h.hexdigest()

def original_rows(npc):
    fixed=pinned(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json",GAP_PIN)
    a=[r for r in fixed["result"]["rows"] if r["reason"]=="GRAPHIC_NOT_QUALIFIED"]
    require(len(a)==5 and {r["graphic"] for r in a}==FIXED_IDS,"exact five fixed graphic holds")
    receipts={}
    for n,(pin,run,job) in RECEIPTS.items():
        r=pinned(ROOT/("STONEAGE-CHARACTER-NPC-"+n+"-CI-20261223.json"),pin)
        require((r["run_id"],r["job_id"])==(run,job),"exact generation receipt")
        receipts[n]=r["result"]
    g=select(receipts["GENERATION-SOURCE"]["source_rows"],receipts["GENERATION-REUSE"]["rows"],receipts["GENERATION-NEW-VISUAL"]["rows"],receipts["TRANSPORT-VISUAL"]["rows"])
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    out=[]
    for lane,rows in (("FIXED",a),("GENERATION",g)):
        for r in rows:
            key=tuple(r["key"]);s=src[key];raw=owner_path(Path(npc).resolve(),key[0]).read_bytes();pin=files[key[0]]
            require((len(raw),sha256(raw).hexdigest())==(pin[1],pin[2]) and sha256(raw[s[2]:s[3]]).hexdigest()==s[4]==r["block_sha256"]
                    and (s[5],s[6],s[10])==(r["floor"],r["graphic"],r["direction"]),"exact original missing source")
            out.append(dict(key=list(key),lane=lane,floor=r["floor"],graphic=r["graphic"],direction=r["direction"],role=r["role"],block_sha256=s[4]))
    require(len(out)==13 and len({tuple(r["key"]) for r in out})==13 and {r["graphic"] for r in out}==IDS,"complete missing source scope")
    return out

def inventory(root,primary):
    root=Path(root).resolve();primary={Path(p).resolve() for p in primary}
    candidates=[]
    for p in sorted(root.rglob("*")):
        if not p.is_file():continue
        n=p.name.casefold()
        if not re.fullmatch(r"(?:adrn|real|spradrn|spr)(?:[_-].*)?\.bin|palet[^/]*\.sap",n):continue
        candidates.append(dict(path=p.relative_to(root).as_posix(),bytes=p.stat().st_size,sha256=sha(p),
                               primary=p.resolve() in primary))
    require(len(candidates)<=128 and sum(r["primary"] for r in candidates)==5,"bounded exact source member inventory")
    return candidates

def run(npc,client,adrn,real,palette,spr_index,spr):
    rows=original_rows(npc)
    materials,statuses,images,groups,_=decode_pairs(rows,adrn,real,palette,spr_index,spr)
    ad=Path(adrn).read_bytes();si=Path(spr_index).read_bytes()
    require(len(ad)//80==234564 and len(si)%12==0 and len(si)//12==847,"complete original indices")
    aliases,bitmaps=index_adrn(ad,IDS)
    sprite_counts=Counter(struct.unpack_from("<I",si,i)[0] for i in range(0,len(si),12))
    results=[]
    for g in sorted(IDS):
        def records(items):
            return [dict(index=i,bitmap=struct.unpack_from("<I",r)[0],alias=struct.unpack_from("<I",r,76)[0],adrn_sha256=sha256(r).hexdigest()) for i,r in items]
        a=records(aliases[g]);b=records(bitmaps[g])
        pairs=[dict(direction=d,status=statuses[g,d],material=materials.get((g,d))) for d in sorted({r["direction"] for r in rows if r["graphic"]==g})]
        results.append(dict(graphic=g,source_count=sum(r["graphic"]==g for r in rows),alias_records=a,
                            sprite_group_count=sprite_counts[g],literal_bitmap_records=b,qualified_pairs=pairs,
                            literal_bitmap_is_npc_identity=False))
    members=inventory(client,(adrn,real,palette,spr_index,spr))
    return dict(schema="stoneage.character-npc.missing-graphics-same-carrier-census.r1",
                original_source_rows=rows,distinct_graphic_ids=7,adrn_records=234564,spr_records=847,
                results=results,resource_members=members,nonprimary_members=sum(not r["primary"] for r in members),
                strict_source_rows=sum((r["graphic"],r["direction"]) in materials for r in rows),
                strict_pairs=len(materials),new_runtime_admissions=0,new_interactions=0,
                cross_version_substitution=False,npc_identity_from_numeric_bitmap=False,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","client","adrn","real","palette","spr-index","spr"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.client,a.adrn,a.real,a.palette,a.spr_index,a.spr),sort_keys=True))
if __name__=="__main__":main()
