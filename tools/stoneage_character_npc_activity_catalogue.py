"""Qualify the original activity rectangles and argument sources of the 1742
accepted fixed NPC references. An area is not an autonomous movement command.

No generic random-walk invention, NPC callback execution or user save changes.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import read,PINS,indexed,require
from tools.stoneage_character_npc_spawn_qualification import inventory
from tools.stoneage_character_npc_visual_layer import exact,SPAWN_SHA,SPAWN_BYTES
from tools.stoneage_npc_world_graph_probe import iter_blocks,magic_kind
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields

BINDING_BYTES=153941
BINDING_SHA="1cf5852a79196d5677ce1aba0c306069192002767bc8555aecf38723137d5e60"
FIXED_BYTES=87413
FIXED_SHA="2bb6244b6fe2a8f53dea3c060d765a04a2aec9629ef06f214e02706487ffa1e4"
MOVEMENT_SHA="e66d4cd9902dd76ca053d53fe7dc7d1876a6219bd86622e18684efefde3f2e0b"
FUNCTION_SHA="c12c286224283ab90b82bac83f2a0f6f992be8aeb091ef61f33c644fc8874c16"
REGION_ROLES={"NPCEnemy":240,"Familyman":16,"Windowman":14,"Bankman":8,"Scheduleman":5}
# Three fixed server descendants agree on these character-type assignments.
# Their shared CHAR_walk_move boundary branch applies to CHAR_TYPEENEMY only.
DESCENDANT_CHARACTER_TYPES={"NPCEnemy":"CHAR_TYPENPCENEMY","Familyman":"CHAR_TYPEWINDOWMAN",
    "Windowman":"CHAR_TYPEWINDOWMAN","Bankman":"CHAR_TYPEWINDOWMAN","Scheduleman":"CHAR_TYPEFMSCHEDULEMAN"}

def digest(raw):return sha256(raw).hexdigest()

def manifest_digest(rows):
    return digest(json.dumps(sorted(rows),separators=(",",":"),ensure_ascii=True).encode())

def area_kind(rect):
    if rect is None:return "ABSENT"
    require(len(rect)==4 and rect[0]<=rect[2] and rect[1]<=rect[3],"normalized rectangle required")
    return "FIXED" if tuple(rect[:2])==tuple(rect[2:]) else "REGION"

def argument_source(arg,actual):
    if not arg:return "NO_ARGUMENT",None,None
    if not arg.startswith(b"file:") or b"|" in arg:return "INLINE_OR_COMPLEX",None,None
    try:ref=arg[5:].decode("ascii")
    except UnicodeDecodeError:return "NON_ASCII_FILE",None,None
    if ref not in actual:return "MISSING_FILE",ref,None
    return "EXACT_FILE",ref,digest(actual[ref].read_bytes())

def audit(npc,spawn,binding,fixed):
    index=read(next(iter(PINS)))
    source=indexed(index["create_rows"])
    root=Path(npc)
    actual,kinds=inventory(root,index)
    require(len(actual)==2205 and kinds=={"create":187,"template":49},"original NPC subtree extent")
    b=exact(Path(binding).read_bytes(),BINDING_BYTES,BINDING_SHA)
    a=exact(Path(fixed).read_bytes(),FIXED_BYTES,FIXED_SHA)
    s=exact(Path(spawn).read_bytes(),SPAWN_BYTES,SPAWN_SHA)
    old={tuple(r[:2]) for r in b["rows"] if r[-1]=="exact_key_existing_unique"}
    new={tuple(r[:2]) for r in a["added_rows"]}
    require(len(old)==1368 and len(new)==374 and not old&new,"exact admitted source partition")
    wanted=old|new
    rows=[r for r in s["candidates"] if (r["source_ref"],r["ordinal"]) in wanted]
    require(len(rows)==1742 and len({r["floor"] for r in rows})==392,"fixed source extent")
    templates=defaultdict(list);creates={}
    for ref,p in actual.items():
        kind=magic_kind(p)
        if kind=="template":
            for ordinal,entries in enumerate(iter_blocks(p)):
                d=dict(entries);name=d.get(b"templatename",b"").lower()
                if name:templates[name].append((ref,ordinal,d))
        elif kind=="create":
            creates[ref]=list(iter_blocks(p))
    functions=[];movements=[];source_roles=Counter();regions=Counter();areas=Counter();args=Counter()
    role_args=defaultdict(Counter);arg_paths=set()
    for row in rows:
        ref,ordinal=row["source_ref"],row["ordinal"];key=(ref,ordinal)
        src=source[key];raw=actual[ref].read_bytes()
        require(digest(raw[src[2]:src[3]])==src[4]==row["block_sha256"],"original create block identity")
        entries=creates[ref][ordinal];fields=dict(entries)
        refs=[v for k,v in entries if k==b"enemy"]
        require(len(refs)==1,"exact source template reference")
        token,_,argument=refs[0].partition(b"|")
        variants=templates[token.strip().lower()]
        require(len(variants)==1,"unique original template")
        tref,ti,template=variants[0]
        role=row["role"]
        require(template.get(b"functionset",b"").decode("ascii")==role,"original functionset identity")
        mv=_rect_from_fields(fields,center_key=b"movecenter",corner_key=b"movecorner")
        mv=list(mv) if mv is not None else None
        require(mv==row["move_rect_candidate"],"original activity rectangle differs")
        require(b"boundary" not in fields,"raw boundary must remain absent")
        kind=area_kind(mv)
        areas[kind]+=1;source_roles[role]+=1
        if kind=="REGION":
            require(role in DESCENDANT_CHARACTER_TYPES and DESCENDANT_CHARACTER_TYPES[role]!="CHAR_TYPEENEMY",
                    "region role not a qualified ordinary enemy walk type")
            regions[role]+=1
        if mv is not None:
            movements.append([ref,ordinal,row["floor"],role,mv,"DEFAULT",row["birth_rect"],tref,ti])
        status,argref,argsha=argument_source(argument,actual)
        args[status]+=1;role_args[role][status]+=1
        if status=="EXACT_FILE":arg_paths.add(argref)
        functions.append([ref,ordinal,row["floor"],role,kind,status,argref,argsha,tref,ti])
    require(areas=={"ABSENT":1456,"FIXED":3,"REGION":283} and regions==REGION_ROLES,
            "activity denominator")
    require(len(source_roles)==27 and args=={"EXACT_FILE":1557,"INLINE_OR_COMPLEX":111,"NO_ARGUMENT":59,"MISSING_FILE":15}
            and len(arg_paths)==1532,"functional argument denominator")
    require(manifest_digest(movements)==MOVEMENT_SHA and manifest_digest(functions)==FUNCTION_SHA,
            "exact activity/function manifest drift")
    return dict(schema="stoneage.character-npc.activity-catalogue.r1",admitted_source_rows=len(rows),
                admitted_floors=392,activity_area_counts=dict(areas),explicit_boundary_rows=0,
                region_role_counts=dict(regions),descendant_type_mapping=DESCENDANT_CHARACTER_TYPES,
                movement_manifest_sha256=MOVEMENT_SHA,function_manifest_sha256=FUNCTION_SHA,
                role_counts=dict(source_roles),argument_counts=dict(args),
                distinct_exact_argument_files=len(arg_paths),
                role_argument_counts={k:dict(v) for k,v in role_args.items()},
                autonomous_movement_admitted=0,raw_boundary_default_native_verified=False,
                original_native_callbacks_verified=False,user_save_modified=False,
                quest_unlocked=False,raw_assets_published=False,
                movement_rows=movements,function_rows=functions)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","spawn","binding","fixed","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=audit(a.npc,a.spawn,a.binding,a.fixed)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    summary={k:v for k,v in r.items() if k not in ("movement_rows","function_rows")}
    summary.update(report_bytes=len(raw),report_sha256=digest(raw))
    print(json.dumps(summary,sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()
