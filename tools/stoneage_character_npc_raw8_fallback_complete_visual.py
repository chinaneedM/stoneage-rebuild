"""Draw both complete original raw8 fallback animations in isolation.

Pin the accepted census, then permit only two exact terminal-zero RD
blocks, with matching independent indexed pixels and PNG hashes. No
general codec changes, native timing claim or world entity admission.
"""
import argparse,json,struct,base64
from pathlib import Path
from hashlib import sha256
from collections import Counter
from tools.stoneage_character_npc_raw8_fallback_frame_census import run as census
from tools.stoneage_character_npc_raw8_rd_terminal_witness import inspect
from tools.stoneage_character_npc_graphic_qualification import index_adrn,ASSETS,initial_rgb,require
from tools.stoneage_item06_mixed25_item_pixels import render_bitmap
from tools.stoneage_character_npc_raw8_role_init_callback import source_rows
from tools.stoneage_character_npc_animation import frame_index

CENSUS_SHA="456ddd70ffc6facffcff39c19b42d6a7974db295e9e221f5340fc9ad3088b417"
PINS={
82729:("8b53918b554e4ecc01507378cc96142b661e2b7e5a2d94a3a46a25d8826edde8","f8f7e0b754e3b454a31546eb181adc9fcd9cf2f946e6b02af82bcbc7eddf687a","7233e2b476e8aa60930376ca37c5fac33d755034cc0b066ab2342f39cff35630","47fbf99f3fbbef56808a893dfa5f37a12dd3147a74545ebd4af557116cec2dce"),
84257:("9cc549fd450e4f5a123b863e415fe18bc9d873d5ae148c13f6e36a4b4e0cf3ef","e7b583d9b3e48954166ab1716c6f8b6c515e4d1f95f73931b9f677d0446e559f","d74307bdffb2e0d5fbe2140f121af5c98b245b650d040763895b9705c0b084be","d0a498a26fae85ba7194f215d5bbed572595d3697a6d2d46b4188068ad9fc02a")}
def digest(b):return sha256(b).hexdigest()

def terminal_ok(bitmap,row):
    return bitmap in PINS and row.get("candidate_pixels_verified") is True and row.get("render_status")=="bounded_terminal_zero" and tuple(row.get(k) for k in ("adrn_sha256","rd_sha256","indices_sha256","png_sha256"))==PINS[bitmap]

def prepare(client,npc,adrn,real,palette,spr_index,spr,*,execute_selector=True):
    prior=census(client,adrn,real,palette,spr_index,spr,execute_selector=execute_selector)
    packed=json.dumps(prior,sort_keys=True,separators=(",",":")).encode()
    require((len(packed),digest(packed))==(21680,CENSUS_SHA),"accepted full frame census identity")
    sources=source_rows(npc);_,bitmap_rows=index_adrn(Path(adrn).read_bytes(),set())
    rgb=initial_rgb(Path(palette).read_bytes());images={};meta={}
    with Path(real).open("rb") as fd:
        for g in prior["rows"]:
            for row in g["frames"]:
                key=row["bitmap"]
                if key in images:continue
                (index,raw),=bitmap_rows[key]
                bmp,start,size,x,y,w,h=struct.unpack_from("<IIIiiii",raw)
                require(bmp==key and row["adrn_indices"]==[index] and 16<=size<=1000000 and start+size<=ASSETS["real_15.bin"][0],"exact frame source extent")
                fd.seek(start);block=fd.read(size);require(len(block)==size,"exact RD source read")
                status,_,pixels,png=render_bitmap(block,w,h,rgb)
                require(pixels is not None and png is not None,"complete decoded frame")
                evidence=dict(adrn_sha256=digest(raw),rd_sha256=digest(block),indices_sha256=digest(pixels),png_sha256=digest(png))
                if row["status"]=="STRICT":
                    require(status=="strict" and all(row["image"][k]==v for k,v in evidence.items()),"unchanged strict pixel identity")
                else:
                    require(row["status"]=="RD_HELD" and terminal_ok(key,inspect(block,raw,rgb)) and tuple(evidence.values())==PINS[key],"exact isolated terminal witness")
                images[key]=png;meta[key]=dict(offset=[x,y],size=[w,h],status=status,**evidence)
    require(len(images)==16 and {k for k,v in meta.items() if v["status"]!="strict"}==set(PINS),"complete 16 distinct source bitmaps")
    return prior,sources,images,meta

def run(client,npc,adrn,real,palette,spr_index,spr):
    prior,sources,images,meta=prepare(client,npc,adrn,real,palette,spr_index,spr)
    import tkinter as tk
    root=tk.Tk();canvas=tk.Canvas(root,width=480,height=320);canvas.pack()
    drawn=0;terminal=0;wraps=0;negative=0;groups=[]
    try:
        photos={k:tk.PhotoImage(data=base64.b64encode(v).decode("ascii"),format="png",master=root) for k,v in images.items()}
        for k,v in photos.items():require([v.width(),v.height()]==meta[k]["size"],"actual Tk source dimensions")
        for group in prior["rows"]:
            frames=group["frames"];duration=group["duration_raw"];n=len(frames)
            require(n==26 and duration>=n,"bounded preview clock")
            item=canvas.create_image(240,160,anchor="nw")
            for i,row in enumerate(frames):
                require(frame_index(duration,n,(i*duration+n-1)//n)==i,"ordered original preview frame")
                k=row["bitmap"];x,y=meta[k]["offset"];dx,dy=row["frame_offset"]
                expected=[240+x+dx,160+y+dy]
                canvas.itemconfigure(item,image=photos[k]);canvas.coords(item,*expected)
                root.update_idletasks()
                require(canvas.itemcget(item,"image")==str(photos[k]) and canvas.coords(item)==expected,"actual Tk frame image and position")
                drawn+=1;terminal+=int(meta[k]["status"]=="bounded_terminal_zero")
            first=frames[0];x,y=meta[first["bitmap"]]["offset"];dx,dy=first["frame_offset"]
            require(frame_index(duration,n,duration)==0,"preview cycle wraps")
            canvas.itemconfigure(item,image=photos[first["bitmap"]]);canvas.coords(item,240+x+dx,160+y+dy)
            require(canvas.itemcget(item,"image")==str(photos[first["bitmap"]]),"actual first image restored")
            wraps+=1
            canvas.delete(item);require(not canvas.find_all(),"isolated display removed")
            negative+=1
            groups.append(dict(graphic=group["graphic"],raw_direction=8,selected_direction=0,frame_count=n,duration_raw=duration))
        require((drawn,terminal,wraps,negative)==(52,14,2,2),"complete isolated display witness")
    finally:root.destroy()
    return dict(schema="stoneage.character-npc.raw8-fallback-complete-visual.r1",source_rows=sources,groups=groups,
                actual_tk_draws=drawn,actual_terminal_zero_draws=terminal,actual_strict_draws=drawn-terminal,
                actual_preview_wraps=wraps,actual_removal_checks=negative,distinct_bitmaps=len(images),
                complete_reference_animations=2,raw_direction_preserved=True,global_codec_relaxed=False,
                native_timing_verified=False,native_final_direction_verified=False,native_client_launch=False,
                actual_map_position_verified=False,new_runtime_admissions=0,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("client","npc","adrn","real","palette","spr-index","spr"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.client,a.npc,a.adrn,a.real,a.palette,a.spr_index,a.spr),sort_keys=True))
