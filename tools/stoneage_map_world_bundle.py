"""Fixed owner-local map preview bundle layout, no network and no installers.

The runtime's source hashes and pixel readers remain the authority. This module
only removes manual path selection. All required data is sibling to the app.
"""
from pathlib import Path
import sys

REQUIRED_DIRS={
    "client_dat_dir":"runtime/client-map",
    "npc_dir":"runtime/npc",
    "server_map_root":"runtime/server-map",
}
REQUIRED_FILES={
    "setup":"runtime/setup.cf",
    "mapset":"runtime/mapset.txt",
    "client_adrn":"runtime/adrn_15.bin",
    "map09":"assets/map09.zip",
}
LEGACY_FILES={
    "village_exit_preview":"assets/village-exit.zip",
    "village1000_preview":"assets/village1000.zip",
    "village3000_preview":"assets/village3000.zip",
}
COMBINED_FILES={"village_all_preview":"assets/villages.zip"}
OPTIONAL_FILES={"actor_preview":"assets/actor.zip","classic_ui":"assets/classic-ui.zip",
                "npc_preview":"assets/npc-16207.png","shop_preview":"assets/first-shop.zip","world_gap_preview":"assets/world-gap.zip"}

def default_bundle():
    """A frozen executable lives alongside runtime/ and assets/."""
    return Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else None

def resolve_bundle(root):
    root=Path(root).resolve(strict=True)
    if not root.is_dir():raise ValueError("地图运行包不是目录")
    result={}
    missing=[]
    def add(key,name,kind,optional=False):
        p=root/name
        if optional and not p.exists() and not p.is_symlink():return
        if not (p.is_dir() if kind=="dir" else p.is_file()):
            missing.append(name)
            return
        if not p.resolve().is_relative_to(root):
            raise ValueError("地图资源路径超出运行包："+name)
        result[key]=p
    for key,name in REQUIRED_DIRS.items():add(key,name,"dir")
    for key,name in REQUIRED_FILES.items():add(key,name,"file")
    # One combined supplement for new bundles; old bundles stay usable.
    selected=COMBINED_FILES if (root/"assets/villages.zip").exists() else LEGACY_FILES
    for key,name in selected.items():add(key,name,"file")
    for key,name in OPTIONAL_FILES.items():add(key,name,"file",True)
    if missing:raise ValueError("地图运行包缺少资源："+", ".join(missing))
    for key in (*LEGACY_FILES,*COMBINED_FILES,*OPTIONAL_FILES):result.setdefault(key,None)
    return result
