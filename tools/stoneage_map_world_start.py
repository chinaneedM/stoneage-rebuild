"""Owner-local launcher: verified recovered25 inputs, private MAP09, no network.

Map-stage preview, not full gameplay: uses the existing creation-state model
and a provisional name, does not enable battle/quests or original player sprites.
Run from the repository with python -m tools.stoneage_map_world_start --help.
"""
from __future__ import annotations
import argparse
from concurrent.futures import Future
import os
from pathlib import Path
from threading import Thread
from time import monotonic
from types import MappingProxyType
import tkinter as tk
from tkinter import messagebox, ttk
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
from tools.stoneage_singleplayer_domain import PlayerState,PersistentPlayerState
from tools.stoneage_player_creation_model import build_creation_state
from tools.stoneage_map_world_initial_stone import load_initial_stone
from tools.stoneage_map_world_shop import load_first_shop
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_village_npc_reference import load_village_npc_references, load_village_npc_occupancy
from tools.stoneage_map_world_bundle import default_bundle,resolve_bundle,REQUIRED_DIRS,REQUIRED_FILES,LEGACY_FILES,COMBINED_FILES,OPTIONAL_FILES

ROOT=Path(__file__).resolve().parents[1]

def player_state(_ordinal, *, initial_stone):
    fields=build_creation_state(5,5,5,5,5,5,0,0)
    fields["name"]="地图运行参考"
    if type(initial_stone) is not int or initial_stone<=0:
        raise ValueError("verified initial Stone required for new reference character")
    fields["gold"]=initial_stone
    # New reference character, never retroactively fill missing legacy fields.
    fields["transmigrations"]=0
    return PersistentPlayerState(character=PlayerState(MappingProxyType(fields)))

def default_saves():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home())/"StoneAgeWorld"/"map-reference-r1"

def expansion_saves():
    return default_saves().with_name("map-expansion-1067-r2")


def fixed_npc_saves():
    return default_saves().with_name("npc-fixed-1067-r1")


def full_npc_saves():
    return default_saves().with_name("npc-full-reference-1067-r1")


def quest_courier_saves():
    return default_saves().with_name("quest-courier-reference-1067-r1")


def quest_exchange_saves():
    # One combined quest candidate using the same session and save codec;
    # never migrate or overwrite the earlier courier-only candidate.
    return default_saves().with_name("quest-combined-reference-1067-r1")


def quiz_saves():
    # Explicit isolated candidate: never reuse an earlier map/quest save key.
    return default_saves().with_name("quest-quiz-reference-1067-r1")


def full_reference_requested(a):
    return any(getattr(a,k,None) is not None for k in ("npc_raw8_client","npc_raw8_spr_index","npc_raw8_spr"))


def overlapping_paths(a,b):
    a,b=Path(a).resolve(),Path(b).resolve()
    return a.is_relative_to(b) or b.is_relative_to(a)


def resolve_expansion_arguments(a,bundle):
    if not getattr(a,"expansion_1067",False):
        return
    keys=("expansion_carrier","expansion_first","expansion_residual")
    supplied=[getattr(a,k,None) is not None for k in keys]
    if any(supplied) and not all(supplied):
        raise ValueError("扩展资源须全部指定，或使用固定目录")
    if not any(supplied):
        if bundle is None:
            raise ValueError("请指定完整运行包或全部扩展资源")
        from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
        for k,v in resolve_expansion_bundle(bundle).items():
            setattr(a,k,v)


