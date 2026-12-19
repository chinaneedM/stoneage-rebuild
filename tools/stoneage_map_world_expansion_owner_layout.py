"""Fixed private expansion resource folder for the existing owner-local game.

This module does not activate a runtime profile or change any save. Both packs
are verified together, the preserved carrier is checked before and after copy,
and an incomplete install is never exposed as an expansion directory.
"""
from pathlib import Path
import argparse
import json
import shutil
import tempfile
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge, open_bridge, replay
from tools.stoneage_map_world_bundle import resolve_bundle

ROOT=Path(__file__).resolve().parents[1]
EXPANSION_FILES={
    "expansion_carrier":"recovered25.rar",
    "expansion_first":"first-174.zip",
    "expansion_residual":"residual-69.zip",
}


def resolve_expansion_bundle(root):
    root=Path(root).resolve(strict=True)
    target=root/"expansion"
    require(target.is_dir() and not target.is_symlink() and target.resolve().is_relative_to(root),
            "expansion resource directory missing or outside owner bundle")
    paths={}
    for key,name in EXPANSION_FILES.items():
        p=target/name
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(target.resolve()),
                "missing or escaped expansion resource: "+name)
        paths[key]=p
    require(len({p.resolve() for p in paths.values()})==len(paths),"duplicate resource paths")
    return paths


def install_packs(root,carrier,first,residual,client,server):
    root=Path(root).resolve(strict=True)
    require(root.is_dir() and root!=ROOT and ROOT not in root.parents,"private output outside repository")
    target=root/"expansion"
    lock=root/".expansion-install-lock"
    require(not target.exists() and not target.is_symlink(),"existing expansion directory not overwritten")
    lock.mkdir()
    try:
        require(not target.exists() and not target.is_symlink(),"existing expansion directory not overwritten")
        qualify_carrier(Path(carrier))
        with tempfile.TemporaryDirectory(prefix=".expansion-stage-",dir=root) as tmp:
            stage=Path(tmp)/"expansion"
            stage.mkdir()
            for key,src in (("expansion_carrier",carrier),("expansion_first",first),("expansion_residual",residual)):
                shutil.copyfile(src,stage/EXPANSION_FILES[key])
            qualify_carrier(stage/EXPANSION_FILES["expansion_carrier"])
            with ExpansionAssetBridge(stage/EXPANSION_FILES["expansion_first"],
                                      stage/EXPANSION_FILES["expansion_residual"],client,server) as bridge:
                require(bridge.first.verify_all()==2893 and bridge.residual.verify_all()==5244,
                        "complete private index readback")
                result=replay(bridge)
            require(not target.exists() and not target.is_symlink(),"existing expansion directory not overwritten")
            stage.rename(target)
        resolve_expansion_bundle(root)
        return dict(schema="stoneage.map-world.expansion-owner-install.r1",
                    original_carrier_verified=True,private_packs_readback=True,
                    fixed_owner_layout=True,viewport=result,raw_assets_published=False)
    finally:
        lock.rmdir()


def install_from_local_sources(root,carrier,real,palette,tw85_client_root):
    require(tw85_client_root is not None and Path(tw85_client_root).is_dir(),
            "local TW85 original client required; no download in owner provisioning")
    paths=resolve_bundle(root)
    client,server,adrn=(paths[k] for k in ("client_dat_dir","server_map_root","client_adrn"))
    qualify_carrier(Path(carrier))
    # Rebuild privately from already-owned inputs; temporary generated zips
    # disappear only after installed copies pass their independent readback.
    with open_bridge(client,server,adrn,real,palette,tw85_client_root=tw85_client_root) as bridge:
        return install_packs(root,carrier,bridge.first.archive.filename,
                             bridge.residual.archive.filename,client,server)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","carrier","real","palette","tw85-client-root"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(install_from_local_sources(a.bundle,a.carrier,a.real,a.palette,a.tw85_client_root),sort_keys=True))
