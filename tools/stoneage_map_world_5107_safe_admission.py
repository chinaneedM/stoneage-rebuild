"""Admit two original 5107 exits and preserve the separate 30607 candidate.

Only the 1067 profile is extended. 30607 remains diagnostic until its
correct regional (300, not 100) onward continuation is accepted. No
new legitimate ingress, native execution, user-save or default changes.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT,require
from tools.stoneage_map_world_mapwarp_frontier import preserved,PLAIN
from tools.stoneage_map_world_103_corridor_admission import birth_reachable
from tools.stoneage_map_world_5107_30607_portal_boundaries import EXPECTED
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology,LegacyWarpEdge

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-5107-30607-REPLAY-CI-20261221.json"
BEFORE=2805
AFTER=2807


def qualified(mapwarp):
    prior=json.loads(RECEIPT.read_bytes())
    require(prior["head"]=="eaa7bcbfb2beab91b074dcac905c34e70c95ac18"
            and prior["run_id"]==50728449501 and prior["job_id"]==156536588803,"accepted receipt")
    result=prior["result"]
    rows=result["rows"]
    require(result["local_direction_count"]==3 and result["actual_approaches"]==9
            and result["synthetic_initial_placement"] and not result["birth_ingress_verified"]
            and {tuple(r["origin"]):tuple(r["destination"]) for r in rows}==EXPECTED,"prior scope")
    table=preserved(mapwarp)
    for r in rows:
        matches=[v for v in table if v["origin"]==tuple(r["origin"])]
        require(len(matches)==1 and matches[0]["flags"]==PLAIN
                and matches[0]["destination"]==tuple(r["destination"])
                and [matches[0]["line"]]==r["original_table_lines"] and r["exact_plain"]
                and not r["conflicting"],"source correspondence")
    safe=[r for r in rows if r["origin"][0]==5107]
    require(len(safe)==2 and all(r["continuation"]["end"][0]==300
                and r["continuation"]["commands"]==71 and len(r["approaches"])==3 for r in safe),
            "safe onward proof")
    return safe


def admit(stack,mapwarp):
    rows=qualified(mapwarp)
    adapter=stack.world_adapter;old=adapter.topology
    require(len(old.maps)==1067 and len(old.legacy_warps)==BEFORE
            and not any(e.active and e.destination.floor_id==5107 for e in old.legacy_warps),
            "prior profile or external ingress drift")
    edges=[]
    for row in rows:
        a,b=MapPosition(*row["origin"]),MapPosition(*row["destination"])
        require(old.is_valid_position(a) and old.is_valid_position(b) and old.active_warp_at(a) is None,
                "source conflict")
        edges.append(LegacyWarpEdge(source=a,destination=b,active=True,time_token=None))
    graph=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    raw=dict(adapter.profile.raw)
    raw["world"]=dict(raw["world"],active_classic_warp_count=len(graph.legacy_warps))
    candidate=replace(adapter,profile=replace(adapter.profile,raw=raw),
                      runtime=replace(adapter.runtime,topology=graph))
    candidate._validate()
    require(graph.maps==old.maps and len(graph.legacy_warps)==AFTER and graph.legacy_warps[:BEFORE]==old.legacy_warps
            and birth_reachable(graph)==birth_reachable(old),"previous topology or birth graph drift")
    return replace(stack,profile=candidate.profile,world_adapter=candidate)


def verify(a):
    from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA,hash_file
    from tools.stoneage_map_world_start import make_facade
    from tools.stoneage_map_world_preserved_corridors import replay,save,follow
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    rows=qualified(a.server/"mapwarp.txt")
    with TemporaryDirectory(prefix="5107-admission-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
            server_map_root=a.server,setup=a.setup,mapset=a.mapset,client_adrn=a.adrn,
            expansion_1067=True,expansion_carrier=a.bundle)
        first,second=make_facade(args),make_facade(args)
        graph=first.coordinator.topology
        require(len(graph.legacy_warps)==len(second.coordinator.topology.legacy_warps)==2808
                and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "actual expansion profile")
        seed=first.new_game(1);arrivals=[]
        for r in rows:
            site=MapPosition(*r["origin"]);target=MapPosition(*r["destination"])
            for n,p in enumerate(r["approaches"]):
                state=replace(seed,player_position=MapPosition(*p))
                result=save(first,second,f"5107-active-{r['line']}-{n}",replay(first,second,state,(site,)))
                require(result.player_position==target and result.player_state==seed.player_state,
                        "actual active arrival")
            arrivals.append(result)
        args.expansion_1067=False
        default,other=make_facade(args),make_facade(args)
        require(len(default.coordinator.topology.maps)==826 and len(default.coordinator.topology.legacy_warps)==2724,
                "default extent drift")
        for r,result in zip(rows,arrivals):
            for n in range(len(r["approaches"])):
                slot=f"5107-active-{r['line']}-{n}"
                require(default.continue_game(slot)==other.continue_game(slot)==result,"default reopen drift")
            require(follow(default,other,result,300)==r["continuation"],"accepted onward drift")
        return dict(schema="stoneage.map-world.5107-safe-admission.r1",expansion_edges=len(graph.legacy_warps),
            default_edges=2724,admitted_edges=2,actual_approaches=6,default_reopens=6,
            onward_replays=2,new_birth_reachable_floors=[],held_30607=graph.active_warp_at(MapPosition(30607,7,24)) is None,
            synthetic_initial_placement=True,legitimate_ingress_verified=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(verify(p.parse_args()),sort_keys=True))