def configure_expansion(a):
    selected=bool(getattr(a,"expansion_1067",False))
    exchange=bool(getattr(a,"quest_exchange_runtime",False))
    question=getattr(a,"quiz_question",None)
    quiz=question is not None
    if quiz and not (selected and exchange and getattr(a,"npc_fixed_reference",False)
                     and getattr(a,"npc_live_reference",False) and full_reference_requested(a)
                     and Path(question).is_file()):
        raise ValueError("答题候选需要完整独立任务及原始题库")
    if exchange and not (selected and getattr(a,"quest_runtime",False)):
        raise ValueError("交换候选须同时启用1067隔离及任务运行模式")
    resources=tuple(getattr(a,k,None) for k in ("expansion_carrier","expansion_first","expansion_residual"))
    if selected:
        if not all(p is not None and Path(p).is_file() for p in resources):
            raise ValueError("1067隔离模式需要本地原始RAR及两份可信扩展资源ZIP")
        if a.saves is not None or a.priority_ingress is True:
            raise ValueError("1067隔离模式固定独立存档，不混用正式入口选项")
        fixed=bool(getattr(a,"npc_fixed_reference",False))
        full=full_reference_requested(a)
        if full and not fixed:
            raise ValueError("完整NPC参考须使用独立NPC占位模式")
        quest=bool(getattr(a,"quest_runtime",False))
        if quest and not (fixed and getattr(a,"quest_reference",None) is not None):
            raise ValueError("任务运行模式须使用独立NPC模式及精确任务源索引")
        selected_path=quiz_saves() if quiz else quest_exchange_saves() if exchange else quest_courier_saves() if quest else full_npc_saves() if full else fixed_npc_saves() if fixed else expansion_saves()
        others=(default_saves(),expansion_saves(),fixed_npc_saves(),full_npc_saves(),quest_courier_saves(),quest_exchange_saves(),quiz_saves())
        a.saves=selected_path
        if any(overlapping_paths(a.saves,p) for p in others if p!=selected_path):
            raise ValueError("隔离存档目录与正式目录重叠")
        a.priority_ingress=False
    else:
        if any(p is not None for p in resources):
            raise ValueError("扩展资源须显式指定 --expansion-1067")
        a.saves=a.saves or default_saves()
        if getattr(a,"quest_runtime",False):
            raise ValueError("任务运行模式只允许1067隔离入口")
        if any(overlapping_paths(a.saves,p) for p in (expansion_saves(),fixed_npc_saves(),full_npc_saves(),quest_courier_saves(),quest_exchange_saves(),quiz_saves())):
            raise ValueError("正式存档目录与隔离目录重叠")
        if a.priority_ingress is None:a.priority_ingress=True
    return selected


def facade_from_stack(stack,a):
    if stack.collision_router is None:
        raise ValueError("qualified collision route required")
    refs=load_village_npc_references(a.npc_dir)
    objects=load_village_npc_occupancy(a.npc_dir,refs,stack.npc_initial_occupancy.overability_profile)
    return LocalApplicationFacade(LocalRuntimeSessionCoordinator(
        stack=stack,persistence=LocalFilesystemPersistenceStore(a.saves)),
        initial_reference_objects=objects)


def apply_expansion_admissions(stack, mapwarp, *, historical_2808=False):
    """Use the desktop admission order for qualified desktop and R3 stacks."""
    from tools.stoneage_map_world_preserved_admission import admit
    from tools.stoneage_map_world_103_corridor_admission import admit as admit_103
    from tools.stoneage_map_world_5107_safe_admission import admit as admit_5107
    from tools.stoneage_map_world_30607_safe_admission import admit as admit_30607
    from tools.stoneage_map_world_six_table_admission import admit as admit_six

    for step in (admit, admit_103, admit_5107, admit_30607):
        stack = step(stack, mapwarp)
    return stack if historical_2808 else admit_six(stack, mapwarp)


def run_expansion_stack(a, inspect_stack, *, historical_2808=False):
    """Apply the same ordered checks for desktop startup and the metadata trace."""
    from tools.stoneage_map_world_947_stack_candidate import run

    def complete(stack):
        stack = apply_expansion_admissions(stack, a.server_map_root / "mapwarp.txt",
                                           historical_2808=historical_2808)
        return inspect_stack(stack)

    return run(a.expansion_carrier, a.client_dat_dir, a.npc_dir, a.server_map_root,
               a.setup, a.mapset, a.client_adrn, include_five=True, include_server=True,
               include_residual_server=True, include_residual_client=True, owner_direct=True,
               floor40_ingress=True, regional_floor40_ingress=True, floor40_pair=True,
               inspect_stack=complete)


