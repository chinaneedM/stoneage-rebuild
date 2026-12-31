"""Compare the tested Windows release to the original code-only build.

Take --snapshot before any source recovery. Only the seven public receipts
and three validated installer inputs may appear between build and delivery.
"""
import argparse
import json
import os
from pathlib import Path

from tools.stoneage_map_world_owner_migrate import inventory


ROOT = Path(__file__).resolve().parents[1]
EXE = "StoneAgeMap.exe"
PUBLIC = "public-metadata-manifest.json"
README = "QUEST-README-zh.txt"
MANIFEST = "quest-owner-delivery-manifest.json"
ARCHIVES = ("NPC-derived-inputs.zip", "NPC-full-visual-derived-inputs.zip",
            "NPC-reference-derived-inputs.zip")
LAUNCHERS = {
    "ImportResources.cmd": "--import-owner-resources",
    "InstallNPCComplete.cmd": "--install-npc-complete",
    "StartQuestCombined.cmd": "--start-quest-combined",
}
BASE = {EXE, PUBLIC, "_internal", *LAUNCHERS, "VerifyMaps.cmd", "VerifyExpandedMaps.cmd",
        "StartExpanded.cmd", "ObserveMaps.cmd", "InstallExpansion.cmd", "InstallFullMaps.cmd",
        "InstallNPC.cmd", "StartNPC.cmd", "InstallNPCFullVisuals.cmd",
        "InstallNPCReferenceMaterials.cmd", "StartNPCFull.cmd"}
PRIVATE_DIRS = {"runtime", "assets", "expansion", "observations", "npc-extension",
                "npc-reference-full", "npc-reference-materials", "quiz-extension", "saves"}
PRIVATE_FILES = {"setup.cf", "itemset.txt", "petskill.txt", "mapset.txt", "mapwarp.txt",
                 "enemy.txt", "enemy2.txt", "enemybase.txt", "enemybase2.txt", "question.txt"}
GUIDE = """石器时代｜Windows 组合任务参考版

首次使用
1. 将程序完整解压到独立的新目录，保留 _internal 和三份 NPC 安装用 ZIP。请勿覆盖旧版。
2. 运行 ImportResources.cmd，选择已有 1067 地图资源的旧程序目录。需包含 runtime、assets 和 expansion。缺少资源时先按地图包说明完成安装。
3. 确认电脑已安装 7-Zip，运行 InstallNPCComplete.cmd。即使旧版已安装完整 NPC，也需要在新版目录重建完整参考资源。若安装失败，请保留旧目录，检查原始资源和 7-Zip 后再试。
4. 双击 StartQuestCombined.cmd。核验完成后，窗口标题会显示「任务交换隔离候选」。首次进入请选择「新游戏」。

1 号任务 · 取件往返
第三村、第四村可以用一级新角色先做这项单机任务。保留单机初始余额 1000 万、空背包、空装备和空宠物栏。通过 F6 的「1 号任务」可查看每段入口、落点和站位，随进度更新。已确认的进度请自行存档。
1. 到 3110（15,15），点击东侧（16,15）。确认接取后仍是空包。
2. 到 20105（15,20），点击东侧（16,20）。第二页决定是否同意，读完第六页再点「领取」。第 1 格放入物品 2401。
3. 回 3110 同一人物处。第一页同意，第二页点「交付」，第 1 格换得回礼 2427。可按 F6 显示的路线回家。
未到生效页可关闭对话重新开始。交付前请保持余额，只携任务所需物品。没有开放放弃、重置、物品使用或其他事件的分支。

2 号任务 · 两村信物
在 F6 中点「2 号任务」查看当前状态、下一站、站位与途经门格。再点一次返回之前的列表，原来的筛选和选择都会保留。
在组合任务模式用第一村或第二村的新角色体验。保持一级、开局余额、未装备、无宠物，先空包前往。任务按单机存档的出生村判断方向，不扣钱。接取后请保存，并且只携带第 1 格的信物，交付前不要购物、领其他物品或开启其他任务。
第一村出屋走 1006（10,20）。在 1000（56,124）点击东侧（57,124），确认接取。出村走 1000（117,112），再走 100（78,614）到第二村。在 2000（55,93）点击北侧（55,92）交付。
第二村出屋走 2006（20,21），从上述第二村站位接取。出村走 2000（74,33），再走 100（706,487）到第一村，在第一村站位交付。
未确认可直接关闭。交付后原格换成回礼，请再次保存。重复交谈不会再发放。此为单机参考，开局余额与原创建草稿有差异，未模拟原版登录、放弃或重置任务。

任务与存档
本入口包含四村送信和满足特定条件的物品交换。走到人物邻格，点击交换人物，按提示核实物品并两次确认。在已验证的站点，条件不符时请查看状态栏。99 石币仅为测试角色的余额，交换不收取这笔费用。
点击上方「任务记录」或按 F6，可查看四村的十二项委托记录。选中一行可查等级、条件、收件位置和当前进度。点「查看入口」可以查到对应的室外门和室内人物位置。当前版本未开放时段入室，窗口中的原版时间资料不能用于倒计时。站到门上仍会留在室外，请查看状态栏提示，旁边的门属于另一间房。按 Esc 返回。记录窗口不会接取、交付或存档。
在 F6 中点「查交换点」可按地图号或材料查找。部分地点提供「查看路线」，其他地区只显示站位。四村宠物指导及 1212 的两处说明可用一级空包、无进度的新角色在现场查阅。
领取送信物品后，状态栏显示收件地图和坐标。读档后，可向发件人再次查询。若提示石币超限，当前委托不能交付，系统会保留原余额及物品。
新游戏或读档时如遇画面失败，先查看状态栏。若画面仍不可用，选择重试，恢复前不能存档。
操作完成后点击「存档」，看到「已存档」再退出。下次从同一入口选择「继续游戏」。
组合任务存档位于 %LOCALAPPDATA%\\StoneAgeWorld\\quest-combined-reference-1067-r1。程序不迁移旧版地图、NPC 或送信存档。

本包只含程序和派生资料。55 个交换输入使用指定角色、背包和位置测试。28 种跨站衔接使用存档读回的背包，第二站位置由测试指定。新角色能否取得全部物品、走通所有路线仍待验证。战斗未启用。
"""


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _read(path):
    def distinct(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON fields")
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=distinct)


