"""Read-only map browser for the 226 residual expansion floors.

Reuse the existing verified asset bridge. Camera selection is not player
movement. No save, NPC creation, warp dispatch, or network acquisition.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned

INDEX = ROOT / "STONEAGE-MAP-WORLD-RESIDUAL-226-OBSERVATION-INDEX-20261220.json"
INDEX_BLOB = "52228a3b37e0c17ab024f741c168315862c0801c"


def load_index():
    data = json.loads(pinned(INDEX, INDEX_BLOB))
    rows = {r["floor"]: r for r in data["rows"]}
    require(len(rows) == len(data["rows"]) == 226 and not data["actual_arrivals"]
            and data["new_active_edges"] == 0, "residual observation scope")
    return rows


def load_names():
    data = json.loads(pinned(ROOT / "STONEAGE-MAP-WORLD-RESIDUAL-IDENTITY-CI-20261220.json", "13e19548057033bb6bc9be0f107f276c4983a5a1"))["result"]
    rows = {r["floor"]: r for r in data["rows"]}
    require(len(rows) == len(data["rows"]) == 226 and set(rows) == set(load_index())
            and data["counts"] == {"EXACT_LAYOUT_NAME":56,"NO_EXACT_LAYOUT_NAME":170}
            and not data["actual_arrivals"] and data["new_active_edges"] == 0,
            "residual name receipt scope")
    require(sum(r["name_status"]=="EXACT_LAYOUT_NAME" and bool(r["name"]) for r in rows.values())==56
            and all(r["name"] is None for r in rows.values() if r["name_status"]!="EXACT_LAYOUT_NAME"),
            "residual name status")
    return rows


def observation_labels(bridge, rows, names):
    labels = {}
    for floor in sorted(rows):
        r = names[floor]
        key = bridge.layout_key(floor)
        require(r["layout"]==key and r["payload_sha256"]==bridge.layouts[key]["source_sha256"],
                "name layout identity")
        labels[floor] = str(floor) + (" · "+r["name"] if r["name"] else "")
    return labels


def initial_camera(bridge,key,w,h):
    """Prefer the original center unless its viewport contains no graphic IDs.

    The fallback is a camera coordinate only, not an entry or walkable point.
    Use the same >99 graphic ID boundary as the existing viewport renderer.
    """
    x,y=w//2,h//2
    region=bridge.original_region(key,max(0,x-8),max(0,y-8),min(w-1,x+8),min(h-1,y+8))
    if any(v>99 for v in region.tile_ids+region.object_ids):
        return x,y
    ow,oh,t,p,_=bridge.original(key)
    require((ow,oh)==(w,h),"camera original geometry drift")
    candidates=(i for i,(a,b) in enumerate(zip(t,p)) if a>99 or b>99)
    chosen=min(candidates,key=lambda i:((i%w-x)**2+(i//w-y)**2,i),default=None)
    return (x,y) if chosen is None else (chosen%w,chosen//w)


class Observer:
    def __init__(self, bridge, rows):
        self.bridge, self.rows = bridge, rows
        require(all(bridge.has_floor(f) for f in rows), "missing observation map")
        self.floor = None
        self.key = None

    def select(self, floor, *, prefer_visible=True):
        require(floor in self.rows, "map outside observation scope")
        key = self.bridge.layout_key(floor)
        w, h = self.bridge.layouts[key]["geometry"]
        require(w > 0 and h > 0, "invalid map geometry")
        self.floor, self.key = floor, key
        self.w, self.h = w, h
        self.x, self.y = w // 2, h // 2
        if prefer_visible:
            self.x, self.y = initial_camera(self.bridge,key,w,h)

    def pan(self, dx, dy):
        require(self.key is not None, "select a map first")
        self.x = max(0, min(self.w - 1, self.x + dx))
        self.y = max(0, min(self.h - 1, self.y + dy))

    def frame(self):
        require(self.key is not None, "select a map first")
        rect = (max(0,self.x-8),max(0,self.y-8),
                min(self.w-1,self.x+8),min(self.h-1,self.y+8))
        payload = self.bridge.original_region(self.key,*rect)
        require(payload.floor_id == self.floor, "observation floor drift")
        # A floor's runtime collision provider and its visual layout can differ.
        # In particular 5580 uses server collision but original client DAT visuals.
        layout = self.bridge.layouts[self.key]
        visual_server = layout["source_kind"] == "LS2MAP"
        require(layout["source_kind"] in ("DAT","LS2MAP")
                and visual_server == layout["event_plane_absent"]
                and (payload.event_ids is None) == visual_server,
                f"observation plane scope: {self.floor} {self.key}")
        collision_source = self.rows[self.floor]["source_kind"]
        require(collision_source in ("RECOVERED25_SERVER_COLLISION",
                                     "RECOVERED25_CLIENT_HITMAP_RECONSTRUCTION"),
                "unknown collision provenance")
        image, meta = self.bridge.render_region(payload,self.x,self.y,
                                                size=(640,480),explicit_layout=self.key)
        require(image.size == (640,480), "observation viewport dimensions")
        return image, dict(meta, visual_source=layout["source_kind"],
                           collision_source=collision_source,
                           event_plane_absent=visual_server)


class Desktop:
    def __init__(self, root, observer):
        import tkinter as tk
        from tkinter import ttk
        self.root, self.o = root, observer
        root.title("石器时代 · 扩展地图观察")
        bar = ttk.Frame(root)
        bar.pack(padx=8,pady=8)
        ttk.Label(bar,text="地图编号 / 原名").pack(side="left")
        self.labels = observation_labels(observer.bridge,observer.rows,load_names())
        self.floors = tuple(self.labels)
        self.selector = ttk.Combobox(bar,state="readonly",
                                    values=tuple(self.labels.values()),width=32)
        self.selector.pack(side="left",padx=6)
        self.selector.bind("<<ComboboxSelected>>",self.select)
        self.canvas = tk.Label(root,text="请选择地图",width=60,height=12)
        self.canvas.pack()
        self.status = ttk.Label(root,text="仅观察 · 不创建玩家或存档")
        self.status.pack(pady=6)
        for key,dx,dy in (("Left",-1,0),("Right",1,0),("Up",0,-1),("Down",0,1)):
            root.bind("<"+key+">",lambda event,dx=dx,dy=dy:self.pan(dx,dy))

    def select(self,event=None):
        index = self.selector.current()
        require(0 <= index < len(self.floors), "invalid observation selection")
        self.o.select(self.floors[index])
        self.redraw()

    def pan(self,dx,dy):
        if self.o.key is None:
            return
        self.o.pan(dx,dy)
        self.redraw()

    def redraw(self):
        from PIL import ImageTk
        image, meta = self.o.frame()
        self.photo = ImageTk.PhotoImage(image,master=self.root)
        self.canvas.configure(image=self.photo,text="",width=640,height=480)
        self.status.configure(text=f"{self.labels[self.o.floor]} · {self.o.w}×{self.o.h} · "
                              f"({self.o.x},{self.o.y}) · {self.o.key} · "
                              f"碰撞：{'服务器' if meta['collision_source']=='RECOVERED25_SERVER_COLLISION' else '客户端'}")


def batch(bridge, *, gui_smoke=False):
    rows = load_index()
    observer = Observer(bridge, rows)
    result = []
    for floor in sorted(rows):
        observer.select(floor,prefer_visible=False)
        image, meta = observer.frame()
        result.append(dict(floor=floor,layout=observer.key,geometry=[observer.w,observer.h],
                           center=[observer.x,observer.y],frame_sha256=sha256(image.tobytes()).hexdigest(),
                           payload_sha256=meta["payload_sha256"],drawn_positions=meta["drawn_positions"],
                           visual_source=meta["visual_source"],collision_source=meta["collision_source"],
                           event_plane_absent=meta["event_plane_absent"]))
    from collections import Counter
    source_pairs = Counter((r["collision_source"],r["visual_source"]) for r in result)
    require(source_pairs == {("RECOVERED25_CLIENT_HITMAP_RECONSTRUCTION","DAT"):170,
                             ("RECOVERED25_SERVER_COLLISION","LS2MAP"):55,
                             ("RECOVERED25_SERVER_COLLISION","DAT"):1}, "visual/collision scope")
    require([r["floor"] for r in result if r["collision_source"]=="RECOVERED25_SERVER_COLLISION"
             and r["visual_source"]=="DAT"]==[5580],"mixed-source map identity")
    preferred = []
    for row in result:
        if row['drawn_positions']:
            continue
        observer.select(row['floor'])
        image, meta = observer.frame()
        require(meta['drawn_positions']>0, 'map has no drawable observation fallback')
        preferred.append(dict(floor=row['floor'],camera=[observer.x,observer.y],
                              frame_sha256=sha256(image.tobytes()).hexdigest(),
                              drawn_positions=meta['drawn_positions']))
    require([r['floor'] for r in preferred]==[704,5576,8007], 'empty center scope drift')
    samples = []
    if gui_smoke:
        import tkinter as tk
        root = tk.Tk()
        try:
            app = Desktop(root,observer)
            root.update()
            require(app.selector.get()=="","no default selection")
            # Both source families, using actual installed resources.
            for f in (min(r["floor"] for r in result if r["collision_source"]=="RECOVERED25_CLIENT_HITMAP_RECONSTRUCTION"),
                      min(r["floor"] for r in result if r["visual_source"]=="LS2MAP"), 5580,704):
                app.selector.current(app.floors.index(f))
                require(app.selector.get()==app.labels[f],"source name display")
                if f==104:
                    require(app.selector.get()=="104 · 元神宮|0","exact original name display")
                if f==600:
                    require(app.selector.get()=="600","unresolved name must remain numeric")
                app.selector.event_generate("<<ComboboxSelected>>")
                root.update()
                require(observer.floor==f and app.photo.width()==640 and app.photo.height()==480,
                        "real Tk observation selection")
                if f==704:
                    _,meta=observer.frame()
                    require(meta['drawn_positions']>0,'visible initial camera')
                app.pan(-observer.w,-observer.h)
                root.update()
                require((observer.x,observer.y)==(0,0),"lower camera bound")
                app.pan(observer.w,observer.h)
                root.update()
                require((observer.x,observer.y)==(observer.w-1,observer.h-1),"upper camera bound")
                samples.append(f)
        finally:
            root.destroy()
    return dict(schema="stoneage.map-world.residual-observation.r1",frames=result,
                frame_count=len(result),preferred_camera_fallbacks=preferred,tk_samples=samples,windows_gui_verified=False,
                player_created=False,save_created=False,new_active_edges=0,actual_arrivals=[])


def main(argv=None):
    from tools.stoneage_map_world_bundle import default_bundle, resolve_bundle
    from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
    from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge
    from tools.stoneage_private_scene_source_r2 import qualify_carrier
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle())
    a = p.parse_args(argv)
    if a.bundle is None:
        p.error("specify owner-local --bundle")
    paths, expansion = resolve_bundle(a.bundle), resolve_expansion_bundle(a.bundle)
    qualify_carrier(expansion["expansion_carrier"])
    with ExpansionAssetBridge(expansion["expansion_first"],expansion["expansion_residual"],
                              paths["client_dat_dir"],paths["server_map_root"]) as bridge:
        import tkinter as tk
        root = tk.Tk()
        try:
            app = Desktop(root,Observer(bridge,load_index()))
            root.mainloop()
        finally:
            root.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
