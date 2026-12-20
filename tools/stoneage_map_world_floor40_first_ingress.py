"""Two independently qualified floor40 ingress edges, isolated test only.

Rebuild ordinary origins from four legitimate births through the existing
real-start harness. Reuse its freshly written saves, not invented positions.
Keep the regional 31301 and overlap 6000 gates out of this first admission.
No default activation, new reverse edge, task predicate or native-client claim.
"""
from dataclasses import replace
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_regional_access import floor40_source_receipt, approach, FLOOR40_SITES
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology, LegacyWarpEdge

ROOT=Path(__file__).resolve().parents[1]
RECEIPT="research/recovered/STONEAGE-MAP-WORLD-1067-WARP-CENSUS-CI-20261220.json"
SITES=(
    ((31401,94,27),(40,1,9),"map-world-directed-100-31401"),
    ((31501,34,2),(40,11,18),"map-world-directed-200-31501"),
)
REGIONAL_SITE=((31301,10,103),(40,12,1),"regional-30301-walk-10-31301")
FLOOR40_SHA="3c62e11cba026ab27b212d7450ebdc9b73859bb7f3037657b2a6b70a8d3ec874"


def qualified_rows(*,include_regional=False):
    q=json.loads((ROOT/RECEIPT).read_bytes())
    require(q["source_head"]=="489683484b88f1eb4040397d46301eec60790a85" and
            q["run_id"]==50511768254 and q["job_id"]==155857422627,
            "census receipt identity")
    rows=q["result"]["rows"]
    selected=[]
    for source,dest,_ in SITES+((REGIONAL_SITE,) if include_regional else ()):
        matches=[r for r in rows if r["source"]==[*source,source[1],source[2]]
                 and r["destination"]==list(dest)]
        require(len(matches)==1,"unique source record")
        row=matches[0]
        require(row["status"]=="ORDINARY_GEOMETRY_CANDIDATE" and not row["timed"]
                and row["competing_signatures"]==1 and row["static_allowed_approaches"]>0
                and row["origin_cell"]["event_low"]==3 and row["landing_cell"]["event_low"]==0,
                "floor40 ordinary source/landing evidence")
        selected.append(row)
    return selected


def admit_two(adapter,npc,*,include_regional=False,include_pair=False):
    qualified_rows(include_regional=include_regional)
    floor40_source_receipt(npc)
    old=adapter.topology
    require(len(old.maps)==1067 and 147 not in old.maps,"full isolated map extent")
    require(old.maps[40].provenance.payload_sha256==FLOOR40_SHA,"floor40 exact original")
    edges=[]
    for source,dest,_ in SITES+((REGIONAL_SITE,) if include_regional else ()):
        start,end=MapPosition(*source),MapPosition(*dest)
        require(old.is_valid_position(start) and old.is_valid_position(end)
                and old.active_warp_at(start) is None,"source collision with prior active warp")
        edges.append(LegacyWarpEdge(source=start,destination=end,time_token=None,active=True))
    require(len(edges)==len(qualified_rows(include_regional=include_regional)),"qualified ingress admission count")
    if include_pair:
        from tools.stoneage_map_world_floor40_6000_pair import qualified_pair
        for source,dest in qualified_pair(npc):
            start,end=MapPosition(*source),MapPosition(*dest)
            require(old.is_valid_position(start) and old.is_valid_position(end) and old.active_warp_at(start) is None,"pair original endpoint conflict")
            edges.append(LegacyWarpEdge(source=start,destination=end,time_token=None,active=True))
    new=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    raw=dict(adapter.profile.raw);world=dict(raw["world"])
    world["active_classic_warp_count"]=len(new.legacy_warps)
    raw["world"]=world
    candidate=replace(adapter,profile=replace(adapter.profile,raw=raw),
                      runtime=replace(adapter.runtime,topology=new))
    candidate._validate()
    require(new.legacy_warps[:-len(edges)]==old.legacy_warps and new.maps==old.maps,
            "old topology changed")
    if not include_pair:
        require(new.active_warp_at(MapPosition(6000,32,68))==old.active_warp_at(MapPosition(6000,32,68)),
                "held event changed")
    return candidate


