"""Offline incremental NPC installation for an existing R5 owner directory.

Original files are read from the already-owned, exact expansion carrier;
only selected data members are streamed, never executed. All new persistent
files live in npc-extension; existing resources and saves are not changed.
"""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from tools.stoneage_map_world_bundle import default_bundle,resolve_bundle
from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
from tools.stoneage_map_world_owner_migrate import ordinary
from tools.stoneage_private_scene_source_r2 import qualify_carrier
from tools.stoneage_character_npc_visual_layer import NpcVisualPack,export,exact,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_shop_reference import ACTIVITY_BYTES,ACTIVITY_SHA
from tools.stoneage_character_npc_enemy_reference import catalogue
from tools.stoneage_preserved_item_shop_r44 import EXPECTED
from tools.stoneage_preserved_pet_skill_r45 import EXPECTED as SKILL_EXPECTED,skill_config
from tools.stoneage_item06_mixed25_item_pixels import ASSETS,portable_png_encoding

INPUTS={"npc-spawn-report.json":(SPAWN_BYTES,SPAWN_SHA),
        "npc-graphics-report.json":(GRAPHICS_BYTES,GRAPHICS_SHA),
        "npc-activity-catalogue.json":(ACTIVITY_BYTES,ACTIVITY_SHA)}
TABLES=("enemy.txt","enemy2.txt","enemybase.txt","enemybase2.txt")
SKILL_TABLE="petskill.txt"
SKILL_PIN=SKILL_EXPECTED["data/petskill.txt"]
INPUT_ARCHIVE="NPC-derived-inputs.zip"
DIRECTORY="npc-extension"
ROOT=Path(__file__).resolve().parents[1]

def require(ok,why):
    if not ok:raise ValueError(why)

def fingerprint(path):
    ordinary(path)
    with Path(path).open("rb") as f:return Path(path).stat().st_size,file_digest(f,"sha256").hexdigest()

def report_input(path):
    ordinary(path)
    with zipfile.ZipFile(path) as z:
        require(len(z.infolist())==3 and set(z.namelist())==set(INPUTS),"NPC derived input inventory")
        out={}
        for name,(size,digest) in INPUTS.items():
            require(z.getinfo(name).file_size==size,"NPC derived input extent")
            raw=z.read(name);exact(raw,size,digest);out[name]=raw
        return out

def table_pins():
    c=catalogue()
    return {n:(c["original_table_byte_custody"][n]["raw_size"],c["original_table_byte_custody"][n]["sha256"]) for n in TABLES}

def extension_paths(root):
    root=Path(root).resolve(strict=True)
    d=root/DIRECTORY;ordinary(d)
    require(d.is_dir() and d.resolve().is_relative_to(root),"NPC extension directory")
    files={"npc_visual_pack":d/"visuals.zip","npc_shop_catalogue":d/"npc-activity-catalogue.json",
           "npc_shop_itemset":d/"itemset.txt","npc_enemy_data":d}
    for p in [*files.values(),*(d/n for n in TABLES)]:
        ordinary(p)
        require(p.resolve().is_relative_to(d),"NPC extension path escaped")
    require(fingerprint(files["npc_shop_catalogue"])==INPUTS["npc-activity-catalogue.json"],"activity report identity")
    require(fingerprint(files["npc_shop_itemset"])==EXPECTED["data/itemset.txt"],"item table identity")
    for n,pin in table_pins().items():require(fingerprint(d/n)==pin,"enemy table identity: "+n)
    skill=d/SKILL_TABLE
    if skill.exists() or skill.is_symlink():
        require(fingerprint(skill)==SKILL_PIN,"original pet skill table identity")
    return files

def start_args(root):
    root=Path(root).resolve(strict=True);resolve_bundle(root);resolve_expansion_bundle(root)
    p=extension_paths(root)
    return ["--bundle",str(root),"--expansion-1067","--npc-live-reference","--npc-fixed-reference",
            "--npc-visual-pack",str(p["npc_visual_pack"]),"--npc-shop-itemset",str(p["npc_shop_itemset"]),
            "--npc-shop-catalogue",str(p["npc_shop_catalogue"]),"--npc-enemy-data",str(p["npc_enemy_data"])]

