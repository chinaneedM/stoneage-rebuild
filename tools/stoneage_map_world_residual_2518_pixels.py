"""Physical source qualification of the remaining map aliases in original PC carriers.

Both scans independently authenticate the complete carrier and all actual ADRN
matches. No selection of ambiguous patch rows, no pixel or collision equivalence
to recovered25. No original asset publication.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_residual_alias_catalog import ROOT,PINS,inspect_catalog,verified_rows,require
from tools.stoneage_map_world_late_alias_metadata import BASE,PINS as LATE_PINS,PATCH,FIELDS,PAIR_FIELDS,NATIVE_FIELDS,inspect
from tools.stoneage_map_world_tw85_155_pixels import scan
from tools.stoneage_map_world_tw85_residual_pixels import file_identity
from tools.stoneage_adrn129_real_pair import CARRIER,acquire_tw85
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_map_world_cn50_155_original import inspect as inspect_cn
from tools.stoneage_cn50_original_resource_catalog import (
    qualify_sources,verify_four,load_root,find_entry,EXPECTED_SIZE,iso_file_slice,
    checked_layout,download_cab,extracted_inventory)

RECEIPT="research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-67-CATALOG-CI-20261219.json"
BLOB="fa45a0de6a1aa96ac20335feaf2e385f2e308621"


def scope():
    rec=json.loads(pinned(ROOT/RECEIPT,BLOB))
    require(rec["checks_passed"]==5 and rec["job_id"]==155833227419,"catalog receipt identity")
    q=rec["result"]
    wanted=set(q["screening"]["requested"])
    require(len(wanted)==2518 and len(q["client_source_rows"])==50 and len(q["server_source_rows"])==17,
            "residual catalog scope")
    require(wanted==set().union(*(set(r["missing_pixels"])|set(r["missing_collision_aliases"])
                                for r in q["client_source_rows"]),
                               *(set(r["missing_pixels"]) for r in q["server_source_rows"])),
            "residual per-floor identity")
    return q,wanted


def patch_refs(rows,wanted):
    require(len(rows)==len(wanted) and {r["alias"] for r in rows}==wanted,"patch scan scope")
    refs={r["alias"]:r["candidates"][0] for r in rows if len(r["candidates"])==1}
    held=[dict(alias=r["alias"],candidates=r["candidates"]) for r in rows if len(r["candidates"])!=1]
    return refs,held


def floor_screen(q,qualified):
    return dict(client_visual=[r["floor"] for r in q["client_source_rows"] if set(r["missing_pixels"])<=qualified],
                client_visual_and_collision_metadata=[r["floor"] for r in q["client_source_rows"]
                    if set(r["missing_pixels"])|set(r["missing_collision_aliases"])<=qualified
                    and not r["conflicting_collision_aliases"]],
                server_visual=[r["floor"] for r in q["server_source_rows"] if set(r["missing_pixels"])<=qualified])


def tw85(q,wanted):
    catalog=inspect(verified_rows(ROOT/PATCH,LATE_PINS["patch"],FIELDS),
                   verified_rows(BASE/"PAIRS-R1.tsv.gz",LATE_PINS["pairs"],PAIR_FIELDS),
                   verified_rows(BASE/"NATIVE-R1.tsv.gz",LATE_PINS["native"],NATIVE_FIELDS),
                   wanted=sorted(wanted))
    require({r["alias"] for r in catalog["rows"] if r["candidates"]}==
            set(q["screening"]["found_by_catalog"]["TW85_PATCH_JOIN"]),"patch membership drift")
    refs,held=patch_refs(catalog["rows"],wanted)
    expected=json.loads((ROOT/CARRIER).read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
    old={r["path"]:(r["size"],r["sha256"]) for r in expected}
    with tempfile.TemporaryDirectory(prefix="stoneage-tw85-2518-") as tmp:
        work=Path(tmp);report=work/"acquisition.json"
        acquire_tw85(work,report)
        obs=json.loads(report.read_bytes())["inspection"]["inventory"]["samples"][0]["files"]
        require(len(old)==len(obs)==557 and {r["path"]:(r["size"],r["sha256"]) for r in obs}==old,"557 source files")
        data=work/"msi-client/Program Files/WAYI/石器時代 魔域大冒險/data"
        adrn=data/"adrn_158.bin";real=data/"real_158.bin";palette=data/"pal/PALET_1.SAP"
        for path,pin in ((adrn,(33297600,"16ba4fa3825b2c4b6645bab8b4fe3152a262a4789c8bb89e3043a7d3f0d53681")),
                         (real,(1607321502,"e0f9c0d20fd3d9daae0701d8a872c9842e27d3da1be4d449d558c9c76d1c5f5b")),
                         (palette,(708,"32870080c47537a59beaf770b6df7bd79820fd52a23825058460900494f0b4b0"))):
            require(file_identity(path)==pin,"original file identity")
        with real.open("rb") as stream:
            rows=scan(adrn.read_bytes(),stream,1607321502,refs,initial_rgb(palette.read_bytes()))
    good={r["alias"] for r in rows if r["unique_strict_later_pixel_candidate"]}
    return dict(schema="stoneage.map-world.tw85-2518-pixels.r1",requested=len(wanted),
                source_557_files_rehashed=True,full_ADRN_records=416220,rows=rows,
                held_patch_multiplicity=held,qualified_aliases=sorted(good),
                candidate_complete_floors=floor_screen(q,good),original_collision_changed=False,
                cross_version_equivalence_verified=False,active_topology_changed=False,raw_assets_published=False)


def cn50(q,wanted):
    directory,ap,cp,ac,cc=PINS["CN50"]
    refs={r["alias"]:r for r in inspect_catalog(ROOT/"research/recovered"/directory,ap,cp,ac,cc,wanted)}
    require({k for k,r in refs.items() if r["status"]=="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE"}==
            set(q["screening"]["found_by_catalog"]["CN50"]),"CN50 effective membership drift")
    source,_,lookup=qualify_sources(ROOT)
    meta,cue_name,cue,track,carrier,url,volume,entries=load_root()
    cab=find_entry(entries,"DATA1.CAB")
    require(cab and int(cab["size"])==EXPECTED_SIZE,"CN50 source cabinet")
    prefix,status,_=iso_file_slice(url,cab,track,0,65536)
    require(status==206,"source range not honored")
    _,expected=checked_layout(prefix)
    with tempfile.TemporaryDirectory(prefix="stoneage-cn50-2518-") as d:
        root=Path(d);file=root/"DATA1.CAB"
        sha=download_cab(url,cab,track,int(carrier["size"]),file)
        require(sha==source["source"]["cab_sha256"],"CN50 original cabinet SHA")
        with file.open("rb") as stream:require(stream.read(len(prefix))==prefix,"cabinet prefix drift")
        expanded=root/"contents";expanded.mkdir()
        result=subprocess.run(["cabextract","-q","-d",str(expanded),str(file)],capture_output=True,text=True,timeout=1500)
        require(result.returncode==0,"static CAB extraction")
        inv=extracted_inventory(expanded,expected)
        require(len(inv)==413 and all(lookup.get(x["name"])==(x["size"],x["sha256"]) for x in inv),"413 originals")
        pins=verify_four(expanded,lookup)
        adrn=(expanded/"adrn_31.bin").read_bytes()
        require(len(adrn)==80*ac,"full CN50 ADRN extent")
        with (expanded/"real_31.bin").open("rb") as real:
            rows=inspect_cn(adrn,real,pins["real"]["bytes"],refs)
    good={r["alias"] for r in rows if r["full_ADRN_match_count"]==1 and
          r["candidates"][0]["status"]=="STRICT_INDEXED_PIXELS" and
          r["candidates"][0].get("saved_effective_reference_match",False)}
    return dict(schema="stoneage.map-world.cn50-2518-pixels.r1",requested=len(wanted),
                source_413_files_rehashed=True,full_ADRN_records=ac,cab_sha256=sha,source_pins=pins,
                rows=rows,qualified_aliases=sorted(good),candidate_complete_floors=floor_screen(q,good),
                cross_version_equivalence_verified=False,native_palette_verified=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--version",choices=("tw85","cn50"),required=True)
    a=p.parse_args();q,wanted=scope()
    print(json.dumps((tw85 if a.version=="tw85" else cn50)(q,wanted),sort_keys=True))
