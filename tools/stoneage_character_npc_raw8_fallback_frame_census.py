"""Audit every frame of the actual selected raw8 fallback animations.

Earlier strict decode stops on the first failed frame. Preserve all 52
frame occurrences, exact bitmap joins and each distinct failure reason.
No partial animation admission, replacement bitmap or raw pixel publication.
"""
import argparse,json,struct
from pathlib import Path
from collections import Counter
from hashlib import sha256
from tools.stoneage_character_npc_graphic_qualification import index_adrn,decode_record,ASSETS,source_pin,initial_rgb,require
from tools.stoneage_preserved_pet_spr_r40 import EXPECTED,parse_pair
from tools.stoneage_character_npc_sa2903_raw8_selector_replay import run as selector

def digest(raw):return sha256(raw).hexdigest()

def classify(recs,real,real_size,rgb):
    if len(recs)!=1:
        return dict(status="BITMAP_ABSENT" if not recs else "BITMAP_AMBIGUOUS",adrn_indices=[r[0] for r in recs])
    index,row=recs[0]
    try:
        image=decode_record(recs[0],real,real_size,rgb)
    except ValueError as exc:
        return dict(status="RD_HELD",adrn_indices=[index],reason=str(exc))
    return dict(status="STRICT",adrn_indices=[index],image=image)

def run(client,adrn,real,palette,spr_index,spr,*,execute_selector=True):
    proof=selector(client,execute=execute_selector)
    require(proof["total_cases"]==200 and (proof["original_selector_instructions_executed"] if execute_selector else
            proof.get("accepted_replay_identity_verified") is True),"exact replay scope")
    for p,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(p),ASSETS[name])
    i,b=Path(spr_index).read_bytes(),Path(spr).read_bytes()
    for raw,name in ((i,"spradrn_5.bin"),(b,"spr_4.bin")):
        require((len(raw),digest(raw))==EXPECTED[name],"exact same carrier SPR identity")
    groups=parse_pair(i,b,[100401,100406])["selected_groups"]
    _,bitmaps=index_adrn(Path(adrn).read_bytes(),set())
    rgb=initial_rgb(Path(palette).read_bytes());out=[];cache={}
    with Path(real).open("rb") as fd:
        for g in groups:
            witnesses=[r["literal_raw8_action0"] for r in proof["rows"] if r["graphic"]==g["spr_no"]]
            require(len(witnesses)==2 and witnesses[0]==witnesses[1],"two original selectors agree")
            v=witnesses[0];a=g["animations"][v["record_index"]]
            require((a["direction"],a["anim_no"],len(a["frames"]),a["frames"][0][0])==(0,0,26,v["first_bitmap"]),"exact selected frame sequence")
            rows=[]
            for k,(bmp,x,y,sound) in enumerate(a["frames"]):
                if bmp not in cache:cache[bmp]=classify(bitmaps.get(bmp,[]),fd,ASSETS["real_15.bin"][0],rgb)
                rows.append(dict(frame=k,bitmap=bmp,frame_offset=[x,y],sound_token=sound,**cache[bmp]))
            counts=dict(Counter(r["status"] for r in rows))
            out.append(dict(graphic=g["spr_no"],raw_direction=8,selected_direction=0,record_index=0,duration_raw=a["duration"],frames=rows,
                            counts=counts,all_frames_strict=counts=={"STRICT":26}))
    require(len(out)==2 and sum(len(r["frames"]) for r in out)==52,"complete selected sequence census")
    return dict(schema="stoneage.character-npc.raw8-fallback-frame-census.r1",rows=out,frame_occurrences=52,
                distinct_bitmap_tokens=len(cache),strict_groups=sum(r["all_frames_strict"] for r in out),
                all_status_counts=dict(Counter(f["status"] for r in out for f in r["frames"])),
                partial_animation_admitted=False,native_final_direction_verified=False,new_runtime_admissions=0,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("client","adrn","real","palette","spr-index","spr","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.client,a.adrn,a.real,a.palette,a.spr_index,a.spr);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**r,"rows":[{**{k:v for k,v in x.items() if k!="frames"},"frames":[{k:v for k,v in y.items() if k!="image"} for y in x["frames"]]} for x in r["rows"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
