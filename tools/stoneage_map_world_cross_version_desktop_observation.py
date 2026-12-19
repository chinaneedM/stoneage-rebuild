"""Explicit local observation desktop for ten version-qualified source maps.

Camera and collision probe are diagnostic coordinates, never player positions.
No save, game coordinator, native entry, warp, or default profile mutation.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk
from tools.stoneage_map_world_cross_version_region_observation import (
    CrossVersionObservationProvider,profile_for,WorldRegionRequest,placements,render)
from tools.stoneage_map_world_cross_version_ten_resource_screen import inspect,sample_centers
from tools.stoneage_map_world_inventory_audit import require

class Observer:
    def __init__(self,provider,images,offsets):
        self.provider=provider;self.images=images;self.offsets=offsets
        self.floors=tuple(sorted(provider.maps))
        require(bool(self.floors),"empty observation scope")
        self.select(self.floors[0])

    def select(self,floor):
        require(floor in self.floors,"unqualified observation map")
        w,h,planes,*_=self.provider.maps[floor]
        self.floor=floor
        self.profile=profile_for(floor)
        # Camera starts at a deterministic original-coordinate sample, not a birth.
        points=sample_centers(w,h,planes)
        self.x,self.y=min(points,key=lambda p:(abs(p[0]-w//2)+abs(p[1]-h//2),p))
        self.last_probe=None

    def pan(self,dx,dy):
        w,h,*_=self.provider.maps[self.floor]
        self.x=max(0,min(w-1,self.x+dx));self.y=max(0,min(h-1,self.y+dy))
        self.last_probe=None

    def probe(self,dx,dy):
        self.last_probe=self.provider.reference_step(self.profile,self.floor,self.x,self.y,dx,dy)
        return self.last_probe

    def frame(self):
        w,h,*_=self.provider.maps[self.floor]
        x,y=self.x,self.y
        region=self.provider.materialize_region(WorldRegionRequest(self.floor,max(0,x-4),max(0,y-4),
            min(w-1,x+4),min(h-1,y+4),self.profile)).payload
        ps=placements(region)
        records={a:dict(xoff=self.offsets[a][0],yoff=self.offsets[a][1]) for a in {p["image_key"] for p in ps}}
        return render(self.images,records,ps,False,True,False,
            [320-(x+y)*32,240-(y-x)*24],(640,480)),len(ps)

class ObservationDesktop:
    def __init__(self,root,observer):
        self.root=root;self.observer=observer
        root.title("石器时代 · 跨版本地图观察（非游戏存档）")
        root.resizable(False,False)
        bar=ttk.Frame(root);bar.pack(fill="x",padx=8,pady=6)
        ttk.Label(bar,text="地图编号").pack(side="left")
        self.selector=ttk.Combobox(bar,state="readonly",width=10,values=tuple(map(str,observer.floors)))
        self.selector.set(str(observer.floor));self.selector.pack(side="left",padx=8)
        self.selector.bind("<<ComboboxSelected>>",self.select)
        self.meta=ttk.Label(bar);self.meta.pack(side="left")
        self.image=tk.Label(root,bd=0);self.image.pack(padx=8)
        self.status=ttk.Label(root);self.status.pack(fill="x",padx=8,pady=4)
        row=ttk.Frame(root);row.pack(pady=6)
        for label,dx,dy in (("←",-1,0),("↑",0,-1),("↓",0,1),("→",1,0)):
            ttk.Button(row,text=label,width=5,command=lambda dx=dx,dy=dy:self.move(dx,dy)).pack(side="left")
        ttk.Button(row,text="检查右侧碰撞",command=self.probe).pack(side="left",padx=12)
        ttk.Label(root,text="方向键移动观察视角；不移动玩家、不传送、不存档。").pack(pady=(0,8))
        for key,dx,dy in (("Left",-1,0),("Up",0,-1),("Down",0,1),("Right",1,0)):
            root.bind("<"+key+">",lambda event,dx=dx,dy=dy:self.move(dx,dy))
        self.redraw()

    def select(self,event=None):
        self.observer.select(int(self.selector.get()));self.redraw()

    def move(self,dx,dy):
        self.observer.pan(dx,dy);self.redraw()

    def probe(self):
        self.observer.probe(1,0);self.redraw()

    def redraw(self):
        o=self.observer
        frame,count=o.frame()
        self.frame_sha256=sha256(frame.tobytes()).hexdigest()
        self.photo=ImageTk.PhotoImage(frame,master=self.root)
        self.image.configure(image=self.photo)
        w,h,*_=o.provider.maps[o.floor]
        source="TW8.5 同载体" if o.profile.startswith("tw85") else "2003-12 · TW8.5 图像兼容参考"
        self.meta.configure(text=f"{source}  {w}×{h}")
        probe="" if o.last_probe is None else (" · 右侧参考通行" if o.last_probe else " · 右侧参考阻挡")
        self.status.configure(text=f"观察坐标 ({o.x}, {o.y}) · 图像放置 {count} · 非原生碰撞{probe}")

def observe(maps,attrs,images,offsets,rows,*,smoke=False):
    provider=CrossVersionObservationProvider(maps,attrs)
    o=Observer(provider,images,offsets)
    root=tk.Tk()
    try:
        app=ObservationDesktop(root,o)
        root.update()
        if not smoke:
            root.mainloop()
            return {"observation_closed":True}
        out=[]
        for floor in o.floors:
            app.selector.set(str(floor))
            app.selector.event_generate("<<ComboboxSelected>>");root.update()
            require(o.floor==floor and app.photo.width()==640 and app.photo.height()==480,"desktop map selection")
            w,h,*_=provider.maps[floor]
            o.pan(-w,-h);app.redraw();root.update()
            require((o.x,o.y)==(0,0),"lower camera bound")
            app.move(1,0);root.update()
            require((o.x,o.y)==(min(1,w-1),0),"camera pan")
            app.probe();root.update()
            require(o.last_probe==provider.reference_step(o.profile,floor,o.x,o.y,1,0),"probe consistency")
            o.pan(w,h);app.redraw();root.update()
            require((o.x,o.y)==(w-1,h-1),"upper camera bound")
            app.move(1,0);root.update()
            require((o.x,o.y)==(w-1,h-1),"edge clamp")
            app.probe();root.update()
            require(o.last_probe is False,"boundary probe")
            out.append(dict(floor=floor,selected=True,viewport=[640,480],camera_bounds_verified=True,
                reference_probe_verified=True,frame_sha256=app.frame_sha256))
        return dict(schema="stoneage.map-world.cross-version-desktop-observation.r1",
            rows=out,observed_maps=len(out),actual_tk_event_loop=True,
            player_sessions_created=0,saves_written=0,new_active_edges=0,
            production_topology_changed=False,native_renderer_verified=False,native_collision_verified=False)
    finally:
        try:root.destroy()
        except tk.TclError:pass

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tw85",type=Path,required=True)
    for k in ("dec-root","dec-carrier"):p.add_argument("--"+k,type=Path)
    p.add_argument("--scope",choices=("all","tw85","dec2003"),default="tw85")
    p.add_argument("--smoke",action="store_true")
    a=p.parse_args(argv)
    result=inspect(a.tw85,a.dec_root,a.dec_carrier,scope=a.scope,
        observe=lambda maps,attrs,images,offsets,rows:observe(maps,attrs,images,offsets,rows,smoke=a.smoke))
    if a.smoke:print(json.dumps(result["runtime_reference"],sort_keys=True))
    return 0

if __name__=="__main__":raise SystemExit(main())
