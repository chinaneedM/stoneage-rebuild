"""Audit all original NPC files and spawn controls on the frozen world stack.

Private inputs only. No runtime instances, dialogue, image admission or loader
order assumptions. Preserve all source-block identities and rejection reasons.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
import re
from pathlib import Path
from tools.stoneage_character_npc_world_census import read,PINS,group,require,indexed
from tools.stoneage_npc_world_graph_probe import iter_blocks,magic_kind,setup_values
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields
from tools.stoneage_map_world_947_stack_candidate import run as stack_run

def inventory(root,index):
    expected={r[0]:r for r in index["source_files"]}
    actual={p.relative_to(root).as_posix():p for p in root.rglob("*") if p.is_file()}
    require(actual.keys()==expected.keys(),"NPC subtree file membership drift")
    by_kind=Counter()
    for ref,p in actual.items():
        raw=p.read_bytes();r=expected[ref]
        require(len(raw)==r[1] and sha256(raw).hexdigest()==r[2],"original NPC file identity: "+ref)
        kind=magic_kind(p)
        if kind:by_kind[kind]+=1
    return actual,by_kind

def strict_int(fields,key):
    if key not in fields:return None
    try:return int(fields[key])
    except ValueError:return None

def source_direction(fields):
    """Strict original CP950 integer; trim Unicode whitespace, not comments."""
    raw=fields.get(b"dir")
    if raw is None:return None
    try:text=raw.decode("cp950",errors="strict").strip()
    except UnicodeDecodeError:return None
    return int(text) if re.fullmatch(r"[+-]?[0-9]+",text) else None

def inspect_spawn(fields,definition,role,variants,ref_count):
    issues=[]
    if role=="Warp":issues.append("CLASSIC_WARP_SEPARATE")
    if role in ("","AMBIGUOUS_OR_MISSING"):issues.append("ROLE_UNRESOLVED")
    if ref_count!=1 or len(variants)!=1:issues.append("TEMPLATE_VARIANT_UNRESOLVED")
    corner=_rect_from_fields({k:v for k,v in fields.items() if k==b"borncorner"},center_key=b"borncenter",corner_key=b"borncorner")
    center=_rect_from_fields({k:v for k,v in fields.items() if k==b"borncenter"},center_key=b"borncenter",corner_key=b"borncorner")
    if corner is not None and center is not None and corner!=center:issues.append("BIRTH_FIELDS_DISAGREE")
    rect=corner if corner is not None else center
    if rect is None:issues.append("BIRTH_MISSING")
    elif definition is None or not (0<=rect[0]<=rect[2]<definition.width and 0<=rect[1]<=rect[3]<definition.height):
        issues.append("BIRTH_OUTSIDE_CANONICAL_MAP")
    elif rect[:2]!=rect[2:]:issues.append("RANDOM_BIRTH_REGION")
    cap=strict_int(fields,b"createnum");delay=strict_int(fields,b"time");direction=source_direction(fields)
    graphic=strict_int(fields,b"graphicname")
    if cap!=1:issues.append("POPULATION_CAP_NOT_ONE")
    if delay is None or delay<0:issues.append("RESPAWN_UNRESOLVED_OR_DISABLED")
    if direction not in range(8):issues.append("DIRECTION_UNRESOLVED")
    if graphic is None or graphic<=0:issues.append("POSITIVE_GRAPHIC_MISSING")
    if not fields.get(b"name",b""):issues.append("NAME_MISSING")
    return rect,issues

def audit(root,setup,topology,index,graphics):
    root=Path(root)
    actual,kinds=inventory(root,index)
    require(len(topology.maps)==1067 and 147 not in topology.maps,"frozen canonical scope")
    source=indexed(index["create_rows"]);joins=indexed(graphics["create_source_rows"])
    require(source.keys()==joins.keys(),"source role joins drift")
    templates=defaultdict(list)
    for ref,p in sorted(actual.items()):
        if magic_kind(p)=="template":
            for ordinal,entries in enumerate(iter_blocks(p)):
                fields=dict(entries);name=fields.get(b"templatename",b"").lower()
                if name:templates[name].append((ref,ordinal,fields.get(b"functionset",b"")))
    counts=Counter();roles=defaultdict(Counter);ready=[];held=[];coords=defaultdict(list);seen=set()
    parsed=0
    witnesses={}
    direction_matches=0
    for ref,p in sorted(actual.items()):
        if magic_kind(p)!="create":continue
        raw=p.read_bytes()
        for ordinal,entries in enumerate(iter_blocks(p)):
            key=(ref,ordinal);row=source.get(key)
            require(row is not None,"unindexed original create block")
            require(0<=row[2]<row[3]<=len(raw) and sha256(raw[row[2]:row[3]]).hexdigest()==row[4],"original create slice identity")
            seen.add(key);parsed+=1
            fields=dict(entries)
            require(strict_int(fields,b"floorid")==row[5] and strict_int(fields,b"graphicname")==row[6],"original field identity")
            require(source_direction(fields)==row[10],"original dir field differs from retained index")
            direction_matches+=int(row[10] is not None)
            if key in (("genout/1000npc_m.create",19),("genout/1000npc_m.create",20)):
                witnesses[key[1]]=(row[5],row[6],row[7],source_direction(fields))
            refs=[v.partition(b"|")[0].strip().lower() for k,v in entries if k==b"enemy"]
            variants=templates.get(refs[0],[]) if len(refs)==1 else []
            role=joins[key][2]
            if len(variants)==1:
                native_role=variants[0][2].decode("ascii","replace")
                if native_role!=role:role="AMBIGUOUS_OR_MISSING"
            try:rect,issues=inspect_spawn(fields,topology.maps.get(row[5]),role,variants,len(refs))
            except ValueError:rect=None;issues=["UNPARSEABLE_BIRTH"]
            label=group(role);roles[label]["source_rows"]+=1
            try:
                move=_rect_from_fields(fields,center_key=b"movecenter",corner_key=b"movecorner")
            except ValueError:
                move=None;issues.append("UNPARSEABLE_MOVE")
            record=dict(source_ref=ref,ordinal=ordinal,block_sha256=row[4],floor=row[5],
                        birth_rect=rect,graphic=row[6],direction=source_direction(fields),
                        role=role,template_variant_count=len(variants),issues=issues,
                        move_rect_candidate=move,population_cap=strict_int(fields,b"createnum"),
                        respawn_time=strict_int(fields,b"time"))
            if issues:
                counts.update(issues);held.append(record)
            else:
                ready.append(record);coords[(row[5],rect[0],rect[1])].append(record)
                roles[label]["pre_overlap_candidates"]+=1
    require(seen==source.keys() and parsed==4985,"all retained source blocks must parse exactly")
    require(witnesses=={19:(1000,16207,[97,43,97,43],6),20:(1000,16207,[97,46,97,46],6)},
            "previous actual TownPeople witnesses not reproduced")
    require(direction_matches==2155,"original numeric direction coverage differs")
    # Never choose an occupant by traversal order. Multiple source blocks at
    # one point are held until native generation precedence is established.
    overlap={k for k,v in coords.items() if len(v)>1}
    candidates=[]
    for row in ready:
        rect=row["birth_rect"]
        if (row["floor"],rect[0],rect[1]) in overlap:
            row["issues"]=["MULTIPLE_SOURCE_BLOCKS_AT_POINT"];held.append(row);counts.update(row["issues"])
        else:
            candidates.append(row)
            roles[group(row["role"])]["structural_candidates"]+=1
    require(len(candidates)+len(held)==4985,"candidate partition")
    require(len(candidates)>100,"nontrivial structural candidate coverage collapsed")
    return dict(schema="stoneage.character-npc.original-spawn-qualification.r1",
                source_files_verified=len(actual),magic_files=dict(kinds),template_blocks=sum(map(len,templates.values())),
                template_duplicate_names=sum(len(v)>1 for v in templates.values()),source_blocks_verified=parsed,
                setup_controls=setup_values(setup),original_numeric_dir_matches=direction_matches,
                prior_two_townpeople_direction_witnesses_verified=True,structural_candidates=len(candidates),
                structural_candidate_floors=len({r["floor"] for r in candidates}),
                structural_candidate_graphics=len({r["graphic"] for r in candidates}),
                held_blocks=len(held),overlap_points=len(overlap),reason_counts=dict(counts),
                groups={k:dict(v) for k,v in roles.items()},
                candidates=candidates,held=held,actual_native_loader_order_verified=False,
                collision_and_visual_qualification_pending=True,npc_instances_created=0,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--output",type=Path,required=True,help="new derived report outside repository")
    a=p.parse_args()
    index,graphics=(read(k) for k in list(PINS)[:2])
    r=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
                include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
                inspect_stack=lambda stack:audit(a.npc,a.setup,stack.world_adapter.topology,index,graphics))
    result=r["runtime_viewport"]
    # Only derived configuration identity/geometry is emitted; no original text.
    raw=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    summary={k:v for k,v in result.items() if k not in ("candidates","held")}
    summary.update(report_bytes=len(raw),report_sha256=sha256(raw).hexdigest())
    print(json.dumps(summary,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
