"""Check 116 held template placements against the complete current live world.
No new runtime objects, graphics publication, role assumptions or callbacks.
"""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_world_census import read,PINS,indexed,require
from tools.stoneage_character_npc_visual_layer import NpcVisualPack,exact,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_template_native_screen import REPORT_BYTES,REPORT_SHA
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_texts,load_functions,stack_run,apply_expansion_admissions
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks,DIRECT_FUNC_KEYS
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

def digest(raw):return sha256(raw).hexdigest()

def source_shape(entries):
    d=dict(entries)
    refs=[v for k,v in entries if k==b"enemy"]
    require(len(refs)==1,"one original template assignment")
    token,sep,arg=refs[0].partition(b"|")
    name=d.get(b"name",b"")
    try:name.decode("cp950","strict");name_status="NAMED" if name.strip() else "EMPTY"
    except UnicodeDecodeError:name_status="ENCODING_HELD"
    return dict(template_token=token.strip().lower().decode("ascii"),
                argument_shape="FILE" if arg.startswith(b"file:") else "INLINE" if arg else "EMPTY",
                argument_sha256=digest(arg),name_status=name_status,
                direct_callback_keys=sorted(k.decode("ascii") for k,v in entries if k in DIRECT_FUNC_KEYS and v))

def classify_cell(valid,reserved,occupied,active_warp,other_sources,neighbors):
    if not valid:return "OUTSIDE_TOPOLOGY"
    if reserved:return "RESERVED_REFERENCE_OR_BIRTH"
    if active_warp:return "ACTIVE_WARP_CELL"
    if occupied:return "EXISTING_OCCUPANT"
    if other_sources:return "OTHER_SOURCE_AT_POINT"
    if not neighbors:return "NO_QUALIFIED_NEIGHBOR_ENTRY"
    return "GEOMETRY_CLEAR_ROLE_PENDING"

def inspect_stack(stack,pack,npc,server,setup,itemset,activity,data,report,spawn,*,seed_visual=None):
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    require(len(report["rows"])==116 and report["strict_graphic_rows"]==116,"exact accepted template graphics")
    cells=defaultdict(list)
    for rec in spawn["candidates"]+spawn["held"]:
        rect=rec["birth_rect"]
        if rect is not None and rect[:2]==rect[2:]:
            cells[(rec["floor"],*rect[:2])].append((rec["source_ref"],rec["ordinal"]))
    with TemporaryDirectory(prefix="stoneage-template-preflight-") as tmp:
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=npc,saves=Path(tmp)))
        bind(pack,npc,server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,npc,setup,itemset,activity,enemy_data=data)
        session=facade.new_game(1);registry=facade.coordinator.occupancy_registry
        before=dict(registry.objects);topology=facade.coordinator.topology
        require(len(before)==4271 and len(pack.generation_visual_keys)==117 and
                sum(pack.source_present(tuple(v["key"])) for v in pack.rows)==1886,"current exact unified visual baseline")
        joins=replay_source_keys(npc,server,stack.npc_initial_occupancy,ix)
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in facade.initial_reference_objects)}
        existing={tuple(v["key"]) for v in pack.rows};out=[];seen=set()
        for row in report["rows"]:
            key=tuple(row["key"]);s=source[key];ref,ordinal=key
            require(key not in seen and key not in existing,"disjoint held source")
            seen.add(key);p=owner_path(Path(npc).resolve(),ref);raw=p.read_bytes();f=files[ref]
            require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==s[4]==row["block_sha256"],"exact original create")
            shape=source_shape(list(iter_blocks(p))[ordinal])
            require(shape["template_token"]==row["template_token"],"exact template assignment")
            rect=row["birth_rect"];require(rect is not None and rect[:2]==rect[2:],"fixed original template point")
            floor=row["floor"];point=rect[:2];pos=MapPosition(floor,*point)
            valid=topology.is_valid_position(pos);other=[list(k) for k in cells[(floor,*point)] if k!=key]
            occupants=registry.query(pos).objects if valid else ()
            warp=valid and topology.active_warp_at(pos) is not None
            neighbors=[]
            if valid:
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    if min(pos.x+dx,pos.y+dy)<0:continue
                    q=MapPosition(floor,pos.x+dx,pos.y+dy)
                    if topology.is_valid_position(q) and not registry.query(q).objects and stack.collision_router.routed_step_verdict(origin=q,destination=pos).decision.allowed:
                        neighbors.append([q.x,q.y])
            seed=joins.get(key);seed_match=False
            if seed is not None:
                obj=expected_object(seed)
                seed_match=seed.spawn_integrity_eligible and obj.position==pos and occupants==(obj,)
            status=classify_cell(valid,pos in reserved,bool(occupants),warp,bool(other),neighbors)
            out.append(dict(key=list(key),floor=floor,point=point,graphic=row["graphic"],direction=row["direction"],
                            block_sha256=s[4],classification=row["classification"],**shape,
                            original_structural_issues=row["remaining_structural_issues"],
                            occupancy_status=status,other_source_keys=other,
                            occupant_count=len(occupants),exact_seed_reuse_candidate=seed_match,
                            active_warp=warp,qualified_neighbor_count=len(neighbors),runtime_admitted=False))
        require(len(out)==116 and registry.objects==before,"exact source scope and unchanged occupancy")
        facade.save_game("template-preflight",session)
        require(facade.continue_game("template-preflight")==session and facade.coordinator.occupancy_registry.objects==before,"isolated unchanged save readback")
        visual_result=None
        if seed_visual is not None:
            from tools.stoneage_character_npc_template_seed_visual import smoke
            visual_result=smoke(facade,pack,report,*seed_visual[:1],joins,*seed_visual[1:])
    result=dict(schema="stoneage.character-npc.template-placement-preflight.r1",source_rows=116,
                occupancy_counts=dict(Counter(r["occupancy_status"] for r in out)),
                role_geometry_counts=dict(Counter(r["template_token"]+"/"+r["occupancy_status"] for r in out)),
                name_status_counts=dict(Counter(r["name_status"] for r in out)),
                direct_callback_source_rows=sum(bool(r["direct_callback_keys"]) for r in out),
                exact_seed_reuse_candidates=sum(r["exact_seed_reuse_candidate"] for r in out),
                baseline_occupancy=4271,baseline_visible=1886,rows=out,
                native_role_verified=False,new_runtime_admissions=0,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)
    if visual_result is not None:result["seed_visual_candidate"]=visual_result
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data","report","spawn","output"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--seed-visual",nargs=4,type=Path,metavar=("PLACEMENT","ADRN","REAL","PALETTE"))
    a=p.parse_args();report=exact(a.report.read_bytes(),REPORT_BYTES,REPORT_SHA)
    spawn=exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA)
    pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:inspect_stack(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a.npc,a.server,a.setup,a.itemset,a.activity,a.data,report,spawn,seed_visual=a.seed_visual))["runtime_viewport"]
        raw=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
        with a.output.open("xb") as f:f.write(raw)
        print(json.dumps({**{k:v for k,v in result.items() if k not in ("rows","seed_visual_candidate")},
                      **({"seed_visual_candidate":{k:v for k,v in result["seed_visual_candidate"].items() if k!="rows"}} if "seed_visual_candidate" in result else {}),
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
    finally:pack.close()
