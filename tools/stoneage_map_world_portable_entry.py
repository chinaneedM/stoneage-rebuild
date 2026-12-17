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

def verify_maps(argv):
    import argparse
    from datetime import datetime, timezone
    from uuid import uuid4
    from tools.stoneage_map_world_owner_visual_acceptance import run
    parser=argparse.ArgumentParser(description="Owner-local map image inventory and sampled visual acceptance")
    parser.add_argument("--bundle",type=Path,default=default_bundle())
    parser.add_argument("--output",type=Path)
    parser.add_argument("--floor",type=int,action="append")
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
    return run(bundle,output,a.floor)

def main():
    if sys.argv[1:2]==["--verify-maps"]:
        return verify_maps(sys.argv[2:])
    if sys.argv[1:2]==["--portable-selftest"]:
        if len(sys.argv)!=3:raise ValueError("selftest receipt path required")
        frozen_selftest(sys.argv[2]);return 0
    if sys.argv[1:2]==["--public-runtime-smoke"]:
        del sys.argv[1];runtime_smoke();return 0
    print("StoneAge Map R2 | 正在核验并加载地图运行数据，请等待程序窗口出现。",flush=True)
    return launch()

if __name__=="__main__":raise SystemExit(main())
