"""One-off code + tracked derived metadata source pack for local joint testing.

Trace actual public real-start and visual metadata initialization. Never include
runtime inputs or private archives. Only bytes from exact tracked Git paths.
"""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    output=Path(sys.argv[1]).resolve()
    if output.is_relative_to(ROOT):raise ValueError("output must be outside repository")
    output.mkdir(parents=True,exist_ok=False)
    tracked={os.fsdecode(x) for x in subprocess.check_output(
        ["git","ls-files","-z"],cwd=ROOT).split(b"\0") if x}
    accessed=set()
    def hook(event,args):
        if event!="open" or not args or not isinstance(args[0],(str,bytes,os.PathLike)):return
        try:
            p=Path(os.fsdecode(args[0]))
            if not p.is_absolute():p=Path.cwd()/p
            # No filesystem read in the audit hook.
            rel=Path(os.path.abspath(p)).relative_to(ROOT).as_posix()
            if rel in tracked:accessed.add(rel)
        except (ValueError,TypeError,OSError):pass
    sys.addaudithook(hook)
    sys.argv=["stoneage_map_world_real_start_smoke",*sys.argv[2:]]
    runpy.run_module("tools.stoneage_map_world_real_start_smoke",run_name="__main__")
    # The public run omits private archives; explicitly capture the two public
    # metadata initialization paths used by the graphical source reader.
    from tools.stoneage_map_world_viewport import pinned,ready_names,META
    pins=pinned()
    ready=ready_names(json.loads(META.read_bytes()))
    assert pins and ready
    selected=accessed|{p for p in tracked if (p.startswith("tools/") and p.endswith(".py")) or p.startswith("game/")}
    selected.discard("tools/stoneage_map_world_source_pack_trace.py")
    # git archive obtains only committed bytes (not runner state / source assets).
    archive=output/"map-world-source.zip"
    proc=subprocess.run(["git","archive","--format=zip","--output",str(archive),"HEAD","--",*sorted(selected)],cwd=ROOT,check=True)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert {n for n in z.namelist() if not n.endswith("/")}==selected
    with archive.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
    report=dict(schema="stoneage.map-world.public-source-pack.r1",source_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                bytes=archive.stat().st_size,sha256=digest,tracked_file_count=len(selected),
                accessed_tracked_files=sorted(accessed),raw_runtime_inputs_included=False,
                private_pixels_included=False,complete_desktop_joint_acceptance=False)
    (output/"source-pack-receipt.json").write_text(json.dumps(report,sort_keys=True))
    print(json.dumps({k:v for k,v in report.items() if k!="accessed_tracked_files"},sort_keys=True))

if __name__=="__main__":main()
