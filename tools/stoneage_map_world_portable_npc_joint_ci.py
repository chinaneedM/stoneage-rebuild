"""Actual frozen Windows NPC joint reference replay using exact original source.

CI only. Reuse the established unified Tk controller and source-bound camera
fixtures. This is not full map-pixel acceptance or user-computer gameplay.
"""
import json,os,shutil,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_portable_verify import acquire
from tools.stoneage_map_world_portable_npc import report_input as legacy
from tools.stoneage_map_world_npc_full_visual_provision import report_input as full
from tools.stoneage_map_world_npc_reference_materials import report_input as reference
from tools.stoneage_character_npc_visual_layer import export
from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding
from tools.stoneage_map_world_portable_npc import fingerprint
from tools.stoneage_item06_mixed25_item_pixels import ASSETS

ROOT=Path(__file__).resolve().parents[1]

def main():
    assert sys.platform=="win32"
    out=ROOT/"dist/StoneAgeMap";exe=out/"StoneAgeMap.exe"
    source_reports=Path(os.environ["RUNNER_TEMP"])/"npc-joint-derived"
    r=full(source_reports/"NPC-full-visual-derived-inputs.zip")
    a=legacy(source_reports/"NPC-derived-inputs.zip")
    p=reference(source_reports/"NPC-reference-derived-inputs.zip")
    assert all(r[k]==a[k] for k in set(r)&set(a))
    with TemporaryDirectory(prefix="stoneage-frozen-npc-joint-") as tmp:
        work=Path(tmp).resolve();carrier=acquire(work);source=work/"original";source.mkdir()
        seven=shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        subprocess.run([seven,"x","-y","-o"+str(source),str(carrier)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=900)
        def find(suffix,directory=False):
            hits=[p for p in source.rglob("*") if (p.is_dir() if directory else p.is_file()) and p.as_posix().endswith(suffix)]
            assert len(hits)==1,"source path ambiguity: "+suffix
            return hits[0]
        client=find("/SA2.5主程式/stoneage2.5/map",True)
        npc=find("/SA2.5服務端/gmsv/data/npc",True)
        server=find("/SA2.5服務端/gmsv/data/map",True)
        setup=find("/SA2.5服務端/gmsv/setup.cf")
        mapset=find("/SA2.5服務端/gmsv/data/map/mapset.txt")
        adrn=find("/SA2.5主程式/stoneage2.5/data/adrn_15.bin")
        real=find("/SA2.5主程式/stoneage2.5/data/real_15.bin")
        pals=[x for x in client.parent.rglob("*") if x.is_file() and x.name.casefold()=="palet_1.sap" and fingerprint(x)==ASSETS["Palet_1.sap"][:2]]
        assert len(pals)==1,"exact palette"
        pal=pals[0]
        index=find("/SA2.5主程式/stoneage2.5/data/spradrn_5.bin")
        spr=find("/SA2.5主程式/stoneage2.5/data/spr_4.bin")
        item=find("/SA2.5服務端/gmsv/data/itemset.txt")
        reports=work/"reports";reports.mkdir()
        for n,raw in {**r,**a,**p}.items():(reports/n).write_bytes(raw)
        pack=work/"private-visuals.zip"
        with portable_png_encoding():
            generated=export(reports/"npc-spawn-report.json",reports/"npc-graphics-report.json",adrn,real,pal,pack,
                generation_graphics=reports/"npc-generation-graphics.json",template_graphics=reports/"npc-template-graphics.json",
                template_placement=reports/"npc-template-placement.json")
        assert generated==dict(visual_reference_rows=1784,floors=393,pngs_verified=1714)
        command=[str(exe),"--npc-full-joint-runtime-selftest","--bundle",str(carrier),"--client",str(client),"--npc",str(npc),
                 "--server",str(server),"--setup",str(setup),"--mapset",str(mapset),"--adrn",str(adrn),"--pack",str(pack),
                 "--activity",str(reports/"npc-activity-catalogue.json"),"--itemset",str(item),"--data",str(npc.parent),
                 "--random-graphic-report",str(reports/"npc-random-region-graphic.json"),"--random-real",str(real),"--random-palette",str(pal),
                 "--static-direction-report",str(reports/"npc-direction-independent-appearance.json"),"--raw8-spr-index",str(index),"--raw8-spr",str(spr)]
        proc=subprocess.run(command,cwd=work,capture_output=True,encoding="utf-8",errors="replace",timeout=2400)
        if proc.returncode:
            print(proc.stdout[-5000:],flush=True);print(proc.stderr[-8000:],file=sys.stderr,flush=True);proc.check_returncode()
        print("\n".join(proc.stdout.strip().splitlines()[:-1]),flush=True)
        result=json.loads(proc.stdout.strip().splitlines()[-1]);combined=result["raw8_combined_reference"]
        assert result["actual_live_visuals"]==2017 and result["actual_canvas_registered_tags"]==1906
        assert result["actual_tk_function_windows"]==1313 and result["actual_birth_walk_save_round_trips"]==4
        assert combined["combined_reference_visuals"]==2031 and combined["combined_reference_entities"]==4318
        assert combined["actual_map_animation_frames"]==312 and combined["actual_preview_wraps"]==12
        assert combined["actual_residual_shared_draws"]==20 and combined["actual_birth_save_round_trips"]==4
        assert not combined["quest_unlocked"] and not combined["combat_enabled"] and not result["actual_full_map_scene_verified"]
        receipt=dict(frozen_windows=True,actual_private_source_joint_reference=True,actual_live_visuals=2017,
                     combined_reference_visuals=2031,combined_reference_entities=4318,actual_canvas_registered_tags=1906,
                     actual_tk_function_windows=1313,actual_animation_frames=312,actual_preview_wraps=12,actual_shared_draws=20,
                     actual_birth_walk_save_round_trips=4,actual_combined_birth_save_round_trips=4,
                     actual_full_map_scene_verified=False,all_npc_walk_routes_verified=False,
                     original_client_launched=False,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)
        print(json.dumps(receipt,sort_keys=True))
        (out/"npc-full-joint-runtime-frozen-receipt.json").write_text(json.dumps(receipt,sort_keys=True),encoding="utf-8")
    assert all(not (out/n).exists() for n in ("runtime","assets","expansion","npc-extension","npc-reference-full","npc-reference-materials","saves"))

if __name__=="__main__":main()
