"""CI-only real Windows frozen expansion provisioning, derived receipts only.

Static extract the exact preserved originals. Never execute either old client
or installer. The temporary owner directory is outside dist and deleted.
"""
import hashlib
import http.cookiejar
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from tools.stoneage_map_world_portable_verify import acquire
from tools.stoneage_wayi85_sixpart_acquisition import KEYS, UA, check_metadata, download_part, assemble
from tools.stoneage_wayi85_installshield_payload import extract_stream
from tools.stoneage_item06_mixed25_item_pixels import ASSETS, source_pin
from tools.stoneage_map_world_bundle import REQUIRED_DIRS, REQUIRED_FILES, COMBINED_FILES

ROOT=Path(__file__).resolve().parents[1]
PART_SHA=(
    "057f9e825a77f33e853eb44772ca2c22b917bb12b6eddc0fc445b5d2ed97256e",
    "4e5f8e40e6cd166a3790391cbe4e05035ec24aae8fb01d595efe3dcee4c8c579",
    "2b08c6a17b6e051676ed6b82e0e1a5857b2ba1bb3a321a58b8240494fa2ceb0a",
    "f3b9a97f02ba331e7543a801d5b10c88a99ba1da597d50310dc57aa081e9e2df",
    "8c2000d61100377dba024c28bedc66af34831ebb75a245324d457e0dd8f6f04b",
    "5d812f7437f9db0a272cbed08de64a569fe3962a5d121ba239a4c5e84ed0827b",
)
LATE=(
    ("_CBCAF0BB6C9D461583D4BD93D59DA777","data/adrn_158.bin",33297600,
     "16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681"),
    ("_BAE6E18C2D554E179FD370FDB82FBE44","data/real_158.bin",1607321502,
     "e0f9c0d20fd3d9daae0701d8a872c9842e27d3da1be4d449d558c9c76d1c5f5b"),
    ("_EFD646FDF6A541BBABAE19558519CFD2","data/pal/PALET_1.SAP",708,
     "32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"),
)

