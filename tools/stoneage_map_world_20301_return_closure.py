"""Return closure from all eight accepted conditional cave arrivals.

Actual canonical movement only after the source-qualified conditional
reference. Search all in-scope directed cells, including ordinary same-floor
resets; do not add a reverse conditional portal or fake a successful return.
"""
import argparse
from collections import deque
import json
from pathlib import Path

from tools.stoneage_map_world_20301_condition_replay import inspect, require, ROOT, SCOPE
from tools.stoneage_map_world_preserved_corridors import adjacent, commands, replay, save, follow
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_singleplayer_domain import MapPosition

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-20301-CONDITION-REPLAY-CI-20261221.json"
REGION=SCOPE|{20301}


def find_exit(graph,start,allowed,*,limit=300000):
    require(start.floor_id in REGION and limit>0,"invalid return origin")
    parents={start:None}
    todo=deque([start])
    expanded=0
    while todo and expanded<limit:
        p=todo.popleft()
        expanded+=1
        for cmd in adjacent(graph,p):
            edge=graph.active_warp_at(cmd)
            if edge is not None and (not edge.active or edge.time_token is not None):
                continue
            q=edge.destination if edge else cmd
            if q in parents or q.floor_id not in REGION|{200} or not allowed(p,cmd):
                continue
            if q.floor_id==200:
                return commands(parents,p,cmd),q,expanded,"REACHED"
            parents[q]=(p,cmd)
            todo.append(q)
    return (),None,expanded,"LIMIT" if todo else "EXHAUSTED"


def return_paths(first,second,arrivals):
    require(set(arrivals)==SCOPE,"eight accepted arrivals required")
    graph=first.coordinator.topology
    rows=[]
    def allowed(p,q):
        return collision(first.coordinator,p,q).allowed
    for floor,start in sorted(arrivals.items()):
        path,landing,expanded,status=find_exit(graph,start.player_position,allowed)
        row=dict(floor=floor,start=position_row(start.player_position),status=status,
                 expanded=expanded,ordinary_commands=len(path))
        if status=="REACHED":
            result=replay(first,second,start,path)
            require(result.player_position==landing and result.player_state==start.player_state
                    and result.world_flags==start.world_flags,"return path changed state")
            result=save(first,second,f"20301-return-outdoor-{floor}",result)
            row["outdoor_landing"]=position_row(landing)
            row["birth_return"]=follow(first,second,result,3006)
            require(row["birth_return"]["end"][0]==3006,"return did not reach birth map")
        else:
            require(not path and landing is None,"false return")
        rows.append(row)
    return rows


def run(a):
    accepted=json.loads(RECEIPT.read_bytes())
    require(accepted["head"]=="837e0b281e9b4ab1b77ea3371eb5893d3dbe12c7"
            and accepted["job_id"]==156518284685,"accepted forward receipt identity")
    report,rows=inspect(a,inspect_returns=return_paths)
    require(json.loads(json.dumps(report))==accepted["result"],"accepted forward route changed")
    return dict(schema="stoneage.map-world.20301-return-closure.r1",rows=rows,
                accepted_forward_equal=True,ordinary_return_to_birth_count=sum(r["status"]=="REACHED" for r in rows),
                event_fixtures_only=True,authentic_event_progress_verified=False,
                new_active_edges=0,production_topology_changed=False,temporary_saves_only=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
