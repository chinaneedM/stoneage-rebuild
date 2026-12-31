"""Actual frozen Windows private quiz replay, with numeric-only evidence.

Separate from the existing quest release branch. No private input, map
pixels, screenshots, raw question text or owner save keys leave the
temporary workspace. Compare the exact original round receipt on the host;
the frozen executable itself reads only its two compact quiz indices.
"""
import json,os,re,shutil,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_portable_verify import acquire
from tools.stoneage_map_world_portable_npc import report_input as legacy,fingerprint
from tools.stoneage_map_world_npc_full_visual_provision import report_input as full
from tools.stoneage_map_world_npc_reference_materials import report_input as reference
from tools.stoneage_character_npc_visual_layer import export
from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding,ASSETS
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load

ROOT=Path(__file__).resolve().parents[1]
PORTABLE_RECEIPT="STONEAGE-QUEST-QUIZ-PORTABLE-START-20261231.json"
PORTABLE_BLOB="91febbd97dccbbef82318583c00d6cff0d8b197c"
WORLD_RECEIPT="STONEAGE-QUEST-QUIZ-WORLD-TRANSACTIONS-20261231.json"
WORLD_BLOB="14a7fa644001a073a59e48f24871d5e0980761eb"
ROUND_RECEIPT="STONEAGE-QUEST-QUIZ-FULL-ROUND-20261231.json"
ROUND_BLOB="5483eb4c2f02596e8e68e982cbe3bf59ba441fde"


def verify_receipt(data):
    p=_load(PORTABLE_RECEIPT,PORTABLE_BLOB)
    world=_load(WORLD_RECEIPT,WORLD_BLOB)["observation"]
    original=_load(ROUND_RECEIPT,ROUND_BLOB)["observation"]
    require(p["workflow_conclusion"]=="success" and p["checks_passed"]==25
            and p["private_install"]["verified"] and p["private_install"]["actual_extraction"]
            and p["frozen_metadata"]["frozen"] and world["verified"] and original["verified"],
            "unqualified previous numeric evidence")
    expected={k:v for k,v in dict(verified=True,rounds=44,answers=398,reward_credits=4,
        position_changes=36,temporary_save_readbacks=44,actual_tk_widgets=True,
        decline_verified=True,active_cancel_verified=True,pixel_viewport_rendered=False,
        verified_pixel_positions=[],position_fixture=True,natural_ticket_obtained=False,
        natural_route_verified=False,player_save_modified=False,raw_published=False,
        question_text_exported=False,frozen=True,private_install=p["private_install"]).items()}
    require(set(data)==set(expected)|{"rows"} and all(data[k]==v for k,v in expected.items()),
            "different frozen private summary")
    def index(rows):
        out={(r["floor"],r["mode"]):r for r in rows}
        require(len(rows)==len(out)==44,"different round population")
        return out
    accepted=index(world["rows"]);native=index(original["rows"]);observed=index(data["rows"])
    require(set(accepted)==set(native)==set(observed),"different frozen round keys")
    for key,row in observed.items():
        want=accepted[key];orig=native[key]
        extra=dict(score=orig["score"],history_sha256=orig["history_sha256"],
                   kinds=[s["kind"] for s in orig["steps"]])
        require(row==dict(want,**extra),"frozen private round differs from accepted native/world")
    return expected


def safe_diagnostic(proc):
    # Only known module basenames, line numbers and exception classes.
    # Do not print source strings, full private paths, or arbitrary output.
    stderr=proc.stderr.decode("utf-8","replace")
    frames=re.findall(r'File "[^"\r\n]*[/\\](stoneage_[a-z0-9_]+\.py)", line ([0-9]+)',stderr)
    errors=re.findall(r"(?m)^([A-Za-z]+Error|StopIteration):",stderr)
    print(json.dumps(dict(returncode=proc.returncode,frames=frames[-10:],error_types=errors[-3:]),
                     sort_keys=True),flush=True)


