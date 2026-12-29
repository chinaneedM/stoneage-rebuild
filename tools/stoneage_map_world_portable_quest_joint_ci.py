"""Same-build frozen Windows quest acceptance; temporary private inputs only."""
import json,os,shutil,subprocess,sys
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_portable_verify import acquire
from tools.stoneage_map_world_portable_npc import report_input as legacy,fingerprint
from tools.stoneage_map_world_npc_full_visual_provision import report_input as full
from tools.stoneage_map_world_npc_reference_materials import report_input as reference
from tools.stoneage_character_npc_visual_layer import export
from tools.stoneage_item06_mixed25_item_pixels import portable_png_encoding,ASSETS
from tools.stoneage_quest_exchange_joint_smoke import validate_receipt

ROOT=Path(__file__).resolve().parents[1]
LINUX_RECEIPT="4033d6e17cbfeb1469a72dd726c6416462b5738370e669fc18df764ae204959a"


def require(ok,why):
    if not ok:raise ValueError(why)


def checked_handoffs(stdout):
    # Echo only a known numeric report, never any other frozen output.
    expected = dict(candidate_pairs=28, held_pairs=0, second_save_reloads=28,
                    remote_refusals=28, adjacent_fixtures=28, same_item_ids=6, walked_routes=0)
    line = json.dumps({"exchange_handoff_fixtures":expected}, sort_keys=True).encode("ascii")
    reports = [r for r in stdout.splitlines() if b'"exchange_handoff_fixtures"' in r]
    require(reports == [line], "missing or changed cross-site save evidence")
    return expected


def expected_one_station_fixtures():
    # Two configured starts, each with three contacts at fixed positions.
    return dict(contacts=6, declines=6, save_reloads=6, repeat_refusals=6, walked_routes=0,
                births=2, configured_balance_trials=2, wallet_changes=0, requests=2, receipts=2, deliveries=2)


def checked_one_station_fixtures(stdout):
    expected = expected_one_station_fixtures()
    line = json.dumps({"one_station_fixtures": expected}, sort_keys=True).encode("ascii")
    reports = [r for r in stdout.splitlines() if b'"one_station_fixtures"' in r or b'"one_journey"' in r]
    require(reports == [line], "missing or changed event 1 position evidence")
    return expected


def expected_two_station_fixtures():
    # Windows tests the dialogue at fixed positions. The walked journeys are Linux-only.
    return dict(contacts=8, declines=8, save_reloads=8, repeat_refusals=8, walked_routes=0,
                directions=2, draft_balance_trials=2, configured_balance_trials=2, wallet_changes=0)


def checked_two_station_fixtures(stdout):
    expected = expected_two_station_fixtures()
    line = json.dumps({"two_station_fixtures": expected}, sort_keys=True).encode("ascii")
    # Require exactly the canonical integer fields. Do not echo untrusted output on failure.
    reports = [r for r in stdout.splitlines() if b'"two_station_fixtures"' in r or b'"two_journey"' in r]
    require(reports == [line], "missing or changed event 2 position evidence")
    return expected


def checked_ticket_walk(stdout):
    expected = dict(birth_refusals=4, wallet_fixtures=4, issued=4, exchanged=2,
                    duplicate_refusals=6, save_reloads=6, position_substitutions=0,
                    injected_items=0, timed_entries=0, natural_issuances=0)
    line = json.dumps({"ticket_walk":expected}, sort_keys=True).encode("ascii")
    require([r for r in stdout.splitlines() if b'"ticket_walk"' in r] == [line],
            "missing or changed ticket walk evidence")
    return expected


def checked_counter(stdout):
    expected = dict(birth=1, stock=17, purchases=2, spent=1000, save_reloads=2, outside=True,
                    sold=False, equipped=False, quest_materials_acquired=False)
    line = json.dumps({"first_counter":expected}, sort_keys=True).encode("ascii")
    require([r for r in stdout.splitlines() if b'"first_counter"' in r] == [line],
            "missing or changed counter evidence")
    return expected


def expected_task_journals():
    common = dict(directions=2, before_accept=2, after_accept_readbacks=2,
                  after_delivery_readbacks=2, session_changes=0, save_writes=0)
    return dict(one_journal_views=dict(common, views=8, list_returns=8, after_receive_readbacks=2),
                two_journal_views=dict(common, views=6, list_returns=6))


def checked_task_journals(stdout):
    expected = expected_task_journals()
    for name, row in expected.items():
        key = json.dumps(name).encode("ascii")
        canonical = json.dumps({name: row}, sort_keys=True).encode("ascii")
        require([line for line in stdout.splitlines() if key in line] == [canonical],
                "missing or different fixed-station task journal")
    return expected


def checked_journal(stdout):
    expected = dict(entries=12, filters=4, read_only=True, exterior_doors=4,
                              guide_sites=12, guide_inputs=55, guide_issues=4)
    line = json.dumps({"courier_journal":expected}, sort_keys=True).encode("ascii")
    require([r for r in stdout.splitlines() if b'"courier_journal"' in r] == [line],
            "missing or changed frozen journal evidence")
    return expected


