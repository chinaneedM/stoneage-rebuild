"""Admit six independently verified ordinary table-only exits.

Preserve historical 2808-edge diagnostic profile for exact receipt replay.
The actual 1067 startup adds only six qualified directions. Do not infer
reverse links, NPC conditions or birth ingress from local test placement.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology,LegacyWarpEdge

REPLAY=ROOT/"STONEAGE-MAP-WORLD-TABLE-ONLY-REPLAY-CI-20261221.json"
CONTINUATION=ROOT/"STONEAGE-MAP-WORLD-TABLE-ONLY-CONTINUATION-CI-20261221.json"
# The continuation receipt is stored with this admission as well as the
# independent corridor candidate; no dependency on an unmerged branch.
BEFORE=2808
AFTER=2814
LINES={537,538,1661,1662,2940,2941}


def qualified(mapwarp):
    a=json.loads(REPLAY.read_bytes());b=json.loads(CONTINUATION.read_bytes())
    require(a["head"]=="1fe8cd6f77ef71ff1aa4c96dfcb863251d57a92d"
            and a["job_id"]==156549695320 and a["result"]["actual_landings"]==19
            and b["head"]=="893008e237e7d8184486afa5ebc99c18ff28939d"
            and b["job_id"]==156552443463 and b["result"]["reached"]==6,
            "accepted evidence identity")
    prior={r["line"]:r for r in b["result"]["rows"]}
    rows=[r for r in a["result"]["rows"] if r["line"] in LINES]
    table=preserved(mapwarp)
    require(set(prior)=={r["line"] for r in rows}==LINES,"six direction scope")
    for r in rows:
        n=r["line"];a0,b0=tuple(r["origin"]),tuple(r["destination"])
        raw=[v for v in table if v["origin"]==a0]
        require(sorted(v["line"] for v in raw)==r["source_lines"]
                and all(v["destination"]==b0 and v["flags"]==PLAIN for v in raw)
                and r["landing_verified"] and r["approaches"] and prior[n]["status"]=="REACHED"
                and prior[n]["arrival"]==r["destination"],"source and continuation evidence")
    return rows,prior


def admit(stack,mapwarp):
    rows,_=qualified(mapwarp)
    adapter=stack.world_adapter;old=adapter.topology
    require(len(old.maps)==1067 and len(old.legacy_warps)==BEFORE,"previous profile extent")
    edges=[]
    for r in rows:
        a,b=MapPosition(*r["origin"]),MapPosition(*r["destination"])
        require(old.is_valid_position(a) and old.is_valid_position(b) and old.active_warp_at(a) is None,
                "source conflict")
        edges.append(LegacyWarpEdge(source=a,destination=b,active=True,time_token=None))
    graph=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    raw=dict(adapter.profile.raw)
    raw["world"]=dict(raw["world"],active_classic_warp_count=len(graph.legacy_warps))
    candidate=replace(adapter,profile=replace(adapter.profile,raw=raw),
                      runtime=replace(adapter.runtime,topology=graph))
    candidate._validate()
    require(graph.maps==old.maps and len(graph.legacy_warps)==AFTER
            and graph.legacy_warps[:BEFORE]==old.legacy_warps,"prior topology mutation")
    return replace(stack,profile=candidate.profile,world_adapter=candidate)


def compare_onward(expected, current, changed_floors):
    """Keep route endpoints and every hop strict. Record search work separately."""
    require(current["start"] == expected["start"] and current["end"] == expected["end"],
            "onward endpoint drift")
    changes = []
    for old, new in zip(expected["legs"], current["legs"], strict=True):
        if old == new:
            continue
        floor = old["origin"]
        require(floor in changed_floors, f"unexpected difference on {floor}: {old} -> {new}")
        keys = {"planner_expanded", "commands"}
        require({k:v for k,v in old.items() if k not in keys} ==
                {k:v for k,v in new.items() if k not in keys}, "onward hop or status drift")
        changes.append(dict(floor=floor, expanded=[old["planner_expanded"], new["planner_expanded"]],
                            commands=[old["commands"], new["commands"]]))
    return changes


def check_legacy_path(first, second, state, path, additions, expected):
    """Replay the exact earlier command stream until its first new trigger, if any."""
    from tools.stoneage_map_world_preserved_corridors import replay, position_row
    for index, point in enumerate(path):
        if point in additions:
            line, dest = additions[point]
            arrived = replay(first, second, state, path[:index+1])
            require(arrived.player_position == dest, "unexpected redirect of previous path")
            return dict(command=index+1, line=line)
    end = replay(first, second, state, path)
    require(position_row(end.player_position) == expected["end"], "previous path endpoint drift")
    return None


def verify(a):
    from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
    from tools.stoneage_map_world_start import make_facade
    from tools.stoneage_map_world_preserved_corridors import replay,save,follow,position_row
    from tools.stoneage_map_world_103_corridor_admission import birth_reachable
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    rows,prior=qualified(a.server/"mapwarp.txt")
    with TemporaryDirectory(prefix="six-table-admission-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        first,second=make_facade(args),make_facade(args)
        graph=first.coordinator.topology
        require(len(graph.legacy_warps)==len(second.coordinator.topology.legacy_warps)==AFTER
                and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "actual startup extent")
        seed=first.new_game(1);arrivals={};count=0
        for r in rows:
            n=r["line"];a0,b0=MapPosition(*r["origin"]),MapPosition(*r["destination"])
            for i,p in enumerate(r["approaches"]):
                state=replace(seed,player_position=MapPosition(*p))
                result=save(first,second,f"six-active-{n}-{i}",replay(first,second,state,(a0,)))
                require(result.player_position==b0 and result.player_state==seed.player_state
                        and result.world_flags==seed.world_flags,"actual arrival")
                count+=1
            arrivals[n]=result
        old=make_facade(args,historical_2808=True)
        other=make_facade(args,historical_2808=True)
        require(old.coordinator.topology.legacy_warps==graph.legacy_warps[:BEFORE],"prior prefix")
        added=sorted(birth_reachable(graph)-birth_reachable(old.coordinator.topology))
        additions={MapPosition(*r["origin"]):(r["line"],MapPosition(*r["destination"])) for r in rows}
        changed_floors={p.floor_id for p in additions}
        continuations=[]
        for r in rows:
            n=r["line"];target=prior[n]["target"]
            slot=f"six-active-{n}-0"
            state=first.continue_game(slot)
            require(state==arrivals[n]==second.continue_game(slot),"active profile reopen")
            require(old.continue_game(slot)==state==other.continue_game(slot),"prior profile reopen")
            # Also test the upgrade direction. All stores are in the test directory.
            legacy_slot=f"six-previous-{n}"
            save(old,other,legacy_slot,state)
            require(first.continue_game(legacy_slot)==state==second.continue_game(legacy_slot),
                    "previous save failed on active profile")
            expected=prior[n]["continuation"]
            if state.player_position.floor_id==target:
                pos=position_row(state.player_position)
                proof=dict(start=pos,end=pos,commands=0,legs=[])
                require(proof==expected,"zero movement evidence")
                redirect=None
            else:
                path=[]
                previous=follow(old,other,state,target,record_path=path.extend)
                require(previous==expected and len(path)==previous["commands"],"accepted onward proof drift")
                redirect=check_legacy_path(first,second,state,path,additions,expected)
                proof=follow(first,second,state,target)
            changes=compare_onward(expected,proof,changed_floors)
            identical=proof.get("command_sha256")==expected.get("command_sha256")
            require(identical==(redirect is None),f"unexplained command change at {n}: {changes}, {redirect}")
            continuations.append(dict(line=n,target=target,commands=proof["commands"],
                                      identical_commands=identical,legacy_redirect=redirect,
                                      leg_changes=changes,active_digest=proof.get("command_sha256")))
        args.expansion_1067=False
        default,default2=make_facade(args),make_facade(args)
        require(len(default.coordinator.topology.maps)==826 and len(default.coordinator.topology.legacy_warps)==2724,
                "default profile extent")
        for n,state in arrivals.items():
            require(default.continue_game(f"six-active-{n}-0")==state==default2.continue_game(f"six-active-{n}-0"),
                    "default profile reopen")
        return dict(schema="stoneage.map-world.six-table-admission.r2",expansion_edges=AFTER,
            default_edges=2724,admitted_edges=6,actual_approaches=count,default_reopens=6,
            previous_to_active_reopens=len(continuations),active_onward_commands=sum(c["commands"] for c in continuations),
            onward=continuations,added_birth_floor_graph=added,floor_graph_is_not_walkability=True,
            synthetic_initial_placement=True,legitimate_ingress_verified=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(verify(p.parse_args()),sort_keys=True))
