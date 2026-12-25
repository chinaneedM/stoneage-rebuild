"""Investigate only the two RD blocks held by the raw8 fallback census.

No global codec relaxation. Compare exact legacy strict error, independent
bounded terminal-zero decoder and a separately parsed final run. A qualifying
pixel array is still reference evidence, not a native client render proof.
"""
import argparse,json,struct
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_graphic_qualification import index_adrn,ASSETS,source_pin,initial_rgb,require
from tools.stoneage_rd_codec import parse_rd_header,decode_rd_block,RDDecodeError
from tools.stoneage_pet11_tw10_capture_sprite_source import rd_indices
from tools.stoneage_item06_mixed25_item_pixels import render_bitmap

KEYS=(82729,84257)
def digest(raw):return sha256(raw).hexdigest()

def terminal_witness(block):
    h=parse_rd_header(block);n=h["width_s"]*h["height_s"]
    require(h["flag"]==1 and 0<n<=1024*1024,"bounded legacy image")
    p=16;total=0;last=None
    while p<len(block):
        start=p;c=block[p];p+=1;family=c>>4
        require(family in (0,1,2,8,9,10,12,13,14),"legacy run family")
        kind="literal" if family<=2 else "repeat" if family<=10 else "zero"
        if kind=="repeat":
            require(p<len(block),"repeat value bounds");p+=1
        extra=family%4;count=c&15
        require(p+extra<=len(block),"run length bounds")
        for _ in range(extra):count=(count<<8)|block[p];p+=1
        if kind=="literal":
            require(p+count<=len(block),"literal extent");p+=count
        last=dict(start=start,end=p,control=c,kind=kind,count=count,before=total,after=total+count)
        total+=count
        require(total<=n+1,"bounded decoded extent")
    return dict(pixel_count=n,decoded_count=total,last=last,
                exact_terminal_zero=last is not None and last["control"]==0xc2 and last["kind"]=="zero"
                and last["before"]==n-1 and last["after"]==n+1 and last["end"]==len(block))

def inspect(block,row,rgb):
    h=parse_rd_header(block)
    result=dict(header=h,rd_sha256=digest(block),adrn_sha256=digest(row))
    try:decode_rd_block(block)
    except RDDecodeError as exc:result["strict_error"]=str(exc)
    else:result["strict_error"]=None
    try:result["terminal_witness"]=terminal_witness(block)
    except (ValueError,struct.error) as exc:result["terminal_error"]=str(exc)
    try:
        w,h,pix,n,strict=rd_indices(block)
        status,error,indices,png=render_bitmap(block,w,h,rgb)
        result.update(independent_decoded_count=n,independent_strict=strict,render_status=status,
                      indices_sha256=digest(pix),png_sha256=digest(png) if png else None,
                      candidate_pixels_verified=bool(not strict and status=="bounded_terminal_zero" and indices==pix
                        and result.get("terminal_witness",{}).get("exact_terminal_zero")
                        and (w,h)==struct.unpack_from("<ii",row,20)))
    except (ValueError,struct.error) as exc:result.update(independent_error=str(exc),candidate_pixels_verified=False)
    return result

def run(adrn,real,palette):
    for p,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(p),ASSETS[name])
    _,bitmaps=index_adrn(Path(adrn).read_bytes(),set())
    rgb=initial_rgb(Path(palette).read_bytes());rows=[]
    with Path(real).open("rb") as f:
        for key in KEYS:
            rec,=bitmaps[key];idx,row=rec
            bitmap,start,size,x,y,w,h=struct.unpack_from("<IIIiiii",row)
            require(idx==bitmap==key and 16<=size<=1000000 and start+size<=ASSETS["real_15.bin"][0],"exact held bitmap extent")
            f.seek(start);block=f.read(size);require(len(block)==size,"exact RD read")
            rows.append(dict(bitmap=key,index=idx,offset=[x,y],size=[w,h],**inspect(block,row,rgb)))
    return dict(schema="stoneage.character-npc.raw8-rd-terminal-witness.r1",rows=rows,
                candidate_pixels_verified=sum(r["candidate_pixels_verified"] for r in rows),
                global_codec_relaxed=False,native_decoder_verified=False,animation_admitted=False,new_runtime_admissions=0,
                quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("adrn","real","palette"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.adrn,a.real,a.palette),sort_keys=True))