def main():
    require(sys.platform=="win32","Windows host required")
    out=ROOT/"dist/StoneAgeMap";exe=out/"StoneAgeMap.exe"
    source_reports=Path(os.environ["RUNNER_TEMP"])/"quest-joint-derived"
    a=legacy(source_reports/"NPC-derived-inputs.zip")
    b=full(source_reports/"NPC-full-visual-derived-inputs.zip")
    c=reference(source_reports/"NPC-reference-derived-inputs.zip")
    require(all(a[k]==b[k] for k in set(a)&set(b)),"derived input mismatch")
    with TemporaryDirectory(prefix="stoneage-frozen-quest-joint-") as tmp:
        work=Path(tmp).resolve();carrier=acquire(work);source=work/"original";source.mkdir()
        seven=shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        subprocess.run([seven,"x","-y","-o"+str(source),str(carrier)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=900)
        def find(suffix,directory=False):
            hits=[p for p in source.rglob("*") if (p.is_dir() if directory else p.is_file())
                  and p.as_posix().endswith(suffix)]
            require(len(hits)==1,"source member ambiguity")
            return hits[0]
        client=find("/SA2.5主程式/stoneage2.5/map",True)
        npc=find("/SA2.5服務端/gmsv/data/npc",True)
        server=find("/SA2.5服務端/gmsv/data/map",True)
        setup=find("/SA2.5服務端/gmsv/setup.cf")
        mapset=find("/SA2.5服務端/gmsv/data/map/mapset.txt")
        adrn=find("/SA2.5主程式/stoneage2.5/data/adrn_15.bin")
        real=find("/SA2.5主程式/stoneage2.5/data/real_15.bin")
        item=find("/SA2.5服務端/gmsv/data/itemset.txt")
        pals=[p for p in client.parent.rglob("*") if p.is_file() and p.name.casefold()=="palet_1.sap"
              and fingerprint(p)==ASSETS["Palet_1.sap"][:2]]
        require(len(pals)==1,"exact palette")
        reports=work/"reports";reports.mkdir()
        for n,raw in {**a,**b,**c}.items():(reports/n).write_bytes(raw)
        pack=work/"private-visuals.zip"
        with portable_png_encoding():
            generated=export(reports/"npc-spawn-report.json",reports/"npc-graphics-report.json",adrn,real,pals[0],pack,
                generation_graphics=reports/"npc-generation-graphics.json",template_graphics=reports/"npc-template-graphics.json",
                template_placement=reports/"npc-template-placement.json")
        require(generated==dict(visual_reference_rows=1784,floors=393,pngs_verified=1714),"private visual generation")
        receipt=work/"quest-private-receipt.json"
        command=[str(exe),"--quest-private-joint-selftest","--bundle",str(carrier),"--client",str(client),
                 "--npc",str(npc),"--server",str(server),"--setup",str(setup),"--mapset",str(mapset),"--adrn",str(adrn),
                 "--pack",str(pack),"--activity",str(reports/"npc-activity-catalogue.json"),"--itemset",str(item),
                 "--data",str(npc.parent),"--receipt",str(receipt)]
        # Never echo private command output or original dialogue on failure.
        p=subprocess.run(command,cwd=work,capture_output=True,timeout=2400)
        require(p.returncode==0 and receipt.is_file(),"frozen quest joint process failed: "+str(p.returncode))
        data=json.loads(receipt.read_text(encoding="utf-8"))
        summary=validate_receipt(data)
        require(summary["results"]=={"settled_and_reloaded":55}
                and summary["settled_sections"]==14 and summary["settled_sites"]==12
                and summary["settled_keyword_cases"]==6 and summary["receipt_sha256"]==LINUX_RECEIPT,
                "frozen exchange differs from accepted Linux receipt")
        result=dict(summary,courier_journal=checked_journal(p.stdout), **checked_task_journals(p.stdout),
                    first_counter=checked_counter(p.stdout),
                    ticket_walk=checked_ticket_walk(p.stdout),
                    one_station_fixtures=checked_one_station_fixtures(p.stdout),
                    two_station_fixtures=checked_two_station_fixtures(p.stdout),
                    exchange_handoff_fixtures=checked_handoffs(p.stdout),frozen_windows=True,same_linux_receipt=True,
                    private_sources_loaded=True,owner_natural_play_verified=False,
                    user_save_modified=False,raw_assets_published=False)
        (out/"quest-private-joint-frozen-receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
        print(json.dumps(result,sort_keys=True))
    require(all(not (out/n).exists() for n in ("runtime","assets","expansion","npc-extension",
                "npc-reference-full","npc-reference-materials","saves")),"raw material in code-only deliverable")


if __name__=="__main__":main()
