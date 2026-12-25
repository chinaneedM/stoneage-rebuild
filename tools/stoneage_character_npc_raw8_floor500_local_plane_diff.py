"""Quantify actual floor500 static-plane discrepancies and local NPC context.

No map variant substitution. The same archive is not proof of identical
deployed maps. A locally matching reference may be reviewed separately
from global equivalence or native NPC generation.
"""
import argparse,json
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_raw8_floor500_carrier import audit as carrier_audit, CELLS, KEYS
from tools.stoneage_character_npc_unified_reference import stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_map_world_sixteen_stack_extension import parse_dat,WorldRegionRequest

CLIENT_SHA="19888b5456d4124bd03eddbc30cf30b050286a8761d1477c324fb3435ef4b09c"
SERVER_SHA="6592fc0ce5ab299841a39baac7b858ce635f1fafe66084b8ef8c39d827a838e5"
RADII=(0,1,2,4,8,16,32)

def difference(w,h,ct,co,st,so,cells):
    require(w>0 and h>0 and all(len(p)==w*h for p in (ct,co,st,so)),"exact full plane dimensions")
    td=od=both=0;bounds=None;nearest=[None]*len(cells)
    for i,(a,b,c,d) in enumerate(zip(ct,co,st,so)):
        t=a!=c;o=b!=d
        td+=int(t);od+=int(o);both+=int(t and o)
        if not (t or o):continue
        y,x=divmod(i,w)
        bounds=[x,y,x,y] if bounds is None else [min(bounds[0],x),min(bounds[1],y),max(bounds[2],x),max(bounds[3],y)]
        for j,(cx,cy) in enumerate(cells):
            dist=max(abs(x-cx),abs(y-cy))
            if nearest[j] is None or dist<nearest[j]["chebyshev_distance"]:
                nearest[j]=dict(cell=[x,y],chebyshev_distance=dist,client=[a,b],runtime=[c,d])
    local=[]
    for j,(cx,cy) in enumerate(cells):
        require(0<=cx<w and 0<=cy<h,"source coordinate bounds")
        rings=[]
        for r in RADII:
            x1,x2=max(0,cx-r),min(w-1,cx+r);y1,y2=max(0,cy-r),min(h-1,cy+r)
            n=tcount=ocount=union=0
            for y in range(y1,y2+1):
                for x in range(x1,x2+1):
                    k=y*w+x;t=ct[k]!=st[k];o=co[k]!=so[k]
                    n+=1;tcount+=int(t);ocount+=int(o);union+=int(t or o)
            rings.append(dict(radius=r,cells=n,tile_differences=tcount,object_differences=ocount,different_cells=union))
        local.append(dict(cell=[cx,cy],nearest_difference=nearest[j],windows=rings))
    return dict(total_cells=w*h,tile_differences=td,object_differences=od,both_differences=both,different_cells=td+od-both,
                difference_bounds=bounds,local=local)

def audit(stack,pack,a):
    prior=carrier_audit(stack,pack,a)
    require(prior["map_status"]=="CARRIER_PLANE_CORRESPONDENCE_HELD" and prior["client_sha256"]==CLIENT_SHA and prior["runtime_provenance"]["payload_sha256"]==SERVER_SHA,"exact accepted carrier discrepancy")
    require(len(prior["source_rows"])==2 and all(x["local_gate"]=="QUALIFIED_TEMPORARY_ADDITION" and x["original_time"]==0 and x["population_cap"]==1 for x in prior["source_rows"]),"exact source conditions")
    path,=[p for p in a.client.iterdir() if p.is_file() and p.name.casefold()=="500.dat"]
    raw=path.read_bytes();require(sha256(raw).hexdigest()==CLIENT_SHA,"exact original client DAT")
    w,h,t,o,e=parse_dat(path)
    require((w,h)==(800,800),"exact original dimensions")
    region=stack.region_provider.materialize_region(WorldRegionRequest(floor_id=500,x1=0,y1=0,x2=w-1,y2=h-1,world_profile="recovered25"))
    require(region.provenance["payload_sha256"]==SERVER_SHA,"exact runtime server payload")
    d=difference(w,h,t,o,region.payload.tile_ids,region.payload.object_ids,CELLS)
    require(d["different_cells"]>0,"retain global mismatch")
    for k,local,old in zip(KEYS,d["local"],prior["source_rows"]):
        require(old["key"]==list(k) and local["windows"][0]["different_cells"]==0,"exact original source center")
        local["key"]=list(k);local["graphic"]=old["graphic"];local["raw_direction"]=8
        local["local_gate"]=old["local_gate"]
        local["disposition"]="LOCAL_9X9_STATIC_REFERENCE_REVIEW" if local["windows"][3]["different_cells"]==0 else "LOCAL_STATIC_PLANE_HELD"
    return dict(schema="stoneage.character-npc.raw8-floor500-local-plane-diff.r1",floor=500,client_sha256=CLIENT_SHA,runtime_sha256=SERVER_SHA,
                **d,global_map_equivalence=False,original_quarantine_retained=True,original_native_generation_verified=False,
                local_reference_review_only=True,new_runtime_admissions=0,new_interactions=0,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
