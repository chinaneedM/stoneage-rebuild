"""Explicit offline expansion provisioning using already-owned PC sources only."""
import argparse
import json
import sys
from pathlib import Path
from hashlib import sha1, file_digest
from tools.stoneage_map_world_bundle import default_bundle, resolve_bundle
from tools.stoneage_map_world_expansion_owner_layout import install_from_local_sources
from tools.stoneage_map_world_residual_alias_catalog import PINS, WANTED, inspect_catalog
from tools.stoneage_map_world_residual_69_visual import SEED, SEED_BLOB, load_seed
from tools.stoneage_map_world_first_174_assets import accepted_rows
from tools.stoneage_map_world_inventory_audit import dat_inventory, server_hashes
from tools.stoneage_map_world_owner_migrate import ordinary

ROOT=Path(__file__).resolve().parents[1]

def generation_metadata(root=ROOT):
    root=Path(root)
    paths={}
    for directory,adrn,collision,_,_ in PINS.values():
        for name,pin in (("ADRN-R1.tsv.gz",adrn),("COLLISION-ATTR-R1.tsv.gz",collision)):
            key=f"research/recovered/{directory}/{name}"
            path=root/key
            with path.open("rb") as stream:
                value=(path.stat().st_size,file_digest(stream,"sha256").hexdigest())
            if value!=pin:raise ValueError("生成元数据校验失败："+key)
            paths[key]=dict(bytes=value[0],sha256=value[1])
    raw=(root/SEED).read_bytes()
    if sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=SEED_BLOB:
        raise ValueError("生成种子校验失败")
    from hashlib import sha256
    paths[SEED]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    return paths

def metadata_selftest():
    rows=generation_metadata()
    early,_=accepted_rows()
    seed,late=load_seed()
    dat,*_=dat_inventory()
    hashes=server_hashes()
    for directory,ap,cp,ac,cc in PINS.values():
        refs=inspect_catalog(ROOT/"research/recovered"/directory,ap,cp,ac,cc,WANTED)
        assert len(refs)==len(WANTED)
    assert len(early)==174 and len(seed["client_rows"])==50 and len(late)==2524
    assert len(dat)==995 and "mapset.txt" in hashes
    return dict(generation_metadata_files=len(rows),first_layouts=len(early),residual_layouts=69,
                late_aliases=len(late),client_dat_tokens=len(dat),original_inputs_loaded=False)

def preflight(bundle,carrier,real,palette,tw85):
    if any(p is None for p in (bundle,carrier,real,palette,tw85)):
        raise ValueError("必须选择完整本地原始资源，禁止自动下载")
    bundle=Path(bundle).resolve(strict=True)
    target=bundle/"expansion"
    if target.exists() or target.is_symlink():
        raise ValueError("已有扩展资源目录，拒绝覆盖")
    resolve_bundle(bundle)
    carrier,real,palette,tw85=map(Path,(carrier,real,palette,tw85))
    for path in (carrier,real,palette,tw85):
        ordinary(path)
    if not tw85.is_dir():raise ValueError("请选择已解压的台湾8.5客户端目录")
    for path in (carrier,real,palette,tw85/"data/adrn_158.bin",tw85/"data/real_158.bin",tw85/"data/pal/PALET_1.SAP"):
        ordinary(path)
        if not path.is_file():raise ValueError("缺少原始文件："+str(path))
    return bundle,carrier.resolve(),real.resolve(),palette.resolve(),tw85.resolve()

def provision(bundle,carrier,real,palette,tw85):
    args=preflight(bundle,carrier,real,palette,tw85)
    generation_metadata()
    # Existing generator qualifies every original and replays every accepted frame.
    from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding
    with portable_png_encoding():
        return install_from_local_sources(*args)

def configure_output(stream):
    """UTF-8 for redirected machine-readable output; preserve console encoding."""
    if hasattr(stream, "reconfigure"):
        if stream.isatty():
            stream.reconfigure(errors="backslashreplace")
        else:
            stream.reconfigure(encoding="utf-8", errors="strict")


def main(argv=None):
    configure_output(sys.stdout)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle())
    p.add_argument("--carrier",type=Path)
    p.add_argument("--real",type=Path)
    p.add_argument("--palette",type=Path)
    p.add_argument("--tw85-client-root",type=Path)
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify --bundle")
    vals=(a.carrier,a.real,a.palette,a.tw85_client_root)
    if any(v is not None for v in vals):
        result=provision(a.bundle,*vals)
    else:
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk();root.withdraw()
        try:
            vals=[]
            for title in ("选择已拥有的2.5原始RAR","选择2.5 real_15.bin","选择2.5 Palet_1.sap"):
                value=filedialog.askopenfilename(title=title,parent=root)
                if not value:return 0
                vals.append(Path(value))
            value=filedialog.askdirectory(title="选择已解压的台湾8.5客户端根目录",parent=root)
            if not value:return 0
            vals.append(Path(value))
        finally:root.destroy()
        print("正在核验原始资源并生成扩展包。完成之前请勿关闭窗口。",flush=True)
        result=provision(a.bundle,*vals)
    print(json.dumps(result,ensure_ascii=False,sort_keys=True))
    print("扩展资源已验证并安装。",flush=True)
    return 0