def find_extractor():
    candidates=[shutil.which("7z")]
    if sys.platform=="win32":
        candidates.extend(str(Path(os.environ.get(k,default))/"7-Zip/7z.exe") for k,default in
                          (("ProgramFiles",r"C:\Program Files"),("ProgramFiles(x86)",r"C:\Program Files (x86)")))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():return Path(candidate)
    raise ValueError("需要本机7-Zip用于读取已有RAR；请安装官方7-Zip后重试。不下载游戏资源。")

def archive_members(seven,carrier):
    p=subprocess.run([str(seven),"l","-slt","-ba","-sccUTF-8",str(carrier)],capture_output=True,check=True,timeout=120)
    rows=[]
    for block in p.stdout.decode("utf-8","strict").replace("\r\n","\n").split("\n\n"):
        fields=dict(line.split(" = ",1) for line in block.splitlines() if " = " in line)
        if fields.get("Folder")=="+" or "Path" not in fields or "Size" not in fields:continue
        name=fields["Path"]
        require("\0" not in name and "\n" not in name,"original member name")
        rows.append((name,int(fields["Size"])))
    require(0<len(rows)<=20000 and len({n for n,_ in rows})==len(rows),"bounded exact carrier member inventory")
    return rows

def matching(rows,suffix,size):
    suffix=suffix.casefold()
    return [name for name,n in rows if n==size and name.replace("\\","/").casefold().endswith(suffix)]

def extract_exact(seven,carrier,rows,suffix,pin,target,*,multiple=False):
    size,digest=pin
    candidates=matching(rows,suffix,size)
    require(1<=len(candidates)<=20 and (multiple or len(candidates)==1),"missing or ambiguous original member: "+suffix)
    for name in candidates:
        with target.open("xb") as out:
            subprocess.run([str(seven),"x","-so","-spd","-y",str(carrier),name],
                           stdout=out,stderr=subprocess.PIPE,check=True,timeout=900)
        if fingerprint(target)==pin:return
        target.unlink()
    raise ValueError("original member hash mismatch: "+suffix)

def upgrade_skill_table(bundle,paths,expansion,*,extractor=None):
    """Add one missing exact original table; never overwrite a present file."""
    target=bundle/DIRECTORY/SKILL_TABLE
    if target.exists() or target.is_symlink():
        require(fingerprint(target)==SKILL_PIN,"original pet skill table identity")
        return False
    carrier=expansion["expansion_carrier"];qualify_carrier(carrier)
    require(fingerprint(paths["setup"])==SKILL_EXPECTED["setup.cf"],"original skill setup identity")
    skill_config(paths["setup"].read_bytes())
    seven=Path(extractor) if extractor is not None else find_extractor()
    ordinary(seven)
    lock=bundle/".npc-install-lock";lock.mkdir()
    try:
        if target.exists() or target.is_symlink():
            require(fingerprint(target)==SKILL_PIN,"original pet skill table identity")
            return False
        rows=archive_members(seven,carrier)
        with TemporaryDirectory(prefix=".npc-skill-stage-",dir=bundle) as tmp:
            staged=Path(tmp)/SKILL_TABLE
            extract_exact(seven,carrier,rows,"/gmsv/data/"+SKILL_TABLE,SKILL_PIN,staged)
            # The hard link creates an exact file atomically and refuses to
            # replace an existing destination. Both paths share one volume.
            os.link(staged,target)
            require(fingerprint(target)==SKILL_PIN,"installed pet skill table readback")
        return True
    finally:lock.rmdir()

