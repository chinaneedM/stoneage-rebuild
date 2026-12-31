"""Build the code-only Windows portable executable with exact traced metadata.

No proprietary map, image, original executable, account or save files included.
"""
from pathlib import Path
import hashlib,json,subprocess,sys
import PyInstaller.__main__
from tools.stoneage_map_world_expansion_desktop_metadata import desktop_runtime_metadata, MANIFEST

from tools.stoneage_map_world_observation_metadata import observation_metadata
from tools.stoneage_map_world_owner_provision import generation_metadata
from tools.stoneage_map_world_portable_npc import metadata_files as npc_metadata_files
from tools.stoneage_map_world_npc_full_desktop import metadata_files as full_npc_metadata_files
from tools.stoneage_quest_portable_metadata import metadata_files as quest_metadata_files
from tools.stoneage_quest_quiz_portable import metadata_manifest as quiz_metadata_manifest

ROOT=Path(__file__).resolve().parents[1]
DATA=[
    "research/recovered/STONEAGE-INTEGRATION59-FOUR-VILLAGE-SHOP-120-ORIGINAL-NUMERIC-TW1-PIXEL-CROSSWALK-R1.json",
    "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json",
    "game/STONEAGE-RUNTIME-GOLDEN-CONTRACT-R1.json",
    "game/STONEAGE-BATTLEMODEL-RUNTIME-GOLDEN-R1.json",
    "research/recovered/STONEAGE-25-AMBIGUOUS-WARP-CREATE-ORDER-R1.txt",
    "research/recovered/STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt",
    "research/recovered/STONEAGE-25-NPC-OVERABILITY-LINEAGE-R1.txt",
    "research/recovered/STONEAGE-25-SHADOWED-BRANCH-PROGRESSION-R1.txt",
    "research/recovered/STONEAGE-25-STABLE-NPC-TEMPLATE-BINDINGS-R1.txt",
    "research/recovered/STONEAGE-25-STABLE-NPC-TEMPLATE-PROFILES-R1.txt",
    "research/recovered/STONEAGE-25-STABLE-WORLD-CONTENT-COVERAGE-R1.txt",
    "research/recovered/STONEAGE-25-STABLE-WORLD-GEOMETRY-R1.txt",
    "research/recovered/STONEAGE-25-SUPPLEMENTAL-WORLD-AUDIT-R1.txt",
    "research/recovered/STONEAGE-MAP-SCENE-MODULE-04-955-ORIGINAL-DAT-4166-RD-PIXEL-INDEX-R1.json",
    "research/recovered/STONEAGE-MAP09-691-SOURCE-READY-SCENES-R1.json",
    "research/recovered/STONEAGE-MAP-WORLD-CONDITIONAL-INGRESS-CANDIDATES-R1.json",
    "research/recovered/STONEAGE-MAP-WORLD-GAP-IMAGE-SOURCE-R8.json",
    "research/recovered/STONEAGE-MAP-WORLD-EQUIVALENT-DUPLICATE-IMAGE-SOURCE-R1.json",
    "research/recovered/STONEAGE-MAP-WORLD-LATE-VISUAL-FALLBACK-R1.json",
    "research/recovered/STONEAGE-TW10-FIELDMAP-LINEAGE-R1.txt"
]

def main():
    if sys.platform!="win32":raise ValueError("Windows build host required")
    metadata={}
    args=["--noconfirm","--clean","--onedir","--console","--name","StoneAgeMap","--paths","."]
    expansion=desktop_runtime_metadata(ROOT)
    for name in sorted(set(DATA)|set(expansion)|set(observation_metadata(ROOT))|set(generation_metadata(ROOT))|npc_metadata_files()|full_npc_metadata_files()|quest_metadata_files(ROOT)|set(quiz_metadata_manifest(ROOT))|{MANIFEST}):
        p=ROOT/name
        raw=p.read_bytes()
        blob=subprocess.check_output(["git","show","HEAD:"+name],cwd=ROOT)
        assert raw==blob,"Windows checkout byte drift: "+name
        metadata[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        args.extend(["--add-data",name+":"+Path(name).parent.as_posix()])
    args.extend(["--collect-all","capstone","--collect-all","unicorn"])
    args.append("tools/stoneage_map_world_portable_entry.py")
    PyInstaller.__main__.run(args)
    out=ROOT/"dist/StoneAgeMap"
    for name,row in metadata.items():
        raw=(out/"_internal"/name).read_bytes()
        assert len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"]
    (out/"public-metadata-manifest.json").write_text(json.dumps(metadata,sort_keys=True),encoding="utf-8")
    # Owner-local verifier uses the same frozen application and private input.
    (out/"VerifyMaps.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --verify-maps\r\nset "RESULT=%ERRORLEVEL%"\r\necho Map acceptance exit code: %RESULT%\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"VerifyExpandedMaps.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --verify-maps --expansion-1067\r\nset "RESULT=%ERRORLEVEL%"\r\necho Map acceptance exit code: %RESULT%\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"StartExpanded.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --expansion-1067\r\nset "RESULT=%ERRORLEVEL%"\r\nif not "%RESULT%"=="0" pause\r\nexit /b %RESULT%\r\n')
    (out/"ObserveMaps.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --observe-maps\r\nset "RESULT=%ERRORLEVEL%"\r\nif not "%RESULT%"=="0" pause\r\nexit /b %RESULT%\r\n')
    (out/"ImportResources.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --import-owner-resources\r\nset "RESULT=%ERRORLEVEL%"\r\nif not "%RESULT%"=="0" pause\r\nexit /b %RESULT%\r\n')
    (out/"InstallExpansion.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --provision-expansion\r\nset "RESULT=%ERRORLEVEL%"\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"InstallFullMaps.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --provision-full-maps\r\nset "RESULT=%ERRORLEVEL%"\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"InstallNPC.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --install-npc\r\nset "RESULT=%ERRORLEVEL%"\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"StartNPC.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --start-npc\r\nset "RESULT=%ERRORLEVEL%"\r\nif not "%RESULT%"=="0" pause\r\nexit /b %RESULT%\r\n')
    (out/"InstallNPCFullVisuals.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --install-npc-full-visuals\r\nset "RESULT=%ERRORLEVEL%"\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"InstallNPCReferenceMaterials.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --install-npc-reference-materials\r\nset "RESULT=%ERRORLEVEL%"\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"StartNPCFull.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --start-npc-full\r\nset "RESULT=%ERRORLEVEL%"\r\nif not "%RESULT%"=="0" pause\r\nexit /b %RESULT%\r\n')
    (out/"InstallNPCComplete.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --install-npc-complete\r\nset "RESULT=%ERRORLEVEL%"\r\npause\r\nexit /b %RESULT%\r\n')
    (out/"StartQuestCombined.cmd").write_bytes(b'@echo off\r\n"%~dp0StoneAgeMap.exe" --start-quest-combined\r\nset "RESULT=%ERRORLEVEL%"\r\nif not "%RESULT%"=="0" pause\r\nexit /b %RESULT%\r\n')
    assert (out/"StoneAgeMap.exe").is_file()
    assert not (out/"assets").exists() and not (out/"runtime").exists() and not (out/"expansion").exists()

if __name__=="__main__":main()
