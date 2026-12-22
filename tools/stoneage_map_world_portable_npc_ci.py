"""Real Windows frozen NPC installation using exact original carrier, CI only.

Only the final code/derived reports enter dist. Temporary map path fixtures
do not constitute actual gameplay or map-pixel verification.
"""
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile
from tools.stoneage_map_world_portable_verify import acquire
from tools.stoneage_map_world_portable_npc import INPUTS,report_input,find_extractor,archive_members,extract_exact,INPUT_ARCHIVE,extension_paths
from tools.stoneage_item06_mixed25_item_pixels import ASSETS
from tools.stoneage_preserved_item_shop_r44 import EXPECTED
from tools.stoneage_map_world_bundle import REQUIRED_DIRS,REQUIRED_FILES,COMBINED_FILES

ROOT=Path(__file__).resolve().parents[1]
def main():
    if sys.platform!="win32":raise ValueError("Windows required")
    out=ROOT/"dist/StoneAgeMap"
    exe=out/"StoneAgeMap.exe"
    with TemporaryDirectory(prefix="stoneage-npc-frozen-") as tmp:
        work=Path(tmp);owner=work/"owner";owner.mkdir()
        carrier=acquire(work)
        seven=find_extractor();rows=archive_members(seven,carrier)
        for path in REQUIRED_DIRS.values():(owner/path).mkdir(parents=True)
        for path in (REQUIRED_FILES|COMBINED_FILES).values():
            p=owner/path;p.parent.mkdir(parents=True,exist_ok=True)
            if path in (REQUIRED_FILES["client_adrn"],REQUIRED_FILES["setup"]):continue
            p.write_bytes(b"unused map layout fixture")
        extract_exact(seven,carrier,rows,"/adrn_15.bin",ASSETS["adrn_15.bin"][:2],owner/REQUIRED_FILES["client_adrn"])
        extract_exact(seven,carrier,rows,"/gmsv/setup.cf",EXPECTED["setup.cf"],owner/REQUIRED_FILES["setup"])
        expansion=owner/"expansion";expansion.mkdir()
        shutil.move(carrier,expansion/"recovered25.rar")
        for name in ("first-174.zip","residual-69.zip"):(expansion/name).write_bytes(b"unused expansion layout fixture")
        receipt=work/"metadata.json"
        subprocess.run([str(exe),"--npc-metadata-selftest",str(receipt)],check=True,cwd=work,timeout=120)
        assert json.loads(receipt.read_bytes())==dict(frozen=True,npc_metadata_files=7,original_private_inputs_loaded=False)
        def invoke():
            p=subprocess.run([str(exe),"--install-npc","--bundle",str(owner),"--inputs",str(out/INPUT_ARCHIVE),"--extractor",str(seven)],
                             capture_output=True,encoding="utf-8",check=True,cwd=work,timeout=1800)
            return json.loads(p.stdout.splitlines()[-1])
        a=invoke();b=invoke()
        assert a["carrier_verified"] and a["private_extension_reopened"] and a["pngs"]==1236 and a["visuals"]==1784
        assert not a["reused"] and b["reused"] and b["pngs"]==1236 and not a["save_modified"]
        assert not (owner/".npc-install-lock").exists() and not list(owner.glob(".npc-stage-*"))
        assert not (owner/"saves").exists()
        assert not (out/"npc-extension").exists()
        result=dict(frozen_windows=True,actual_original_npc_install=True,private_images_verified=1236,
                    private_visual_source_rows=1784,original_tables=5,reopen_and_reuse=True,
                    actual_map_scene_verified=False,actual_npc_gameplay_verified=False,user_save_modified=False,
                    raw_assets_published=False)
        (out/"npc-install-frozen-receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
        print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