def install(bundle,*,inputs=None,extractor=None):
    bundle=Path(bundle);ordinary(bundle);bundle=bundle.resolve(strict=True)
    paths=resolve_bundle(bundle)
    expansion=resolve_expansion_bundle(bundle)
    target=bundle/DIRECTORY
    if target.exists() or target.is_symlink():
        p=extension_paths(bundle);pack=NpcVisualPack(p["npc_visual_pack"])
        try:
            upgraded=upgrade_skill_table(bundle,paths,expansion,extractor=extractor)
            return dict(schema="stoneage.character-npc.owner-increment.r1",reused=True,visuals=len(pack.rows),pngs=len(pack.images),
                        skill_table_added=upgraded,skill_table_verified=True,save_modified=False)
        finally:pack.close()
    report=report_input(Path(inputs) if inputs is not None else bundle/INPUT_ARCHIVE)
    carrier=expansion["expansion_carrier"];qualify_carrier(carrier)
    require(fingerprint(paths["setup"])==EXPECTED["setup.cf"],"R5 original setup identity")
    skill_config(paths["setup"].read_bytes())
    require(fingerprint(paths["client_adrn"])==ASSETS["adrn_15.bin"][:2],"R5 original ADRN identity")
    seven=Path(extractor) if extractor is not None else find_extractor()
    ordinary(seven)
    lock=bundle/".npc-install-lock";lock.mkdir()
    try:
        rows=archive_members(seven,carrier)
        with TemporaryDirectory(prefix=".npc-stage-",dir=bundle) as tmp:
            stage=Path(tmp);output=stage/DIRECTORY;output.mkdir()
            for name,data in report.items():(stage/name).write_bytes(data)
            for name,pin in {"real_15.bin":ASSETS["real_15.bin"][:2],"Palet_1.sap":ASSETS["Palet_1.sap"][:2]}.items():
                extract_exact(seven,carrier,rows,"/"+name,pin,stage/name,multiple=name=="Palet_1.sap")
            for name,pin in {"itemset.txt":EXPECTED["data/itemset.txt"],**table_pins(),SKILL_TABLE:SKILL_PIN}.items():
                extract_exact(seven,carrier,rows,"/gmsv/data/"+name,pin,output/name)
            with portable_png_encoding():
                result=export(stage/"npc-spawn-report.json",stage/"npc-graphics-report.json",
                              paths["client_adrn"],stage/"real_15.bin",stage/"Palet_1.sap",output/"visuals.zip")
            require(result=={"visual_reference_rows":1784,"floors":393,"pngs_verified":1236},"private NPC visual generation")
            (output/"npc-activity-catalogue.json").write_bytes(report["npc-activity-catalogue.json"])
            require(not target.exists() and not target.is_symlink(),"NPC destination already exists")
            output.rename(target)
            try:
                p=extension_paths(bundle);pack=NpcVisualPack(p["npc_visual_pack"])
                try:require(len(pack.rows)==1784 and len(pack.images)==1236,"installed NPC visual readback")
                finally:pack.close()
            except BaseException:
                target.rename(output);raise
        return dict(schema="stoneage.character-npc.owner-increment.r1",reused=False,visuals=1784,pngs=1236,
                    original_tables=6,skill_table_added=True,skill_table_verified=True,carrier_verified=True,private_extension_reopened=True,
                    save_modified=False,raw_assets_published=False)
    finally:lock.rmdir()

def metadata_files():
    from tools.stoneage_character_npc_world_census import PINS,read
    from tools.stoneage_character_npc_exchange_reference import CATALOGUE as EXCHANGE,frozen_catalogue
    from tools.stoneage_map_world_regional_transport_frontier import WARP,pinned_json
    from tools.stoneage_character_npc_enemy_reference import CATALOGUE as ENEMY
    for k in PINS:read(k)
    frozen_catalogue();pinned_json(WARP);catalogue()
    return {"research/recovered/"+k for k in (*PINS,EXCHANGE,ENEMY,WARP.name)}

def install_main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle())
    p.add_argument("--inputs",type=Path);p.add_argument("--extractor",type=Path)
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify --bundle")
    print(json.dumps(install(a.bundle,inputs=a.inputs,extractor=a.extractor),sort_keys=True))
    return 0

def frozen_selftest(receipt):
    require(getattr(sys,"frozen",False),"frozen application required")
    paths=metadata_files()
    result=dict(frozen=True,npc_metadata_files=len(paths),original_private_inputs_loaded=False)
    Path(receipt).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
