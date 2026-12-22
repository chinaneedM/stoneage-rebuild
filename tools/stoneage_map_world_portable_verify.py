"""Actual frozen Windows R5 smoke using only pinned preserved source on runner.

The preservation data never enters dist or an uploaded artifact.
"""
import hashlib,json,subprocess,sys,shutil,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def acquire(folder):
    # Exact preserved carrier metadata and byte verification reused from real-start CI.
    import hashlib,html,json,re,http.cookiejar,urllib.parse,urllib.request,sys
    from pathlib import Path
    ua='Mozilla/5.0'
    expected={
      'ev7l29fw77891go':'7cb7acdecd56617132e6f284c468158917c91d542cad5b2e7b3c7774fb5630d5',
      'ytaa168o5jih0lx':'567e1ec0aeff9ea6a9ada791a339aa8f8bb8ffba83cf762e4b445fc0f1cb16bb',
    }
    op=urllib.request.build_opener(
      urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
    )
    def get(key,suffix):
      data=urllib.parse.urlencode({'quick_key':key,'response_format':'json'}).encode()
      req=urllib.request.Request(
        'https://www.mediafire.com/api/1.5/file/get_info.php',
        data=data,headers={'User-Agent':ua}
      )
      with op.open(req,timeout=60) as r:
        info=json.load(r)['response']['file_info']
      if str(info.get('hash','')).lower()!=expected[key]:
        raise SystemExit('metadata hash changed')
      with op.open(
        urllib.request.Request(info['links']['normal_download'],headers={'User-Agent':ua}),
        timeout=60
      ) as r:
        page=r.read().decode('utf-8','replace'); ref=r.geturl()
      m=re.search(r'id="downloadButton"[^>]*href="([^"]+)"',page,re.I|re.S) or re.search(r'(https://download\d+\.mediafire\.com/[^"\'<> ]+)',page,re.I)
      if not m:
        raise SystemExit('no direct link')
      path=folder/('part.'+suffix); h=hashlib.sha256()
      request=urllib.request.Request(
        html.unescape(m.group(1)),headers={'User-Agent':ua,'Referer':ref}
      )
      with op.open(request,timeout=300) as r,path.open('wb') as out:
        while True:
          block=r.read(1048576)
          if not block: break
          out.write(block); h.update(block)
      if h.hexdigest()!=expected[key]:
        raise SystemExit('hash mismatch')
    get('ev7l29fw77891go','001')
    get('ytaa168o5jih0lx','002')
    carrier=folder/"bundle.rar"
    with carrier.open("wb") as f:
        for part in ("001","002"):
            with (folder/("part."+part)).open("rb") as src:shutil.copyfileobj(src,f)
    with carrier.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()=="d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"
    return carrier

def verify_portable_metadata(out):
    """Run the release preflight in code-only pull requests too."""
    from tools.stoneage_map_world_expansion_desktop_metadata import desktop_runtime_metadata
    from tools.stoneage_map_world_observation_metadata import observation_metadata

    out=Path(out)
    expansion=json.loads((out/"expansion-frozen-receipt.json").read_bytes())
    assert expansion["frozen"] and expansion["preserved_corridor_records"]==42
    assert expansion["admission_metadata_files"]==8 and expansion["admission_metadata_bytes"]==146752
    assert (out/"StartExpanded.cmd").is_file()
    assert b"--provision-full-maps" in (out/"InstallFullMaps.cmd").read_bytes()
    assert b"--verify-maps --expansion-1067" in (out/"VerifyExpandedMaps.cmd").read_bytes()
    # A release must retain the newly accepted frozen observation entry.
    observation=json.loads((out/"observation-frozen-receipt.json").read_bytes())
    assert observation["frozen"] and observation["residual_map_tokens"]==226
    assert observation["observation_metadata_files"]==len(observation_metadata(ROOT)) and observation["fixed_owner_paths"]
    assert observation["residual_exact_names"]==56 and observation["explicit_147_variants"]==2
    assert observation["private_pixels_loaded"] is False and observation["actual_observation_gui"] is False
    assert (out/"ObserveMaps.cmd").is_file()
    # The owner migration launcher must be present and the frozen fixture passed.
    migration=json.loads((out/"migration-frozen-receipt.json").read_bytes())
    assert migration==dict(frozen=True,migration_cli=True,copy_sha256_verified=True,
        expansion_paths_verified=True,save_excluded=True,overwrite_rejected=True,private_resources_loaded=False)
    assert (out/"ImportResources.cmd").is_file()

    manifest=json.loads((out/"public-metadata-manifest.json").read_bytes())
    for verify in (desktop_runtime_metadata, observation_metadata):
        expected=verify(ROOT)
        assert verify(out/"_internal")==expected
        assert all(manifest[name]==row for name,row in expected.items())
    name="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-226-OBSERVATION-INDEX-20261220.json"
    raw=(out/"_internal"/name).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==manifest[name]["sha256"]
    assert len(raw)==manifest[name]["bytes"] and len(json.loads(raw)["rows"])==226