def _scan(out, expected):
    try:
        rows = inventory(out)  # Includes directories, rejects links and Windows reparse points.
    except (ValueError, OSError):
        raise ValueError("unsafe or unreadable package entry") from None
    require({key for key in rows if "/" not in key} == expected, "unexpected package root")
    require(rows["_internal"] is None and all(rows[key] is not None for key in expected-{"_internal"}),
            "incorrect package entry type")
    for key, record in rows.items():
        if not key.startswith("_internal/"):
            continue
        name = key.rsplit("/", 1)[-1].casefold()
        if record is None:
            require(name not in PRIVATE_DIRS, "private resource directory in package")
        else:
            require(name not in PRIVATE_FILES and not name.endswith((".save.json", ".sav", ".bin",
                    ".rar", ".sap", ".create", ".ls2map", ".exe", ".7z"))
                    and (not name.endswith(".zip") or key == "_internal/base_library.zip"),
                    "private resource in package")
    return {name: list(row) if row is not None else None for name, row in rows.items()}


def _check_build(out, rows):
    require(rows[EXE][0] > 0, "empty Windows executable")
    for name, flag in LAUNCHERS.items():
        pause = "pause" if name == "InstallNPCComplete.cmd" else 'if not "%RESULT%"=="0" pause'
        lines = ["@echo off", f'"%~dp0StoneAgeMap.exe" {flag}', 'set "RESULT=%ERRORLEVEL%"', pause,
                 "exit /b %RESULT%", ""]
        require((out/name).read_bytes() == "\r\n".join(lines).encode("ascii"), "launcher drift: " + name)
    # The builder has already compared these public files to the exact Git checkout.
    metadata = {name.removeprefix("_internal/"): dict(bytes=row[0], sha256=row[1])
                for name, row in rows.items() if row and name.startswith(("_internal/game/", "_internal/research/"))}
    require(metadata and _encode(metadata) == _encode(_read(out/PUBLIC)), "packaged public metadata mismatch")
    from tools.stoneage_quest_portable_metadata import metadata_manifest
    metadata_manifest(out/"_internal")
    from tools.stoneage_quest_quiz_portable import metadata_manifest as quiz_metadata
    quiz_metadata(out/"_internal")


def _check_archives(out):
    from tools.stoneage_map_world_portable_npc import report_input as legacy
    from tools.stoneage_map_world_npc_full_visual_provision import report_input as full
    from tools.stoneage_map_world_npc_reference_materials import report_input as reference
    a, b, _ = [read(out/name) for read, name in zip((legacy, full, reference), ARCHIVES, strict=True)]
    require(all(a[k] == b[k] for k in a.keys() & b.keys()), "installer inputs disagree")