def make_facade(a, *, historical_2808=False):
    if getattr(a,"expansion_1067",False):
        result = run_expansion_stack(a, lambda stack: facade_from_stack(stack, a),
                                     historical_2808=historical_2808)
        return result["runtime_viewport"]
    profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    if getattr(a,"priority_ingress",False):
        from tools.stoneage_map_world_priority_gate import extend_profile
        profile=extend_profile(profile)
    initial_stone=load_initial_stone(a.setup)
    stack=Recovered25LocalRuntimeStack.from_verified_bundle(
        profile=profile,player_state_factory=lambda ordinal: player_state(ordinal,initial_stone=initial_stone),
        client_dat_dir=a.client_dat_dir,
        npc_dir=a.npc_dir,setup=a.setup,server_map_root=a.server_map_root,
        mapset_path=a.mapset,client_adrn_path=a.client_adrn)
    return facade_from_stack(stack,a)


def desktop_sources(a):
    """Check source data in the existing worker. Tk images stay on the UI thread."""
    facade=make_facade(a)
    paid=None
    if getattr(a,"expansion_1067",False):
        from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference
        paid=PaidReturnReference.from_original(a.npc_dir)
    return (facade, load_village_npc_references(a.npc_dir),
            load_first_shop(a.npc_dir, a.client_dat_dir, private_pack=a.shop_preview),paid)


def load_with_status(root, build):
    """Keep the one Tk window live while checking the local runtime inputs."""
    result = Future()
    finished = tk.BooleanVar(master=root, value=False)
    panel = ttk.Frame(root, padding=24)
    panel.pack()
    root.title("石器时代 · 正在启动")
    ttk.Label(panel, text="正在核验本地地图与通行数据，可能需要几分钟。").pack()
    clock = ttk.Label(panel, text="已用时 0 秒")
    clock.pack(pady=10)
    bar = ttk.Progressbar(panel, mode="indeterminate", length=300)
    bar.pack()
    bar.start(30)
    cancelled = False

    def cancel():
        nonlocal cancelled
        cancelled = True
        finished.set(True)

    def run():
        # Never access Tk, display assets or write progress from this thread.
        try:
            result.set_result(build())
        except BaseException as exc:
            result.set_exception(exc)

    def poll():
        nonlocal timer
        if result.done():
            finished.set(True)
        else:
            clock.configure(text=f"已用时 {int(monotonic() - start)} 秒")
            timer = root.after(200, poll)

    ttk.Button(panel, text="退出启动", command=cancel).pack(pady=(12,0))
    root.protocol("WM_DELETE_WINDOW", cancel)
    root.deiconify()
    start = monotonic()
    timer = root.after(0, poll)
    try:
        Thread(target=run, name="world-input-check", daemon=True).start()
        root.wait_variable(finished)
    finally:
        root.after_cancel(timer)
        bar.stop()
        panel.destroy()
        root.protocol("WM_DELETE_WINDOW", "")
    return None if cancelled else result.result()


def raw8_reference_assets(a):
    """Require explicit complete private inputs; no implicit expansion."""
    assets=(a.npc_raw8_client,a.npc_raw8_spr_index,a.npc_raw8_spr)
    if not any(assets):return None
    if not (all(assets) and a.npc_visual_pack is not None and a.npc_live_reference and a.npc_fixed_reference
            and a.npc_shop_itemset is not None and a.npc_shop_catalogue is not None and a.npc_enemy_data is not None
            and all((a.npc_static_direction_report,a.npc_static_direction_real,a.npc_static_direction_palette,
                     a.npc_random_reference_report,a.npc_random_reference_real,a.npc_random_reference_palette))):
        raise ValueError("方向8动画参考需要完整NPC联合参考模式及三个私人原客户端资源参数")
    return assets


