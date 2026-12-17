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
    require(actual==receipt["audit"],"duplicate exact source replay differs")
    return records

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

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("adrn","real","palette","output"):
        parser.add_argument("--"+key,type=Path,required=True)
    parser.add_argument("--include-equivalent",action="store_true",help="include four exact same-source duplicate-equivalent tiles")
    args=parser.parse_args()
    print(json.dumps(export(args.adrn,args.real,args.palette,args.output,include_equivalent=args.include_equivalent),sort_keys=True))

if __name__=="__main__":main()
