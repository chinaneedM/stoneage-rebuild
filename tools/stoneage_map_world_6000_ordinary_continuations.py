"""Ordinary exits from a freshly verified free 40->6000 arrival.

Independent forks of the genuine arrival save; no transport fixture or
synthetic relocation. Report unsuccessful bounded paths explicitly.
"""
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
from tools.stoneage_singleplayer_domain import MapPosition

KEY="floor40-pair-6000"
LANDING=MapPosition(6000,32,68)
TARGETS={400,6004,6005,6006,6009}

def verify_continuations(facade,independent):
    seed=facade.continue_game(KEY)
    require(seed.player_position==LANDING and independent.continue_game(KEY)==seed,"genuine reciprocal arrival")
    topology=facade.coordinator.topology
    edges=[e for e in topology.legacy_warps if e.active and e.time_token is None
        and e.source.floor_id==6000 and e.destination.floor_id in TARGETS]
    require({e.destination.floor_id for e in edges}==TARGETS,"original ordinary child scope")
    rows=[]
    for f in sorted(TARGETS):
        before=facade.continue_game(KEY)
        require(before==seed,"independent fork origin drift")
        end,commands,expanded,status,diagnostic=planned_walk(facade,before,target_floor=f,limit=32768)
        row=dict(target_floor=f,status=status,actual_commands=len(commands),expanded=expanded,
            diagnostic=diagnostic)
        rows.append(row)
        if end is None:
            require(status!="REACHED" and not commands,"unsuccessful replay inconsistent")
            continue
        require(status=="REACHED" and commands and end.player_position.floor_id==f,
            "actual ordinary arrival")
        require(end.player_state==seed.player_state and end.world_flags==seed.world_flags,
            "ordinary travel changed unrelated state")
        slot=f"floor6000-free-continuation-{f}"
        replay_save(facade,independent,KEY,commands,end,slot)
        p=end.player_position
        region=facade.read_viewport(end,radius=1).payload
        row.update(destination=[p.floor_id,p.x,p.y],destination_save=slot,
            original_payload_sha256=region.payload_sha256,independent_replay_verified=True,
            independent_disk_reopen_verified=True)
    from tools.stoneage_map_world_exit_roundtrips import verify as verify_exits
    roundtrips = verify_exits(facade, independent, KEY, LANDING, TARGETS)
    require(independent.continue_game(KEY) == seed, "hub origin save drift")
    return dict(schema="stoneage.map-world.6000-ordinary-continuations.r1",
        source_roundtrips=roundtrips,
        genuine_origin_save=KEY,origin=[6000,32,68],rows=rows,
        verified_arrival_floor_ids=[r["target_floor"] for r in rows if r["status"]=="REACHED"],
        source_qualified_target_ids=sorted(TARGETS),synthetic_relocation=False,
        paid_transport_required=False,new_active_edges=0,production_topology_changed=False)
