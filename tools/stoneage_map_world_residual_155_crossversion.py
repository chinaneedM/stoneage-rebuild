"""Cross-version candidate metadata only, for 155 absent original aliases."""
import json
from tools.stoneage_map_world_residual_alias_catalog import (
    ROOT, PINS, inspect_catalog, verified_rows,
)
from tools.stoneage_map_world_late_alias_metadata import (
    BASE, PINS as LATE_PINS, PATCH, FIELDS, PAIR_FIELDS, NATIVE_FIELDS, inspect,
)

RECEIPT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-102-VISUAL-CI-20261219.json"


def run():
    receipt=json.loads(RECEIPT.read_bytes())
    result=receipt["result"]
    if (receipt["source_head"],receipt["run_id"],receipt["job_id"],receipt["checks_passed"]) != (
            "d84428f2ec0c50f1d1868123d81ea04263ed05ca",50484273836,155772818911,5):
        raise ValueError("actual receipt identity")
    wanted={r["alias"] for r in result["decode_records"] if r["status"]=="ABSENT"}
    if len(wanted)!=155 or wanted!={k for row in result["rows"] for k in row["remaining_unqualified"]}:
        raise ValueError("residual exact alias scope")
    catalogs={}
    for version,(directory,ap,cp,ac,cc) in PINS.items():
        catalogs[version]=inspect_catalog(ROOT/"research/recovered"/directory,ap,cp,ac,cc,wanted)
    later=inspect(verified_rows(ROOT/PATCH,LATE_PINS["patch"],FIELDS),
                  verified_rows(BASE/"PAIRS-R1.tsv.gz",LATE_PINS["pairs"],PAIR_FIELDS),
                  verified_rows(BASE/"NATIVE-R1.tsv.gz",LATE_PINS["native"],NATIVE_FIELDS),
                  wanted=sorted(wanted))
    sets={v:{r["alias"] for r in rows if r["status"]=="CROSS_VERSION_EFFECTIVE_ALIAS_CANDIDATE"}
          for v,rows in catalogs.items()}
    sets["TW85_PATCH_JOIN"]={r["alias"] for r in later["rows"] if r["candidates"]}
    union=set().union(*sets.values())
    floors={v:[r["floor"] for r in result["rows"] if r["remaining_unqualified"]
               and set(r["remaining_unqualified"])<=keys] for v,keys in sets.items()}
    return dict(schema="stoneage.map-world.residual-155-crossversion.r1",
                requested=sorted(wanted),catalogs=catalogs,tw85_patch_join=later,
                found_by_catalog={v:sorted(keys) for v,keys in sets.items()},
                missing_all_saved_catalogs=sorted(wanted-union),
                candidate_complete_floors_by_single_catalog=floors,
                candidate_complete_floors_union=[r["floor"] for r in result["rows"]
                    if r["remaining_unqualified"] and set(r["remaining_unqualified"])<=union],
                native_only_tw85_aliases_scanned=False,actual_pixels_redecoded=False,
                cross_version_equivalence_verified=False,active_topology_changed=False,
                raw_assets_published=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
