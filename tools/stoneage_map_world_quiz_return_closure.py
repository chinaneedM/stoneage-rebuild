"""Reference-only exit from the two accepted quiz corridor terminal saves.

Bind source CREATE, exact exit script and its fields. Actual movement before
and after an explicit local exit fixture. No quiz reward or authentic
inventory settlement is claimed; no production routes are changed.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_quiz_corridor_continuous import inspect, ROOT, require, approach
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_gate_approaches import active_point
from tools.stoneage_map_world_airplane_approach import exact_field
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets
from tools.stoneage_map_world_preserved_corridors import replay, save, follow
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state

RECEIPT=ROOT/"STONEAGE-MAP-WORLD-QUIZ-CORRIDOR-CI-20261221.json"
EXITS={810:(17,811,2006),850:(138,851,4006)}
DELETE_IDS={2751,2752,2754}


def source(npc):
    idx=char_index()
    files={r[0]:r[2] for r in idx["source_files"]}
    create="genout/quiz.create"
    raw=(npc/create).read_bytes()
    require(sha256(raw).hexdigest()==files[create],"CREATE digest")
    blocks=list(iter_blocks(npc/create))
    functions=_template_functionsets(npc)
    catalog=pinned_json(WARP)
    result={}
    for floor,(ordinal,gate,birth) in EXITS.items():
        path=f"genout/wpm_{floor}_33_17"
        row,=(r for r in idx["create_rows"] if r[:2]==[create,ordinal])
        require(sha256(raw[row[2]:row[3]]).hexdigest()==row[4]
                and [path,"EXACT_SAME_NPC_SUBTREE_PATH",files[path]] in row[15]
                and active_point(blocks,functions,row,path,b"warpman")==MapPosition(floor,33,17),
                "source placement")
        require(sha256((npc/path).read_bytes()).hexdigest()==files[path],"script digest")
        segment,=(r for r in catalog["source_control_segments"] if r["script_path"]==path)
        require(segment["original_file_sha256"]==files[path]
                and segment["source_warp_coordinate_triples"]==[[gate,32,26]]
                and set(segment["source_item_numbers_by_operation"]["DelItem"])==DELETE_IDS,
                "source fields")
        merged=merge_file(npc/path)
        free=exact_field(merged,b"FREE")
        require(free==b"LV>0" and sha256(free).hexdigest()==segment["original_FREE_decoded_cp950_utf8_sha256"]
                and exact_field(merged,b"MONEY")==b"-1"
                and exact_field(merged,b"WARP").rstrip(b";")==f"{gate},32,26".encode()
                and set(map(int,exact_field(merged,b"DelItem").rstrip(b";").split(b",")))==DELETE_IDS,
                "exit script semantics")
        result[floor]=dict(source=[floor,33,17],target=[gate,32,26],birth=birth,
            script=path,script_sha256=files[path],condition="LV>0",delete_ids=sorted(DELETE_IDS))
    return result


def returns(first,second,terminals,npc):
    specs=source(npc)
    require(set(terminals)==set(EXITS),"terminal scope")
    graph=first.coordinator.topology
    rows=[]
    for floor,state in sorted(terminals.items()):
        spec=specs[floor]
        site=MapPosition(*spec["source"])
        row=dict(floor=floor,source=spec,start=[state.player_position.floor_id,state.player_position.x,state.player_position.y])
        try:
            path,point,expanded=approach(graph,state.player_position,site,
                                        lambda p,q:collision(first.coordinator,p,q).allowed)
        except ValueError as exc:
            rows.append(dict(row,status="APPROACH_HELD",reason=str(exc)))
            continue
        at=save(first,second,f"quiz-terminal-exit-approach-{floor}",replay(first,second,state,path))
        require(at.player_position==point and at.player_state.character.fields["level"]>0,"exit approach")
        # The accepted corridor seed contains no quiz items. Do not invent
        # their acquisition or delete items from an authentic player record.
        require(not any(i.template_id.value in DELETE_IDS for i in at.player_state.inventory.values()),
                "unexpected quiz item in baseline fixture")
        snapshot=encode_persistent_state(at.player_state)
        target=MapPosition(*spec["target"])
        result=replace(at,player_position=target)
        require(first.read_viewport(result,radius=1)==second.read_viewport(result,radius=1),"target payload")
        result=save(first,second,f"quiz-terminal-exit-fixture-{floor}",result)
        require(encode_persistent_state(result.player_state)==snapshot and result.world_flags==at.world_flags,
                "fixture mutated state")
        row.update(approach_commands=len(path),approach_expanded=expanded,
                   standing=[point.floor_id,point.x,point.y],reference_exit=True)
        try:
            tail=follow(first,second,result,spec["birth"])
        except ValueError as exc:
            rows.append(dict(row,status="RETURN_HELD",reason=str(exc)))
            continue
        rows.append(dict(row,status="REACHED_BIRTH",return_tail=tail))
    return rows


def run(a):
    accepted=json.loads(RECEIPT.read_bytes())
    require(accepted["head"]=="78cfd006c3c7d6b6b46c279d7489e8e617d36cec"
            and accepted["job_id"]==156519799071,"accepted corridor receipt")
    report,rows=inspect(a,inspect_returns=returns)
    require(json.loads(json.dumps(report))==accepted["result"],"accepted corridor drift")
    return dict(schema="stoneage.map-world.quiz-return-closure.r1",rows=rows,
                accepted_forward_equal=True,return_to_birth_count=sum(r["status"]=="REACHED_BIRTH" for r in rows),
                exit_reference_fixture=True,authentic_items_or_native_settlement_verified=False,
                legitimate_full_roundtrip_verified=False,new_active_edges=0,production_topology_changed=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
