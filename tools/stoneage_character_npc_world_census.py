"""Join the complete retained recovered25 NPC source index to the frozen 1067-map scope.

Source rows are configuration blocks, not active NPC instances or historical
official characters. No raw text, names, images, runtime placement or quests.
"""
from collections import Counter, defaultdict
from hashlib import sha1
import json
from pathlib import Path
from tools.stoneage_map_world_inventory_audit import dat_inventory
ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
PINS={
    "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json":"a088b61a3212f7049e7793f587123ffb29bebad7",
    "STONEAGE-CHARACTER-NPC-MODULE-04-SAME-CARRIER-GRAPHIC-FUNCTION-JOIN-R1.json":"1c564b07e829bce8360f57e63d32866c03e225e3",
    "STONEAGE-MAP-WORLD-SOURCE-CENSUS-CI-20261219.json":"e21926c45e2d88c6a7f654698346bdcbb23563ef",
    "STONEAGE-MAP-WORLD-1067-STACK-CI-20261219.json":"b3e2a2dec1ed8850aad0702137f00db72c954982",
}
CARRIER="d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"

def require(ok, reason):
    if not ok:raise ValueError(reason)

def read(name):
    raw=(ROOT/name).read_bytes()
    require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==PINS[name],"source pin drift: "+name)
    return json.loads(raw)

def indexed(rows):
    out={}
    for row in rows:
        key=tuple(row[:2])
        require(key not in out,"duplicate source block identity")
        out[key]=row
    return out

def group(role):
    if role=="Warp":return "classic_warp"
    if role=="NPCEnemy":return "npc_enemy"
    if role in ("","AMBIGUOUS_OR_MISSING"):return "unresolved"
    return "other_function"

def join(rows,graphics,base,expanded):
    base,expanded=set(base),set(expanded)
    require(not base&expanded and 147 not in base|expanded,"world scope overlaps or selects held floor")
    canonical=base|expanded
    source=indexed(rows);joined=indexed(graphics)
    require(source.keys()==joined.keys(),"unmatched source/graphic identity")
    scope=Counter();roles=Counter();groups=defaultdict(Counter)
    floor_counts={f:Counter() for f in sorted(canonical)}
    outside=Counter(); role_scope=defaultdict(Counter)
    for key,row in source.items():
        j=joined[key]
        require(len(row)==16 and len(j)==5 and row[6]==j[3],"source row or graphic identity drift")
        f,g,corner,center,cap,direction=row[5:11]
        role=j[2];kind=group(role)
        where="base" if f in base else "expanded" if f in expanded else "held147" if f==147 else "outside"
        scope[where]+=1;roles[role]+=1;role_scope[role][where]+=1
        if f in canonical:floor_counts[f][kind]+=1
        else:outside[str(f)]+=1
        a=groups[kind];a["rows"]+=1
        for label,ok in (("numeric_graphic",g is not None),("positive_graphic",g is not None and g>0),
                         ("same_carrier_spr_index",bool(j[4])),("nonempty_name_hash",bool(row[14])),
                         ("corner",corner is not None),("center",center is not None),
                         ("both",corner is not None and center is not None),
                         ("neither",corner is None and center is None),
                         ("positive_cap",cap is not None and cap>0),
                         ("octant_direction",type(direction) is int and 0<=direction<8)):
            a[label]+=int(ok)
    return dict(source_block_count=len(source),scope_counts=dict(scope),function_counts=dict(roles),
                function_scope_counts={k:dict(v) for k,v in role_scope.items()},
                groups={k:dict(v) for k,v in groups.items()},
                canonical_floors=len(canonical),base_floors=len(base),expanded_floors=len(expanded),
                floors_with_source_blocks=sum(bool(v) for v in floor_counts.values()),
                expanded_floors_with_source_blocks=sum(bool(floor_counts[f]) for f in expanded),
                no_source_block_floors=[f for f,c in floor_counts.items() if not c],
                out_of_scope_floor_counts=dict(outside),
                floor_group_counts=[{"floor":f,**c} for f,c in floor_counts.items() if c],
                actual_runtime_instances_verified=False,active_loader_membership_verified=False,
                original_renderer_verified=False,npc_complete=False,quest_unlocked=False,
                raw_assets_published=False)

def run():
    a,b,c,d=(read(k) for k in PINS)
    require(a["original_rar_sha256"]==b["original_private_RAR_sha256"]==CARRIER,"source carrier mismatch")
    dat,*_=dat_inventory()
    canonical=(set(dat)|set(c["result"]["server_only_ids"]))-{147}
    s=d["result"]
    expanded={r["floor"] for r in s["rows"]+s["server_only_rows"]}
    require(len(canonical)==1067 and len(expanded)==241 and expanded<=canonical,"frozen map denominator")
    result=join(a["create_rows"],b["create_source_rows"],canonical-expanded,expanded)
    require(result["source_block_count"]==4985 and len(a["source_files"])==2205 and len(a["template_rows"])==119,
            "NPC source denominator")
    require(result["scope_counts"]=={"base":4863,"expanded":122} and not result["out_of_scope_floor_counts"],
            "source/map crosswalk drift")
    require(result["floors_with_source_blocks"]==633 and result["expanded_floors_with_source_blocks"]==15,
            "source floor denominator")
    require({k:v["rows"] for k,v in result["groups"].items()}==
            {"classic_warp":2904,"npc_enemy":279,"other_function":1715,"unresolved":87},"function group drift")
    return dict(schema="stoneage.character-npc.1067-source-census.r1",source_pins=PINS,**result)

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))
