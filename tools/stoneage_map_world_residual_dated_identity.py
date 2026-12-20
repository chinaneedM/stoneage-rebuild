"""Dated evidence for the 170 residual maps with no exact server name.

Compare fixed derived receipts; this is not a fresh archive extraction.
"""
from collections import Counter
import json
import re
from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_missing_floor_audit import pinned

PINS={
    "STONEAGE-MAP-WORLD-RESIDUAL-IDENTITY-CI-20261220.json":"13e19548057033bb6bc9be0f107f276c4983a5a1",
    "STONEAGE-HISTORICAL-MAPEXE-INVENTORY-R1.txt":"09a596daa9e760ffb972f0910f27019901ea8c85",
    "STONEAGE-2003-MAP-TIMELINE-R1.txt":"50a86ac87a193b683b1455f0e3ec8b74b82bdb96",
}

def fields(line):
    return unique(tuple(x.split("=",1)) for x in line.split("|")[1:])

def compare(identity,june,timeline):
    require(identity["counts"]=={"EXACT_LAYOUT_NAME":56,"NO_EXACT_LAYOUT_NAME":170},"identity scope")
    header=fields(june.splitlines()[0])
    require(header["sha256"]=="372426e46765a1cf479041bdafc1d3e58fb019117d00d0b43d6a5f796620776e"
            and "20030623234451id_" in header["final"],"June archive identity")
    inventory={}
    for line in june.splitlines():
        if not line.startswith("DAT|"):
            continue
        row=fields(line)
        match=re.fullmatch(r"map/([0-9]+)\.dat",row["path"],re.I)
        if match:
            floor=int(match[1])
            require(floor not in inventory,"duplicate June token")
            inventory[floor]=row
    require(len(inventory)==1008,"June numeric scope")
    changes=unique((int(row["id"]),row) for row in
        (fields(l) for l in timeline.splitlines() if l.startswith("MAP_TIMELINE|")))
    require(len(changes)==310,"explicit timeline scope")
    result=[]
    for row in identity["rows"]:
        if row["name_status"]!="NO_EXACT_LAYOUT_NAME":
            continue
        f=row["floor"]
        require(row["name"] is None and row["layout"]==f"DAT/{f}","unresolved visual identity")
        j=inventory[f]
        require(j["valid_three_layer"]=="1" and row["payload_sha256"]==j["sha256"],"June exact DAT identity")
        t=changes.get(f)
        if t is not None:
            require(t["lineage"]=="DEC_ONLY_DIVERGENCE" and
                    t["j_sha256"]==t["p_sha256"]==j["sha256"] and
                    t["d_sha256"]!=j["sha256"],"explicit changed December identity")
        result.append(dict(floor=f,layout=row["layout"],june_path=j["path"],
            june_sha256=j["sha256"],geometry=[int(j["width"]),int(j["height"])],
            december_status="EXPLICIT_DIFFERENT" if t else "NO_EXPLICIT_ROW",
            december_sha256=t["d_sha256"] if t else None, name=None))
    require(len(result)==170 and len({r["floor"] for r in result})==170,"residual scope")
    counts=dict(Counter(r["december_status"] for r in result))
    require(counts=={"EXPLICIT_DIFFERENT":54,"NO_EXPLICIT_ROW":116},"dated partition")
    return dict(schema="stoneage.map-world.residual-dated-identity.r1",
        june_archive_capture="2003-06-23T23:44:51Z",june_exact=170,
        december_counts=counts,rows=result,original_bytes_reextracted=False,
        official_deployment_verified=False,new_active_edges=0,actual_arrivals=[])

def audit():
    data={name:pinned(ROOT/name,blob).decode() for name,blob in PINS.items()}
    a,b,c=data.values()
    return compare(json.loads(a)["result"],b,c)

if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))
