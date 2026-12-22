"""Reconcile accepted original NPC visuals with exact existing live occupancy seeds.

Reproduce the original stable-world source-block traversal and every retained
geometry/template witness. Never identify an entity by position alone, never
add a second object for an existing seed, and never mutate user saves.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_spawn_qualification import inventory
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_recovered25_npc_initial_occupancy import load_recovered25_npc_initial_occupancy_manifest
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets,_rect_from_fields,_int
from tools.stoneage_npc_world_graph_probe import iter_blocks,magic_kind,collect_server_map_ids
from tools.stoneage_world_map_library import parse_stable_later_map_manifest,LINEAGE_REPORT_REF
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry,LiveRuntimeObject
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_singleplayer_domain import MapPosition

ROOT=Path(__file__).resolve().parents[1]
JOIN_SHA="415c2ee69720f7d8540003049dac19ac8348c8971b0957c37ed0306f850b09ce"
EXPECTED_COUNTS={"exact_key_existing_unique":1368,"exact_key_existing_with_other_occupants":4,
                 "no_existing_key_known_role":380,"no_existing_key_unresolved_role":32}

def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def replay_source_keys(npc,server,manifest,index):
    npc=Path(npc).resolve()
    actual,kinds=inventory(npc,index)
    require(len(actual)==2205 and kinds=={"create":187,"template":49},"original NPC file denominator")
    source=indexed(index["create_rows"])
    stable={x.floor_id for x in parse_stable_later_map_manifest((ROOT/LINEAGE_REPORT_REF).read_text(encoding="utf-8")).candidates}
    server_ids,_=collect_server_map_ids(Path(server))
    floors=stable&server_ids
    functions=_template_functionsets(npc)
    joins={};seen=set();n=0
    for path in sorted(actual.values(),key=lambda p:str(p).lower()):
        if magic_kind(path)!="create":continue
        ref=path.relative_to(npc).as_posix()
        raw=path.read_bytes()
        for ordinal,entries in enumerate(iter_blocks(path)):
            key=(ref,ordinal);row=source[key];seen.add(key)
            require(0<=row[2]<row[3]<=len(raw) and digest(raw[row[2]:row[3]])==row[4],"original source block identity")
            fields=dict(entries)
            floor=_int(fields.get(b"floorid"),0)
            birth=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
            refs=[v.partition(b"|")[0].strip().lower() for k,v in entries if k==b"enemy"]
            resolved=[functions[x] for x in refs if x in functions]
            if floor not in floors or birth is None or not resolved:continue
            require(n in manifest.projection.by_placement,"unexpected baseline placement")
            intent=manifest.projection.by_placement[n];seed=manifest.by_placement[n]
            move=_rect_from_fields(fields,center_key=b"movecenter",corner_key=b"movecorner") or birth
            require((floor,birth,move,_int(fields.get(b"dir"),0),_int(fields.get(b"createnum"),0),_int(fields.get(b"time"),0))==
                    (intent.floor_id,intent.birth_rect,intent.move_rect,intent.raw_direction,intent.population_cap,intent.respawn_delay_ms),
                    "existing geometry witness differs")
            require(len(refs)==len(resolved)==1 and digest(refs[0])==intent.template_key and
                    resolved[0].decode("ascii","replace")==intent.functionset.lower().replace("<none>","") and
                    seed.functionset==intent.functionset,"existing template witness differs")
            joins[key]=seed;n+=1
    require(seen==source.keys() and len(seen)==4985 and n==len(manifest.rows)==3856,
            "complete source replay denominator")
    return joins

def binding_status(row,seed,other,profile):
    cell=(row["floor"],row["x"],row["y"])
    if seed is not None:
        if (seed.position.floor_id,seed.position.x,seed.position.y)!=cell or seed.functionset!=row["role"]:
            return "exact_key_position_or_role_differs"
        if not seed.spawn_integrity_eligible:return "exact_key_quarantined"
        return "exact_key_existing_with_other_occupants" if other else "exact_key_existing_unique"
    if other:return "no_exact_key_existing_cell_occupant"
    if row["role"] in profile.rules and profile.rule_for_functionset(row["role"]).initial_overable is not None:
        return "no_existing_key_known_role"
    return "no_existing_key_unresolved_role"

def classify(visual_rows,joins,manifest):
    cells=defaultdict(list)
    for seed in manifest.seedable_rows:
        p=seed.position;cells[p.floor_id,p.x,p.y].append(seed)
    rows=[];counts=Counter()
    for row in visual_rows:
        key=tuple(row["key"]);cell=(row["floor"],row["x"],row["y"]);seed=joins.get(key)
        other=[s for s in cells.get(cell,()) if seed is None or s.placement_id!=seed.placement_id]
        status=binding_status(row,seed,other,manifest.overability_profile)
        counts[status]+=1
        rows.append([*key,*cell,row["role"],seed.placement_id if seed is not None else None,status])
    checksum=digest(json.dumps(sorted(rows),separators=(",",":"),ensure_ascii=True).encode())
    require(len(rows)==1784 and counts==EXPECTED_COUNTS and checksum==JOIN_SHA,"exact source-binding manifest drift")
    return rows

def expected_object(seed):
    return LiveRuntimeObject(object_id=seed.object_id,kind=CHARACTER,position=seed.position,
                             overable=seed.overable,provenance=seed.provenance)

def live_source_present(registry,seed):
    """Exact live ID, kind, position, collision flag and source provenance."""
    expected=expected_object(seed)
    return any(obj==expected for obj in registry.query(seed.position).objects)

def audit(npc,server,spawn,graphics):
    visual_rows=records(exact(Path(spawn).read_bytes(),SPAWN_BYTES,SPAWN_SHA),
                        exact(Path(graphics).read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    index=read(next(iter(PINS)))
    manifest=load_recovered25_npc_initial_occupancy_manifest()
    joins=replay_source_keys(npc,server,manifest,index)
    rows=classify(visual_rows,joins,manifest)
    registry=RuntimeDynamicOccupancyRegistry()
    seeded=manifest.populate_registry(registry)
    require(len(seeded)==3852 and len(registry.objects)==3852,"baseline live occupancy extent")
    # Read the actual existing registry; no new NPC is added. Separate negative
    # tests on this disposable registry, not on a player's current session.
    unique=[joins[tuple(r[:2])] for r in rows if r[-1]=="exact_key_existing_unique"]
    require(len(unique)==1368 and all(live_source_present(registry,s) for s in unique),"unique live source binding")
    witness=unique[0];before=expected_object(witness)
    registry.remove(witness.object_id)
    require(not live_source_present(registry,witness),"removed reference must disappear")
    registry.upsert(LiveRuntimeObject(object_id=before.object_id,kind=before.kind,position=before.position,
                                     overable=not before.overable,provenance=before.provenance))
    require(not live_source_present(registry,witness),"changed collision reference rejected")
    registry.upsert(before)
    require(live_source_present(registry,witness) and len(registry.objects)==3852,"disposable baseline restored")
    return dict(schema="stoneage.character-npc.live-source-binding.r1",source_keys_replayed=len(joins),
                original_blocks_verified=4985,existing_seedable=3852,existing_quarantined=4,
                binding_counts=EXPECTED_COUNTS,manifest_sha256=JOIN_SHA,
                actual_disposable_registry_unique_reads=len(unique),removed_or_changed_reference_rejected=True,
                new_npc_instances_created=0,actual_game_desktop_binding_verified=False,
                user_save_modified=False,quest_unlocked=False,raw_assets_published=False,rows=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","server","spawn","graphics","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=audit(a.npc,a.server,a.spawn,a.graphics)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    summary={k:v for k,v in r.items() if k!="rows"}
    summary.update(report_bytes=len(raw),report_sha256=digest(raw))
    print(json.dumps(summary,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
