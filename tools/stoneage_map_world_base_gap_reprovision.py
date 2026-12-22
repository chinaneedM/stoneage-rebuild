"""Owner-local reconstruction of all 1536 accepted base-map gap images.

Use exact original sources, never the inaccessible historical private ZIP.
No network in owner mode; CI-only source reacquisition is explicit and emits
derived receipts, never the private archive.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_gap_assets import GapAssets, LATE_IDS, export, combine_private
from tools.stoneage_map_world_tw85_residual_pixels import export_private, pinned_refs
from tools.stoneage_map_world_inventory_audit import require

ROOT=Path(__file__).resolve().parents[1]

def inspect_complete(path):
    reader=GapAssets(path)
    try:
        require(len(reader.records)==1536 and LATE_IDS<=reader.records.keys(),
                "full base gap archive required")
        fingerprints=[]
        for key,row in sorted(reader.records.items()):
            reader.load(key)
            fingerprints.append([key,row["candidate_png_sha256"],row["indices_sha256"]])
        return dict(schema="stoneage.map-world.base-gap-reprovision.r1",
                    complete_gap_aliases=1536,strict_original_aliases=1528,
                    duplicate_equivalent_aliases=4,later_PC_visual_aliases=sorted(LATE_IDS),
                    member_identity_sha256=sha256(json.dumps(fingerprints,separators=(",",":")).encode()).hexdigest(),
                    all_member_png_and_indices_verified=True,
                    original_layout_changed=False,original_collision_changed=False,
                    full_1067_joint_private_acceptance=False,raw_assets_published=False)
    finally:
        reader.close()

def build_gap(adrn,real,palette,tw85,output,*,refs=None):
    output=Path(output).resolve()
    require(output!=ROOT and ROOT not in output.parents and not output.exists(),
            "new owner-local output outside repository required")
    require(output.parent.is_dir(),"output parent missing")
    # Stage beside the final destination; never delete or overwrite a pre-existing
    # owner archive even if a different process creates it after preflight.
    created=False
    try:
        with TemporaryDirectory(prefix=".base-gap-",dir=output.parent) as tmp:
            stage=Path(tmp); base=stage/"base.zip"; later=stage/"later.zip"; full=stage/"full.zip"
            export(Path(adrn),Path(real),Path(palette),base,include_equivalent=True)
            export_private(Path(tw85),later,pinned_refs() if refs is None else refs)
            combine_private(base,later,full)
            expected=inspect_complete(full)
            with output.open("xb") as target:
                created=True
                with full.open("rb") as source:shutil.copyfileobj(source,target)
            require(inspect_complete(output)==expected,"installed archive readback mismatch")
            return expected
    except BaseException:
        if created:output.unlink(missing_ok=True)
        raise

def ci_rebuild(adrn,real,palette):
    from tools.stoneage_map_world_tw85_residual_pixels import CARRIER, acquire_tw85
    with TemporaryDirectory(prefix="stoneage-base-gap-ci-") as tmp:
        work=Path(tmp)
        old=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        receipt=work/"acquisition.json"
        acquire_tw85(work,receipt)
        observed=json.loads(receipt.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        key=lambda rows:{r["path"]:(r["size"],r["sha256"]) for r in rows}
        require(len(old)==len(observed)==557 and key(old)==key(observed),"TW85 original identity")
        client=work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險"
        result=build_gap(adrn,real,palette,client,work/"world-gap.zip")
        result["tw85_557_original_files_rehashed"]=True
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("adrn","real","palette"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    p.add_argument("--output",type=Path)
    p.add_argument("--ci-rebuild",action="store_true")
    a=p.parse_args()
    if a.ci_rebuild:
        require(a.tw85_client_root is None and a.output is None,"CI derived-only mode")
        result=ci_rebuild(a.adrn,a.real,a.palette)
    else:
        require(a.tw85_client_root is not None and a.output is not None,"owner-local inputs and new output required")
        result=build_gap(a.adrn,a.real,a.palette,a.tw85_client_root,a.output)
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