def _receipts():
    from tools.stoneage_map_world_portable_quest_joint_ci import (
        LINUX_RECEIPT, expected_one_station_fixtures, expected_two_station_fixtures, expected_task_journals,
    )
    from tools.stoneage_quest_portable_metadata import source_preflight
    return {
        "quest-metadata-frozen-receipt.json": dict(source_preflight(), frozen=True, combined_save_isolated=True),
        "quest-private-joint-frozen-receipt.json": dict(
            cases=55, sections=14, keyword_cases=6, settled_sections=14, settled_sites=12,
            settled_keyword_cases=6, results={"settled_and_reloaded": 55}, receipt_sha256=LINUX_RECEIPT,
            binding=dict(bound_sites=12, held_sites=0, bound_cases=55, keyword_cases_bound=6, keyword_cases_held=0),
            courier_journal=dict(entries=12, filters=4, read_only=True, exterior_doors=4,
                              guide_sites=12, guide_inputs=55, guide_issues=4),
            ticket_walk=dict(birth_refusals=4, wallet_fixtures=4, issued=4, exchanged=2,
                             duplicate_refusals=6, save_reloads=6, position_substitutions=0,
                             injected_items=0, timed_entries=0, natural_issuances=0),
            first_counter=dict(birth=1, stock=17, purchases=2, spent=1000, save_reloads=2, outside=True,
                               sold=False, equipped=False, quest_materials_acquired=False),
            **expected_task_journals(),
            one_station_fixtures=expected_one_station_fixtures(),
            two_station_fixtures=expected_two_station_fixtures(),
            exchange_handoff_fixtures=dict(candidate_pairs=28, held_pairs=0, second_save_reloads=28,
                remote_refusals=28, adjacent_fixtures=28, same_item_ids=6, walked_routes=0),
            frozen_windows=True, same_linux_receipt=True, private_sources_loaded=True,
            owner_natural_play_verified=False, user_save_modified=False, raw_assets_published=False),
        "frozen-receipt.json": dict(frozen=True, actual_tk=True, background_metadata_verified=True, pillow=True,
            public_map_pins=955, public_source_ready_floors=691, bundle_layout_verified=True,
            private_pixels_loaded=False, original_client_executed=False),
        "expansion-frozen-receipt.json": dict(frozen=True, metadata_files=32, metadata_bytes=33014001,
            candidate_DAT=176, candidate_LS2MAP=65, fixed_expansion_paths=True, connected_metadata_files=3,
            qualified_ingress_records=2, admission_metadata_files=8, admission_metadata_bytes=146752,
            preserved_corridor_records=42, private_pixels_loaded=False, actual_expanded_gui=False),
        "observation-frozen-receipt.json": dict(frozen=True, observation_metadata_files=4,
            source_map_tokens=10, residual_map_tokens=226, residual_exact_names=56, explicit_147_variants=2,
            fixed_owner_paths=True, reference_camera_fixture=True, private_pixels_loaded=False,
            actual_observation_gui=False),
        "migration-frozen-receipt.json": dict(frozen=True, migration_cli=True, copy_sha256_verified=True,
            expansion_paths_verified=True, save_excluded=True, overwrite_rejected=True, private_resources_loaded=False),
        "provision-frozen-receipt.json": dict(generation_metadata_files=5, first_layouts=174, residual_layouts=69,
            late_aliases=2524, client_dat_tokens=995, original_inputs_loaded=False),
    }


def snapshot(out, baseline):
    rows = _scan(out, BASE)
    _check_build(out, rows)
    with baseline.open("x", encoding="utf-8") as stream:
        stream.write(_encode(rows))


def deliver(out, baseline):
    receipts = _receipts()
    additions = {*ARCHIVES, *receipts}
    rows = _scan(out, BASE | additions)
    require({k: v for k, v in rows.items() if k not in additions} == _read(baseline),
            "code-only build changed after snapshot")
    for name, expected in receipts.items():
        require(_encode(_read(out/name)) == _encode(expected), "receipt mismatch: " + name)
    _check_archives(out)
    with (out/README).open("x", encoding="utf-8-sig", newline="\r\n") as stream:
        stream.write(GUIDE)
    final = _scan(out, BASE | additions | {README})
    require({k: v for k, v in final.items() if k != README} == rows, "package changed during verification")
    info = dict(schema="stoneage.quest.combined.windows.delivery.r1", code_and_derived_only=True,
                exchange_reloaded=55, linux_receipt_sha256=receipts["quest-private-joint-frozen-receipt.json"]["receipt_sha256"],
                user_pc_verified=False, natural_acquisition_verified=False, raw_assets_published=False,
                user_save_modified=False, exe_sha256=final[EXE][1], excluded_manifest=MANIFEST)
    files = {k: v for k, v in final.items() if v is not None}
    with (out/MANIFEST).open("x", encoding="utf-8") as stream:
        stream.write(_encode(dict(info, files=files)))
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true")
    args = parser.parse_args()
    out = ROOT/"dist/StoneAgeMap"
    baseline = Path(os.environ["RUNNER_TEMP"])/"quest-code-only-build.json"
    if args.snapshot:
        snapshot(out, baseline)
    else:
        print(_encode(deliver(out, baseline)))


if __name__ == "__main__":
    main()
