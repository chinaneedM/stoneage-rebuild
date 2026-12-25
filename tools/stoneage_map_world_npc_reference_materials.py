"""Install the exact owner-local material for full optional NPC references.

Original client bytes stay private; PE files are inputs to the bounded
selector replay, never launched. Separate directory, no overwrite or saves.
"""
import argparse,json,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_bundle import default_bundle,resolve_bundle
from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
from tools.stoneage_map_world_portable_npc import extension_paths,start_args,archive_members,extract_exact,find_extractor,fingerprint,ordinary,require
from tools.stoneage_map_world_npc_full_visual_provision import DIRECTORY as FULL_VISUAL,validate_full
from tools.stoneage_map_world_owner_migrate import inventory
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_item06_mixed25_item_pixels import ASSETS
from tools.stoneage_preserved_pet_spr_r40 import EXPECTED as SPR
from tools.stoneage_character_npc_same_carrier_selector_instructions import PINS as CLIENT_PINS
from tools.stoneage_character_npc_static_direction_reference import BYTES,SHA
from tools.stoneage_character_npc_random_region_isolated_visual import REPORT_BYTES,REPORT_SHA
from tools.stoneage_character_npc_visual_layer import exact

DIRECTORY="npc-reference-materials"
ARCHIVE="NPC-reference-derived-inputs.zip"
CLIENT="stoneage2.5"
REPORTS={"npc-direction-independent-appearance.json":(BYTES,SHA),
         "npc-random-region-graphic.json":(REPORT_BYTES,REPORT_SHA)}
ORIGINALS={
    CLIENT+"/data/real_15.bin":ASSETS["real_15.bin"][:2],
    CLIENT+"/data/pal/Palet_1.sap":ASSETS["Palet_1.sap"][:2],
    CLIENT+"/data/spradrn_5.bin":SPR["spradrn_5.bin"],
    CLIENT+"/data/spr_4.bin":SPR["spr_4.bin"],
    CLIENT+"/sa_2903.exe":CLIENT_PINS["sa_2903.exe"][:2],
    CLIENT+"/sa_2903网通.exe":CLIENT_PINS["sa_2903网通.exe"][:2],
}
PINS={**ORIGINALS,**REPORTS}
DIRS={str(p.as_posix()) for n in PINS for p in Path(n).parents if str(p)!="."}

def report_input(path):
    ordinary(path)
    with zipfile.ZipFile(path) as z:
        require(len(z.infolist())==len(REPORTS) and set(z.namelist())==set(REPORTS),"exact reference report archive")
        out={}
        for n,pin in REPORTS.items():
            require(z.getinfo(n).file_size==pin[0],"exact report length")
            raw=z.read(n);exact(raw,*pin);out[n]=raw
        return out

def validate(root):
    root=Path(root);ordinary(root);require(root.is_dir(),"reference material directory")
    rows=inventory(root)
    require(set(rows)==set(PINS)|DIRS and all(rows[d] is None for d in DIRS),"exact reference material inventory")
    require(all(rows[n]==p for n,p in PINS.items()),"exact original reference material fingerprints")
    for n,p in REPORTS.items():exact((root/n).read_bytes(),*p)
    return root

def install(bundle,inputs=None,extractor=None):
    bundle=Path(bundle).resolve(strict=True);paths=resolve_bundle(bundle);exp=resolve_expansion_bundle(bundle)
    legacy=extension_paths(bundle)["npc_visual_pack"];validate_full(legacy,bundle/FULL_VISUAL)
    target=bundle/DIRECTORY
    if target.exists() or target.is_symlink():
        validate(target);return dict(reused=True,verified_files=len(PINS),save_modified=False,original_client_launched=False)
    reports=report_input(Path(inputs) if inputs is not None else bundle/ARCHIVE)
    carrier=exp["expansion_carrier"];qualify_carrier(carrier)
    seven=Path(extractor) if extractor else find_extractor();ordinary(seven)
    lock=bundle/".npc-reference-material-lock";lock.mkdir()
    try:
        rows=archive_members(seven,carrier)
        with TemporaryDirectory(prefix=".npc-reference-stage-",dir=bundle) as tmp:
            output=Path(tmp)/DIRECTORY;output.mkdir()
            for n,raw in reports.items():(output/n).write_bytes(raw)
            for n,pin in ORIGINALS.items():
                dest=output/n;dest.parent.mkdir(parents=True,exist_ok=True)
                extract_exact(seven,carrier,rows,"/"+n,pin,dest)
            validate(output)
            require(not target.exists() and not target.is_symlink(),"reference destination already exists")
            output.rename(target)
            try:validate(target)
            except BaseException:target.rename(output);raise
        return dict(reused=False,verified_files=len(PINS),save_modified=False,original_client_launched=False)
    finally:lock.rmdir()

def full_start_args(bundle):
    bundle=Path(bundle).resolve(strict=True)
    base=start_args(bundle);legacy=extension_paths(bundle)["npc_visual_pack"]
    full=validate_full(legacy,bundle/FULL_VISUAL);r=validate(bundle/DIRECTORY);client=r/CLIENT
    base[base.index("--npc-visual-pack")+1]=str(full)
    real=str(client/"data/real_15.bin");pal=str(client/"data/pal/Palet_1.sap")
    return [*base,"--npc-static-direction-report",str(r/"npc-direction-independent-appearance.json"),
            "--npc-static-direction-real",real,"--npc-static-direction-palette",pal,
            "--npc-random-reference-report",str(r/"npc-random-region-graphic.json"),
            "--npc-random-reference-real",real,"--npc-random-reference-palette",pal,
            "--npc-raw8-client",str(client),"--npc-raw8-spr-index",str(client/"data/spradrn_5.bin"),
            "--npc-raw8-spr",str(client/"data/spr_4.bin")]

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle());p.add_argument("--inputs",type=Path);p.add_argument("--extractor",type=Path)
    p.add_argument("--preflight",action="store_true")
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify --bundle")
    if a.preflight:
        args=full_start_args(a.bundle)
        print(json.dumps(dict(full_reference_args=args,actual_gameplay_verified=False),ensure_ascii=False))
    else:print(json.dumps(install(a.bundle,a.inputs,a.extractor),sort_keys=True))
    return 0
if __name__=="__main__":main()
