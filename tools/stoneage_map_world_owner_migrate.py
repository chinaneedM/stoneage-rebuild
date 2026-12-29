"""Copy existing owner-local resources into a fresh portable code directory.

No download, source modification, overwrite, save migration or claim of
historical identity. Actual resource qualification remains the game reader's job.
"""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import shutil
import stat
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_bundle import default_bundle, resolve_bundle
from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle

BASE_DIRS=("runtime","assets")
OPTIONAL_DIRS=("expansion","observations","npc-extension")


def ordinary(path):
    info=path.lstat()
    if path.is_symlink() or getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400):
        raise ValueError("不允许链接或重解析点："+str(path))
    if not (path.is_dir() or path.is_file()):
        raise ValueError("资源不是普通文件或目录："+str(path))


def inventory(root):
    ordinary(root)
    rows={}
    for path in sorted(root.rglob("*")):
        ordinary(path)
        key=path.relative_to(root).as_posix()
        if path.is_dir():
            rows[key]=None
        else:
            with path.open("rb") as stream:
                rows[key]=(path.stat().st_size,file_digest(stream,"sha256").hexdigest())
    return rows


def validate_npc_extension(root):
    # Local import avoids a cycle: the installer uses ordinary() above.
    from tools.stoneage_map_world_portable_npc import extension_paths,DIRECTORY,TABLES,SKILL_TABLE
    from tools.stoneage_character_npc_visual_layer import NpcVisualPack
    directory=Path(root)/DIRECTORY
    ordinary(directory)
    required={"visuals.zip","npc-activity-catalogue.json","itemset.txt",*TABLES}
    present={x.name for x in directory.iterdir()}
    if present not in (required,required|{SKILL_TABLE}):
        raise ValueError("NPC扩展含未知或缺失文件，拒绝迁移")
    paths=extension_paths(root)
    pack=NpcVisualPack(paths["npc_visual_pack"])
    try:
        if len(pack.rows)!=1784 or len(pack.images)!=1236:
            raise ValueError("NPC扩展图像范围不匹配")
    finally:pack.close()


def migrate(source,target):
    source=Path(source)
    target=Path(target)
    ordinary(source)
    ordinary(target)
    source=source.resolve(strict=True)
    target=target.resolve(strict=True)
    if not source.is_dir() or not target.is_dir() or source.is_relative_to(target) or target.is_relative_to(source):
        raise ValueError("新旧程序目录必须独立")
    if not (target/"StoneAgeMap.exe").is_file() or not (target/"_internal").is_dir():
        raise ValueError("目标不是已解压的新版代码包")
    resolve_bundle(source)
    names=list(BASE_DIRS)
    for name in OPTIONAL_DIRS:
        src=source/name
        if src.exists() or src.is_symlink():
            if not src.is_dir():raise ValueError("无效资源目录："+name)
            ordinary(src)
            if name=="expansion":resolve_expansion_bundle(source)
            if name=="npc-extension":
                resolve_expansion_bundle(source)
                validate_npc_extension(source)
            names.append(name)
    manifests={}
    for name in names:
        manifests[name]=inventory(source/name)
        if (target/name).exists() or (target/name).is_symlink():
            raise ValueError("已有目录，拒绝覆盖："+name)
    lock=target/".owner-migrate-lock"
    lock.mkdir()
    moved=[]
    try:
        with TemporaryDirectory(prefix=".owner-migrate-",dir=target) as tmp:
            stage=Path(tmp)
            for name in names:
                shutil.copytree(source/name,stage/name)
                if inventory(stage/name)!=manifests[name] or inventory(source/name)!=manifests[name]:
                    raise ValueError("复制资源字节不一致或源目录变化："+name)
            resolve_bundle(stage)
            if "expansion" in names:resolve_expansion_bundle(stage)
            if "npc-extension" in names:validate_npc_extension(stage)
            try:
                for name in names:
                    dest=target/name
                    if dest.exists() or dest.is_symlink():raise ValueError("已有目录，拒绝覆盖："+name)
                    (stage/name).rename(dest)
                    moved.append(dest)
            except BaseException:
                for dest in reversed(moved):
                    dest.rename(stage/dest.name)
                raise
    finally:
        lock.rmdir()
    return dict(copied=names,base_paths_present=True,expansion_paths_present="expansion" in names,
                npc_extension_verified_and_copied="npc-extension" in names,
                copied_files=sum(v is not None for rows in manifests.values() for v in rows.values()),
                copy_sha256_verified=True,original_bytes_qualified=False,source_modified=False,save_migrated=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle())
    p.add_argument("--source",type=Path)
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify new --bundle")
    if a.source is not None:
        print(json.dumps(migrate(a.source,a.bundle),ensure_ascii=False))
        return 0
    import tkinter as tk
    from tkinter import filedialog,messagebox
    root=tk.Tk()
    root.withdraw()
    try:
        source=filedialog.askdirectory(title="选择旧版已解压的 StoneAgeMap 目录",parent=root)
        if not source:return 0
        try:result=migrate(source,a.bundle)
        except (ValueError,OSError) as exc:
            messagebox.showerror("资源迁移失败",str(exc),parent=root)
            return 1
        msg="旧版资源已复制，新旧程序互不覆盖。"
        if not result["expansion_paths_present"]:
            msg+="\n尚无扩展资源，1067层和226层入口仍需配套资源。"
        msg+="\n启动程序时仍会执行原始资源核验。"
        if result["npc_extension_verified_and_copied"]:
            msg+="\n已校验并复制 NPC 扩展。运行 InstallNPC.cmd 可补齐缺少的技能表。"
        if result["expansion_paths_present"] and (a.bundle/"StartQuestCombined.cmd").is_file():
            msg+="\n使用组合任务前，请在新版目录运行 InstallNPCComplete.cmd，再启动 StartQuestCombined.cmd。"
        msg+="\n旧存档未复制或删除。"
        messagebox.showinfo("资源迁移",msg,parent=root)
        return 0
    finally:
        root.destroy()
