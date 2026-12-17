"""Owner-local launcher: verified recovered25 inputs, private MAP09, no network.

Map-stage preview, not full gameplay: uses the existing creation-state model
and a provisional name, does not enable battle/quests or original player sprites.
Run from the repository with python -m tools.stoneage_map_world_start --help.
"""
from __future__ import annotations
import argparse
from concurrent.futures import Future
import os
from pathlib import Path
from threading import Thread
from time import monotonic
from types import MappingProxyType
import tkinter as tk
from tkinter import messagebox, ttk
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
from tools.stoneage_singleplayer_domain import PlayerState,PersistentPlayerState
from tools.stoneage_player_creation_model import build_creation_state
from tools.stoneage_map_world_initial_stone import load_initial_stone
from tools.stoneage_map_world_shop import load_first_shop
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_village_npc_reference import load_village_npc_references, load_village_npc_occupancy
from tools.stoneage_map_world_bundle import default_bundle,resolve_bundle,REQUIRED_DIRS,REQUIRED_FILES,LEGACY_FILES,COMBINED_FILES,OPTIONAL_FILES

ROOT=Path(__file__).resolve().parents[1]

def player_state(_ordinal, *, initial_stone):
    fields=build_creation_state(5,5,5,5,5,5,0,0)
    fields["name"]="地图运行参考"
    if type(initial_stone) is not int or initial_stone<=0:
        raise ValueError("verified initial Stone required for new reference character")
    fields["gold"]=initial_stone
    # New reference character, never retroactively fill missing legacy fields.
    fields["transmigrations"]=0
    return PersistentPlayerState(character=PlayerState(MappingProxyType(fields)))

def default_saves():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home())/"StoneAgeWorld"/"map-reference-r1"

def make_facade(a):
    profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    if getattr(a,"priority_ingress",False):
        from tools.stoneage_map_world_priority_gate import extend_profile
        profile=extend_profile(profile)
    initial_stone=load_initial_stone(a.setup)
    stack=Recovered25LocalRuntimeStack.from_verified_bundle(
        profile=profile,player_state_factory=lambda ordinal: player_state(ordinal,initial_stone=initial_stone),
        client_dat_dir=a.client_dat_dir,
        npc_dir=a.npc_dir,setup=a.setup,server_map_root=a.server_map_root,
        mapset_path=a.mapset,client_adrn_path=a.client_adrn)
    if stack.collision_router is None:
        raise ValueError("qualified collision route required")
    refs=load_village_npc_references(a.npc_dir)
    objects=load_village_npc_occupancy(a.npc_dir,refs,stack.npc_initial_occupancy.overability_profile)
    return LocalApplicationFacade(LocalRuntimeSessionCoordinator(
        stack=stack,persistence=LocalFilesystemPersistenceStore(a.saves)),
        initial_reference_objects=objects)


def desktop_sources(a):
    """Check source data in the existing worker. Tk images stay on the UI thread."""
    return (make_facade(a), load_village_npc_references(a.npc_dir),
            load_first_shop(a.npc_dir, a.client_dat_dir, private_pack=a.shop_preview))


def load_with_status(root, build):
    """Keep the one Tk window live while checking the local runtime inputs."""
    result = Future()
    finished = tk.BooleanVar(master=root, value=False)
    panel = ttk.Frame(root, padding=24)
    panel.pack()
    root.title("石器时代 · 正在启动")
    ttk.Label(panel, text="正在核验本地地图与通行数据，可能需要几分钟。").pack()
    clock = ttk.Label(panel, text="已用时 0 秒")
    clock.pack(pady=10)
    bar = ttk.Progressbar(panel, mode="indeterminate", length=300)
    bar.pack()
    bar.start(30)
    cancelled = False

    def cancel():
        nonlocal cancelled
        cancelled = True
        finished.set(True)

    def run():
        # Never access Tk, display assets or write progress from this thread.
        try:
            result.set_result(build())
        except BaseException as exc:
            result.set_exception(exc)

    def poll():
        nonlocal timer
        if result.done():
            finished.set(True)
        else:
            clock.configure(text=f"已用时 {int(monotonic() - start)} 秒")
            timer = root.after(200, poll)

    ttk.Button(panel, text="退出启动", command=cancel).pack(pady=(12,0))
    root.protocol("WM_DELETE_WINDOW", cancel)
    root.deiconify()
    start = monotonic()
    timer = root.after(0, poll)
    try:
        Thread(target=run, name="world-input-check", daemon=True).start()
        root.wait_variable(finished)
    finally:
        root.after_cancel(timer)
        bar.stop()
        panel.destroy()
        root.protocol("WM_DELETE_WINDOW", "")
    return None if cancelled else result.result()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,help="complete owner-local runtime bundle; no manual paths")
    for option in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn","map09"):
        p.add_argument("--"+option,type=Path)
    p.add_argument("--actor-preview",type=Path,help="qualified private TW1 actor preview ZIP")
    p.add_argument("--classic-ui",type=Path,help="qualified private TW1 classic UI ZIP")
    p.add_argument("--shop-preview",type=Path,help="optional owner-local SCENE14 shop archive")
    p.add_argument("--npc-preview",type=Path,help="qualified private TW1 NPC static image")
    p.add_argument("--village-exit-preview",type=Path,help="qualified partial village viewport supplement")
    p.add_argument("--village1000-preview",type=Path,help="qualified 1000 client-reference image supplement")
    p.add_argument("--village3000-preview",type=Path,help="qualified 3000 original image supplement")
    p.add_argument("--village-all-preview",type=Path,help="one complete four-village image supplement")
    p.add_argument("--world-gap-preview",type=Path,help="optional exact world gap image supplement")
    p.add_argument("--saves",type=Path,default=default_saves())
    p.add_argument("--priority-ingress",action=argparse.BooleanOptionalAction,default=True,
                   help="enable two exact source-qualified level-only dialogue routes (default on)")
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
        viewport=SourceMapViewport(map09=a.map09,actor_preview=a.actor_preview,village_exit=a.village_exit_preview,village1000=a.village1000_preview,village3000=a.village3000_preview,village_all=a.village_all_preview,server_map_root=a.server_map_root,world_gap=a.world_gap_preview,client_dat_dir=a.client_dat_dir)
        sources=load_with_status(root, lambda: desktop_sources(a))
        if sources is None:
            return 0
        facade, npc_references, shop = sources
        app=MapWorldDesktop(root,facade,viewport,classic_ui=a.classic_ui,
                            npc_references=npc_references,npc_preview=a.npc_preview,shop=shop)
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
