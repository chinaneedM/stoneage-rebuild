"""Qualify missing fixed NPC occupancy on the real 1067-map stack.

Only candidate admissions in a temporary save; no production launch change,
native generation/callback claims or user save mutation.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,classify,require
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_world_census import read,PINS
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_start import apply_expansion_admissions
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_village_npc_reference import load_village_npc_references,load_village_npc_occupancy
from tools.stoneage_map_world_shop import SHOP

def digest(raw):return sha256(raw).hexdigest()

def qualification(row,topology,registry,router,reserved,profile):
    key=tuple(row["key"]);p=MapPosition(row["floor"],row["x"],row["y"])
    if not topology.is_valid_position(p):return "OUTSIDE_TOPOLOGY",None
    if p in reserved:return "RESERVED_EXISTING_REFERENCE_OR_BIRTH",None
    if registry.query(p).objects:return "EXISTING_OCCUPANT",None
    if any(w.source==p and w.active for w in topology.legacy_warps):return "ACTIVE_WARP_CELL",None
    rule=profile.rule_for_functionset(row["role"])
    if rule.initial_overable is None:return "ROLE_NOT_CLOSED",None
    # Actual routed static check, not proof that a player can reach the map.
    # Require at least one admissible neighboring entry to this cell.
    adjacent=False
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
        if p.x+dx<0 or p.y+dy<0:continue
        q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
        if not topology.is_valid_position(q) or registry.query(q).objects:continue
        if router.routed_step_verdict(origin=q,destination=p).decision.allowed:
            adjacent=True;break
    if not adjacent:return "NO_QUALIFIED_NEIGHBOR_ENTRY",None
    token=digest(json.dumps(list(key),separators=(",",":")).encode())
    obj=LiveRuntimeObject(object_id="npc-fixed-source:"+token,kind=CHARACTER,
        position=p,overable=bool(rule.initial_overable),
        provenance="RECOVERED25_FIXED_SOURCE_CANDIDATE:"+token)
    return "QUALIFIED_TEMPORARY_ADDITION",obj

def audit(stack,npc,server,visual_rows):
    manifest=stack.npc_initial_occupancy
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    cross=classify(visual_rows,joins,manifest)
    wanted={tuple(r[:2]) for r in cross if r[-1]=="no_existing_key_known_role"}
    require(len(wanted)==380,"fixed missing candidate extent")
    refs=load_village_npc_references(npc)
    existing=load_village_npc_occupancy(npc,refs,manifest.overability_profile)
    with TemporaryDirectory(prefix="stoneage-npc-fixed-") as tmp:
        coordinator=LocalRuntimeSessionCoordinator(stack=stack,persistence=LocalFilesystemPersistenceStore(Path(tmp)))
        facade=LocalApplicationFacade(coordinator,initial_reference_objects=existing)
        births=[stack.create_fresh_start(i).position for i in range(1,5)]
        reserved={SHOP,*births,*(o.position for o in existing)}
        baseline=facade.new_game(1)
        baseline_objects=dict(coordinator.occupancy_registry.objects)
        held=[];admitted=[];counts=Counter();seen=set()
        for row in visual_rows:
            key=tuple(row["key"])
            if key not in wanted:continue
            require(key not in seen,"duplicate source")
            seen.add(key)
            status,obj=qualification(row,coordinator.topology,coordinator.occupancy_registry,
                                     stack.collision_router,reserved,manifest.overability_profile)
            counts[status]+=1
            if obj is None:held.append([*key,status])
            else:
                reserved.add(obj.position)
                admitted.append((key,obj))
        require(seen==wanted and len(admitted)+len(held)==380 and len(admitted)>0,"candidate partition")
        additions=tuple(o for _,o in admitted)
        require(len({o.object_id for o in additions})==len({o.position for o in additions})==len(additions),
                "unique candidate identity/position")
        require(not set(baseline_objects)&{o.object_id for o in additions},"baseline id collision")
        facade.initial_reference_objects=tuple(existing)+additions
        checked=0
        for ordinal in range(1,5):
            session=facade.new_game(ordinal)
            require(session.player_position==births[ordinal-1],"birth regression")
            live=coordinator.occupancy_registry.objects
            require(all(live.get(k)==v for k,v in baseline_objects.items()) and
                    len(live)==len(baseline_objects)+len(additions),"baseline/additive registry identity")
            for obj in additions:
                require(coordinator.occupancy_registry.query(obj.position).objects==(obj,),"exact unique new occupant")
                checked+=1
            facade.save_game("candidate",session)
            resumed=facade.continue_game("candidate")
            require(resumed==session and coordinator.occupancy_registry.objects==live,"temporary save round trip")
        rows=[[key[0],key[1],o.position.floor_id,o.position.x,o.position.y,o.object_id,o.overable,o.provenance] for key,o in admitted]
        return dict(schema="stoneage.character-npc.fixed-occupancy-qualification.r1",
                    requested_missing_known_role=380,qualified=len(admitted),held=len(held),
                    reason_counts=dict(counts),qualified_floors=len({o.position.floor_id for o in additions}),
                    baseline_objects=len(baseline_objects),temporary_live_objects=len(live),
                    actual_unique_occupancy_reads=checked,actual_birth_and_save_round_trips=4,
                    added_rows=rows,held_rows=held,production_admission=False,
                    user_save_modified=False,native_generation_verified=False,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","spawn","graphics","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),
                 exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    def inspect(stack):
        return audit(apply_expansion_admissions(stack,a.server/"mapwarp.txt"),a.npc,a.server,rows)
    result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
             include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
             owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,inspect_stack=inspect)["runtime_viewport"]
    raw=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    summary={k:v for k,v in result.items() if k not in ("added_rows","held_rows")}
    summary.update(report_bytes=len(raw),report_sha256=digest(raw))
    print(json.dumps(summary,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
