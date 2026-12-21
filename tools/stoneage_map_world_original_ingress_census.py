"""Original NPC subtree ingress census for isolated preserved corridors.

Every file must match the source inventory. Numeric matches are candidates,
not executable route semantics. Only coordinate triples within qualified DAT
bounds are shown; no raw dialogue, original bytes or new route is exported.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_map_world_inventory_audit import dat_inventory, require, unique
from tools.stoneage_map_world_gate_facing_replay import pinned, CHAR
from tools.stoneage_map_world_mapwarp_frontier import preserved

TARGETS=frozenset({148,817,5575,5576,5580,5582,9355,9356,9357,
                   30022,30023,30024,30025,30026})
TOKEN=re.compile(rb"(?<![0-9])("+b"|".join(str(n).encode() for n in sorted(TARGETS))+rb")(?![0-9])")
TRIPLE=re.compile(rb"(?<![0-9])("+b"|".join(str(n).encode() for n in sorted(TARGETS))
                  +rb")[ \t]*,[ \t]*([0-9]{1,10})[ \t]*,[ \t]*([0-9]{1,10})(?![0-9])")
KEY=re.compile(rb"(?:^|[|;\r\n])[ \t]*([A-Za-z_][A-Za-z0-9_]{0,31})[ \t]*:[ \t]*$")


def scan_file(raw,geometry):
    hits=Counter(int(m[1]) for m in TOKEN.finditer(raw))
    rows=[]
    for m in TRIPLE.finditer(raw):
        f,x,y=map(int,m.groups())
        bounds=geometry.get(f)
        before=raw[max(0,m.start()-96):m.start()]
        key=KEY.search(before)
        rows.append(dict(point=[f,x,y],line=raw.count(b"\n",0,m.start())+1,
                         key=key[1].decode("ascii").upper() if key else None,
                         in_qualified_dat=bounds is not None and 0<=x<bounds[0] and 0<=y<bounds[1]))
    return hits,rows


def audit(npc,mapwarp):
    index=pinned(CHAR,"a088b61a3212f7049e7793f587123ffb29bebad7")
    inventory=unique((r[0],r) for r in index["source_files"])
    paths=unique((p.relative_to(npc).as_posix(),p) for p in npc.rglob("*") if p.is_file())
    require(len(inventory)==2205 and paths.keys()==inventory.keys(),"NPC inventory mismatch")
    by_reference=defaultdict(list)
    for row in index["create_rows"]:
        for path,relation,digest in row[15]:
            if relation=="EXACT_SAME_NPC_SUBTREE_PATH":
                by_reference[path].append((row[0],row[1],row[5],digest))
    valid,_,_,_=dat_inventory()
    geometry={f:valid[f][3] for f in TARGETS if f in valid}
    counts=Counter()
    files=defaultdict(set)
    triples=Counter()
    candidates=[]
    for path,record in sorted(inventory.items()):
        raw=paths[path].read_bytes()
        require(len(raw)==record[1] and sha256(raw).hexdigest()==record[2],"NPC bytes changed")
        hits,rows=scan_file(raw,geometry)
        counts.update(hits)
        for f in hits:
            files[f].add(path)
        for row in rows:
            f=row["point"][0]
            triples[(f,"IN_DAT" if row["in_qualified_dat"] else "OUTSIDE_OR_UNKNOWN")]+=1
            if row["in_qualified_dat"]:
                refs=by_reference[path]
                require(all(r[3]==record[2] for r in refs),"script reference digest drift")
                candidates.append(dict(row,path=path,source_sha256=record[2],
                    create_refs=[list(r[:3]) for r in refs]))
    require(len(candidates)<=256,"candidate output exceeds bounded review; split scope")
    table=preserved(mapwarp)
    floors=[]
    for f in sorted(TARGETS):
        inbound=[r["line"] for r in table if r["destination"][0]==f and r["origin"][0]!=f]
        outbound=[r["line"] for r in table if r["origin"][0]==f and r["destination"][0]!=f]
        floors.append(dict(floor=f,numeric_occurrences=counts[f],files_with_token=len(files[f]),
            in_dat_triples=triples[f,"IN_DAT"],other_triples=triples[f,"OUTSIDE_OR_UNKNOWN"],
            original_table_inbound=inbound,original_table_outbound=outbound,
            create_placements=sum(r[5]==f for r in index["create_rows"])))
    return dict(schema="stoneage.map-world.original-ingress-census.r1",
                npc_files_verified=len(inventory),create_rows=len(index["create_rows"]),
                source_table_rows=len(table),floors=floors,coordinate_candidates=candidates,
                numeric_reference_is_not_route=True,dynamic_references_excluded=False,
                legitimate_external_ingress_verified=False,new_active_edges=0,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--npc",type=Path,required=True)
    p.add_argument("--mapwarp",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.npc,a.mapwarp),sort_keys=True))
