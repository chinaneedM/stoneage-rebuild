"""Windows portable map reference entry, code and derived metadata only."""
from pathlib import Path
import json
import sys
import tempfile
from threading import get_ident
import tkinter as tk
from PIL import Image, ImageTk
from tools.stoneage_map_world_start import load_with_status, main as launch
from tools.stoneage_map_world_real_start_smoke import main as runtime_smoke
from tools.stoneage_map_world_viewport import pinned,ready_names,META
from tools.stoneage_map_world_bundle import (
    default_bundle,resolve_bundle,REQUIRED_DIRS,REQUIRED_FILES,COMBINED_FILES,
)

def frozen_selftest(receipt):
    assert getattr(sys,"frozen",False)
    assert default_bundle()==Path(sys.executable).resolve().parent
    root=tk.Tk()
    try:
        worker, maps, ready = load_with_status(root, lambda: (
            get_ident(), len(pinned()), len(ready_names(json.loads(META.read_bytes())))))
        assert worker != get_ident() and maps == 955 and ready == 691
        assert not root.winfo_children()
        canvas=tk.Canvas(root,width=32,height=32)
        canvas.pack()
        im=ImageTk.PhotoImage(Image.new("RGBA",(32,32),"red"),master=root)
        canvas.create_image(0,0,anchor="nw",image=im)
        root.update_idletasks();root.update()
        assert im.width()==32 and im.height()==32
    finally:root.destroy()
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        for name in REQUIRED_DIRS.values():(p/name).mkdir(parents=True)
        for name in (REQUIRED_FILES|COMBINED_FILES).values():
            target=p/name;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(b"layout fixture only")
        assert resolve_bundle(p)["village_all_preview"]==p.resolve()/"assets/villages.zip"
    result=dict(frozen=True,actual_tk=True,background_metadata_verified=True,
                pillow=True,public_map_pins=maps,public_source_ready_floors=ready,
                bundle_layout_verified=True,
                private_pixels_loaded=False,original_client_executed=False)
    Path(receipt).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")

def frozen_expansion_selftest(receipt):
    assert getattr(sys,"frozen",False)
    from types import SimpleNamespace
    from tools.stoneage_map_world_expansion_desktop_metadata import (
        expansion_metadata, connected_metadata, admission_metadata,
    )
    from tools.stoneage_map_world_preserved_admission import evidence
    from tools.stoneage_map_world_floor40_first_ingress import qualified_rows
    from tools.stoneage_map_world_947_stack_candidate import load_candidate_data, load_five
    from tools.stoneage_map_world_1067_stack_candidate import load_client_candidates
    from tools.stoneage_map_world_1000_stack_candidate import load_server_rows
    from tools.stoneage_map_world_expansion_owner_layout import EXPANSION_FILES
    from tools.stoneage_map_world_start import resolve_expansion_arguments
    rows=expansion_metadata()
    connected=connected_metadata()
    admissions=admission_metadata()
    _, corridors=evidence()
    assert len(admissions)==8 and len(corridors)==42
    assert len(connected)==3 and len(qualified_rows())==2
    selected,_,_=load_candidate_data()
    five,_=load_five()
    residual,_,_=load_client_candidates()
    server=load_server_rows(include_mixed=True)
    assert len(selected)==121 and len(five)==5 and len(residual)==50 and len(server)==65
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/"expansion").mkdir()
        for name in EXPANSION_FILES.values():
            (p/"expansion"/name).write_bytes(b"layout fixture only")
        a=SimpleNamespace(expansion_1067=True,expansion_carrier=None,expansion_first=None,expansion_residual=None)
        resolve_expansion_arguments(a,p)
        assert all(getattr(a,k)==p.resolve()/"expansion"/v for k,v in EXPANSION_FILES.items())
    result=dict(frozen=True,metadata_files=len(rows),metadata_bytes=sum(r["bytes"] for r in rows.values()),
                candidate_DAT=len(selected)+len(five)+len(residual),candidate_LS2MAP=len(server),
                fixed_expansion_paths=True,connected_metadata_files=len(connected),qualified_ingress_records=2,
                admission_metadata_files=len(admissions),admission_metadata_bytes=sum(r["bytes"] for r in admissions.values()),
                preserved_corridor_records=len(corridors),
                private_pixels_loaded=False,actual_expanded_gui=False)
    Path(receipt).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")


