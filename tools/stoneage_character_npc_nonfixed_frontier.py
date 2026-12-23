"""Separate nonfixed NPC restoration from classic map warp configuration.

A complete accepted spawn report is the input, not a list of runtime entities.
No placement generation, movement, combat, quest or asset publication.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import read,PINS,indexed,group,require

SPAWN_BYTES=1885351
SPAWN_SHA="edf1426e769da0cb3f1158988b198d2b19d827562ecf287af7004d47ec76ac10"
ISSUES={"CLASSIC_WARP_SEPARATE","ROLE_UNRESOLVED","TEMPLATE_VARIANT_UNRESOLVED",
        "BIRTH_FIELDS_DISAGREE","BIRTH_MISSING","BIRTH_OUTSIDE_CANONICAL_MAP",
        "RANDOM_BIRTH_REGION","POPULATION_CAP_NOT_ONE","RESPAWN_UNRESOLVED_OR_DISABLED",
        "DIRECTION_UNRESOLVED","POSITIVE_GRAPHIC_MISSING","NAME_MISSING",
        "UNPARSEABLE_BIRTH","UNPARSEABLE_MOVE","MULTIPLE_SOURCE_BLOCKS_AT_POINT"}

def lane(kind,issues):
    """Priority denotes investigation order, not readiness for admission."""
    if kind=="classic_warp":return "MAP_TRIGGER_SEPARATE"
    if kind=="unresolved" or issues&{"ROLE_UNRESOLVED","TEMPLATE_VARIANT_UNRESOLVED"}:
        return "TEMPLATE_ROLE_EVIDENCE"
    if issues&{"BIRTH_FIELDS_DISAGREE","BIRTH_MISSING","BIRTH_OUTSIDE_CANONICAL_MAP","UNPARSEABLE_BIRTH","UNPARSEABLE_MOVE","MULTIPLE_SOURCE_BLOCKS_AT_POINT"}:
        return "PLACEMENT_EVIDENCE"
    if issues&{"RANDOM_BIRTH_REGION","POPULATION_CAP_NOT_ONE","RESPAWN_UNRESOLVED_OR_DISABLED"}:
        return "GENERATION_LIFECYCLE_EVIDENCE"
    if issues&{"DIRECTION_UNRESOLVED","POSITIVE_GRAPHIC_MISSING","NAME_MISSING"}:
        return "PRESENTATION_SOURCE_EVIDENCE"
    raise ValueError("unclassified held NPC source")

def run(spawn):
    raw=Path(spawn).read_bytes()
    require(len(raw)==SPAWN_BYTES and sha256(raw).hexdigest()==SPAWN_SHA,"accepted original spawn report identity")
    report=json.loads(raw)
    source,join=(read(k) for k in list(PINS)[:2])
    src=indexed(source["create_rows"]);roles=indexed(join["create_source_rows"])
    require(src.keys()==roles.keys(),"source/role identity")
    seen=set();totals=Counter();fixed=Counter();held=Counter();lanes=Counter();issue_counts=Counter()
    by_lane=defaultdict(Counter);by_role=defaultdict(Counter);rows=[]
    for status in ("candidates","held"):
        for rec in report[status]:
            key=(rec["source_ref"],rec["ordinal"])
            require(key in src and key not in seen,"exact source partition")
            seen.add(key);s=src[key];j=roles[key];kind=group(j[2])
            require((s[4],s[5],s[6],s[10])==(rec["block_sha256"],rec["floor"],rec["graphic"],rec["direction"])
                    and j[3]==s[6],"source geometry identity")
            totals[kind]+=1
            issues=set(rec["issues"])
            require(issues<=ISSUES and len(issues)==len(rec["issues"]),"known reason vocabulary")
            if status=="candidates":
                require(not issues and kind!="classic_warp","fixed structural candidate identity")
                fixed[kind]+=1;continue
            require(bool(issues),"held source needs reason")
            held[kind]+=1;bucket=lane(kind,issues)
            if kind=="classic_warp":continue
            lanes[bucket]+=1;issue_counts.update(issues);by_lane[bucket].update(issues)
            by_role[j[2]][bucket]+=1
            rows.append(dict(key=list(key),block_sha256=s[4],floor=s[5],source_role=j[2],
                             audited_role=rec["role"],graphic=s[6],direction=s[10],
                             birth_rect=rec["birth_rect"],move_rect=rec["move_rect_candidate"],
                             population_cap=rec["population_cap"],respawn_time=rec["respawn_time"],
                             template_variant_count=rec["template_variant_count"],
                             lane=bucket,issues=sorted(issues)))
    require(seen==src.keys() and totals=={"classic_warp":2904,"npc_enemy":279,"other_function":1715,"unresolved":87},
            "full source denominator")
    require(fixed=={"npc_enemy":251,"other_function":1538} and held=={"classic_warp":2904,"npc_enemy":28,"other_function":177,"unresolved":87},
            "accepted fixed/held denominator")
    require(len(rows)==sum(lanes.values())==292,"nonfixed frontier denominator")
    rows.sort(key=lambda r:r["key"])
    return dict(schema="stoneage.character-npc.nonfixed-frontier.r1",source_config_blocks=4985,
                fixed_structural_candidates=1789,classic_warp_configurations_separate=2904,
                nonfixed_held_source_blocks=292,held_group_counts={k:v for k,v in held.items() if k!="classic_warp"},
                lane_counts=dict(lanes),issue_counts=dict(issue_counts),
                lane_issue_counts={k:dict(v) for k,v in by_lane.items()},
                role_lane_counts={k:dict(v) for k,v in by_role.items()},rows=rows,
                native_generation_verified=False,new_runtime_admissions=0,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--spawn",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=run(a.spawn)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("rows","role_lane_counts")},
                      "report_bytes":len(raw),"report_sha256":sha256(raw).hexdigest()},sort_keys=True))