def main():
    if sys.platform!="win32":raise ValueError("Windows verification host required")
    out=ROOT/"dist/StoneAgeMap";exe=out/"StoneAgeMap.exe"
    verify_portable_metadata(out)
    with tempfile.TemporaryDirectory(prefix="stoneage-map-windows-") as tmp:
        work=Path(tmp)
        carrier=acquire(work);source=work/"out";source.mkdir()
        seven=shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        subprocess.run([seven,"x","-y","-o"+str(source),str(carrier)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=300)
        def find(suffix,dir=False):
            hits=[p for p in source.rglob("*") if (p.is_dir() if dir else p.is_file())
                  and p.as_posix().endswith(suffix)]
            assert len(hits)==1,"source path ambiguity: "+suffix
            return hits[0]
        d=find("/SA2.5主程式/stoneage2.5/map",True)
        n=find("/SA2.5服務端/gmsv/data/npc",True)
        c=find("/SA2.5服務端/gmsv/setup.cf")
        s=find("/SA2.5服務端/gmsv/data/map",True)
        m=find("/SA2.5服務端/gmsv/data/map/mapset.txt")
        a=find("/SA2.5主程式/stoneage2.5/data/adrn_15.bin")
        proc=subprocess.run([str(exe),"--public-runtime-smoke","--client-dat-dir",str(d),"--npc-dir",str(n),
                             "--setup",str(c),"--server-map-root",str(s),"--mapset",str(m),"--client-adrn",str(a)],
                             cwd=work,check=False,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=900)
        # The full runtime receipt is retained locally; keep CI logs bounded.
        print("\n".join(proc.stdout.strip().splitlines()[:-1]),flush=True)
        if proc.stderr:print(proc.stderr,file=sys.stderr,flush=True)
        proc.check_returncode()
        r=json.loads(proc.stdout.strip().splitlines()[-1])
        assert r["actual_recovered25_input"] is True and r["canonical_warps"]==r["destination_moves"]==r["destination_disk_reopens"]==4
        # The frozen smoke runner itself asserts exactly 12 independently
        # verified server rectangles at the four-village checkpoint. Later
        # retained-origin routes increase the final aggregate to 64.
        assert r["schema"]=="stoneage.map-world-real-start.r13"
        assert r["independent_server_views"]==64 and r["private_pixels_loaded"] is False
        assert len(r["warp_witnesses"])==4
        assert {v["witness"]["destination"][0] for v in r["warp_witnesses"]}=={1000,2000,3000,4000}
        assert all(v["witness"]["post_warp_disk_reopen"] and
                   all(v["witness"][k]["source_kind"]=="SERVER_LS2MAP_TWO_PLANE"
                       for k in ("arrival_DAT","moved_DAT")) for v in r["warp_witnesses"])
        retained=r["directed_retained_origins"]
        verified=set(retained["verified_floor_ids"])
        blocked=set(retained["unverified_ordinary_floor_ids"])
        assert len(verified)==193 and blocked==set(range(800,811))|set(range(840,851))|set(range(20302,20310))
        assert not verified & blocked and len(verified|blocked)==223
        assert not retained["complete_world_verified"] and r["admitted_warps"]==0
        print(json.dumps(dict(frozen_runtime_server_views=r["independent_server_views"],
                              canonical_warps=r["canonical_warps"],ordinary_verified=len(verified),
                              ordinary_blocked=len(blocked),private_pixels_loaded=False),sort_keys=True),flush=True)
        assert r["original_executable_executed"] is False and r["actual_tk_window_verified"] is False
        r["actual_frozen_windows_runtime"]=True
        (out/"frozen-runtime-receipt.json").write_text(json.dumps(r,sort_keys=True),encoding="utf-8")
    assert not (out/"assets").exists() and not (out/"runtime").exists() and not (out/"expansion").exists()

if __name__=="__main__":main()