def frozen_observation_selftest(receipt):
    assert getattr(sys,"frozen",False)
    from tools.stoneage_map_world_observation_metadata import observation_metadata
    from tools.stoneage_map_world_observation_menu import observation_args,SOURCES
    from tools.stoneage_map_world_cross_version_ten_resource_screen import RECEIPT,PINS
    from tools.stoneage_map_world_cross_version_region_observation import CrossVersionObservationProvider
    from tools.stoneage_map_world_cross_version_desktop_observation import Observer
    from tools.stoneage_map_world_floor147_desktop_observation import VariantObserver
    from tools.stoneage_tw10_hit_map_model import load_taiwan_v10_collision_profile
    from tools.stoneage_map_world_inventory_audit import ci_result,server_hashes
    from tools.stoneage_map_world_residual_private_assets import ROOT as SOURCE_ROOT
    from types import SimpleNamespace
    from tools.stoneage_map_world_residual_observation import load_index,load_names
    assert len(observation_metadata())==4 and len(load_index())==226
    names=load_names()
    assert names[104]["name"]=="元神宮|0" and names[600]["name"] is None
    rec=json.loads(RECEIPT.read_bytes())
    assert {r["numeric_token"]:(r["sha256"],r["geometry"]) for r in rec["result"]["rows"]}==PINS
    profile=load_taiwan_v10_collision_profile(SOURCE_ROOT/"research/recovered/tw10-resource-metadata/COLLISION-ATTR-R1.tsv.gz")
    assert len(profile.by_map_number)>0
    assert "mapset.txt" in server_hashes()
    assert ci_result("SOURCE-CENSUS")["union_ids"]==1068
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name in {n for v in SOURCES.values() for n in v}:
            q=root/name
            if name.endswith((".exe",".zip",".rar")):
                q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b"fixture only")
            else:q.mkdir(parents=True,exist_ok=True)
        assert observation_args(root,"tw85")[2:]==["--scope","tw85"]
        assert observation_args(root,"dec2003")[2:4]==["--scope","dec2003"]
        assert observation_args(root,"147")[0]=="--server"
        assert observation_args(root,"residual226")==["--bundle",str(root.resolve())]
        (root/"expansion/first-174.zip").unlink()
        try:observation_args(root,"residual226")
        except ValueError:pass
        else:raise AssertionError("missing residual observation pack admitted")
    provider=CrossVersionObservationProvider({1214:(2,1,[(0,0),(0,0),(0,1)],set(),set())},{},pins={1214:("fixture",[2,1])})
    o=Observer(provider,{},{});o.pan(-20,-20)
    assert not o.probe(1,0) and o.frame()[0].size==(640,480)
    v=VariantObserver({"extra/147":SimpleNamespace(width=30,height=30),"family/147":SimpleNamespace(width=180,height=180)},None,{},{})
    assert v.key is None
    v.select("extra/147");v.pan(500,500);assert (v.x,v.y)==(29,29)
    result=dict(frozen=True,observation_metadata_files=4,source_map_tokens=10,residual_map_tokens=226,residual_exact_names=56,
        explicit_147_variants=2,fixed_owner_paths=True,reference_camera_fixture=True,
        private_pixels_loaded=False,actual_observation_gui=False)
    Path(receipt).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")

def verify_maps(argv):
    import argparse
    from datetime import datetime, timezone
    from uuid import uuid4
    from tools.stoneage_map_world_owner_visual_acceptance import run
    parser=argparse.ArgumentParser(description="Owner-local map image inventory and sampled visual acceptance")
    parser.add_argument("--bundle",type=Path,default=default_bundle())
    parser.add_argument("--output",type=Path)
    parser.add_argument("--floor",type=int,action="append")
    parser.add_argument("--expansion-1067",action="store_true",help="verify the explicit isolated 1067-map runtime")
    a=parser.parse_args(argv)
    if a.bundle is None:parser.error("specify --bundle when running from source")
    bundle=a.bundle.resolve(strict=True)
    if a.output is None:
        reports=bundle/"reports"
        reports.mkdir(exist_ok=True)
        if not reports.resolve().is_relative_to(bundle):
            raise ValueError("report directory escapes owner bundle")
        stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        output=reports/f"map-visual-{stamp}-{uuid4().hex[:8]}.json"
    else:
        output=a.output
    print("Map acceptance report:",output,flush=True)
    return run(bundle,output,a.floor,expansion_1067=True) if a.expansion_1067 else run(bundle,output,a.floor)

