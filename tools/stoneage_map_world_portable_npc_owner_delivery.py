"""Create an explicitly code-and-derived-only Windows owner delivery receipt.

Run only after all same-build frozen private installation and joint tests.
A release artifact is not a user-PC receipt or an all-maps walk claim.
"""
import json,sys,hashlib,shutil
from pathlib import Path
from tools.stoneage_map_world_portable_npc import INPUT_ARCHIVE,report_input as legacy
from tools.stoneage_map_world_npc_full_visual_provision import ARCHIVE as FULL,report_input as full
from tools.stoneage_map_world_npc_reference_materials import ARCHIVE as REF,report_input as reference
from tools.stoneage_map_world_owner_migrate import inventory

ROOT=Path(__file__).resolve().parents[1]
def main():
    out=ROOT/"dist/StoneAgeMap"
    r=json.loads((out/"npc-full-joint-runtime-frozen-receipt.json").read_bytes())
    m=json.loads((out/"npc-reference-materials-frozen-receipt.json").read_bytes())
    c=json.loads((out/"npc-complete-install-frozen-receipt.json").read_bytes())
    assert r["actual_private_source_joint_reference"] and r["combined_reference_visuals"]==2031 and r["actual_canvas_registered_tags"]==1906
    assert m["actual_private_reference_install"] and m["full_start_args_verified"] and c["complete_owner_install_reuse"]
    a,b=legacy(out/INPUT_ARCHIVE),full(out/FULL);reference(out/REF)
    assert all(a[k]==b[k] for k in set(a)&set(b))
    for n in ("runtime","assets","expansion","observations","npc-extension","npc-reference-full","npc-reference-materials","saves"):
        assert not (out/n).exists()
    assert (out/"InstallNPCComplete.cmd").is_file() and (out/"StartNPCFull.cmd").is_file()
    assert not any(p.name.casefold() in ("real_15.bin","spr_4.bin","spradrn_5.bin","adrn_15.bin","sa_2903.exe","sa_2903网通.exe","visuals.zip","itemset.txt","bundle.rar","recovered25.rar") for p in out.rglob("*") if p.is_file())
    (out/"NPC-README-zh.txt").write_text(
        "石器时代｜NPC阶段完整参考候选\n"
        "1. 解压到独立新目录，不覆盖旧程序。\n"
        "2. 运行 ImportResources.cmd，选择已有地图/R7运行目录（需要其私人1067资源）。\n"
        "3. 安装本机7-Zip后，运行 InstallNPCComplete.cmd，一次顺序核验并安装三批私人NPC资源。\n"
        "4. 运行 StartNPCFull.cmd。首次启动需核验原始素材；新建独立NPC完整参考存档，旧存档不迁移。\n"
        "本包仅程序与派生报告。缺少原始私人地图资源时须先按既有地图交付流程恢复。\n"
        "任务与战斗未启用；参考外观与原文预览不等同于全部原生行为。\n"
        "完整地图通行及用户实机验收仍需最终整体验收。\n",encoding="utf-8-sig")
    files=inventory(out)
    receipt=dict(schema="stoneage.character-npc.owner-delivery.r1",code_and_derived_only=True,
        combined_reference_visuals=2031,private_source_joint_verified=True,full_install_reuse_verified=True,
        actual_user_pc_verified=False,actual_full_map_scene_verified=False,quest_unlocked=False,
        raw_assets_published=False,files={k:list(v) for k,v in files.items() if v is not None})
    (out/"npc-owner-delivery-manifest.json").write_text(json.dumps(receipt,sort_keys=True),encoding="utf-8")
    print(json.dumps({k:v for k,v in receipt.items() if k!="files"},sort_keys=True))
if __name__=="__main__":main()
