"""Bind every expansion-related classic Warp record to original CREATE bytes.

Retain numeric evidence and exact source block identities. No new active
edges or inferred reciprocal paths. The original parser's template ordering
is reproduced, and its full numeric census is independently compared.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_versioned_world_geometry_probe import (
    _template_functionsets,_int,_rect_from_fields,_parse_create_geometry,
    CLASSIC_WARP_FUNCTIONSET,iter_blocks,magic_kind,parse_legacy_warp_arg)
from tools.stoneage_map_world_1067_warp_census import signature,inspect as census
from tools.stoneage_map_world_947_stack_candidate import run as stack_run

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-1067-WARP-CENSUS-CI-20261220.json"
BLOB="9a2485eb8907297a3b7cb40d4fa094b638024dff"

def row_key(row):
    return (*row["source"],*row["destination"],bool(row["timed"]))

def bind(npc,known,expected):
    index=char_index()
    pins={r[0]:r[2] for r in index["source_files"]}
    blocks={(r[0],r[1]):r for r in index["create_rows"]}
    funcs=_template_functionsets(npc)
    paths=sorted((p for p in npc.rglob("*") if p.is_file() and magic_kind(p)=="create"),
                 key=lambda p:str(p).lower())
    targets=Counter(row_key(r) for r in expected)
    matched=defaultdict(list);numeric=Counter();verified={}
    for path in paths:
        rel=path.relative_to(npc).as_posix()
        for ordinal,entries in enumerate(iter_blocks(path)):
            fields={k:v for k,v in entries if k!=b"enemy"}
            floor=_int(fields.get(b"floorid"),0)
            if floor not in known:continue
            rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
            if rect is None:continue
            for enemy_index,(_,value) in enumerate((k,v) for k,v in entries if k==b"enemy"):
                name,sep,arg=value.partition(b"|")
                if not sep or funcs.get(name.strip().lower())!=CLASSIC_WARP_FUNCTIONSET:continue
                parsed=parse_legacy_warp_arg(arg.decode("utf-8","replace"))
                if parsed is None:continue
                key=(floor,*rect,*parsed["destination"],bool(parsed["time_token"]))
                numeric[key]+=1
                if key not in targets:continue
                if rel not in verified:
                    raw=path.read_bytes()
                    require(pins.get(rel)==sha256(raw).hexdigest(),"CREATE original file identity: "+rel)
                    verified[rel]=raw
                raw=verified[rel]
                require((rel,ordinal) in blocks,"unindexed original CREATE block")
                row=blocks[rel,ordinal];start,end=row[2:4]
                require(row[5]==floor and 0<=start<end<=len(raw)
                        and sha256(raw[start:end]).hexdigest()==row[4],"CREATE block source identity")
                matched[key].append(dict(path=rel,create_ordinal=ordinal,enemy_ordinal=enemy_index,
                    create_sha256=pins[rel],byte_window=[start,end],block_sha256=row[4]))
    _,original=_parse_create_geometry(npc,set(known))
    require(numeric==Counter(signature(r) for r in original),"full classic parser numeric disagreement")
    require(Counter({k:len(v) for k,v in matched.items()})==targets,"frontier multiplicity mismatch")
    out=[]
    for key,bindings in sorted(matched.items()):
        rows=[r for r in expected if row_key(r)==key]
        require(len({r["status"] for r in rows})==1,"duplicate classification disagreement")
        out.append(dict(source=list(key[:5]),destination=list(key[5:8]),timed=key[8],
                        status=rows[0]["status"],source_bindings=bindings,
                        static_allowed_approaches=rows[0].get("static_allowed_approaches")))
    return out,len(verified),sum(numeric.values())

def inspect(stack,npc):
    old=json.loads(pinned(RECEIPT,BLOB))
    require(old["job_id"]==155857422627,"accepted census source")
    result=census(stack,npc)
    # The persisted receipt serializes tuples as JSON arrays; compare canonical JSON.
    actual=json.loads(json.dumps(result,sort_keys=True))
    require(actual==old["result"],"accepted expansion census drift: "+str(sorted(k for k in set(actual)|set(old["result"]) if actual.get(k)!=old["result"].get(k))))
    known=set(stack.world_adapter.topology.maps)
    rows,files,total=bind(npc,known,result["rows"])
    require(total==2904 and sum(len(r["source_bindings"]) for r in rows)==78,"frontier record extent")
    focused={5107,30607,30689}
    remaining=[r for r in rows if r["source"][0] in focused]
    ordinary=[r for r in remaining if r["status"]=="ORDINARY_GEOMETRY_CANDIDATE"]
    require(sum(len(r["source_bindings"]) for r in ordinary)==10,"remaining ordinary frontier scope")
    return dict(schema="stoneage.map-world.classic-frontier-source-bindings.r1",raw_classic_records=total,
        expansion_records=78,verified_original_create_files=files,rows=rows,
        remaining_source_floors=sorted(focused),remaining_ordinary_rows=ordinary,
        remaining_same_floor_rows=[r for r in remaining if r["status"]=="SAME_FLOOR_REFERENCE"],
        actual_arrivals=[],new_active_edges=0,production_topology_changed=False)

def run(bundle,client,npc,server,setup,mapset,adrn):
    return stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=lambda stack:inspect(stack,npc))["runtime_viewport"]

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
