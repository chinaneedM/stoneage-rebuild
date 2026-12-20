"""Cross-reference manually transcribed early PC guide points with pinned later routes.

A guide location is not a complete directed edge or a native runtime receipt.
"""
import json
from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_missing_floor_audit import pinned

ROUTES="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"
NAMES="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"
GUIDES=(
    (7002,"伊甸游乐场",(7000,70,112),"https://news.17173.com/z/stoneage/banben/sa30-4.htm","VERSION_3_0_SECTION_UNDATED"),
    (7005,"竞速场",(7000,87,135),"https://news.17173.com/z/stoneage/banben/sa30-4.htm","VERSION_3_0_SECTION_UNDATED"),
    (7001,"动物园",(7000,30,96),"https://news.17173.com/z/stoneage/renwu/sa30_01.htm","VERSION_3_0_GUIDE_UNDATED"),
)

def inspect(routes,names):
    require(len(routes["rows"])==505 and len(routes["row_columns"])==10,"route scope")
    rows=[dict(zip(routes["row_columns"],r)) for r in routes["rows"]]
    by_floor={r["floor"]:r for r in names["result"]["rows"]}
    out=[]
    for floor,guide_name,point,url,date_role in GUIDES:
        n=by_floor[floor]
        require(n["later_reference_name"] is None,"unreviewed name promotion")
        exact=[c for c in n["server_candidates"] if c["relation"]=="EXACT_TWO_PLANES"]
        require(any(c["decoding_candidates"].get("gb18030")==guide_name+"|0" for c in exact),
                "guide name candidate absent")
        near=[]
        for row in rows:
            a,b=row["origin"],row["destination"]
            if a[0]==point[0] and b[0]==floor:
                p=a; direction="IN"
            elif b[0]==point[0] and a[0]==floor:
                p=b; direction="OUT"
            else:
                continue
            dist=abs(p[1]-point[1])+abs(p[2]-point[2])
            if dist<=1:
                near.append(dict(line=row["line"],origin=a,destination=b,distance=dist,direction=direction,
                                 line_sha256=row["line_sha256"]))
        exact_in=[r["line"] for r in near if r["distance"]==0 and r["direction"]=="IN"]
        exact_out=[r["line"] for r in near if r["distance"]==0 and r["direction"]=="OUT"]
        out.append(dict(floor=floor,guide_name=guide_name,guide_point=point,source_url=url,source_date_role=date_role,
                        exact_in=exact_in,exact_out=exact_out,near=near,
                        host_layout_exact_later=False,original_direction_authenticated=False))
    require([(r["exact_in"],r["exact_out"]) for r in out]==[([],[680]),([688],[689]),([],[])],
            "early guide cross-reference drift")
    return dict(schema="stoneage.map-world.eden-historical-entrance.r1",rows=out,
                guide_name_candidate_corroborated=3,exact_bidirectional_config_candidates=1,
                exact_return_only_candidates=1,adjacent_only_candidates=1,
                official_deployment_verified=False,new_active_edges=0,actual_arrivals=[])

def audit():
    return inspect(json.loads(pinned(ROOT/ROUTES,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa")),
                   json.loads(pinned(ROOT/NAMES,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d")))

if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))