def main():
    require(sys.platform=="win32","Windows host required")
    out=ROOT/"dist/StoneAgeMap";exe=out/"StoneAgeMap.exe"
    reports_src=Path(os.environ["RUNNER_TEMP"])/"quiz-joint-derived"
    a=legacy(reports_src/"NPC-derived-inputs.zip")
    b=full(reports_src/"NPC-full-visual-derived-inputs.zip")
    c=reference(reports_src/"NPC-reference-derived-inputs.zip")
    require(all(a[k]==b[k] for k in a.keys()&b.keys()),"different accepted NPC inputs")
    with TemporaryDirectory(prefix="stoneage-frozen-quiz-joint-") as tmp:
        work=Path(tmp).resolve();carrier=acquire(work)
        source=work/"original";source.mkdir()
        seven=shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        subprocess.run([seven,"x","-y","-o"+str(source),str(carrier)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=900)
        def find(suffix,directory=False):
            hits=[p for p in source.rglob("*") if (p.is_dir() if directory else p.is_file())
                  and p.as_posix().endswith(suffix)]
            require(len(hits)==1,"original private source member ambiguous")
            return hits[0]
        client=find("/SA2.5主程式/stoneage2.5/map",True)
        npc=find("/SA2.5服務端/gmsv/data/npc",True)
        server=find("/SA2.5服務端/gmsv/data/map",True)
        setup=find("/SA2.5服務端/gmsv/setup.cf")
        mapset=find("/SA2.5服務端/gmsv/data/map/mapset.txt")
        adrn=find("/SA2.5主程式/stoneage2.5/data/adrn_15.bin")
        real=find("/SA2.5主程式/stoneage2.5/data/real_15.bin")
        item=find("/SA2.5服務端/gmsv/data/itemset.txt")
        question=find("/SA2.5服務端/gmsv/data/question.txt")
        pals=[p for p in client.parent.rglob("*") if p.is_file() and p.name.casefold()=="palet_1.sap"
              and fingerprint(p)==ASSETS["Palet_1.sap"][:2]]
        require(len(pals)==1,"different original palette")
        reports=work/"reports";reports.mkdir()
        for name,raw in {**a,**b,**c}.items():(reports/name).write_bytes(raw)
        pack=work/"private-visuals.zip"
        with portable_png_encoding():
            generated=export(reports/"npc-spawn-report.json",reports/"npc-graphics-report.json",adrn,real,pals[0],pack,
                generation_graphics=reports/"npc-generation-graphics.json",
                template_graphics=reports/"npc-template-graphics.json",
                template_placement=reports/"npc-template-placement.json")
        require(generated==dict(visual_reference_rows=1784,floors=393,pngs_verified=1714),
                "different qualified NPC visual source")
        receipt=work/"quiz-private-windows.json"
        options=dict(expansion_carrier=carrier,client_dat_dir=client,npc_dir=npc,server_map_root=server,
                     setup=setup,mapset=mapset,client_adrn=adrn,pack=pack,activity=reports/"npc-activity-catalogue.json",
                     itemset=item,data=npc.parent,question=question,receipt=receipt)
        cmd=[str(exe),"--quiz-private-joint-selftest"]
        for k,v in options.items():cmd.extend(("--"+k.replace("_","-"),str(v)))
        proc=subprocess.run(cmd,cwd=work,capture_output=True,timeout=2400)
        if proc.returncode or not receipt.is_file():
            safe_diagnostic(proc)
            raise ValueError("frozen private quiz process failed")
        result=json.loads(receipt.read_bytes())
        checked=verify_receipt(result)
        print(json.dumps({"quiz_frozen_private":result},sort_keys=True),flush=True)
        require(checked["frozen"],"different frozen private proof")
    require(all(not (out/n).exists() for n in ("runtime","assets","expansion","npc-extension",
        "npc-reference-full","npc-reference-materials","quiz-extension","saves")),
        "private material escaped temporary workspace")


if __name__=="__main__":main()
