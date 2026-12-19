"""Reconcile preserved PC map corpora by source token and byte identity.

This is a metadata-only inventory. A numeric filename is not an authenticated
deployed floor ID; changed layouts and event planes remain version-scoped.
No later version replaces the recovered25 runtime or creates an entry.
"""
from collections import Counter
import json
from pathlib import Path
import re
from tools.stoneage_map_world_inventory_audit import dat_inventory, ci_result, require
from tools.stoneage_map_world_missing_floor_audit import pinned,load_ordered_materializable_runtime_topology

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
PINS={
    "STONEAGE-TW85-MAP-PAYLOAD-STRUCTURE-R1.json":"7b9233aa3876c6a0f3b2b3699964ac5d7f4d94cb",
    "STONEAGE-TW85-MIXED25-MAP-PLANE-DIFF-R1.json":"5c5d10456d1ec55bf7a1bc2a5d3969fffd338f00",
    "STONEAGE-2003-MAP-TIMELINE-R1.txt":"50a86ac87a193b683b1455f0e3ec8b74b82bdb96",
    "STONEAGE-MAP-WORLD-1067-STACK-CI-20261219.json":"b3e2a2dec1ed8850aad0702137f00db72c954982",
}


def read(name):
    return pinned(ROOT/name,PINS[name])


def token(path):
    m=re.fullmatch(r"map/([0-9]+)\.dat",path)
    require(m is not None,"numeric DAT path required")
    return int(m[1])


def classify(number,digest,dat,server):
    if number in dat:
        return "EXACT_CLIENT_BYTES" if digest==dat[number][1] else "SAME_TOKEN_DIFFERENT_CLIENT_BYTES"
    if number in server:return "SERVER_ONLY_TOKEN_OVERLAP"
    return "OUTSIDE_RECOVERED25_NUMERIC_UNION"


def audit():
    dat,_,_,_=dat_inventory()
    census=ci_result("SOURCE-CENSUS")
    server=set(census["server_only_ids"])
    union=set(dat)|server
    base=set(load_ordered_materializable_runtime_topology().topology.maps)
    stack=json.loads(read("STONEAGE-MAP-WORLD-1067-STACK-CI-20261219.json"))["result"]
    added={r["floor"] for r in stack["rows"]+stack["server_only_rows"]}
    candidate=base|added
    require(len(dat)==995 and len(server)==73 and len(union)==1068
            and len(candidate)==1067 and union-candidate=={147},"recovered25 coverage scope")
    tw=json.loads(read("STONEAGE-TW85-MAP-PAYLOAD-STRUCTURE-R1.json"))
    diff=json.loads(read("STONEAGE-TW85-MIXED25-MAP-PLANE-DIFF-R1.json"))
    rows=[]
    compared={r["path"]:r for r in diff["compared_files"]}
    absent=set(diff["tw85_paths_absent_from_mixed25"])
    require(len(tw["files"])==42 and len(compared)==35 and len(absent)==7
            and not compared.keys()&absent,"TW85 source partition")
    for r in tw["files"]:
        f=token(r["path"])
        require(r["filename_numeric_token"]==f and r["bytes"]==8+6*r["width"]*r["height"],
                "original cache layout")
        status=classify(f,r["sha256"],dat,server)
        row=dict(numeric_token=f,source_path=r["path"],geometry=[r["width"],r["height"]],
                 source_sha256=r["sha256"],status=status,candidate_token_present=f in candidate,
                 authenticated_deployed_floor=False)
        if r["path"] in compared:
            d=compared[r["path"]]
            require(f in dat and d["tw85_sha256"]==r["sha256"] and d["mixed25_sha256"]==dat[f][1]
                    and d["whole_file_equal"]==(status=="EXACT_CLIENT_BYTES"),"shared source identity")
            row["mixed25_sha256"]=d["mixed25_sha256"]
            row["ordinal_plane_equal"]=d["plane_equal"]
        else:
            require(r["path"] in absent and status=="OUTSIDE_RECOVERED25_NUMERIC_UNION","absent source identity")
        rows.append(row)
    require(len({r["numeric_token"] for r in rows})==42,"duplicate later token")
    later_extra={r["numeric_token"] for r in rows if r["status"]=="OUTSIDE_RECOVERED25_NUMERIC_UNION"}
    require(later_extra=={1214,1215,7503,8216,9000,61000,61100},"later frontier drift")
    timeline=read("STONEAGE-2003-MAP-TIMELINE-R1.txt").decode()
    line=[x for x in timeline.splitlines() if x.startswith("PAIR_ONLY_A|a=dec2003|b=preserved25|")]
    require(len(line)==1 and line[0].startswith("PAIR_ONLY_A|a=dec2003|b=preserved25|ids="),"timeline exclusive scope")
    dec_extra={int(x) for x in line[0].split("ids=")[1].split(",")}
    require(dec_extra=={8008,8100,8101} and not dec_extra&(union|later_extra),"2003 frontier drift")
    # The published timeline retains aggregate membership, not exact hashes of
    # those three exclusive files. Keep the acquisition/requalification gate.
    common={}
    for line in timeline.splitlines():
        if not line.startswith("MAP_TIMELINE|"):continue
        fields=dict(x.split("=",1) for x in line.split("|")[1:])
        f=int(fields["id"])
        require(f not in common,"duplicate timeline token")
        if f in dat:
            require(fields["p_sha256"]==dat[f][1],"timeline recovered25 byte drift")
        common[f]=fields
    # The historical emitter publishes only changed rows; stable rows are
    # counted in the aggregate header, not enumerated with individual hashes.
    totals={}
    for line in timeline.splitlines():
        if line.startswith("LINEAGE_COUNT|"):
            fields=dict(x.split("=",1) for x in line.split("|")[1:])
            totals[fields["code"]]=int(fields["maps"])
    require(totals=={"STABLE_ALL":698,"DEC_ONLY_DIVERGENCE":295,"THREE_DISTINCT":15}
            and "COUNT|common_three|1008" in timeline.splitlines(),"timeline aggregate extent")
    require(len(common)==310 and Counter(r["lineage"] for r in common.values())==
            Counter({k:v for k,v in totals.items() if k!="STABLE_ALL"}),"changed row extent")
    counts=Counter(r["status"] for r in rows)
    require(counts=={"EXACT_CLIENT_BYTES":1,"SAME_TOKEN_DIFFERENT_CLIENT_BYTES":34,
                     "OUTSIDE_RECOVERED25_NUMERIC_UNION":7},"later evidence classes")
    return dict(schema="stoneage.map-world.cross-version-map-frontier.r1",
        recovered25_union_numeric_ids=len(union),isolated_candidate_count=len(candidate),
        held_recovered25_id=147,tw85_cache_files=len(rows),tw85_status_counts=dict(counts),
        tw85_rows=rows,tw85_outside_numeric_tokens=sorted(later_extra),
        dec2003_exclusive_numeric_tokens=sorted(dec_extra),
        dec2003_exclusive_exact_bytes_requalified=False,
        timeline_common_numeric_files=sum(totals.values()),timeline_explicit_changed_rows=len(common),
        timeline_lineage_counts=totals,
        newly_cataloged_outside_numeric_tokens=sorted(later_extra|dec_extra),
        combined_numeric_reference_union=len(union|later_extra|dec_extra),
        metadata_only=True,new_original_bytes_reread=False,all_deployed_floors_authenticated=False,
        new_active_edges=0,new_runtime_maps=0,actual_arrivals=[],production_topology_changed=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))
