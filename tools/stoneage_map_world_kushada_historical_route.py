"""Compare dated PC guide location facts with the accepted later config receipt.

Guide waypoints are not direct directed warp edges. Never infer missing edges.
"""
import json
from collections import Counter
from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_missing_floor_audit import pinned

WARP="STONEAGE-MAP-WORLD-LATER-WARP-CROSSCHECK-CI-20261220.json"
IDENTITY="STONEAGE-MAP-WORLD-LATER-SERVER-IDENTITY-CI-20261220.json"
GUIDE="https://news.17173.com/z/stoneage/content/2002-11-6/n782_698433.html"
# Numeric facts transcribed from guide, with inferred later floor reference IDs.
WAYPOINTS=(
    (60072,69,60),(60072,69,48),(60073,69,37),(60073,69,24),
    (60072,59,24),(60072,44,24),(60073,34,24),(60073,19,24),
    (60072,19,34),(60072,19,58),(60072,32,72),(60072,44,72),
    (60073,57,72),(60073,69,72),(60074,59,72),(60074,34,72),
    (60074,19,72),(60073,19,60),(60073,19,48),(60074,18,37),
    (60074,32,24),(60074,57,24),(60074,69,35),(60074,59,48),
    (60074,44,47),(60073,44,47),
)

def inspect(warp,identity):
    rows=[dict(zip(warp["row_columns"],r)) for r in warp["rows"]]
    require(len(rows)==505,"warp scope")
    by_floor={r["floor"]:r for r in identity["result"]["rows"]}
    for f,name in ((60072,"库沙达洞窟第一层|0"),(60073,"库沙达洞窟第二层|0"),(60074,"库沙达洞窟第三层|0")):
        require(any(c["relation"]=="EXACT_TWO_PLANES" and c["decoding_candidates"].get("gb18030")==name
                    for c in by_floor[f]["server_candidates"]),"later layout and name candidate")
    def pick(a,b):
        return [r["line"] for r in rows if r["origin"]==list(a) and r["destination"]==list(b)]
    points=[]
    for p in WAYPOINTS:
        cell=warp["dat_points"].get(",".join(map(str,p)))
        points.append(dict(point=p,prior_event=cell["event"] if cell else None,
                           present_in_prior_endpoint_receipt=cell is not None))
    transitions=[]
    for a,b in zip(WAYPOINTS,WAYPOINTS[1:]):
        if a[0]==b[0]:
            continue
        candidates=[dict(line=r["line"],destination=r["destination"])
                    for r in rows if r["origin"]==list(a) and r["destination"][0]==b[0]]
        transitions.append(dict(guide_from=a,guide_next=b,
            exact_direct_config=pick(a,b),same_source_and_next_floor=candidates,
            guide_next_is_proven_landing=False))
    entrance=dict(guide_point=[708,71,51],later_landing=[60072,69,84],
                  inward=pick((708,71,51),(60072,69,84)),
                  outward=pick((60072,69,84),(708,71,51)),host_full_layout_exact=False)
    require(entrance["inward"]==[1463] and entrance["outward"]==[1464],"entrance reference")
    require(len(transitions)==9 and sum(bool(t["same_source_and_next_floor"]) for t in transitions)==8
            and not any(t["exact_direct_config"] for t in transitions),"guide transitions")
    require(sum(p["present_in_prior_endpoint_receipt"] for p in points)==23
            and all(p["prior_event"]==49155 for p in points if p["present_in_prior_endpoint_receipt"]),"guide point scope")
    # The SaYiLuo guide gives two entrance coordinates; second only agrees with
    # the later reverse record at the third floor, not the forward origin.
    sai=dict(first_to_second=pick((60063,0,28),(60064,57,19)),
             second_to_third_later=pick((60064,9,6),(60065,10,12)),
             guide_second_origin=[60064,10,12],guide_second_origin_exact=False)
    require(sai["first_to_second"]==[1423] and sai["second_to_third_later"]==[1427],"sai reference")
    return dict(schema="stoneage.map-world.kushada-historical-route.r1",
                guide_url=GUIDE,guide_date="2002-11-06",entrance=entrance,
                points=points,transitions=transitions,sai=sai,
                guide_floor_id_binding_is_later_reference=True,
                original_deployment_verified=False,new_active_edges=0,actual_arrivals=[])

def audit():
    return inspect(json.loads(pinned(ROOT/WARP,"0365b5dc6bcae1e2998a3e302686866c8f4c2dfa")),
                   json.loads(pinned(ROOT/IDENTITY,"d6906e2c2393ce86a4be4b5c570c31e2f0f3419d")))

if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True))