def verify(a,base,independent,carrier,*,paid_returns=False,include_regional=False,include_pair=False,continue_6000=False):
    from tools.stoneage_map_world_947_stack_candidate import run
    blocked={MapPosition(f,x,y) for f,x,y,*_ in FLOOR40_SITES}
    adjacent=[]
    for source,dest,key in SITES+((REGIONAL_SITE,) if include_regional else ()):
        require(base.save_revision(key) is not None,"legitimate origin save missing: "+key)
        root=base.continue_game(key)
        require(root.player_position.floor_id==source[0],"ordinary origin floor drift")
        slot="floor40-actual-adjacent-"+str(source[0])
        report=approach(base,independent,{key:root.player_position},root,
                        MapPosition(*source),blocked,slot,search_limit=32768)
        require(report["status"] in ("ADJACENT_REACHED","ALREADY_ADJACENT"),"actual approach refused")
        adjacent.append((source,dest,report.get("approach_save",key),report))

    def inspect(stack):
        facade=facade_from_stack(stack,a)
        rows=[]
        arrival_keys=[]
        for source,dest,key,report in adjacent:
            old=base.continue_game(key)
            session=facade.continue_game(key)
            require(session==old,"candidate read of fresh ordinary approach differs")
            step=facade.move_one_cell(session,destination=MapPosition(*source))
            require(step.resolution.moved and step.resolution.warp_triggered
                    and step.session.player_position==MapPosition(*dest),"actual floor40 entry refused: "+str((source,dest,step.session.player_position,step.resolution)))
            landed=step.session
            require(landed.player_state==session.player_state and landed.world_flags==session.world_flags,
                    "ordinary warp changes player or flags")
            region=facade.read_viewport(landed,radius=8)
            require(region.payload.floor_id==40 and region.payload.payload_sha256==FLOOR40_SHA,
                    "arrival original DAT identity")
            fresh=facade_from_stack(stack,a)
            replay=fresh.move_one_cell(fresh.continue_game(key),destination=MapPosition(*source))
            require(replay.resolution.warp_triggered and replay.session==landed,"independent actual ingress replay")
            out="floor40-actual-arrival-"+str(source[0])
            facade.save_game(out,landed)
            arrival_keys.append(out)
            require(fresh.continue_game(out)==landed,"actual arrival save/readback")
            rows.append(dict(source=list(source),destination=list(dest),approach=report,
                             actual_arrival=True,original_payload_verified=True,
                             independent_replay_verified=True,independent_disk_reopen_verified=True))
        result=dict(schema="stoneage.map-world.floor40-first-ingress.r1",rows=rows,
                    actual_arrival_floor_ids=[40],actual_arrival_count=len(rows),
                    original_native_execution_verified=False,held_sources=[6000] if include_regional else [31301,6000],
                    new_reverse_edges=0,production_topology_changed=False,
                    synthetic_relocation=False)
        if paid_returns:
            from tools.stoneage_map_world_floor40_paid_return import verify_returns
            result["paid_return_reference"]=verify_returns(facade,facade_from_stack(stack,a),a.npc_dir,arrival_keys)
        if include_pair:
            from tools.stoneage_map_world_floor40_6000_pair import verify_pair
            result["pair_reference"]=verify_pair(facade,facade_from_stack(stack,a),arrival_keys)
            if continue_6000:
                from tools.stoneage_map_world_6000_ordinary_continuations import verify_continuations
                result["ordinary_continuations"]=verify_continuations(facade,facade_from_stack(stack,a))
        return result
    result=run(carrier,a.client_dat_dir,a.npc_dir,a.server_map_root,a.setup,a.mapset,a.client_adrn,
               include_five=True,include_server=True,include_residual_server=True,
               include_residual_client=True,owner_direct=True,floor40_ingress=True,regional_floor40_ingress=include_regional,floor40_pair=include_pair,inspect_stack=inspect)
    return result["runtime_viewport"]