def main():
    # Explicit observation submode; ordinary game bootstrap and saves stay untouched.
    import sys
    if len(sys.argv)>1 and sys.argv[1]=="--observe-maps":
        from tools.stoneage_map_world_observation_menu import main as observe_menu
        return observe_menu(sys.argv[2:])
    if len(sys.argv)>1 and sys.argv[1]=="--cross-version-observe":
        from tools.stoneage_map_world_cross_version_desktop_observation import main as observe
        return observe(sys.argv[2:])
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,help="complete owner-local runtime bundle; no manual paths")
    for option in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn","map09"):
        p.add_argument("--"+option,type=Path)
    p.add_argument("--actor-preview",type=Path,help="qualified private TW1 actor preview ZIP")
    p.add_argument("--classic-ui",type=Path,help="qualified private TW1 classic UI ZIP")
    p.add_argument("--shop-preview",type=Path,help="optional owner-local SCENE14 shop archive")
    p.add_argument("--npc-preview",type=Path,help="qualified private TW1 NPC static image")
    p.add_argument("--npc-visual-pack",type=Path,help="optional private exact NPC visual reference pack; expansion only")
    p.add_argument("--npc-raw8-client",type=Path,help="opt-in three original raw8 animation references; exact private client root, not native generation")
    p.add_argument("--npc-raw8-spr-index",type=Path,help="exact private spradrn_5.bin")
    p.add_argument("--npc-raw8-spr",type=Path,help="exact private spr_4.bin")
    p.add_argument("--npc-static-direction-report",type=Path,help="opt-in five original direction-independent static reference visuals")
    p.add_argument("--npc-static-direction-real",type=Path)
    p.add_argument("--npc-static-direction-palette",type=Path)
    p.add_argument("--npc-random-reference-report",type=Path,help="opt-in stable original random-region reference; not native spawn")
    p.add_argument("--npc-random-reference-real",type=Path)
    p.add_argument("--npc-random-reference-palette",type=Path)
    p.add_argument("--npc-live-reference",action="store_true",help="bind original visual references to exact existing live objects; requires private pack")
    p.add_argument("--npc-fixed-reference",action="store_true",help="add 374 qualified fixed references; independent NPC save directory")
    p.add_argument("--quest-reference",type=Path,help="opt-in exact courier source index; read-only unless explicit quest runtime")
    p.add_argument("--quest-runtime",action="store_true",help="opt-in isolated modern courier transaction; no original callback, no EXP grant")
    p.add_argument("--quest-exchange-runtime",action="store_true",help="explicit isolated combined quest candidate; exact archived unit-bag exchanges only")
    p.add_argument("--quiz-question",type=Path,help="explicit isolated quiz candidate; exact owner-local question table")
    p.add_argument("--npc-shop-itemset",type=Path,help="exact private original configured itemset.txt")
    p.add_argument("--npc-shop-catalogue",type=Path,help="exact accepted derived activity catalogue JSON")
    p.add_argument("--npc-enemy-data",type=Path,help="private directory containing four exact original enemy tables")
    p.add_argument("--village-exit-preview",type=Path,help="qualified partial village viewport supplement")
    p.add_argument("--village1000-preview",type=Path,help="qualified 1000 client-reference image supplement")
    p.add_argument("--village3000-preview",type=Path,help="qualified 3000 original image supplement")
    p.add_argument("--village-all-preview",type=Path,help="one complete four-village image supplement")
    p.add_argument("--world-gap-preview",type=Path,help="optional exact world gap image supplement")
    p.add_argument("--saves",type=Path)
    p.add_argument("--expansion-1067",action="store_true",help="explicit isolated 1067 candidate with qualified floor40 ingress")
    for option in ("expansion-carrier","expansion-first","expansion-residual"):
        p.add_argument("--"+option,type=Path)
    p.add_argument("--priority-ingress",action=argparse.BooleanOptionalAction,default=None,
                   help="enable two exact source-qualified level-only dialogue routes (default on)")
    a=p.parse_args()
    root=tk.Tk();root.withdraw()
    viewport=None
    expansion=None
    npc_visuals=None
    try:
        bundle=a.bundle or default_bundle()
        resolve_expansion_arguments(a,bundle)
        raw8_assets=raw8_reference_assets(a)
        isolated=configure_expansion(a)
        if (a.npc_shop_itemset is not None or a.npc_shop_catalogue is not None) and not (a.npc_fixed_reference and a.npc_shop_itemset is not None and a.npc_shop_catalogue is not None):
            raise ValueError("原始货单参考须使用独立NPC模式与两份精确输入")
        if a.quest_runtime and not (a.quest_reference is not None and a.npc_fixed_reference and a.npc_shop_itemset is not None and a.npc_shop_catalogue is not None and a.npc_enemy_data is not None):
            raise ValueError("任务运行须同时使用精确任务索引、完整统一NPC与原始道具/宠物表")
        if a.npc_enemy_data is not None and not (a.npc_fixed_reference and a.npc_shop_itemset is not None and a.npc_shop_catalogue is not None):
            raise ValueError("统一NPC敌方参考须使用独立NPC模式、原始道具表及精确活动清单")
        if a.npc_fixed_reference and not (isolated and a.npc_live_reference and a.npc_visual_pack is not None):
            raise ValueError("NPC新增占位模式须同时指定1067隔离、实体绑定及私人原图包")
        if a.npc_live_reference and a.npc_visual_pack is None:
            raise ValueError("NPC实体绑定需要完整私人原图包")
        if a.npc_visual_pack is not None and not isolated:
            raise ValueError("NPC原图参考仅用于1067隔离模式")
        if bundle is not None:
            if any(getattr(a,k) is not None for k in (*REQUIRED_DIRS,*REQUIRED_FILES,*LEGACY_FILES,*COMBINED_FILES,*OPTIONAL_FILES)):
                raise ValueError("运行包模式不能同时指定独立资源路径")
            for k,v in resolve_bundle(bundle).items():setattr(a,k,v)
        else:
            mandatory=("client_dat_dir","npc_dir","setup","server_map_root","mapset","client_adrn","map09")
            if any(getattr(a,k) is None for k in mandatory):
                raise ValueError("请指定完整运行包 --bundle 或全部必要资源路径")
        if isolated:
            from tools.stoneage_map_world_combined_expansion_assets import ExpansionAssetBridge
            expansion=ExpansionAssetBridge(a.expansion_first,a.expansion_residual,a.client_dat_dir,a.server_map_root)
        viewport=SourceMapViewport(expansion=expansion,map09=a.map09,actor_preview=a.actor_preview,village_exit=a.village_exit_preview,village1000=a.village1000_preview,village3000=a.village3000_preview,village_all=a.village_all_preview,server_map_root=a.server_map_root,world_gap=a.world_gap_preview,client_dat_dir=a.client_dat_dir)
        sources=load_with_status(root, lambda: desktop_sources(a))
        if sources is None:
            return 0
        facade, npc_references, shop, paid = sources
        static_assets=(a.npc_static_direction_report,a.npc_static_direction_real,a.npc_static_direction_palette)
        if any(static_assets) and not (all(static_assets) and a.npc_visual_pack is not None and a.npc_live_reference and a.npc_fixed_reference and a.npc_shop_itemset is not None and a.npc_enemy_data is not None):
            raise ValueError("静态方向参考需要完整NPC统一模式及三个私人原资源参数")
        random_assets=(a.npc_random_reference_report,a.npc_random_reference_real,a.npc_random_reference_palette)
        if any(random_assets) and not (all(random_assets) and a.npc_visual_pack is not None and a.npc_live_reference and a.npc_fixed_reference and a.npc_shop_itemset is not None and a.npc_enemy_data is not None):
            raise ValueError("随机区域参考需要完整NPC统一模式及三个私人原资源参数")
        if a.npc_visual_pack is not None:
            from tools.stoneage_character_npc_visual_layer import NpcVisualPack
            npc_visuals=NpcVisualPack(a.npc_visual_pack)
            from tools.stoneage_character_npc_text_reference import load_texts
            npc_visuals.texts,_=load_texts(a.npc_dir,npc_visuals.rows,expanded=a.npc_fixed_reference,boards=a.npc_fixed_reference)
            if a.npc_live_reference:
                from tools.stoneage_character_npc_live_visual import bind
                bind(npc_visuals,a.npc_dir,a.server_map_root,lambda:facade.coordinator.occupancy_registry)
                if a.npc_fixed_reference:
                    from tools.stoneage_character_npc_fixed_live import attach
                    attach(facade,npc_visuals)
                    if a.npc_shop_itemset is not None:
                        from tools.stoneage_character_npc_unified_reference import load_functions
                        load_functions(facade,npc_visuals,a.npc_dir,a.setup,a.npc_shop_itemset,a.npc_shop_catalogue,enemy_data=a.npc_enemy_data)
                        from contextlib import nullcontext
                        from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding
                        import sys
                        # Frozen Windows uses the pinned ordinary-zlib PNG bytes.
                        with portable_png_encoding() if sys.platform=="win32" and raw8_assets is not None else nullcontext():
                            if all(random_assets):
                                from tools.stoneage_character_npc_random_region_stable_reference import attach_reference
                                attach_reference(facade,npc_visuals,a.npc_dir,a.npc_random_reference_report,a.client_adrn,a.npc_random_reference_real,a.npc_random_reference_palette)
                            if all(static_assets):
                                from tools.stoneage_character_npc_static_direction_reference import attach_static
                                attach_static(facade,npc_visuals,a.npc_dir,a.server_map_root,a.npc_static_direction_report,a.client_adrn,a.npc_static_direction_real,a.npc_static_direction_palette)
                            if raw8_assets is not None:
                                from tools.stoneage_character_npc_raw8_fallback_complete_visual import prepare
                                from tools.stoneage_character_npc_raw8_combined_reference import attach_raw8
                                materials=prepare(raw8_assets[0],a.npc_dir,a.client_adrn,a.npc_static_direction_real,a.npc_static_direction_palette,raw8_assets[1],raw8_assets[2],execute_selector=False)
                                attach_raw8(facade,npc_visuals,a.npc_dir,a.server_map_root,a.client_dat_dir,materials)
                                from tools.stoneage_character_npc_residual_shared_combined_reference import attach_residual_shared
                                attach_residual_shared(facade,npc_visuals,a.npc_dir,a.server_map_root)
        if getattr(a,"quest_reference",None) is not None:
            if npc_visuals is None or not a.npc_fixed_reference or a.npc_dir is None:
                raise ValueError("courier reference requires unified private NPC source")
            from tools.stoneage_quest_courier_reference import bind as bind_quest_reference
            bind_quest_reference(npc_visuals,a.npc_dir,a.quest_reference)
            if a.quest_runtime:
                from tools.stoneage_quest_courier_runtime import bind_runtime
                bind_runtime(npc_visuals,a.quest_reference)
                from tools.stoneage_quest_courier_grant import bind as bind_grants
                bind_grants(npc_visuals,a.npc_dir,a.npc_shop_itemset,a.quest_reference.parent)
                if a.quest_exchange_runtime:
                    from tools.stoneage_quest_exchange_runtime import bind as bind_exchanges
                    coverage=bind_exchanges(npc_visuals,a.npc_dir,a.setup,a.npc_shop_itemset)
                    if coverage["bound_cases"]==55 and coverage["bound_sites"]==12:
                        from tools.stoneage_quest_first_counter import attach_counter
                        shop=attach_counter(shop,npc_visuals,a.npc_shop_itemset)
        if a.quiz_question is not None:
            from tools.stoneage_quest_quiz_portable import bind as bind_quiz
            bind_quiz(facade,npc_visuals,a.setup,a.npc_dir,a.npc_shop_itemset,a.quiz_question)
        app=MapWorldDesktop(root,facade,viewport,classic_ui=a.classic_ui,
                            npc_references=npc_references,npc_preview=a.npc_preview,shop=shop,
                            paid_return=paid,allow_legacy=not isolated,npc_visuals=npc_visuals)
        if isolated:
            root.title("石器时代 · 1067地图隔离候选 R2"+(" · 答题隔离候选" if a.quiz_question is not None else " · 任务交换隔离候选" if a.quest_exchange_runtime else " · 新人委托单机参考" if a.quest_runtime else " · 完整NPC参考" if raw8_assets is not None else " · NPC独立占位" if a.npc_fixed_reference else " · NPC原图参考" if npc_visuals is not None else ""))
            app.legacy_button.configure(state="disabled")
        root.deiconify()
        root.mainloop()
        return 0
    except Exception as exc:
        messagebox.showerror("石器时代 · 地图启动失败",str(exc),parent=root)
        return 2
    finally:
        if npc_visuals is not None:npc_visuals.close()
        if viewport is not None:viewport.close()
        if expansion is not None:expansion.close()
        try:root.destroy()
        except tk.TclError:pass

if __name__=="__main__":raise SystemExit(main())