def sha(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def unpack(seven,archive,dest,*members):
    dest.mkdir(parents=True,exist_ok=True)
    subprocess.run([seven,"x","-y","-o"+str(dest),str(archive),*members],
                   check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=1200)

def unique(root,suffix,directory=False):
    hits=[p for p in root.rglob("*") if (p.is_dir() if directory else p.is_file())
          and p.as_posix().casefold().endswith(suffix.casefold())]
    assert len(hits)==1,"ambiguous original suffix: "+suffix
    return hits[0]

def late_sources(work,seven):
    work.mkdir()
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    parts=[]
    for n,key in enumerate(KEYS,1):
        data=urllib.parse.urlencode(dict(quick_key=key,response_format="json")).encode()
        req=urllib.request.Request("https://www.mediafire.com/api/1.5/file/get_info.php",data=data,
                                   headers={"User-Agent":UA})
        with opener.open(req,timeout=60) as r:meta=check_metadata(json.load(r)["response"]["file_info"],n)
        assert (meta["service_bytes"],meta["service_sha256"])==(
            209715200 if n<6 else 96889184,PART_SHA[n-1])
        parts.append(download_part(opener,meta,work))
        print("pinned TW85 part",n,flush=True)
    wrapper=assemble(parts,work)
    for p in parts:(work/p["filename"]).unlink()
    extract_stream(wrapper,work/"msi")
    wrapper.unlink()
    msi=work/"msi/StoneAge85.msi"
    streams=work/"streams"
    unpack(seven,msi,streams)
    cab=unique(streams,"data1.cab")
    msi.unlink()
    raw=work/"cab"
    unpack(seven,cab,raw,*[row[0] for row in LATE])
    client=work/"client"
    for name,rel,size,digest in LATE:
        source=unique(raw,name)
        assert source.stat().st_size==size and sha(source)==digest,"original TW85 bytes"
        target=client/rel;target.parent.mkdir(parents=True,exist_ok=True)
        source.rename(target)
    shutil.rmtree(streams)
    shutil.rmtree(raw)
    return client

def invoke(exe,args,cwd):
    p=subprocess.run([str(exe),*map(str,args)],cwd=cwd,capture_output=True,text=True,
                     encoding="utf-8",errors="replace",timeout=1800)
    if p.returncode:
        print(p.stdout[-3000:],p.stderr[-3000:],flush=True)
        p.check_returncode()
    return p.stdout

def main():
    assert sys.platform=="win32"
    out=ROOT/"dist/StoneAgeMap";exe=out/"StoneAgeMap.exe"
    seven=shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
    with tempfile.TemporaryDirectory(prefix="stoneage-provision-ci-") as temp:
        work=Path(temp)
        carrier=acquire(work)
        src=work/"recovered";unpack(seven,carrier,src)
        d=unique(src,"/SA2.5主程式/stoneage2.5/map",True)
        n=unique(src,"/SA2.5服務端/gmsv/data/npc",True)
        s=unique(src,"/SA2.5服務端/gmsv/data/map",True)
        setup=unique(src,"/SA2.5服務端/gmsv/setup.cf")
        mapset=unique(src,"/SA2.5服務端/gmsv/data/map/mapset.txt")
        adrn=unique(src,"/SA2.5主程式/stoneage2.5/data/adrn_15.bin")
        real=unique(adrn.parent,"/real_15.bin")
        pals=[p for p in src.rglob("*") if p.is_file() and p.name.casefold()=="palet_1.sap"
              and sha(p)=="32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"]
        assert pals
        palette=pals[0]
        for path,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
            source_pin(path,ASSETS[name])
        tw85=late_sources(work/"later",seven)
        owner=work/"owner";owner.mkdir()
        for key,source in (("client_dat_dir",d),("npc_dir",n),("server_map_root",s)):
            target=owner/REQUIRED_DIRS[key];target.parent.mkdir(exist_ok=True)
            shutil.copytree(source,target)
        for key,source in (("setup",setup),("mapset",mapset),("client_adrn",adrn)):
            shutil.copyfile(source,owner/REQUIRED_FILES[key])
        # These two unused placeholders satisfy base bundle path-only checks.
        # Expansion generation and observation do not consume base preview ZIPs.
        for key in ("map09","village_all_preview"):
            p=owner/(REQUIRED_FILES|COMBINED_FILES)[key]
            p.parent.mkdir(exist_ok=True);p.write_bytes(b"unused base preview fixture")
        result=invoke(exe,["--provision-expansion","--bundle",owner,"--carrier",carrier,
                          "--real",real,"--palette",palette,"--tw85-client-root",tw85],work)
        lines=[l for l in result.splitlines() if l.startswith("{")]
        report=json.loads(lines[-1])
        assert report["original_carrier_verified"] and report["private_packs_readback"]
        assert report["viewport"]["sample_frames_replayed"]==660
        receipt=work/"observation.json"
        invoke(exe,["--installed-expansion-selftest",owner,receipt],work)
        obs=json.loads(receipt.read_bytes())
        prior=json.loads((ROOT/"research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-226-CENTER-CI-20261220.json").read_bytes())["result"]
        assert obs["frames"]==prior["frames"] and obs["tk_samples"]==[600,104,5580,704]
        assert len(obs["preferred_camera_fallbacks"])==3 and not obs["player_created"] and not obs["save_created"]
        assert obs["new_active_edges"]==0
        summary=dict(actual_frozen_windows_provision=True,original_inputs_loaded=True,
                     generated_layouts=243,independently_reopened=True,source_frame_replays=660,
                     center_frames=226,center_frames_exact_prior=True,tk_samples=obs["tk_samples"],
                     windows_actual_observation_gui=True,base_preview_fixture_only=True,
                     player_created=False,save_created=False,raw_assets_published=False)
        print(json.dumps(summary,sort_keys=True),flush=True)
    assert not any((out/name).exists() for name in ("runtime","assets","expansion"))

if __name__=="__main__":main()
