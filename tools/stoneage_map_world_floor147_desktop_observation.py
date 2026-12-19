"""Read-only, explicitly selected observation of the two original floor147 layouts."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk
from tools.stoneage_map_world_floor147_variants import load_variants,VARIANTS,server_hashes
from tools.stoneage_map_world_residual_private_assets import ResidualPrivateAssets
from tools.stoneage_server_static_map import parse_mapset_collision_profile
from tools.stoneage_map_world_server_residual_visual import server_region
from tools.stoneage_map_world_viewport import placements
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_server_static_map import static_point_walkable
from tools.stoneage_map_world_inventory_audit import require

class VariantObserver:
    def __init__(self,items,mapset,records,pngs):
        require(set(items)==set(VARIANTS),"both original layouts required")
        self.items=items;self.mapset=mapset;self.records=records;self.pngs=pngs
        self.key=None;self.x=None;self.y=None
    def select(self,key):
        require(key in self.items,"explicit original layout required")
        self.key=key;m=self.items[key];self.x=m.width//2;self.y=m.height//2
    def current(self):
        require(self.key is not None,"no default 147 layout")
        return self.items[self.key]
    def pan(self,dx,dy):
        m=self.current()
        self.x=max(0,min(m.width-1,self.x+dx));self.y=max(0,min(m.height-1,self.y+dy))
    def point(self):
        m=self.current();i=self.y*m.width+self.x
        return static_point_walkable(tile=self.mapset.images[m.tile_ids[i]],
                                     object_part=self.mapset.images[m.object_ids[i]]).allowed
    def frame(self):
        m=self.current();region=server_region(m,self.x,self.y)
        require(region.event_ids is None and region.payload_sha256==m.payload_sha256,
                "original LS2MAP identity, no fabricated event plane")
        rows=placements(region);images={}
        for k in {p["image_key"] for p in rows}:
            rec=self.records[k];raw=self.pngs[k]
            require(sha256(raw).hexdigest()==rec["candidate_png_sha256"],"image identity")
            with Image.open(BytesIO(raw)) as im:
                require(im.mode=="P" and im.size==(rec["width"],rec["height"]) and
                    sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==rec["indices_sha256"],
                    "original indexed pixels")
                images[k]=im.convert("RGBA")
        frame=render(images,self.records,rows,False,True,False,
            [320-(self.x+self.y)*32,240-(self.y-self.x)*24],(640,480))
        return frame

class VariantDesktop:
    def __init__(self,root,o):
        self.root=root;self.o=o
        root.title("石器时代 · 147号地图双布局观察")
        bar=ttk.Frame(root);bar.pack(padx=8,pady=8)
        ttk.Label(bar,text="选择原始布局（无默认）").pack(side="left")
        self.selector=ttk.Combobox(bar,state="readonly",values=tuple(sorted(o.items)),width=18)
        self.selector.pack(side="left",padx=8);self.selector.bind("<<ComboboxSelected>>",self.select)
        self.canvas=tk.Label(root,text="请选择原始布局",width=60,height=12);self.canvas.pack()
        self.status=ttk.Label(root,text="非游戏入口 · 不创建存档");self.status.pack(pady=6)
        for key,dx,dy in (("Left",-1,0),("Right",1,0),("Up",0,-1),("Down",0,1)):
            root.bind("<"+key+">",lambda event,dx=dx,dy=dy:self.pan(dx,dy))
    def select(self,event=None):
        self.o.select(self.selector.get());self.redraw()
    def pan(self,dx,dy):
        if self.o.key is None:return
        self.o.pan(dx,dy);self.redraw()
    def redraw(self):
        m=self.o.current();frame=self.o.frame()
        self.frame_sha256=sha256(frame.tobytes()).hexdigest()
        self.photo=ImageTk.PhotoImage(frame,master=self.root)
        self.canvas.configure(image=self.photo,text="",width=640,height=480)
        verdict="通行" if self.o.point() else "阻挡"
        self.status.configure(text=f"{self.o.key} · {m.width}×{m.height} · ({self.o.x},{self.o.y}) · 静态碰撞参考：{verdict} · 图像含后期兼容来源")

def observe(items,mapset,records,pngs,rows,*,smoke):
    require(all(not r["missing_pixels"] for r in rows),"both original visual scopes complete")
    o=VariantObserver(items,mapset,records,pngs);root=tk.Tk()
    try:
        app=VariantDesktop(root,o);root.update()
        require(o.key is None and app.selector.get()=="","initial default must remain absent")
        if not smoke:
            root.mainloop();return {"observation_closed":True}
        out=[]
        for key in sorted(items):
            app.selector.set(key);app.selector.event_generate("<<ComboboxSelected>>");root.update()
            m=o.current()
            require(o.key==key and m.payload_sha256==VARIANTS[key][1],"exact layout selection")
            require(app.photo.width()==640 and app.photo.height()==480,"real Tk viewport")
            o.pan(-m.width,-m.height);app.redraw();root.update()
            require((o.x,o.y)==(0,0),"lower bound")
            o.pan(m.width,m.height);app.redraw();root.update()
            require((o.x,o.y)==(m.width-1,m.height-1),"upper bound")
            app.pan(1,0);root.update()
            require((o.x,o.y)==(m.width-1,m.height-1),"edge clamp")
            out.append(dict(layout=key,geometry=[m.width,m.height],source_sha256=m.payload_sha256,
                camera_bounds_verified=True,static_collision_probe=o.point(),frame_sha256=app.frame_sha256))
        return dict(schema="stoneage.map-world.floor147-desktop-observation.r1",rows=out,
            actual_tk_event_loop=True,initial_default=None,formal_variant_selected=False,
            player_sessions_created=0,saves_written=0,new_active_edges=0)
    finally:root.destroy()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("server","residual-pack"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--smoke",action="store_true")
    a=p.parse_args(argv)
    items=load_variants(a.server)
    raw=(a.server/"mapset.txt").read_bytes()
    require(sha256(raw).hexdigest()==server_hashes()["mapset.txt"],"original mapset")
    mapset=parse_mapset_collision_profile(raw)
    with ResidualPrivateAssets(a.residual_pack) as pack:
        wanted=set()
        for key,m in items.items():
            layout,=(k for k,v in pack.layouts.items() if v["floor"]==147 and v["source_sha256"]==m.payload_sha256)
            aliases={v for plane in (m.tile_ids,m.object_ids) for v in plane if v>99}
            require(pack.layouts[layout]["geometry"]==[m.width,m.height] and set(pack.layouts[layout]["aliases"])==aliases,
                    "exact full explicit layout visual scope")
            wanted.update(aliases)
        records={k:pack.records[k] for k in wanted}
        pngs={k:pack.archive.read(f"tiles/{k}.png") for k in wanted}
        result=observe(items,mapset,records,pngs,[{"missing_pixels":[]} for _ in items],smoke=a.smoke)
        result["later_PC_fallback_aliases"]=sum(r["later_PC_fallback"] for r in records.values())
        result["original_renderer_verified"]=False
    if a.smoke:print(json.dumps(result,sort_keys=True))

if __name__=="__main__":main()
