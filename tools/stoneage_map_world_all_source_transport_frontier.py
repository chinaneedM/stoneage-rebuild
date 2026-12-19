"""Read-only frontier over all original CREATE origins, not only known maps.

Retain literal transport targets from all placement floors and separate
unmaterialized origins, custom paths, ambiguous templates and other families.
This is a source reference scan, not native loading/conditions/route execution.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_transport_usage_probe import iter_blocks, magic_kind, template_map
from tools.stoneage_versioned_world_geometry_probe import _parse_create_geometry
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology

FAMILIES={b"warpman",b"fmwarpman",b"airplane",b"transman",b"bus"}
DUNGEON=frozenset(range(10301,10309))
TRIPLE=re.compile(rb"\s*([0-9]+)\s*,\s*([0-9]+)\s*,\s*([0-9]+)\s*")
ROUTE_WORD=re.compile(rb"\s*([0-9]+)\s*,\s*([0-9]+)\s*,\s*([0-9]+)(?:\s*,\s*[+-]?[0-9]+)*\s*")


def literal_targets(kind,data):
    """Recognize literal fields only; never evaluate a script or a predicate."""
    if kind==b"bus":return []
    out=[]
    for token in re.split(rb"[|\r\n]+",data):
        k,sep,v=token.strip().partition(b":")
        if not sep:continue
        k=k.strip().lower()
        is_route=kind==b"airplane" and re.fullmatch(rb"routeto[0-9]+",k)
        accepted=(kind==b"warpman" and k==b"warp" or
                  kind==b"fmwarpman" and k in (b"warp1",b"warp2") or
                  kind==b"transman" and k==b"warppoint" or is_route)
        if not accepted:continue
        for item in v.split(b";"):
            m=(ROUTE_WORD if is_route else TRIPLE).fullmatch(item)
            if m:
                target=tuple(map(int,m.groups()))
                if target[0]>0:out.append((k.decode("ascii"),target))
    return out


def scope(source,target,known,base):
    if source not in known:return "SOURCE_LAYOUT_UNAVAILABLE"
    if target not in known:return "TARGET_LAYOUT_UNAVAILABLE"
    if source in base and target not in base:return "BASE_TO_EXPANSION"
    if source not in base and target in base:return "EXPANSION_TO_BASE"
    if source not in base:return "EXPANSION_INTERNAL"
    return "BASE_INTERNAL"


def classify_empty_reference(segments):
    triples=[t for s in segments for t in s["source_warp_coordinate_triples"]]
    require(not any(t[0]>0 for t in triples),"catalog contains positive target")
    return dict(category="ZERO_TARGET_ONLY" if triples and all(t==[0,0,0] for t in triples) else
                "OTHER_NONPOSITIVE_TARGET" if triples else "NO_WARP_TRIPLE",
                zero_triples=sum(t==[0,0,0] for t in triples),
                branch_count=len(segments),
                source_condition_keywords=sorted({k for s in segments for k in s["source_condition_keywords"]}),
                npcpoint_triples=sum(len(s["source_NPCPOINT_coordinate_triples"]) for s in segments),
                unparsed_numeric_fields=sorted({k for s in segments for k in s["source_unparsed_numeric_fields"]}))


def inspect(stack,npc):
    topology=stack.world_adapter.topology
    known=set(topology.maps)
    base=set(load_ordered_materializable_runtime_topology().topology.maps)
    require(len(known)==1067 and len(base)==826,"map scope")
    index=char_index()
    pins={row[0]:row[2] for row in index["source_files"]}
    paths=sorted(p for p in npc.rglob("*") if p.is_file())
    templates=template_map([p for p in paths if magic_kind(p)=="template"])
    names=defaultdict(set)
    for name,defs in templates.items():
        names[name.lower()].update(v.lower() for v in defs)
    creates=[p for p in paths if magic_kind(p)=="create"]
    verified={}
    def identity(p):
        rel=p.relative_to(npc).as_posix()
        if rel not in verified:
            digest=sha256(p.read_bytes()).hexdigest()
            require(pins.get(rel)==digest,"original source identity: "+rel)
            verified[rel]=digest
        return rel,verified[rel]
    catalog=pinned_json(WARP)
    catalog_refs={}
    segments=defaultdict(list)
    for v in catalog["source_control_segments"]:
        segments[v["script_path"]].append(v)
    for v in catalog["source_create_references"]:
        key=(v["source_create_path"],v["source_create_brace_ordinal"],v["original_source_script_path"])
        require(key not in catalog_refs,"duplicate original reference")
        catalog_refs[key]=v
    expected={key for key in catalog_refs if not any(t[0]>0 for s in segments[key[2]] for t in s["source_warp_coordinate_triples"])}
    require(len(catalog_refs)==202 and len(expected)==22,"original unresolved catalog extent")
    unresolved_rows=[]
    observed_empty=set()
    floors=set()
    refs=Counter()
    unresolved=Counter()
    rows=[]
    for path in creates:
        for ordinal,block in enumerate(iter_blocks(path)):
            f=[v for k,v in block if k==b"floorid"]
            if len(f)!=1 or not f[0].isdigit():continue
            source=int(f[0]);floors.add(source)
            if source<=0:continue
            for k,v in block:
                if k!=b"enemy":continue
                name,_,arg=v.partition(b"|")
                kinds=names.get(name.strip().lower(),set())
                selected=kinds&FAMILIES
                if not selected:continue
                if len(kinds)!=1:
                    unresolved["AMBIGUOUS_TEMPLATE"]+=1
                    continue
                kind=next(iter(selected))
                refs[kind.decode("ascii")]+=1
                if kind==b"bus":continue
                # Exact file token; no substring lookup or path escape.
                file_args=[t.split(b":",1)[1].strip() for t in arg.split(b"|")
                           if t.partition(b":")[0].strip().lower()==b"file" and b":" in t]
                data=arg
                script=None
                if file_args:
                    if len(file_args)!=1:
                        unresolved["AMBIGUOUS_FILE"]+=1;continue
                    try:rel=file_args[0].decode("ascii")
                    except UnicodeDecodeError:
                        unresolved["NON_ASCII_FILE"]+=1;continue
                    p=(npc/rel).resolve()
                    if not p.is_relative_to(npc.resolve()) or not p.is_file():
                        unresolved["MISSING_OR_ESCAPED_FILE"]+=1;continue
                    script=p
                    data=p.read_bytes()
                targets=literal_targets(kind,data)
                if not targets:
                    unresolved["NO_RECOGNIZED_LITERAL_"+kind.decode("ascii")]+=1
                    if kind==b"warpman":
                        require(script is not None,"unindexed inline WarpMan reference")
                        create,cd=identity(path);name,sd=identity(script)
                        key=(create,ordinal,name)
                        require(key in expected and key not in observed_empty,"empty reference catalog drift")
                        old=catalog_refs[key]
                        require(old["floor_id"]==source and old["source_create_sha256"]==cd
                                and old["original_source_script_sha256"]==sd
                                and all(s["original_file_sha256"]==sd for s in segments[name]),
                                "empty reference source identity")
                        observed_empty.add(key)
                        unresolved_rows.append(dict(source_floor=source,create=create,create_ordinal=ordinal,
                            create_sha256=cd,script=name,script_sha256=sd,
                            **classify_empty_reference(segments[name])))
                previous=source
                for field,target in targets:
                    target_floor=target[0]
                    origin=previous if kind==b"airplane" else source
                    if kind==b"airplane":previous=target_floor
                    if origin==target_floor:continue
                    if origin in base and target_floor in base:continue
                    create,digest=identity(path)
                    s,sd=identity(script) if script is not None else (None,None)
                    custom=create.startswith("my/") or (s is not None and s.startswith("my/"))
                    rows.append(dict(family=kind.decode("ascii"),field=field,source_floor=origin,
                        create_floor=source,target=list(target),create=create,create_ordinal=ordinal,
                        create_sha256=digest,script=s,script_sha256=sd,
                        custom_scope=custom,status=scope(origin,target_floor,known,base)))
    require(observed_empty==expected,"22 reference membership drift")
    # Reparse original classic Warp from all observed source floor IDs, including
    # sources excluded from the 1067 materializable inventory.
    _,classic=_parse_create_geometry(npc,floors)
    outside=[]
    for r in classic:
        a,b=r.source_floor,r.destination_floor
        if a in known and b in known:continue
        outside.append(dict(source_floor=a,source_rect=list(r.source_rect),
            target=[b,r.destination_x,r.destination_y],timed=r.conditional_time,
            status=scope(a,b,known,base)))
    related=[r for r in rows if r["source_floor"] in DUNGEON or r["target"][0] in DUNGEON]
    classic_related=[r for r in outside if r["source_floor"] in DUNGEON or r["target"][0] in DUNGEON]
    return dict(schema="stoneage.map-world.all-source-transport-frontier.r1",
        map_count=len(known),observed_create_floor_count=len(floors),
        unmaterialized_create_floor_ids=sorted(floors-known),
        classic_all_source_records=len(classic),classic_outside_records=len(outside),
        classic_outside_status_counts=dict(Counter(r["status"] for r in outside)),
        classic_outside_rows=outside,nonclassic_family_ref_counts=dict(refs),
        nonclassic_unresolved_counts=dict(unresolved),nonclassic_frontier_records=len(rows),
        nonclassic_frontier_status_counts=dict(Counter(r["status"] for r in rows)),
        original_relevant_files_verified=len(verified),nonclassic_rows=rows,
        dungeon103_nonclassic_incident=related,dungeon103_unmaterialized_classic_incident=classic_related,
        no_positive_warpman_reference_count=len(unresolved_rows),
        no_positive_warpman_distinct_files=len({r['script'] for r in unresolved_rows}),
        no_positive_warpman_categories=dict(Counter(r['category'] for r in unresolved_rows)),
        no_positive_warpman_rows=unresolved_rows,
        no_positive_catalog_membership_verified=True,
        literal_scan_only=True,native_route_execution_verified=False,
        custom_routes_admitted=False,new_active_edges=0,actual_arrivals=[],
        production_topology_changed=False)


def run(bundle,client,npc,server,setup,mapset,adrn):
    result=stack_run(bundle,client,npc,server,setup,mapset,adrn,include_five=True,
        include_server=True,include_residual_server=True,include_residual_client=True,
        owner_direct=True,inspect_stack=lambda stack:inspect(stack,npc.resolve()))
    return result["runtime_viewport"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn),sort_keys=True))