def frozen_migration_selftest(receipt):
    import subprocess
    from tools.stoneage_map_world_expansion_owner_layout import EXPANSION_FILES
    assert getattr(sys,"frozen",False)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        old=root/"old";new=root/"new"
        old.mkdir();new.mkdir()
        for name in REQUIRED_DIRS.values():(old/name).mkdir(parents=True)
        for name in (REQUIRED_FILES|COMBINED_FILES).values():
            p=old/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(name.encode())
        (old/"expansion").mkdir()
        for name in EXPANSION_FILES.values():(old/"expansion"/name).write_bytes(name.encode())
        (old/"save.dat").write_bytes(b"fixture save")
        (new/"StoneAgeMap.exe").write_bytes(b"fixture executable")
        (new/"_internal").mkdir()
        args=[sys.executable,"--import-owner-resources","--source",str(old),"--bundle",str(new)]
        proc=subprocess.run(args,capture_output=True,text=True,encoding="utf-8",check=True,timeout=90)
        r=json.loads(proc.stdout)
        assert r["copy_sha256_verified"] and r["expansion_paths_present"] and not r["save_migrated"]
        assert not (new/"save.dat").exists() and (old/"save.dat").read_bytes()==b"fixture save"
        assert (new/"runtime/setup.cf").read_bytes()==(old/"runtime/setup.cf").read_bytes()
        assert subprocess.run(args,capture_output=True,timeout=90).returncode!=0
    Path(receipt).write_text(json.dumps(dict(frozen=True,migration_cli=True,copy_sha256_verified=True,
        expansion_paths_verified=True,save_excluded=True,overwrite_rejected=True,private_resources_loaded=False),
        sort_keys=True),encoding="utf-8")


