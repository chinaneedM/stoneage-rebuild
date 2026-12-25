"""Owner-local original NPC visual reference layer in the existing map desktop.

Only exact qualified source PNGs and position references. No NPC lifecycle,
collision, dialogue, battle, trade, quest or save changes. Numeric action 0
supports source frame-order looping on a modern preview clock; no native timing claim.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import zipfile
from PIL import Image
from tools.stoneage_character_npc_graphic_qualification import SPAWN_SHA, SPAWN_BYTES
from tools.stoneage_item06_mixed25_item_pixels import ASSETS,source_pin,render_bitmap
from tools.stoneage_tw10_palette import initial_rgb

GRAPHICS_SHA="75846bbf82b0a84ca6f375725ef6c5f01c459df47cb7f50df2a08775f60f17f7"
GRAPHICS_BYTES=747591
GENERATION_GRAPHICS_BYTES=170619
GENERATION_GRAPHICS_SHA="d0abf464e52c6af899e17bf76df5f5c5357eb6f7e7545070f417ed2f3a69a711"
GENERATION_GRAPHICS_NAME="npc-generation-graphics.json"
TEMPLATE_GRAPHICS_NAME="npc-template-graphics.json"
TEMPLATE_PLACEMENT_NAME="npc-template-placement.json"

def template_extension(graphic_raw,placement_raw,old):
    report=exact(graphic_raw,297915,"2c6dcb9baf1ceda973e5309763df6b92e70d5b3cf3ee94bfeba31e07176ba0ca")
    placement=exact(placement_raw,91403,"af140588982f6fd9ab942e4f3e145cabcde4056ca45fdadd8e6a14732856be78")
    require(len(old)==1427 and report["strict_graphic_rows"]==116 and
            placement["seed_visual_candidate"]["candidate_visuals"]==86,"exact accepted template extension")
    require(all(old[k]==row for k,row in report["images"].items() if k in old),"previous image records unchanged")
    images={**old,**report["images"]}
    require(len(images)==1714,"exact template private images")
    return report,placement,images

def extension_images(raw,old):
    report=exact(raw,GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA)
    require(report["strict_rows"]==82 and report["held_rows"]==8 and len(report["images"])==211,
            "exact private extension scope")
    require(sum(k in old for k in report["images"])==20 and
            all(old[k]==row for k,row in report["images"].items() if k in old),"old private images unchanged")
    images={**old,**report["images"]}
    require(len(images)==1427,"exact extended image count")
    return report,images

def require(ok,reason):
    if not ok:raise ValueError(reason)

def digest(raw):return sha256(raw).hexdigest()

def exact(raw,n,h):
    require(len(raw)==n and digest(raw)==h,"accepted derived report identity")
    return json.loads(raw)

def records(spawn,graphics):
    require(graphics["spawn_report_sha256"]==SPAWN_SHA,"source crosswalk identity")
    pairs={(x["graphic"],x["direction"]):x for x in graphics["rows"]}
    require(len(pairs)==len(graphics["rows"])==321,"graphic pair extent")
    rows=[]
    for row in spawn["candidates"]:
        g=pairs[row["graphic"],row["direction"]]
        material=g["material"]
        if material is None:continue
        if material["kind"]=="STATIC_ADRN":
            index=material["index"];offset=graphics["images"][str(index)]["offset"]
        elif material["kind"]=="SPR_NUMERIC_ACTION_0":
            require(material["direction"]==row["direction"] and material["action"]==0 and material["frames"],
                    "exact numeric action source")
            frame=material["frames"][0];index=frame["index"];offset=frame["composed_offset"]
        else:raise ValueError("unexpected material kind")
        x,y,x2,y2=row["birth_rect"]
        require((x,y)==(x2,y2) and not row["issues"],"fixed qualified source position")
        entry=dict(key=(row["source_ref"],row["ordinal"]),floor=row["floor"],x=x,y=y,
                   index=index,offset=offset,graphic=row["graphic"],direction=row["direction"],
                   role=row["role"],kind=material["kind"])
        if material["kind"]=="SPR_NUMERIC_ACTION_0":
            entry.update(frames=material["frames"],duration_raw=material["duration_raw"])
            require(type(entry["duration_raw"]) is int and entry["duration_raw"]>0 and
                    all(str(f["index"]) in graphics["images"] for f in entry["frames"]),"animation track extent")
        rows.append(entry)
    require(len(rows)==1784 and len({tuple(r["key"]) for r in rows})==1784 and
            len({r["floor"] for r in rows})==393,"visual reference extent")
    return rows

def pixel(raw,row):
    require(digest(raw)==row["png_sha256"],"original derived PNG identity")
    with Image.open(BytesIO(raw)) as im:
        require(im.format=="PNG" and im.mode=="P" and list(im.size)==row["size"],"source PNG geometry")
        indices=im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
        require(digest(indices)==row["indices_sha256"],"original indices identity")
        return im.convert("RGBA")

class NpcVisualPack:
    def __init__(self,path):
        self.archive=zipfile.ZipFile(path)
        try:
            z=self.archive
            spawn=exact(z.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
            graphics=exact(z.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA)
            self.rows=records(spawn,graphics)
            self.images=graphics["images"]
            require(len(self.images)==1236,"ADRN decoded record extent")
            names=["npc-spawn-report.json","npc-graphics-report.json"]
            self.generation_graphics=None
            if GENERATION_GRAPHICS_NAME in z.namelist():
                self.generation_graphics,self.images=extension_images(z.read(GENERATION_GRAPHICS_NAME),self.images)
                names.append(GENERATION_GRAPHICS_NAME)
            self.template_graphics=None;self.template_placement=None
            if TEMPLATE_GRAPHICS_NAME in z.namelist() or TEMPLATE_PLACEMENT_NAME in z.namelist():
                require(self.generation_graphics is not None and all(k in z.namelist() for k in (TEMPLATE_GRAPHICS_NAME,TEMPLATE_PLACEMENT_NAME)),"complete optional template extension")
                self.template_graphics,self.template_placement,self.images=template_extension(z.read(TEMPLATE_GRAPHICS_NAME),z.read(TEMPLATE_PLACEMENT_NAME),self.images)
                names.extend((TEMPLATE_GRAPHICS_NAME,TEMPLATE_PLACEMENT_NAME))
            names += [f"images/{k}.png" for k in self.images]
            require(len(z.namelist())==len(names) and set(z.namelist())==set(names),"private pack inventory")
            self.by_floor=defaultdict(list)
            for row in self.rows:self.by_floor[row["floor"]].append(row)
            # Independently re-open all images before any user-visible draw.
            for k in self.images:self.image(int(k))
        except BaseException:
            self.close();raise
        self.photos=[]
        self.texts={}
        self.shops={}
        self.exchanges={}
        self.warps={}
        self.services={}
        self.enemies={}
        self.live_gate=None
        self.animation_items={}
        self.animation_photos={}

    def close(self):self.archive.close()

    def image(self,index):
        extra=getattr(self,"private_extra_images",{})
        if index in extra:return extra[index].copy()
        return pixel(self.archive.read(f"images/{index}.png"),self.images[str(index)])

    def source_present(self,key):
        gate=getattr(self,"live_gate",None)
        return gate is None or gate.allows(key)

    def visible(self,position,rectangle,size,exclude=()):
        x1,y1,x2,y2=rectangle
        excluded=set(exclude);out=[]
        for row in self.by_floor.get(position.floor_id,()):
            if not self.source_present(row["key"]):continue
            x,y=row["x"],row["y"]
            if (row["floor"],x,y) in excluded or not (x1<=x<=x2 and y1<=y<=y2):continue
            dx,dy=x-position.x,y-position.y
            px=size[0]//2+(dx+dy)*32;py=size[1]//2+(dy-dx)*24
            ox,oy=row["offset"];w,h=self.images[str(row["index"])]["size"]
            if px+ox+w<=0 or py+oy+h<=0 or px+ox>=size[0] or py+oy>=size[1]:continue
            out.append((row,px+ox,py+oy,py,px))
        return sorted(out,key=lambda a:(a[3],a[4],a[0]["key"]))

    def draw(self,canvas,position,rectangle,size,exclude=()):
        from PIL import ImageTk
        photos={};keys=[];tracks={}
        for row,x,y,py,px in self.visible(position,rectangle,size,exclude):
            i=row["index"]
            if i not in photos:photos[i]=ImageTk.PhotoImage(self.image(i),master=canvas)
            tags=("npc_original_visual_reference",)
            if tuple(row["key"]) in self.texts:
                from tools.stoneage_character_npc_text_reference import reference_tag
                tags+=(reference_tag(row["key"]),)
            if tuple(row["key"]) in getattr(self,"shops",{}):
                from tools.stoneage_character_npc_shop_reference import shop_tag
                tags+=(shop_tag(row["key"]),)
            if tuple(row["key"]) in getattr(self,"exchanges",{}):
                from tools.stoneage_character_npc_exchange_reference import exchange_tag
                tags+=(exchange_tag(row["key"]),)
            if tuple(row["key"]) in getattr(self,"warps",{}) and tuple(row["key"]) not in getattr(self,"quest_references",{}):
                from tools.stoneage_character_npc_warp_reference import warp_tag
                tags+=(warp_tag(row["key"]),)
            if tuple(row["key"]) in getattr(self,"services",{}):
                from tools.stoneage_character_npc_service_reference import service_tag
                tags+=(service_tag(row["key"]),)
            if tuple(row["key"]) in getattr(self,"enemies",{}):
                from tools.stoneage_character_npc_unified_reference import enemy_tag
                tags+=(enemy_tag(row["key"]),)
            if tuple(row["key"]) in getattr(self,"quest_references",{}):
                from tools.stoneage_quest_courier_reference import tag
                tags+=(tag(row["key"]),)
            animated=row.get("frames")
            if animated:tags+=("npc_original_animation_preview",)
            item=canvas.create_image(x,y,anchor="nw",image=photos[i],tags=tags)
            key=tuple(row["key"]);keys.append(key)
            if animated:tracks[key]=[item,row,px,py,0]
        self.photos=list(photos.values())
        self.animation_photos=dict(photos)
        self.animation_items=tracks
        return keys

    def advance_animation(self,canvas,elapsed_ms):
        from PIL import ImageTk
        from tools.stoneage_character_npc_animation import frame_index
        removed=[]
        for key,track in list(self.animation_items.items()):
            item,row,px,py,last=track
            if not self.source_present(key):
                canvas.delete(item);del self.animation_items[key];removed.append(key);continue
            idx=frame_index(row["duration_raw"],len(row["frames"]),elapsed_ms)
            if idx==last:continue
            frame=row["frames"][idx];i=frame["index"]
            if i not in self.animation_photos:
                self.animation_photos[i]=ImageTk.PhotoImage(self.image(i),master=canvas)
            ox,oy=frame["composed_offset"]
            canvas.coords(item,px+ox,py+oy)
            canvas.itemconfigure(item,image=self.animation_photos[i])
            track[4]=idx
        return removed

def export(spawn,graphics,adrn,real,palette,out,*,generation_graphics=None,template_graphics=None,template_placement=None):
    sr=Path(spawn).read_bytes();gr=Path(graphics).read_bytes()
    source=exact(sr,SPAWN_BYTES,SPAWN_SHA);material=exact(gr,GRAPHICS_BYTES,GRAPHICS_SHA)
    records(source,material)
    extension_raw=None;images=material["images"]
    if generation_graphics is not None:
        extension_raw=Path(generation_graphics).read_bytes()
        _,images=extension_images(extension_raw,images)
    template_raw=placement_raw=None
    if template_graphics is not None or template_placement is not None:
        require(generation_graphics is not None and template_graphics is not None and template_placement is not None,"complete optional template extension")
        template_raw=Path(template_graphics).read_bytes();placement_raw=Path(template_placement).read_bytes()
        _,_,images=template_extension(template_raw,placement_raw,images)
    for p,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(p),ASSETS[name])
    adrn=Path(adrn).read_bytes();rgb=initial_rgb(Path(palette).read_bytes())
    out=Path(out).resolve();root=Path(__file__).resolve().parents[1]
    require(not out.exists() and not out.is_relative_to(root),"new private archive outside repository")
    created=False
    try:
        with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED) as z,Path(real).open("rb") as f:
            created=True
            z.writestr("npc-spawn-report.json",sr);z.writestr("npc-graphics-report.json",gr)
            if extension_raw is not None:z.writestr(GENERATION_GRAPHICS_NAME,extension_raw)
            if template_raw is not None:
                z.writestr(TEMPLATE_GRAPHICS_NAME,template_raw);z.writestr(TEMPLATE_PLACEMENT_NAME,placement_raw)
            for key,row in images.items():
                i=int(key);rec=adrn[80*i:80*(i+1)]
                require(len(rec)==80 and digest(rec)==row["adrn_sha256"],"original ADRN identity")
                bmp,start,n,x,y,w,h=struct.unpack_from("<IIIiiii",rec)
                require(bmp==row["bitmap"] and [x,y]==row["offset"] and [w,h]==row["size"] and
                        16<=n<=1000000 and start+n<=ASSETS["real_15.bin"][0],"original record extent")
                f.seek(start);rd=f.read(n)
                require(len(rd)==n and digest(rd)==row["rd_sha256"],"original RD identity")
                status,_,indices,png=render_bitmap(rd,w,h,rgb)
                require(status=="strict" and digest(indices)==row["indices_sha256"],"strict original indices")
                pixel(png,row);z.writestr(f"images/{key}.png",png)
        pack=NpcVisualPack(out)
        try:return {"visual_reference_rows":len(pack.rows),"floors":len(pack.by_floor),"pngs_verified":len(pack.images)}
        finally:pack.close()
    except BaseException:
        if created:out.unlink(missing_ok=True)
        raise

def tk_smoke(pack):
    import tkinter as tk
    from tools.stoneage_singleplayer_domain import MapPosition
    root=tk.Tk();canvas=tk.Canvas(root,width=960,height=640);canvas.pack()
    seen=set()
    try:
        # Center a reference camera on each source position; this is not a
        # player move or map arrival. Actual Tk images, no separate game state.
        for row in pack.rows:
            p=MapPosition(row["floor"],row["x"],row["y"])
            canvas.delete("all")
            keys=pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))
            require(len(keys)==1 and keys[0]==tuple(row["key"]),"exact visual placement draw")
            require(len(canvas.find_withtag("npc_original_visual_reference"))==1,"actual canvas image")
            seen.update(keys)
        root.update_idletasks()
    finally:root.destroy()
    return dict(actual_tk_visual_references=len(seen),native_map_scene_render_verified=False,
                player_moves=0,npc_instances_created=0,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("spawn","graphics","adrn","real","palette","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tk-smoke",action="store_true")
    p.add_argument("--generation-graphics",type=Path,help="optional exact additional derived graphics report")
    p.add_argument("--template-graphics",type=Path)
    p.add_argument("--template-placement",type=Path)
    a=p.parse_args()
    r=export(a.spawn,a.graphics,a.adrn,a.real,a.palette,a.output,generation_graphics=a.generation_graphics,template_graphics=a.template_graphics,template_placement=a.template_placement)
    if a.tk_smoke:
        pack=NpcVisualPack(a.output)
        try:r.update(tk_smoke(pack))
        finally:pack.close()
    print(json.dumps(r,sort_keys=True))

if __name__=="__main__":main()
