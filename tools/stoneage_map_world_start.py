"""Owner-local launcher: verified recovered25 inputs, private MAP09, no network.

Map-stage preview, not full gameplay: uses the existing creation-state model
and a provisional name, does not enable battle/quests or original player sprites.
Run from the repository with python -m tools.stoneage_map_world_start --help.
"""
from __future__ import annotations
import argparse
import os
from pathlib import Path
from types import MappingProxyType
import tkinter as tk
from tkinter import messagebox
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
from tools.stoneage_singleplayer_domain import PlayerState,PersistentPlayerState
from tools.stoneage_player_creation_model import build_creation_state
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_map_world_bundle import default_bundle,resolve_bundle,REQUIRED_DIRS,REQUIRED_FILES,LEGACY_FILES,COMBINED_FILES,OPTIONAL_FILES

ROOT=Path(__file__).resolve().parents[1]

def player_state(_ordinal):
    fields=build_creation_state(5,5,5,5,5,5,0,0)
    fields["name"]="地图运行参考"
    return PersistentPlayerState(character=PlayerState(MappingProxyType(fields)))

def default_saves():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home())/"StoneAgeWorld"/"map-reference-r1"

def make_facade(a):
    profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    stack=Recovered25LocalRuntimeStack.from_verified_bundle(
        profile=profile,player_state_factory=player_state,client_dat_dir=a.client_dat_dir,
        npc_dir=a.npc_dir,setup=a.setup,server_map_root=a.server_map_root,
        mapset_path=a.mapset,client_adrn_path=a.client_adrn)
    if stack.collision_router is None:
        raise ValueError("qualified collision route required")
    return LocalApplicationFacade(LocalRuntimeSessionCoordinator(
        stack=stack,persistence=LocalFilesystemPersistenceStore(a.saves)))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,help="complete owner-local runtime bundle; no manual paths")
    for option in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn","map09"):
        p.add_argument("--"+option,type=Path)
    p.add_argument("--actor-preview",type=Path,help="qualified private TW1 actor preview ZIP")
    p.add_argument("--village-exit-preview",type=Path,help="qualified partial village viewport supplement")
    p.add_argument("--village1000-preview",type=Path,help="qualified 1000 client-reference image supplement")
    p.add_argument("--village3000-preview",type=Path,help="qualified 3000 original image supplement")
    p.add_argument("--village-all-preview",type=Path,help="one complete four-village image supplement")
    p.add_argument("--saves",type=Path,default=default_saves())
    a=p.parse_args()
    root=tk.Tk();root.withdraw()
    viewport=None
    try:
        bundle=a.bundle or default_bundle()
        if bundle is not None:
            if any(getattr(a,k) is not None for k in (*REQUIRED_DIRS,*REQUIRED_FILES,*LEGACY_FILES,*COMBINED_FILES,*OPTIONAL_FILES)):
                raise ValueError("运行包模式不能同时指定独立资源路径")
            for k,v in resolve_bundle(bundle).items():setattr(a,k,v)
        else:
            mandatory=("client_dat_dir","npc_dir","setup","server_map_root","mapset","client_adrn","map09")
            if any(getattr(a,k) is None for k in mandatory):
                raise ValueError("请指定完整运行包 --bundle 或全部必要资源路径")
        viewport=SourceMapViewport(map09=a.map09,actor_preview=a.actor_preview,village_exit=a.village_exit_preview,village1000=a.village1000_preview,village3000=a.village3000_preview,village_all=a.village_all_preview,server_map_root=a.server_map_root)
        facade=make_facade(a)
        app=MapWorldDesktop(root,facade,viewport)
        root.deiconify()
        root.mainloop()
        return 0
    except Exception as exc:
        messagebox.showerror("石器时代 · 地图启动失败",str(exc),parent=root)
        return 2
    finally:
        if viewport is not None:viewport.close()
        try:root.destroy()
        except tk.TclError:pass

if __name__=="__main__":raise SystemExit(main())