def main():
    if sys.argv[1:2]==["--install-npc-complete"]:
        from tools.stoneage_map_world_npc_complete_install import main as install_complete
        return install_complete(sys.argv[2:])
    if sys.argv[1:2]==["--npc-full-joint-runtime-selftest"]:
        if not getattr(sys,"frozen",False):raise ValueError("frozen application required")
        from tools.stoneage_character_npc_unified_reference import main as joint
        from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding
        import faulthandler
        faulthandler.enable()
        print("NPC_JOINT: frozen entry",flush=True)
        del sys.argv[1]
        with portable_png_encoding():
            joint()
        return 0
    if sys.argv[1:2]==["--npc-full-desktop-selftest"]:
        if len(sys.argv)!=3:raise ValueError("receipt path required")
        from tools.stoneage_map_world_npc_full_desktop import frozen_selftest as check
        check(sys.argv[2]);return 0
    if sys.argv[1:2]==["--quest-metadata-selftest"]:
        if len(sys.argv)!=3:raise ValueError("receipt path required")
        from tools.stoneage_quest_portable_metadata import frozen_selftest as quest_check
        quest_check(sys.argv[2]);return 0
    if sys.argv[1:2]==["--quest-private-joint-selftest"]:
        if not getattr(sys,"frozen",False):raise ValueError("frozen application required")
        from tools.stoneage_quest_exchange_joint_smoke import main as quest_joint
        from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding
        del sys.argv[1]
        with portable_png_encoding():
            quest_joint()
        return 0
    if sys.argv[1:2]==["--quiz-private-joint-selftest"]:
        from tools.stoneage_quest_quiz_private_acceptance import main as quiz_private
        from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding
        with portable_png_encoding():
            quiz_private(sys.argv[2:])
        return 0
    if sys.argv[1:2]==["--quiz-metadata-selftest"]:
        if len(sys.argv)!=3:raise ValueError("receipt path required")
        from tools.stoneage_quest_quiz_portable import frozen_selftest as quiz_check
        quiz_check(sys.argv[2]);return 0
    if sys.argv[1:2]==["--install-quiz-questions"]:
        if len(sys.argv)!=2:raise ValueError("fixed owner-local quiz install")
        from tools.stoneage_quest_quiz_owner_inputs import install_question
        print(json.dumps(install_question(default_bundle()),sort_keys=True));return 0
    if sys.argv[1:2]==["--start-quest-quiz-candidate"]:
        if len(sys.argv)!=2:raise ValueError("fixed owner-local quiz candidate entry")
        from tools.stoneage_quest_quiz_portable import owner_start_args
        sys.argv[1:]=owner_start_args(default_bundle())
        return launch()
    if sys.argv[1:2]==["--start-quest-combined"]:
        if len(sys.argv)!=2:raise ValueError("fixed owner-local quest entry")
        from tools.stoneage_quest_portable_metadata import owner_start_args
        sys.argv[1:]=owner_start_args(default_bundle())
        return launch()
    if sys.argv[1:2]==["--start-npc-full"]:
        if len(sys.argv)!=2:raise ValueError("fixed owner-local entry")
        from tools.stoneage_map_world_npc_reference_materials import full_start_args
        sys.argv[1:]=full_start_args(default_bundle())
        return launch()
    if sys.argv[1:2]==["--install-npc-reference-materials"]:
        from tools.stoneage_map_world_npc_reference_materials import main as install_materials
        return install_materials(sys.argv[2:])
    if sys.argv[1:2]==["--install-npc-full-visuals"]:
        from tools.stoneage_map_world_npc_full_visual_provision import main as install_full
        return install_full(sys.argv[2:])
    if sys.argv[1:2]==["--npc-metadata-selftest"]:
        if len(sys.argv)!=3:raise ValueError("receipt path required")
        from tools.stoneage_map_world_portable_npc import frozen_selftest as check
        check(sys.argv[2]);return 0
    if sys.argv[1:2]==["--install-npc"]:
        from tools.stoneage_map_world_portable_npc import install_main
        return install_main(sys.argv[2:])
    if sys.argv[1:2]==["--start-npc"]:
        if len(sys.argv)!=2:raise ValueError("fixed owner-local entry")
        from tools.stoneage_map_world_portable_npc import start_args
        sys.argv[1:]=start_args(default_bundle())
        return launch()
    if sys.argv[1:2]==["--installed-expansion-selftest"]:
        if len(sys.argv)!=4:raise ValueError("bundle and receipt required")
        assert getattr(sys,"frozen",False)
        from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
        from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge
        from tools.stoneage_private_scene_source_r2 import qualify_carrier
        from tools.stoneage_map_world_residual_observation import batch
        bundle=Path(sys.argv[2]);paths=resolve_bundle(bundle);expansion=resolve_expansion_bundle(bundle)
        qualify_carrier(expansion["expansion_carrier"])
        with ExpansionAssetBridge(expansion["expansion_first"],expansion["expansion_residual"],
                                  paths["client_dat_dir"],paths["server_map_root"]) as bridge:
            result=batch(bridge,gui_smoke=True)
        Path(sys.argv[3]).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
        return 0
    if sys.argv[1:2]==["--provision-expansion-selftest"]:
        from tools.stoneage_map_world_owner_provision import metadata_selftest
        if len(sys.argv)!=3:raise ValueError("selftest receipt path required")
        assert getattr(sys,"frozen",False)
        Path(sys.argv[2]).write_text(json.dumps(metadata_selftest(),sort_keys=True),encoding="utf-8")
        return 0
    if sys.argv[1:2]==["--provision-full-maps"]:
        from tools.stoneage_map_world_full_provision import main as provision_full
        return provision_full(sys.argv[2:])
    if sys.argv[1:2]==["--provision-expansion"]:
        from tools.stoneage_map_world_owner_provision import main as provision
        return provision(sys.argv[2:])
    if sys.argv[1:2]==["--migration-selftest"]:
        if len(sys.argv)!=3:raise ValueError("selftest receipt path required")
        frozen_migration_selftest(sys.argv[2]);return 0
    if sys.argv[1:2]==["--import-owner-resources"]:
        from tools.stoneage_map_world_owner_migrate import main as migrate
        return migrate(sys.argv[2:])
    if sys.argv[1:2]==["--observation-selftest"]:
        if len(sys.argv)!=3:raise ValueError("selftest receipt path required")
        frozen_observation_selftest(sys.argv[2]);return 0
    if sys.argv[1:2]==["--verify-maps"]:
        return verify_maps(sys.argv[2:])
    if sys.argv[1:2]==["--expansion-selftest"]:
        if len(sys.argv)!=3:raise ValueError("selftest receipt path required")
        frozen_expansion_selftest(sys.argv[2]);return 0
    if sys.argv[1:2]==["--portable-selftest"]:
        if len(sys.argv)!=3:raise ValueError("selftest receipt path required")
        frozen_selftest(sys.argv[2]);return 0
    if sys.argv[1:2]==["--public-runtime-smoke"]:
        del sys.argv[1];runtime_smoke();return 0
    print("StoneAge Map R2 | 正在核验并加载地图运行数据，请等待程序窗口出现。",flush=True)
    return launch()

if __name__=="__main__":raise SystemExit(main())
