"""Pinned PC preservation records: screen regional ingress, never enable travel."""
from collections import defaultdict
from hashlib import sha1
import json
from pathlib import Path
from tools.stoneage_map_world_region_frontier import (
    GEOMETRY,COVERAGE,ROOT,ROW,read_pinned,closure,
)
from tools.stoneage_transport_core_model import (
    init_state,depart,reach_current_target,finish_terminal,wait_departure_ready,
)

WARP=ROOT/"STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json"
TRANSIT=ROOT/"STONEAGE-GAMEPLAY06-ORIGINAL-TRANSPORT-WINDOW-AND-ITEMPOOL-SOURCE-R1.json"
PINS={WARP:"006f47a7aed7a565a643d6bf0d1f477a584d63db",
      TRANSIT:"2a79da65333b6bfbe20de52d15cad3690af0370c"}

def pinned_json(path):
    raw=path.read_bytes()
    if sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=PINS[path]:
        raise ValueError("transport source blob drift")
    return json.loads(raw)

def turnaround_reference(points,oneway,wait):
    """Fixed-descendant model fixture, not original executable or route movement."""
    state=init_state(kind="air",route_count=1,selected_route=1,
                     selected_route_points=points,now=0,waittime=wait,oneway=oneway)
    assert not wait_departure_ready(state,wait) and wait_departure_ready(state,wait+1)
    state=depart(state)["state"]
    visited=[]
    for _ in range(points-1):
        visited.append(state.routepoint)
        step=reach_current_target(state,points,now=1000)
        state=step["state"]
    assert step["terminal"] and visited==list(range(2,points+1))
    assert not finish_terminal(state,now=1003,new_route=1,new_route_points=points)["changed"]
    turn=finish_terminal(state,now=1004,new_route=1,new_route_points=points)
    assert turn["changed"] and turn["discharge_whole_transport_party"]
    reverse=turn["state"]
    assert reverse.roundtrip==1 and reverse.routepoint==points-1
    assert reverse.mode==(1 if oneway==1 else 0)
    return dict(forward_point_indices=visited,reverse_first_index=reverse.routepoint,
                reverse_waiting_mode=reverse.mode==0,reverse_direction=reverse.roundtrip,
                terminal_discharges_party=True,native_execution=False)

def census(raw,coverage,warp,transport):
    known=set(coverage["graph"]["reachable_floor_ids"])
    remaining=set(coverage["graph"]["unreachable_floor_ids"])
    all_floors=known|remaining
    assert len(known)==223 and len(remaining)==603 and not known&remaining
    adj=defaultdict(set)
    for line in raw.splitlines():
        if not line.startswith("MATERIALIZABLE_WARP|"):continue
        m=ROW.fullmatch(line)
        if not m:raise ValueError("geometry row drift")
        a,b,t=map(int,m.groups())
        assert a in all_floors and b in all_floors
        if not t:adj[a].add(b)
    region=closure(adj,5100,all_floors)-known
    assert len(region)==79 and all(closure(adj,f,all_floors)-known==region for f in (300,5000))
    by_script=defaultdict(list)
    for row in warp["source_create_references"]:by_script[row["original_source_script_path"]].append(row)
    ingress=[]
    for seg in warp["source_control_segments"]:
        for target in seg["source_warp_coordinate_triples"]:
            if target[0] not in region:continue
            for row in by_script[seg["script_path"]]:
                f=row["floor_id"]
                if f in region:continue
                ingress.append(dict(source=f,target=target,script=seg["script_path"],
                                    source_in_birth_graph=f in known,source_canonical=f in all_floors,
                                    condition=seg["source_condition_keywords"],
                                    fields=seg["source_misc_numeric_fields"]))
    assert len(ingress)==13 and not any(r["source_in_birth_graph"] for r in ingress)
    assert {r["source"] for r in ingress}=={40,31604,31607,31610}
    planes=[];custom=[]
    for p in transport["original_parameter_source_receipts"]:
        d=p.get("original_derived_numeric") or {}
        path=p["source_parameter_path"]
        if d.get("source_type")=="airplane":
            first=d["first_route_word_tuple"];last=d["last_route_word_tuple"]
            turn=turnaround_reference(d["original_routeto_count"],d["original_oneway_literal"],d["original_waittime_literal"])
            planes.append(dict(path=path,first=first,last=last,sha256=p["source_member_sha256"],
                               fee=d["original_needstone_literal"],oneway=d["original_oneway_literal"],
                               first_in_region=first[0] in region,last_in_region=last[0] in region,
                               descendant_turnaround_fixture=turn,
                               reverse_endpoint_candidate=(last[0]==6000 and first[0]==5100 and turn["reverse_waiting_mode"])))
        if d.get("source_type")=="transman":
            assert path.startswith("my/")
            for target in d["original_warppoint_triples"]:
                f=target[0]
                custom.append(dict(path=path,target=target,canonical=f in all_floors,
                                   in_birth_graph=f in known,quarantined=True,
                                   raw_additional_count=len(closure(adj,f,all_floors)-known) if f in all_floors else None))
    assert len(planes)==5 and sum(p["reverse_endpoint_candidate"] for p in planes)==1
    assert len(custom)==7 and {r["target"][0] for r in custom if not r["canonical"]}=={40,9003}
    return dict(schema="stoneage.map-world.regional-transport-frontier.r1",
                raw_region_floor_ids=sorted(region),warpman_external_ingress=ingress,
                airplane_source_and_descendant_fixtures=planes,quarantined_custom_transman=custom,
                actual_movement_verified=False,native_return_verified=False,
                desktop_enabled=False,new_active_edges=0,newly_verified_floor_ids=[])

def main():
    print(json.dumps(census(read_pinned(GEOMETRY),json.loads(read_pinned(COVERAGE)),
                            pinned_json(WARP),pinned_json(TRANSIT)),sort_keys=True,indent=2))

if __name__=="__main__":main()
