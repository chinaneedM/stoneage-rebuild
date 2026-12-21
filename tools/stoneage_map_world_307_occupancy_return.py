"""Check the existing descendant-qualified occupancy reference at one 307 exit.

The old exclusion list is a diagnostic restriction, not runtime collision.
Only relax it for a separately source-qualified, already registered
overable NPC with no ordinary warp at its position. Do not mutate occupancy,
native flags, events, collision rules or production topology. Report missing
or incompatible occupancy as held rather than inventing an NPC.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_307_return_frontier import run
from tools.stoneage_map_world_region300_held_reference import find
from tools.stoneage_map_world_region300_birth_walk import EXIT
from tools.stoneage_map_world_original_117_fee_probe import source
from tools.stoneage_map_world_preserved_corridors import replay, save
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_recovered25_npc_initial_occupancy import load_recovered25_npc_initial_occupancy_manifest
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-307-RETURN-FRONTIER-CI-20261221.json"
SITE=MapPosition(300,118,171)
EAST=MapPosition(300,119,171)
WEST=MapPosition(300,117,171)


def examine(first,second,session,region,gates,npc):
    raw=[r for r in source(npc) if r["point"]==(300,118,171)]
    require(len(raw)==1 and raw[0]["ordinal"]==85 and raw[0]["target"]==(300,120,171),
            "exact original gate source")
    graph=first.coordinator.topology
    require(SITE in gates and graph.active_warp_at(SITE) is None,"unexpected ordinary portal")
    manifest=load_recovered25_npc_initial_occupancy_manifest()
    rows=[r for r in manifest.seedable_rows if r.position==SITE]
    before=tuple(first.coordinator.occupancy_registry.query(SITE).objects)
    other=tuple(second.coordinator.occupancy_registry.query(SITE).objects)
    require(before==other,"independent occupancy mismatch")
    result=dict(site=position_row(SITE),source_sha256=raw[0]["source_sha256"],
        placement_rows=[dict(id=r.object_id,functionset=r.functionset,overable=r.overable,
                             classification=r.overability_classification) for r in rows],
        registered=[dict(id=r.object_id,overable=r.overable,kind=r.kind) for r in before],
        reference_occupancy_crossing=False,native_occupancy_verified=False,
        authentic_event_progress_verified=False)
    if (len(rows)!=1 or rows[0].functionset!="WarpMan" or not rows[0].overable
            or rows[0].overability_classification!="INHERITED_DEFAULT_OVERABLE"
            or len(before)!=1 or before[0].object_id!=rows[0].object_id or not before[0].overable):
        return dict(result,status="OCCUPANCY_UNQUALIFIED")
    allowed=lambda p,q:collision(first.coordinator,p,q).allowed
    start=first.continue_game("307-frontier-gate-300-118-171")
    require(start==second.continue_game("307-frontier-gate-300-118-171") and
            start.player_position==EAST,"accepted strict standing save")
    original=encode_persistent_state(start.player_state)
    if not all(collision(f.coordinator,p,q).allowed for f in (first,second)
               for p,q in ((EAST,SITE),(SITE,WEST),(WEST,SITE),(SITE,EAST))):
        return dict(result,status="REFERENCE_COLLISION_HELD")
    # Canonical movement must not activate the conditional dialogue.
    cross=replay(first,second,start,(SITE,WEST))
    require(cross.player_position==WEST and cross.player_state==start.player_state
            and cross.world_flags==start.world_flags,"ordinary crossing changed state")
    require(replay(first,second,cross,(SITE,EAST))==start,"reverse movement changed state")
    cross=save(first,second,"307-reference-west",cross)
    path,end,count,status=find(graph,cross.player_position,region,gates,allowed,lambda q:q==EXIT)
    if status!="REACHED":
        return dict(result,status="ONWARD_HELD",reference_occupancy_crossing=True,
                    onward_search=status,onward_expanded=count)
    final=save(first,second,"307-reference-floor40",replay(first,second,cross,path))
    require(final.player_position==EXIT and encode_persistent_state(final.player_state)==original
            and final.world_flags==start.world_flags
            and tuple(first.coordinator.occupancy_registry.query(SITE).objects)==before
            and tuple(second.coordinator.occupancy_registry.query(SITE).objects)==other,
            "ordinary return altered player or occupancy")
    return dict(result,status="REFERENCE_RETURN_REACHED",reference_occupancy_crossing=True,
                crossing_commands=2,reverse_control_commands=2,onward_commands=len(path),
                onward_expanded=count,return_position=position_row(final.player_position),
                occupancy_unchanged=True,dialogue_dispatched=False)


def inspect(a):
    accepted=json.loads(RECEIPT.read_bytes())
    require(accepted["head"]=="4d1acf46c7bf5be7c7667b3a63d7c8084a7791b5"
            and accepted["job_id"]==156527329556,"accepted frontier receipt")
    report,extra=run(a,inspect_occupancy=examine)
    require(json.loads(json.dumps(report))==accepted["result"],"accepted frontier drift")
    return dict(schema="stoneage.map-world.307-occupancy-return.r1",result=extra,
                accepted_frontier_equal=True,descendant_reference_only=True,
                native_full_transaction_verified=False,new_active_edges=0,
                production_topology_changed=False,temporary_saves_only=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(inspect(p.parse_args()),sort_keys=True))
