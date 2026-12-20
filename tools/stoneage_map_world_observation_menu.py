"""Single explicit launcher for read-only cross-version map observations.

Owner-local sources only. No network acquisition, extraction, installer
execution, player session, save or game topology mutation.
"""
from pathlib import Path
import argparse
import tkinter as tk
from tkinter import ttk,messagebox
from tools.stoneage_map_world_bundle import default_bundle

SOURCES={
    "tw85":("observations/tw85-client",),
    "dec2003":("observations/tw85-client","observations/dec2003-map","observations/dec2003-map.exe"),
    "147":("runtime/server-map","expansion/residual-69.zip"),
    "residual226":("runtime/client-map","runtime/server-map","expansion/recovered25.rar",
                   "expansion/first-174.zip","expansion/residual-69.zip"),
}

def observation_args(bundle,mode):
    root=Path(bundle).resolve(strict=True)
    if mode not in SOURCES:raise ValueError("unknown observation mode")
    paths=[]
    for name in SOURCES[mode]:
        p=root/name
        file=name.endswith((".exe",".zip",".rar"))
        if not (p.is_file() if file else p.is_dir()) or not p.resolve().is_relative_to(root):
            raise ValueError("缺少本地原始资源或路径越界："+name)
        paths.append(str(p))
    if mode=="residual226":return ["--bundle",str(root)]
    if mode=="147":return ["--server",paths[0],"--residual-pack",paths[1]]
    args=["--tw85",paths[0],"--scope",mode]
    if mode=="dec2003":args+=["--dec-root",paths[1],"--dec-carrier",paths[2]]
    return args

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle())
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify owner-local --bundle")
    from tools.stoneage_map_world_observation_metadata import observation_metadata
    observation_metadata()
    selected=None
    root=tk.Tk()
    root.title("石器时代 · 地图观察")
    root.resizable(False,False)
    ttk.Label(root,text="跨版本地图观察 · 不创建玩家或存档").pack(padx=18,pady=12)
    def choose(mode):
        nonlocal selected
        try:args=observation_args(a.bundle,mode)
        except ValueError as exc:
            messagebox.showerror("地图观察",str(exc),parent=root);return
        selected=(mode,args);root.quit()
    for label,mode in (("台湾8.5 · 7张地图","tw85"),("2003年12月 · 3张地图","dec2003"),("147号 · 两份原始布局","147"),("扩展地图 · 226层","residual226")):
        ttk.Button(root,text=label,command=lambda m=mode:choose(m)).pack(fill="x",padx=18,pady=4)
    ttk.Button(root,text="退出",command=root.quit).pack(pady=10)
    root.protocol("WM_DELETE_WINDOW",root.quit)
    try:root.mainloop()
    finally:root.destroy()
    if selected is None:return 0
    mode,args=selected
    if mode=="residual226":
        from tools.stoneage_map_world_residual_observation import main as launch
    elif mode=="147":
        from tools.stoneage_map_world_floor147_desktop_observation import main as launch
    else:
        from tools.stoneage_map_world_cross_version_desktop_observation import main as launch
    return launch(args) or 0
