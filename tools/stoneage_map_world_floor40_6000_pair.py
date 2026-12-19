"""Explicit reciprocal source-pair reference from genuine floor40 arrivals.

Both original endpoints contain event3. Test modern one-move landing behavior,
then step off and re-enter, without assuming native landing retrigger rules.
"""
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_regional_access import approach
from tools.stoneage_singleplayer_domain import MapPosition

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
PAIR=(((40,6,3),(6000,32,68)),((6000,32,68),(40,6,3)))

def qualified_pair(npc):
    q=json.loads(pinned(ROOT/"STONEAGE-INTEGRATION80-DUNGEON03-NPC-WARP-DAT-SOURCE-R1.json",
        "af8bfb07a1446cde2cdd727a57e032c6b77cc13b"))
    raw=(npc/"genout/dungeon03.create").read_bytes()
    require(len(raw)==1621 and sha256(raw).hexdigest()==q["original_create_source"]["sha256"],"exact original CREATE")
    for i,(s,t) in enumerate(PAIR):
        row,=(r for r in q["static_warp_creates"] if r["create_order"]==12+i)
        a,b=row["original_create_block_byte_interval_halfopen"]
        require(sha256(raw[a:b]).hexdigest()==row["original_create_block_sha256"]
            and (row["source_floorid"],*row["source_xy"])==s
            and (row["target_floorid"],*row["target_xy"])==t,"reciprocal original block")
    return PAIR

def verify_pair(facade,independent,arrival_keys):
    source,target=map(lambda p:MapPosition(*p),PAIR[0])
    blocked={source,MapPosition(40,10,9),MapPosition(40,1,8),MapPosition(40,13,1),MapPosition(40,12,18)}
    for key in arrival_keys:
        session=facade.continue_game(key)
        report=approach(facade,independent,{key:session.player_position},session,source,blocked,
                        "floor40-pair-approach-"+key,search_limit=4096)
        if report["status"] not in ("ADJACENT_REACHED","ALREADY_ADJACENT"):continue
        slot=report.get("approach_save",key)
        seed=facade.continue_game(slot)
        first=facade.move_one_cell(seed,destination=source)
        require(first.resolution.moved and first.resolution.warp_triggered and first.session.player_position==target,
                "pair first exact landing")
        replay=independent.move_one_cell(independent.continue_game(slot),destination=source)
        require(replay.session==first.session and replay.resolution.warp_triggered,"pair independent landing")
        facade.save_game("floor40-pair-6000",first.session)
        require(independent.continue_game("floor40-pair-6000")==first.session,"pair landing disk reopen")
        topology=facade.coordinator.topology
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)):
            q=MapPosition(target.floor_id,target.x+dx,target.y+dy)
            if not topology.is_valid_position(q) or topology.active_warp_at(q) is not None:continue
            off=facade.move_one_cell(first.session,destination=q)
            if not off.resolution.moved or off.resolution.warp_triggered or off.session.player_position!=q:continue
            back=facade.move_one_cell(off.session,destination=target)
            if not back.resolution.moved or not back.resolution.warp_triggered or back.session.player_position!=source:continue
            off2=independent.move_one_cell(replay.session,destination=q)
            back2=independent.move_one_cell(off2.session,destination=target)
            require(off2.session==off.session and back2.session==back.session and back2.resolution.warp_triggered,
                    "pair independent reentry")
            require(back.session.player_state==seed.player_state and back.session.world_flags==seed.world_flags,
                    "pair changed unrelated state")
            facade.save_game("floor40-pair-return",back.session)
            require(independent.continue_game("floor40-pair-return")==back.session,"pair return disk reopen")
            return dict(schema="stoneage.map-world.floor40-6000-pair-reference.r1",actual_roundtrip=True,
                origin_save=key,approach=report,landings=[list(PAIR[0][1]),list(PAIR[0][0])],
                explicit_step_off=[q.floor_id,q.x,q.y],independent_replay_verified=True,
                independent_disk_reopen_verified=True,native_retrigger_verified=False,
                default_topology_changed=False,synthetic_relocation=False)
    raise ValueError("no verified reciprocal movement reference from actual floor40 arrivals")
