"""Owner-local exact decoded gap tiles; never publish original PNGs."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import argparse
import json
import zipfile
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-GAP-IMAGE-SOURCE-R8.json"

def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def load_receipt():
    r=json.loads(REPORT.read_bytes())
    require(r["schema"]=="stoneage.map-world.gap-image-source-log-receipt.r1" and
            r["source_head"]=="11577f0107b1cc54a8c30a864e1199345a00a376" and
            r["source_tree"]=="0c8b58acef434c6ee8cfec97a7bb02af2ca98106" and
            r["run_id"]==50070501732 and r["job_id"]==154364445353 and r["checks_passed"]==5,
            "gap source receipt identity")
    d=r["decode"]
    require(d["status_counts"]=={"ABSENT":4,"AMBIGUOUS":4,"strict":1528} and
            d["decoded_alias_count"]==1528 and d["attempted"]==1536 and
            d["raw_assets_published"] is False and d["private_runtime_admission_verified"] is False,
            "gap source receipt scope")
    rows=d["records"]
    require(len(rows)==len({x["alias"] for x in rows})==1536 and
            {x["alias"] for x in rows}=={k for f in r["coverage"]["visual_gap_details"] for k in f["missing_image_aliases"]},
            "gap source receipt inventory")
    require(sum(x["status"]=="strict" for x in rows)==1528,"gap source strict count")
    return r

def strict_records(r):
    return {x["alias"]:x for x in r["decode"]["records"] if x["status"]=="strict"}

DUPLICATE_REPORT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-EQUIVALENT-DUPLICATE-IMAGE-SOURCE-R1.json"

def equivalent_records(report):
    require(report["schema"]=="stoneage.map-world.equivalent-duplicate-receipt.r1" and
            report["source_head"]=="035eb2a15da42c848c746eff52abebe1a0cfe480" and
            report["run_id"]==50081756706 and report["job_id"]==154404116084 and report["checks_passed"]==5,
            "duplicate source receipt identity")
    audit=report["audit"]
    require(audit["source_pins_verified"] is True and audit["admitted_new_aliases"]==0 and
            audit["native_selector_verified"] is False and audit["raw_assets_published"] is False,
            "duplicate source receipt scope")
    require(sorted(row["alias"] for row in audit["rows"])==[8326,8327,8328,10651,10681,15402,15404,15999],
            "duplicate source inventory")
    out={}
    fields=("width","height","xoff","yoff","indices_sha256","candidate_png_sha256","rd_sha256","nonstorage_record_sha256")
    for row in audit["rows"]:
        alias=row["alias"]
        candidates=row["candidates"]
        if alias not in (8326,8327,8328,15999):
            require(not candidates and row["relation"]=="ABSENT_FROM_THIS_SOURCE","absent source changed")
            continue
        require(row["relation"]=="PIXELS_AND_NONSTORAGE_FIELDS_EQUIVALENT" and len(candidates)==2 and
                candidates[0]["index"]!=candidates[1]["index"] and all(c["status"]=="strict" for c in candidates)
                and all(candidates[0][k]==candidates[1][k] for k in fields),"duplicate equivalence drift")
        out[alias]={k:candidates[0][k] for k in fields}
        out[alias].update(alias=alias,status="strict",source_kind="EXACT_SAME_SOURCE_DUPLICATE_EQUIVALENCE")
    require(set(out)=={8326,8327,8328,15999},"duplicate alias scope")
    return out

def verify_equivalent(adrn,real,palette,emit_png=None):
    from tools.stoneage_map_world_residual_physical import audit
    receipt=json.loads(DUPLICATE_REPORT.read_bytes())
    records=equivalent_records(receipt)
    actual=audit(adrn,real,palette,emit_png=emit_png)
    if actual!=receipt["audit"]:
        # Bounded derived-field diagnostic, never print entire source receipts.
        def differences(a,b,path="audit"):
            if type(a)!=type(b):
                yield (path,type(a).__name__,type(b).__name__)
            elif isinstance(a,dict):
                for key in sorted(a.keys()|b.keys()):
                    if key not in a or key not in b:
                        yield (path+"."+key,"present" if key in a else "missing","present" if key in b else "missing")
                    else:
                        yield from differences(a[key],b[key],path+"."+key)
            elif isinstance(a,list):
                if len(a)!=len(b):yield (path+".length",len(a),len(b))
                for i,(x,y) in enumerate(zip(a,b)):
                    yield from differences(x,y,path+"["+str(i)+"]")
            elif a!=b:
                yield (path,str(a)[:100],str(b)[:100])
        from itertools import islice
        from PIL import features, __version__ as pillow_version
        import zlib
        info=dict(pillow=pillow_version,pillow_zlib=features.version_codec("zlib"),
                  python_zlib=zlib.ZLIB_RUNTIME_VERSION,
                  differences=list(islice(differences(actual,receipt["audit"]),16)))
        raise ValueError("duplicate exact source replay differs: "+json.dumps(info,sort_keys=True))
    return records

LATE_REPORT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-LATE-VISUAL-FALLBACK-R1.json"
LATE_IDS={10651,10681,15402,15404}

def late_visual_records(receipt):
    """Qualified later-PC fallback only; never an assertion of early equivalence."""
    require(receipt["schema"]=="stoneage.map-world.late-visual-fallback-receipt.r1" and
            receipt["source_head"]=="82178853b201d52ce9253636d4d99cb4309a8abc" and
            receipt["run_id"]==50096540769 and receipt["job_id"]==154456609844 and
            receipt["checks_passed"]==5 and receipt["policy"]=="LATER_PC_VISUAL_FALLBACK_ONLY_NOT_EARLY_EQUIVALENCE"
            and receipt["original_floor_payloads_unchanged"] is True and
            receipt["original_collision_unchanged"] is True,"late visual receipt identity")
    audit=receipt["audit"]
    require(audit["schema"]=="stoneage.map-world.tw85-residual-pixels.r1" and
            audit["source_557_files_rehashed"] is True and audit["source_required_graphics_files_rehashed"] is True and
            audit["full_ADRN_records"]==416220 and
            audit["shared_palette_sha256"]=="32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0" and
            audit["admitted_new_aliases"]==0 and all(audit[k] is False for k in
                ("cross_version_equivalence_verified","native_selector_verified","original_renderer_verified",
                 "raw_assets_published","early_map_geometry_replaced")),"late source receipt scope")
    original=load_receipt()["decode"]["records"]
    require({r["alias"] for r in original if r["status"]=="ABSENT"}==LATE_IDS,"late fallback original absence scope")
    require(len(audit["rows"])==4 and {r["alias"] for r in audit["rows"]}==LATE_IDS,"late alias scope")
    expected={10651:(240610,76,80,-32,-48,"6458286af9bd350a2be83051e99d9011ef0eef9948c2e61f901b8599ca9f597f","edeba59669d2b12b7cfcc2a822a4fa3ae5576325c6c89e821c19a28a5972626f","f0e58e6f5dfbd18b72c4132daa20758010c9228ac0d31bfe766a88a962b5017a","70f37d1cdfd8a15c3c913ec3fe84afef69e7acfdfb883a72148358f165d83de6","c96e4627f694ae07e16bc5efd6c3fc4bae8762668865e44316ad2485261d96d3"),
              10681:(240635,96,77,-44,-63,"39c4e74829dd9044961601c669abeaac06c6922e50a8a6b3ba1c3d42634ac817","cb242cd52f94f45555539594ac8d11580ca65a2c48372c94b45d81ee1d3db770","a513e3ed4c03323cee7e4468c91fc8775d4189d9baf2ad9f3af0c5f757d95585","35cbfb3ecc2e64f902dd5b22e1e5c56b1e2196044915e6d824881203bd454ddf","6e8ba5c0967224f20d06c0bef494beec67d3ac9fddba79d9b0f058cc48da746e"),
              15402:(321888,640,738,-312,-719,"92e571e1d31c350ef51771d294c83acd92150bd828491f19899df1be245de423","ff10257273e316d8bdc6de51d7315b5fa8295fe65f474e64a8c9fcb31441862f","00b225a5ad138db9772039d9ed2f33eaf547378ba87fdf86f89782977ca74a81","fd8d284637668eeadb55b158bb60d0fe09a8dae459009281c045239199d749d6","dbc35533bfd90cdbe6707d8a270ad9b3a39271b16bf32157063f3fe85eed7741"),
              15404:(321890,736,859,-411,-821,"115fcafb201d6a6192d24006b7acd14e393cebe522fb398c4f410ff1c39897f4","6428b36edf72148b8e705a436d3d140bd641534292886032e1406fbc6cf75c75","5ac11400996d2454fb4f855c7b38b750ed20cc3afccb4f545fbdbd0607ff20c4","b10f376b6592e5081ee00dac75e425427f652fd1d6d875b77098e0cb903a135b","4b6720e4bbd9d494bea7f6637b1c110bc7ebcda836729560feaf2f52e057ec1c")}
    out={}
    for row in audit["rows"]:
        alias=row["alias"];candidates=row["candidates"]
        require(row["physical_match_count"]==1 and len(candidates)==1,"late alias multiplicity")
        c=candidates[0]
        require(c["exact_repair_native_match"] is True and c["decode_status"]=="strict" and c["bitmapno"]==c["index"] and
                tuple(c[k] for k in ("index","width","height","xoff","yoff","record_sha256","attr_sha256",
                    "rd_sha256","indices_sha256","png_sha256"))==expected[alias],"late visual source identity drift")
        out[alias]={k:c[k] for k in ("width","height","xoff","yoff","indices_sha256","rd_sha256")}
        out[alias].update(alias=alias,status="strict",candidate_png_sha256=c["png_sha256"],
                          source_kind="LATER_PC_TW85_VISUAL_FALLBACK_NOT_EARLY_EQUIVALENCE")
    return out

class GapAssets:
    def __init__(self,path):
        self.records=strict_records(load_receipt())
        self.archive=zipfile.ZipFile(path)
        try:
            names=self.archive.namelist()
            old_names={f"tiles/{k}.png" for k in self.records}
            if set(names)!=old_names:
                extra=equivalent_records(json.loads(DUPLICATE_REPORT.read_bytes()))
                require(not set(extra)&set(self.records),"duplicate image overlaps old strict receipt")
                self.records.update(extra)
            complete_names={f"tiles/{k}.png" for k in self.records}
            if set(names)==complete_names|{f"tiles/{k}.png" for k in LATE_IDS}:
                late=late_visual_records(json.loads(LATE_REPORT.read_bytes()))
                require(not set(late)&set(self.records),"late visual overlaps prior sources")
                self.records.update(late)
            require(len(names)==len(set(names))==len(self.records) and
                    set(names)=={f"tiles/{k}.png" for k in self.records},"gap image archive inventory")
        except BaseException:
            self.close()
            raise

    def close(self):
        self.archive.close()

    def load(self,key):
        require(type(key) is int and key in self.records,"gap image alias not admitted")
        row=self.records[key]
        raw=self.archive.read(f"tiles/{key}.png")
        require(sha256(raw).hexdigest()==row["candidate_png_sha256"],"gap PNG identity")
        with Image.open(BytesIO(raw)) as im:
            require(im.mode=="P" and im.size==(row["width"],row["height"]) and
                    sha256(im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()).hexdigest()==row["indices_sha256"],
                    "gap indexed pixels identity")
            rgba=im.convert("RGBA")
        return rgba,{k:row[k] for k in ("width","height","xoff","yoff")}

def export(adrn,real,palette,output,*,include_equivalent=False):
    from tools.stoneage_map_world_real_start_smoke import verify_missing_images
    output=Path(output).resolve()
    require(not output.exists() and output!=ROOT and ROOT not in output.parents,
            "new private output outside repository required")
    receipt=load_receipt()
    try:
        with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as z:
            actual=verify_missing_images(receipt["coverage"],adrn,real,palette,
                emit_png=lambda key,png:z.writestr(f"tiles/{key}.png",png))
            if include_equivalent:
                verify_equivalent(adrn,real,palette,emit_png=lambda key,png:z.writestr(f"tiles/{key}.png",png))
        require(actual["records"]==receipt["decode"]["records"],"gap source exact replay differs")
        reader=GapAssets(output)
        try:
            for key in reader.records:
                reader.load(key)
        finally:
            reader.close()
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    return {"private_candidate_pngs_verified":len(strict_records(receipt))+(4 if include_equivalent else 0),
            "private_runtime_admission_verified":False,"original_renderer_verified":False,
            "raw_assets_published":False}

def combine_private(base,candidate,output):
    """Compose existing 1532 same-source images and exactly four later visuals.
    Never mutate either input, emit only to a new owner-local path.
    """
    from tools.stoneage_map_world_tw85_residual_pixels import verify_private_archive
    output=Path(output).resolve()
    require(not output.exists() and output!=ROOT and ROOT not in output.parents,
            "new private output outside repository required")
    receipt=json.loads(LATE_REPORT.read_bytes())
    late=late_visual_records(receipt)
    base_reader=GapAssets(base)
    created=False
    try:
        require(len(base_reader.records)==1532 and not LATE_IDS&set(base_reader.records),
                "base must be complete 1532 same-source gap archive")
        with zipfile.ZipFile(candidate) as extra:
            report=json.loads(extra.read("candidate-report.json"))
            require(report["rows"]==receipt["audit"]["rows"] and
                    report["shared_palette_sha256"]==receipt["audit"]["shared_palette_sha256"] and
                    report["later_same_path_map_context"]==receipt["audit"]["later_same_path_map_context"],
                    "local late candidate differs from accepted source")
            verify_private_archive(candidate,report)
            with zipfile.ZipFile(output,"x",compression=zipfile.ZIP_DEFLATED) as z:
                created=True
                for key in sorted(base_reader.records):
                    base_reader.load(key)
                    z.writestr(f"tiles/{key}.png",base_reader.archive.read(f"tiles/{key}.png"))
                for key in sorted(late):
                    z.writestr(f"tiles/{key}.png",extra.read(f"tiles/{key}.png"))
        combined=GapAssets(output)
        try:
            require(len(combined.records)==1536,"complete gap inventory")
            for key in combined.records:combined.load(key)
        finally:combined.close()
    except BaseException:
        if created:output.unlink(missing_ok=True)
        raise
    finally:base_reader.close()
    return dict(private_candidate_pngs_verified=1536,later_visual_fallback_aliases=sorted(late),
                original_collision_changed=False,original_floor_payloads_changed=False,
                private_runtime_joint_verified=False,original_renderer_verified=False,raw_assets_published=False)

def main():
    import sys
    if len(sys.argv)>1 and sys.argv[1]=="combine":
        parser=argparse.ArgumentParser(description=combine_private.__doc__)
        for name in ("base","candidate","output"):parser.add_argument("--"+name,type=Path,required=True)
        a=parser.parse_args(sys.argv[2:])
        print(json.dumps(combine_private(a.base,a.candidate,a.output),sort_keys=True))
        return
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("adrn","real","palette","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--include-equivalent",action="store_true",help="include four exact same-source duplicate-equivalent tiles")
    args=parser.parse_args()
    print(json.dumps(export(args.adrn,args.real,args.palette,args.output,include_equivalent=args.include_equivalent),sort_keys=True))

if __name__=="__main__":main()
