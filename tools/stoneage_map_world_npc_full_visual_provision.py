"""Owner-local upgrade of the private NPC visual archive, without replacing R7.

Five exact derived reports are inputs, not original assets. Generate the full
1714-image pack from an already-owned carrier. Preserve the legacy pack,
tables, saves and existing directory. No downloads or original pixel upload.
"""
import argparse,json,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_portable_npc import (extension_paths,archive_members,extract_exact,find_extractor,
    fingerprint,ordinary,require)
from tools.stoneage_map_world_bundle import resolve_bundle,default_bundle
from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_item06_mixed25_item_pixels import ASSETS,portable_png_encoding
from tools.stoneage_character_npc_visual_layer import (NpcVisualPack,export,exact,SPAWN_BYTES,SPAWN_SHA,
    GRAPHICS_BYTES,GRAPHICS_SHA,GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA)

DIRECTORY="npc-reference-full"
INPUTS={"npc-spawn-report.json":(SPAWN_BYTES,SPAWN_SHA),
        "npc-graphics-report.json":(GRAPHICS_BYTES,GRAPHICS_SHA),
        "npc-generation-graphics.json":(GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA),
        "npc-template-graphics.json":(297915,"2c6dcb9baf1ceda973e5309763df6b92e70d5b3cf3ee94bfeba31e07176ba0ca"),
        "npc-template-placement.json":(91403,"af140588982f6fd9ab942e4f3e145cabcde4056ca45fdadd8e6a14732856be78")}
ARCHIVE="NPC-full-visual-derived-inputs.zip"

def report_input(path):
    ordinary(path)
    with zipfile.ZipFile(path) as z:
        require(len(z.infolist())==len(INPUTS) and set(z.namelist())==set(INPUTS),"complete exact full visual report inventory")
        result={}
        for n,(size,sha) in INPUTS.items():
            require(z.getinfo(n).file_size==size,"full visual derived extent")
            raw=z.read(n);exact(raw,size,sha);result[n]=raw
        return result

def validate_full(legacy,target):
    ordinary(target)
    require(target.is_dir() and {p.name for p in target.iterdir()}=={"visuals.zip"},"full visual directory inventory")
    path=target/"visuals.zip";ordinary(path)
    a=NpcVisualPack(legacy)
    try:
        b=NpcVisualPack(path)
        try:
            require(len(a.rows)==len(b.rows)==1784 and len(a.images)==1236 and len(b.images)==1714
                    and b.generation_graphics is not None and b.template_graphics is not None and b.template_placement is not None,
                    "exact legacy and full private visual scope")
            require(all(b.images.get(k)==v for k,v in a.images.items()),"all legacy image identities retained")
            for i in a.images:require(a.archive.read("images/"+i+".png")==b.archive.read("images/"+i+".png"),"old private image bytes retained")
            return path
        finally:b.close()
    finally:a.close()

def publish(legacy,target,reports,adrn,real,palette):
    legacy,target=Path(legacy),Path(target)
    ordinary(legacy);ordinary(target.parent)
    before=fingerprint(legacy)
    if target.exists() or target.is_symlink():
        path=validate_full(legacy,target)
        return dict(reused=True,legacy_unchanged=fingerprint(legacy)==before,full_private_images=1714,save_modified=False)
    require(set(reports)==set(INPUTS),"complete derived reports")
    for n,pin in INPUTS.items():exact(reports[n],*pin)
    lock=target.parent/".npc-full-visual-lock";lock.mkdir()
    try:
        with TemporaryDirectory(prefix=".npc-full-visual-stage-",dir=target.parent) as tmp:
            stage=Path(tmp);output=stage/DIRECTORY;output.mkdir()
            for n,raw in reports.items():(stage/n).write_bytes(raw)
            with portable_png_encoding():
                result=export(stage/"npc-spawn-report.json",stage/"npc-graphics-report.json",adrn,real,palette,output/"visuals.zip",
                    generation_graphics=stage/"npc-generation-graphics.json",template_graphics=stage/"npc-template-graphics.json",
                    template_placement=stage/"npc-template-placement.json")
            require(result==dict(visual_reference_rows=1784,floors=393,pngs_verified=1714),"exact full visual pack")
            validate_full(legacy,output)
            require(fingerprint(legacy)==before and not target.exists() and not target.is_symlink(),"legacy preserved, new destination only")
            output.rename(target)
            try:validate_full(legacy,target)
            except BaseException:
                target.rename(output);raise
        return dict(reused=False,legacy_unchanged=fingerprint(legacy)==before,full_private_images=1714,save_modified=False)
    finally:lock.rmdir()

def install(bundle,inputs=None,extractor=None):
    bundle=Path(bundle).resolve(strict=True);paths=resolve_bundle(bundle);exp=resolve_expansion_bundle(bundle)
    legacy=extension_paths(bundle)["npc_visual_pack"];target=bundle/DIRECTORY
    if target.exists() or target.is_symlink():
        return publish(legacy,target,{},None,None,None)
    reports=report_input(Path(inputs) if inputs is not None else bundle/ARCHIVE)
    carrier=exp["expansion_carrier"];qualify_carrier(carrier)
    seven=Path(extractor) if extractor else find_extractor();ordinary(seven)
    rows=archive_members(seven,carrier)
    with TemporaryDirectory(prefix="stoneage-npc-full-material-") as tmp:
        p=Path(tmp);real=p/"real_15.bin";palette=p/"Palet_1.sap"
        extract_exact(seven,carrier,rows,"/real_15.bin",ASSETS["real_15.bin"][:2],real)
        extract_exact(seven,carrier,rows,"/Palet_1.sap",ASSETS["Palet_1.sap"][:2],palette,multiple=True)
        return publish(legacy,target,reports,paths["client_adrn"],real,palette)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle());p.add_argument("--inputs",type=Path);p.add_argument("--extractor",type=Path)
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify --bundle")
    print(json.dumps(install(a.bundle,a.inputs,a.extractor),sort_keys=True));return 0
if __name__=="__main__":main()
