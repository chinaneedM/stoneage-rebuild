"""Decode the actual candidate NPC image sources, without publishing pixels.

Use the exact independently produced spawn report. Static ADRN aliases and
SPR animation group numbers are separate namespaces. Action 0 is a numeric
source selector, not a claim about historical idle behavior.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import json
import struct
from tools.stoneage_item06_mixed25_item_pixels import ASSETS,source_pin,render_bitmap
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_preserved_pet_spr_r40 import EXPECTED,parse_pair

SPAWN_SHA="edf1426e769da0cb3f1158988b198d2b19d827562ecf287af7004d47ec76ac10"
SPAWN_BYTES=1885351

def require(ok,why):
    if not ok:raise ValueError(why)

def load_spawn(path):
    raw=Path(path).read_bytes()
    require(len(raw)==SPAWN_BYTES and sha256(raw).hexdigest()==SPAWN_SHA,"accepted spawn report identity")
    r=json.loads(raw)
    rows=r["candidates"]
    require(r["source_blocks_verified"]==4985 and len(rows)==1789 and len(r["held"])==3196 and
            len({(x["source_ref"],x["ordinal"]) for x in rows+r["held"]})==4985 and
            len({x["graphic"] for x in rows})==215 and
            all(not x["issues"] and x["direction"] in range(8) for x in rows),"accepted candidate partition")
    return rows

def index_adrn(raw,wanted):
    require(len(raw)%80==0,"ADRN record extent")
    aliases=defaultdict(list);bitmaps=defaultdict(list)
    for off in range(0,len(raw),80):
        row=raw[off:off+80]
        bmp=struct.unpack_from("<I",row)[0]
        alias=struct.unpack_from("<I",row,76)[0]
        rec=(off//80,row)
        if alias in wanted:aliases[alias].append(rec)
        bitmaps[bmp].append(rec)
    return aliases,bitmaps

def select_numeric_action(group,direction):
    matches=[a for a in group["animations"] if a["direction"]==direction and a["anim_no"]==0]
    if len(matches)!=1 or not matches[0]["frames"]:
        return None
    if any(f[0]==0xffffffff for f in matches[0]["frames"]):
        return None
    return matches[0]

def decode_record(rec,real,real_size,palette):
    index,row=rec
    bitmap,start,size,x,y,w,h=struct.unpack_from("<IIIiiii",row)
    require(16<=size<=1_000_000 and start+size<=real_size and 0<w<=1024 and 0<h<=1024,
            "ADRN/RD extent")
    real.seek(start);block=real.read(size)
    require(len(block)==size,"RD short read")
    status,error,indices,png=render_bitmap(block,w,h,palette)
    require(status=="strict" and indices is not None and png is not None,"RD not strict")
    return dict(index=index,bitmap=bitmap,offset=[x,y],size=[w,h],
                adrn_sha256=sha256(row).hexdigest(),rd_sha256=sha256(block).hexdigest(),
                indices_sha256=sha256(indices).hexdigest(),png_sha256=sha256(png).hexdigest())

def decode_pairs(rows,adrn,real,palette,spr_index,spr):
    """Decode an explicit source-qualified row set, preserving namespaces."""
    for p,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(p),ASSETS[name])
    i,b=Path(spr_index).read_bytes(),Path(spr).read_bytes()
    for raw,name in ((i,"spradrn_5.bin"),(b,"spr_4.bin")):
        require((len(raw),sha256(raw).hexdigest())==EXPECTED[name],"SPR source identity")
    wanted=defaultdict(set)
    for row in rows:wanted[row["graphic"]].add(row["direction"])
    aliases,bitmaps=index_adrn(Path(adrn).read_bytes(),wanted)
    unique_static_aliases=len([k for k in wanted if len(aliases[k])==1])
    spr_counts=Counter(struct.unpack_from("<I",i,off)[0] for off in range(0,len(i),12))
    materials={};statuses={};image_records={};sprite_groups={};cache={}
    rgb=initial_rgb(Path(palette).read_bytes())
    with Path(real).open("rb") as f:
        def image(rec):
            index=rec[0]
            if index not in cache:
                try:cache[index]=decode_record(rec,f,ASSETS["real_15.bin"][0],rgb)
                except ValueError:cache[index]=None
            item=cache[index]
            if item is not None:image_records[index]=item
            return item
        for g,directions in sorted(wanted.items()):
            static=aliases[g];animated=spr_counts[g]
            if len(static)>1 or animated>1 or (static and animated):
                for d in directions:statuses[g,d]="NAMESPACE_OR_INDEX_AMBIGUITY"
                continue
            if static:
                im=image(static[0])
                for d in directions:
                    statuses[g,d]="STATIC_STRICT" if im else "STATIC_RD_HELD"
                    if im:materials[g,d]={"kind":"STATIC_ADRN","index":im["index"],"source_direction":d}
                continue
            if not animated:
                for d in directions:statuses[g,d]="NO_SAME_CARRIER_GRAPHIC"
                continue
            try:
                group,=parse_pair(i,b,[g])["selected_groups"]
            except ValueError:
                for d in directions:statuses[g,d]="SPR_GROUP_EXTENT_HELD"
                continue
            sprite_groups[g]={k:v for k,v in group.items() if k!="animations"}
            for d in sorted(directions):
                a=select_numeric_action(group,d)
                if a is None:
                    statuses[g,d]="EXACT_NUMERIC_ACTION_0_UNAVAILABLE"
                    continue
                frames=[];ok=True
                for bitmap,x,y,sound in a["frames"]:
                    recs=bitmaps[bitmap]
                    im=image(recs[0]) if len(recs)==1 else None
                    if not im:ok=False;break
                    frames.append(dict(index=im["index"],frame_offset=[x,y],
                                       composed_offset=[x+im["offset"][0],y+im["offset"][1]],sound_token=sound))
                statuses[g,d]="SPR_ACTION_0_STRICT" if ok else "SPR_FRAME_RD_OR_BITMAP_HELD"
                if ok:materials[g,d]=dict(kind="SPR_NUMERIC_ACTION_0",group_index=group["group_index"],
                       direction=d,action=0,duration_raw=a["duration"],frames=frames)
    return materials,statuses,image_records,sprite_groups,unique_static_aliases

def run(spawn,adrn,real,palette,spr_index,spr):
    rows=load_spawn(spawn)
    materials,statuses,image_records,sprite_groups,unique_static_aliases=decode_pairs(rows,adrn,real,palette,spr_index,spr)
    require(unique_static_aliases==133,"independent ADRN alias audit differs")
    candidate_status=Counter(statuses[x["graphic"],x["direction"]] for x in rows)
    passed=[x for x in rows if (x["graphic"],x["direction"]) in materials]
    require(sum(candidate_status.values())==1789 and len(passed)>0,"NPC graphic coverage collapsed")
    return dict(schema="stoneage.character-npc.original-graphic-qualification.r1",spawn_report_sha256=SPAWN_SHA,
                candidate_rows=1789,requested_graphics=215,unique_static_aliases=133,
                graphic_direction_pairs=len(statuses),pair_status_counts=dict(Counter(statuses.values())),
                candidate_status_counts=dict(candidate_status),strict_candidate_rows=len(passed),
                strict_candidate_floors=len({x["floor"] for x in passed}),
                strict_candidate_graphics=len({x["graphic"] for x in passed}),
                strict_distinct_adrn_records=len(image_records),
                source_sprite_groups=sprite_groups,images=image_records,
                rows=[dict(graphic=g,direction=d,status=s,material=materials.get((g,d)))
                      for (g,d),s in sorted(statuses.items())],
                native_action_name_proven=False,native_palette_or_renderer_verified=False,
                collision_and_dialogue_qualification_pending=True,npc_instances_created=0,
                quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("spawn","adrn","real","palette","spr-index","spr","output"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    r=run(a.spawn,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    summary={k:v for k,v in r.items() if k not in ("source_sprite_groups","images","rows")}
    summary.update(report_bytes=len(raw),report_sha256=sha256(raw).hexdigest())
    print(json.dumps(summary,sort_keys=True,separators=(",",":")))

if __name__=="__main__":main()
