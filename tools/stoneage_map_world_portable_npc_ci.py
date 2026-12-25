"""Real Windows frozen NPC installation using exact original carrier, CI only.

Only the final code/derived reports enter dist. Temporary map path fixtures
do not constitute actual gameplay or map-pixel verification.
"""
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile
from tools.stoneage_map_world_portable_verify import acquire
from tools.stoneage_map_world_portable_npc import INPUTS,report_input,find_extractor,archive_members,extract_exact,INPUT_ARCHIVE,extension_paths,SKILL_PIN,SKILL_TABLE,fingerprint
from tools.stoneage_item06_mixed25_item_pixels import ASSETS
from tools.stoneage_preserved_item_shop_r44 import EXPECTED
from tools.stoneage_map_world_bundle import REQUIRED_DIRS,REQUIRED_FILES,COMBINED_FILES

ROOT=Path(__file__).resolve().parents[1]
def main():
    if sys.platform!="win32":raise ValueError("Windows required")
    out=ROOT/"dist/StoneAgeMap"
    exe=out/"StoneAgeMap.exe"
    with TemporaryDirectory(prefix="stoneage-npc-frozen-") as tmp:
        work=Path(tmp);owner=work/"owner";owner.mkdir()
        carrier=acquire(work)
        seven=find_extractor();rows=archive_members(seven,carrier)
        for path in REQUIRED_DIRS.values():(owner/path).mkdir(parents=True)
        for path in (REQUIRED_FILES|COMBINED_FILES).values():
            p=owner/path;p.parent.mkdir(parents=True,exist_ok=True)
            if path in (REQUIRED_FILES["client_adrn"],REQUIRED_FILES["setup"]):continue
            p.write_bytes(b"unused map layout fixture")
        extract_exact(seven,carrier,rows,"/adrn_15.bin",ASSETS["adrn_15.bin"][:2],owner/REQUIRED_FILES["client_adrn"])
        extract_exact(seven,carrier,rows,"/gmsv/setup.cf",EXPECTED["setup.cf"],owner/REQUIRED_FILES["setup"])
        expansion=owner/"expansion";expansion.mkdir()
        shutil.move(carrier,expansion/"recovered25.rar")
        for name in ("first-174.zip","residual-69.zip"):(expansion/name).write_bytes(b"unused expansion layout fixture")
        receipt=work/"metadata.json"
        subprocess.run([str(exe),"--npc-metadata-selftest",str(receipt)],check=True,cwd=work,timeout=120)
        assert json.loads(receipt.read_bytes())==dict(frozen=True,npc_metadata_files=7,original_private_inputs_loaded=False)
        def invoke(bundle=owner):
            p=subprocess.run([str(exe),"--install-npc","--bundle",str(bundle),"--inputs",str(out/INPUT_ARCHIVE),"--extractor",str(seven)],
                             capture_output=True,encoding="utf-8",check=True,cwd=work,timeout=1800)
            return json.loads(p.stdout.splitlines()[-1])
        a=invoke();b=invoke()
        assert a["carrier_verified"] and a["private_extension_reopened"] and a["pngs"]==1236 and a["visuals"]==1784
        assert not a["reused"] and b["reused"] and b["pngs"]==1236 and not a["save_modified"]
        assert a["original_tables"]==6 and a["skill_table_added"] and a["skill_table_verified"]
        assert b["skill_table_verified"] and not b["skill_table_added"]
        extension=owner/"npc-extension"
        source=extension/SKILL_TABLE
        assert fingerprint(source)==SKILL_PIN
        unchanged={p.name:fingerprint(p) for p in extension.iterdir() if p.name!=SKILL_TABLE}
        # Simulate the already-delivered R6 five-table extension, with
        # original images and other files intact.
        source.unlink()
        upgrade=invoke()
        assert upgrade["reused"] and upgrade["skill_table_added"] and upgrade["skill_table_verified"]
        assert fingerprint(source)==SKILL_PIN
        assert unchanged=={p.name:fingerprint(p) for p in extension.iterdir() if p.name!=SKILL_TABLE}
        again=invoke()
        assert again["reused"] and not again["skill_table_added"]
        # Corruption must not be "repaired" by overwriting unknown bytes.
        source.write_bytes(b"held invalid original skill table")
        bad=subprocess.run([str(exe),"--install-npc","--bundle",str(owner),"--inputs",str(out/INPUT_ARCHIVE),"--extractor",str(seven)],
                           capture_output=True,encoding="utf-8",cwd=work,timeout=120)
        assert bad.returncode!=0 and source.read_bytes()==b"held invalid original skill table"
        assert unchanged=={p.name:fingerprint(p) for p in extension.iterdir() if p.name!=SKILL_TABLE}
        source.unlink()
        assert invoke()["skill_table_added"] and fingerprint(source)==SKILL_PIN
        assert not (owner/".npc-install-lock").exists() and not list(owner.glob(".npc-stage-*"))
        assert not list(owner.glob(".npc-skill-stage-*"))
        assert not (owner/"saves").exists()
        # Real old-R6 to new-code import. Exact legacy five-table extension,
        # same images and original tables, no private saves copied.
        source.unlink()
        from tools.stoneage_map_world_owner_migrate import inventory
        previous=inventory(owner)
        (owner/"saves").mkdir();(owner/"saves/private.json").write_bytes(b"private CI fixture")
        previous=inventory(owner)
        new=work/"new";new.mkdir()
        (new/"StoneAgeMap.exe").write_bytes(b"target layout fixture")
        (new/"_internal").mkdir()
        args=[str(exe),"--import-owner-resources","--source",str(owner),"--bundle",str(new)]
        migration=subprocess.run(args,capture_output=True,encoding="utf-8",check=True,cwd=work,timeout=600)
        migrated=json.loads(migration.stdout)
        assert migrated["npc_extension_verified_and_copied"] and migrated["copy_sha256_verified"] and not migrated["save_migrated"]
        assert inventory(new/"npc-extension")==inventory(extension)
        assert not (new/"saves").exists() and inventory(owner)==previous
        # Installation only adds the missing skill table in the new directory.
        new_install=invoke(new)
        assert new_install["reused"] and new_install["skill_table_added"] and new_install["skill_table_verified"]
        assert fingerprint(new/"npc-extension"/SKILL_TABLE)==SKILL_PIN
        assert unchanged=={p.name:fingerprint(p) for p in (new/"npc-extension").iterdir() if p.name!=SKILL_TABLE}
        assert inventory(owner)==previous and not (new/"saves").exists()
        assert subprocess.run(args,capture_output=True,timeout=90,cwd=work).returncode!=0
        assert inventory(owner)==previous
        assert not (out/"npc-extension").exists()
        full_result=None
        if "--full-visuals" in sys.argv[1:]:
            from tools.stoneage_map_world_npc_full_visual_provision import ARCHIVE,DIRECTORY,report_input,validate_full
            full_inputs=out/ARCHIVE;report_input(full_inputs)
            # The migrated owner has exact R7 material. Create an independent
            # save sentinel and verify all existing files across installation.
            (new/"saves").mkdir();(new/"saves/private.json").write_bytes(b"private CI fixture")
            before=inventory(new)
            full_args=[str(exe),"--install-npc-full-visuals","--bundle",str(new),"--inputs",str(full_inputs),"--extractor",str(seven)]
            def invoke_full():
                proc=subprocess.run(full_args,capture_output=True,encoding="utf-8",check=True,cwd=work,timeout=1800)
                return json.loads(proc.stdout.splitlines()[-1])
            first=invoke_full();second=invoke_full()
            assert first==dict(reused=False,legacy_unchanged=True,full_private_images=1714,save_modified=False)
            assert second==dict(reused=True,legacy_unchanged=True,full_private_images=1714,save_modified=False)
            validate_full(new/"npc-extension/visuals.zip",new/DIRECTORY)
            after=inventory(new)
            assert all(after.get(k)==v for k,v in before.items())
            assert set(after)-set(before)=={DIRECTORY,DIRECTORY+"/visuals.zip"}
            marker=new/DIRECTORY/"unexpected";marker.write_bytes(b"preserve")
            assert subprocess.run(full_args,capture_output=True,cwd=work,timeout=120).returncode!=0
            assert marker.read_bytes()==b"preserve"
            marker.unlink();assert inventory(new)==after
            assert not (out/DIRECTORY).exists()
            assert not (new/".npc-full-visual-lock").exists()
            full_result=dict(frozen_windows=True,actual_private_install=True,full_private_images=1714,
                legacy_private_images=1236,legacy_and_save_bytes_unchanged=True,reopen_reuse=True,
                unknown_target_rejected=True,actual_npc_gameplay_verified=False,raw_assets_published=False)
            (out/"npc-full-visual-frozen-receipt.json").write_text(json.dumps(full_result,sort_keys=True),encoding="utf-8")
            print(json.dumps(full_result,sort_keys=True))
            if "--reference-materials" in sys.argv[1:]:
                from tools.stoneage_map_world_npc_reference_materials import ARCHIVE as REF_INPUT,DIRECTORY as REF_DIR,PINS as REF_PINS,validate
                before_ref=inventory(new)
                args_ref=[str(exe),"--install-npc-reference-materials","--bundle",str(new),"--inputs",str(out/REF_INPUT),"--extractor",str(seven)]
                def invoke_ref(args=args_ref):
                    proc=subprocess.run(args,capture_output=True,encoding="utf-8",check=True,cwd=work,timeout=1800)
                    return json.loads(proc.stdout.splitlines()[-1])
                ref_first=invoke_ref();ref_second=invoke_ref()
                assert ref_first==dict(reused=False,verified_files=8,save_modified=False,original_client_launched=False)
                assert ref_second==dict(reused=True,verified_files=8,save_modified=False,original_client_launched=False)
                validate(new/REF_DIR)
                after_ref=inventory(new)
                assert all(after_ref.get(k)==v for k,v in before_ref.items())
                preflight=invoke_ref([*args_ref,"--preflight"])
                opts=preflight["full_reference_args"]
                assert not preflight["actual_gameplay_verified"] and Path(opts[opts.index("--npc-visual-pack")+1])==(new/DIRECTORY/"visuals.zip").resolve(strict=True)
                assert Path(opts[opts.index("--npc-raw8-client")+1])==(new/REF_DIR/"stoneage2.5").resolve(strict=True)
                marker=new/REF_DIR/"unknown";marker.write_bytes(b"preserve")
                assert subprocess.run(args_ref,capture_output=True,cwd=work,timeout=120).returncode!=0
                assert marker.read_bytes()==b"preserve";marker.unlink()
                assert inventory(new)==after_ref and not (out/REF_DIR).exists()
                result_ref=dict(frozen_windows=True,actual_private_reference_install=True,verified_original_files=6,
                    verified_derived_reports=2,full_start_args_verified=True,old_resources_and_saves_unchanged=True,
                    unknown_target_rejected=True,original_client_launched=False,actual_gameplay_verified=False,raw_assets_published=False)
                (out/"npc-reference-materials-frozen-receipt.json").write_text(json.dumps(result_ref,sort_keys=True),encoding="utf-8")
                print(json.dumps(result_ref,sort_keys=True))
                # The single-click upgrade must also work on the exact
                # already-installed owner, and not touch any existing bytes.
                if "--complete-install" in sys.argv[1:]:
                    complete=[str(exe),"--install-npc-complete","--bundle",str(new),"--inputs-dir",str(out),"--extractor",str(seven)]
                    snapshot=inventory(new)
                    proc=subprocess.run(complete,capture_output=True,encoding="utf-8",check=True,cwd=work,timeout=1800)
                    result_complete=json.loads(proc.stdout.splitlines()[-1])
                    assert result_complete["legacy"]["reused"] and result_complete["full_visuals"]["reused"] and result_complete["reference_materials"]["reused"]
                    assert result_complete["full_start_args_verified"] and not result_complete["save_modified"]
                    assert inventory(new)==snapshot
                    # Independently prove the combined command stops before
                    # private writes when any input archive is absent.
                    missing=work/"missing-derived";missing.mkdir()
                    rejected=[str(exe),"--install-npc-complete","--bundle",str(new),"--inputs-dir",str(missing),"--extractor",str(seven)]
                    assert subprocess.run(rejected,capture_output=True,cwd=work,timeout=120).returncode!=0
                    assert inventory(new)==snapshot
                    receipt_complete=dict(frozen_windows=True,complete_owner_install_reuse=True,all_three_stages_verified=True,
                        missing_input_rejected=True,old_resources_and_saves_unchanged=True,raw_assets_published=False)
                    (out/"npc-complete-install-frozen-receipt.json").write_text(json.dumps(receipt_complete,sort_keys=True),encoding="utf-8")
                    print(json.dumps(receipt_complete,sort_keys=True))


        result=dict(frozen_windows=True,actual_original_npc_install=True,private_images_verified=1236,
                    private_visual_source_rows=1784,original_tables=6,reopen_and_reuse=True,
                    legacy_skill_increment_verified=True,existing_extension_files_unchanged=True,
                    corrupt_skill_table_overwrite_denied=True,
                    actual_r6_npc_extension_migration=True,migrated_legacy_skill_increment=True,
                    source_owner_bytes_unchanged=True,save_migration_excluded=True,
                    actual_map_scene_verified=False,actual_npc_gameplay_verified=False,user_save_modified=False,
                    raw_assets_published=False)
        (out/"npc-install-frozen-receipt.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
        print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
