"""One owner-local offline map resource installation. No network or save migration."""
import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_bundle import default_bundle, resolve_bundle
from tools.stoneage_map_world_owner_migrate import ordinary
from tools.stoneage_map_world_owner_encount import select_owner_encount, read_owner_encount
from tools.stoneage_map_world_owner_provision import configure_output, generation_metadata
from tools.stoneage_map_world_base_gap_reprovision import build_gap, inspect_complete
from tools.stoneage_map_world_gap_assets import LATE_REPORT, late_visual_records
from tools.stoneage_map_world_expansion_owner_layout import install_packs, resolve_expansion_bundle
from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge, open_bridge, replay
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding

def compact_refs():
    # The full repair/native join was independently re-run in #1179.
    # Reuse the exact qualified four rows for local generation rather than
    # shipping 100 MB of metadata. Source graphics, RD, PNG, index and context
    # checks remain unchanged in export_private and combine_private.
    receipt=json.loads(LATE_REPORT.read_bytes())
    records=late_visual_records(receipt)
    rows={}
    for row in receipt["audit"]["rows"]:
        c=row["candidates"][0]
        rows[row["alias"]]=[{**c,"native_index":c["index"]}]
    require(rows.keys()==records.keys(),"late compact reference extent")
    return rows

def expansion_check(root,client,server):
    paths=resolve_expansion_bundle(root)
    qualify_carrier(paths["expansion_carrier"])
    with ExpansionAssetBridge(paths["expansion_first"],paths["expansion_residual"],client,server) as bridge:
        require(bridge.first.verify_all()==2893 and bridge.residual.verify_all()==5244,"complete expansion image readback")
        return replay(bridge)

def provision(bundle,carrier,real,palette,tw85,*,encount=None):
    require(all(p is not None for p in (bundle,carrier,real,palette,tw85)),"complete owner-local originals required")
    bundle=Path(bundle)
    ordinary(bundle)
    bundle=bundle.resolve(strict=True)
    paths=resolve_bundle(bundle)
    asset=bundle/"assets";ordinary(asset)
    gap=asset/"world-gap.zip";exp=bundle/"expansion"
    carrier,real,palette,tw85=map(Path,(carrier,real,palette,tw85))
    for p in (carrier,real,palette,tw85,tw85/"data",tw85/"data/pal",tw85/"map",
              tw85/"data/adrn_158.bin",tw85/"data/real_158.bin",tw85/"data/pal/PALET_1.SAP",tw85/"map/100.dat",tw85/"map/200.dat"):
        ordinary(p)
    generation_metadata()
    qualify_carrier(carrier)
    client,server,adrn=(paths[k] for k in ("client_dat_dir","server_map_root","client_adrn"))
    lock=bundle/".expansion-install-lock"
    lock.mkdir()
    try:
        encounter_target,encounter_raw=select_owner_encount(server,encount)
        have_gap=gap.exists() or gap.is_symlink()
        have_exp=exp.exists() or exp.is_symlink()
        if have_gap:ordinary(gap)
        if have_exp:ordinary(exp)
        base=inspect_complete(gap) if have_gap else None
        extended=expansion_check(bundle,client,server) if have_exp else None
        with TemporaryDirectory(prefix=".full-map-stage-",dir=bundle) as tmp, portable_png_encoding():
            stage=Path(tmp)
            if not have_gap:
                base=build_gap(adrn,real,palette,tw85,stage/"world-gap.zip",refs=compact_refs())
            if not have_exp:
                with open_bridge(client,server,adrn,real,palette,tw85_client_root=tw85) as bridge:
                    install_packs(stage,carrier,bridge.first.archive.filename,bridge.residual.archive.filename,client,server)
                extended=expansion_check(stage,client,server)
            # Do not expose either newly generated group before both passed.
            gap_created=False;exp_moved=False;encounter_created=False
            try:
                if encounter_raw is not None:
                    with encounter_target.open("xb") as target:
                        encounter_created=True
                        target.write(encounter_raw)
                    require(read_owner_encount(encounter_target)==encounter_raw,"installed encounter identity")
                if not have_gap:
                    with gap.open("xb") as target:
                        gap_created=True
                        with (stage/"world-gap.zip").open("rb") as source:shutil.copyfileobj(source,target)
                    require(inspect_complete(gap)==base,"installed base gap readback")
                if not have_exp:
                    require(not exp.exists() and not exp.is_symlink(),"existing expansion directory not overwritten")
                    (stage/"expansion").rename(exp)
                    exp_moved=True
                    require(expansion_check(bundle,client,server)==extended,"installed expansion readback")
            except BaseException:
                if exp_moved:exp.rename(stage/"expansion")
                if gap_created:gap.unlink()
                if encounter_created:encounter_target.unlink()
                raise
        return dict(schema="stoneage.map-world.full-offline-provision.r1",
                    base_gap=base,expansion=extended,
                    reused_complete_base_gap=have_gap,reused_complete_expansion=have_exp,
                    base_gap_installed=True,expansion_installed=True,original_encounter_verified=True,save_modified=False,
                    full_1067_joint_private_acceptance=False,raw_assets_published=False)
    finally:
        lock.rmdir()

def main(argv=None):
    import sys
    configure_output(sys.stdout)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle())
    for name in ("carrier","real","palette","tw85-client-root","encount"):p.add_argument("--"+name,type=Path)
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify --bundle")
    vals=(a.carrier,a.real,a.palette,a.tw85_client_root)
    if not any(v is not None for v in vals):
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk();root.withdraw()
        try:
            vals=[]
            for title in ("选择已拥有的2.5原始RAR","选择2.5 real_15.bin","选择2.5 Palet_1.sap"):
                v=filedialog.askopenfilename(title=title,parent=root)
                if not v:return 0
                vals.append(Path(v))
            v=filedialog.askdirectory(title="选择已解压的完整台湾8.5客户端（含map目录）",parent=root)
            if not v:return 0
            vals.append(Path(v))
            target=resolve_bundle(a.bundle)["server_map_root"].parent/"encount.txt"
            if not target.exists():
                v=filedialog.askopenfilename(title="选择原始2.5服务端 data/encount.txt",parent=root)
                if not v:return 0
                a.encount=Path(v)
        finally:root.destroy()
    print(json.dumps(provision(a.bundle,*vals,encount=a.encount),sort_keys=True),flush=True)
    print("基础补图及扩展资源已核验。可运行 VerifyExpandedMaps.cmd 进行联合验收。",flush=True)
    return 0
