"""Five accepted residual shared appearances in explicit full reference mode.

No additional occupancy, selected source branch, or new interaction. Both
exact original live occupants must remain present to display one appearance.
"""
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_residual_four_shared_appearance import EXPECTED as FOUR
from tools.stoneage_character_npc_visual_layer import require,exact,GRAPHICS_BYTES,GRAPHICS_SHA,SPAWN_BYTES,SPAWN_SHA
from tools.stoneage_character_npc_fifth_invariant_static_position import fixed_cell
from tools.stoneage_character_npc_generation_reuse_candidate import visual_row
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

FIFTH=(11107,44,37)
EXPECTED={**FOUR,FIFTH:(16026,6,"ItemShop",(("genout/shop_event.create",10),("genout/shop_event.create",13)),(2584,2587))}
IMAGE5872=dict(index=5872,bitmap=5872,offset=[-15,-84],size=[40,88],
    adrn_sha256="2c9a6ab1ce002ebbf27fae15baad61ac406b4a1575c261c851628081343112d3",
    rd_sha256="02547ba84cc2476b463d1375c781935c3c26a92385310ec66c605cf25bcfbc76",
    indices_sha256="1394edabc89823e5d520d8162ff8669af31d9b046a09127a38ec1128f5f2def9",
    png_sha256="64c8778a82f8abb7b91b33843c6feae317766352ae739144be4d3da88143e7d7")

def attach_residual_shared(facade,pack,npc,server):
    stack=facade.coordinator.stack;topo=facade.coordinator.topology;manifest=stack.npc_initial_occupancy
    gate=pack.live_gate;initial=tuple(facade.initial_reference_objects)
    require(gate is not None and len(gate.shared_appearances)==4 and len(pack.shared_visual_keys)==4,"exact existing shared baseline")
    registry=RuntimeDynamicOccupancyRegistry();manifest.populate_registry(registry)
    for obj in initial:
        require(obj.object_id not in registry.objects,"unique initial reference");registry.upsert(obj)
    require(len(registry.objects)==4318,"complete raw8/static/random reference baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    spawn=exact(pack.archive.read("npc-spawn-report.json"),SPAWN_BYTES,SPAWN_SHA)
    records={(r["source_ref"],r["ordinal"]):r for r in spawn["candidates"]+spawn["held"]}
    require(len(records)==4985,"complete source scope")
    pairs={}
    for report,field in ((exact(pack.archive.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA),"rows"),(pack.generation_graphics,"pairs"),(pack.template_graphics,"pairs")):
        for r in report[field]:
            k=(r["graphic"],r["direction"])
            if k in pairs:require((pairs[k]["status"],pairs[k]["material"])==(r["status"],r["material"]),"unchanged pair")
            pairs[k]=r
    require(pack.images["5872"]==IMAGE5872,"exact independently decoded fifth image")
    pack.image(5872)
    fifth=dict(graphic=16026,direction=6,status="STATIC_STRICT",material=dict(kind="STATIC_ADRN",index=5872,source_direction=6))
    if (16026,6) in pairs:require(pairs[(16026,6)]["material"]==fifth["material"],"unchanged fifth pair")
    pairs[(16026,6)]=fifth
    rows={};groups={};known={tuple(r["key"]) for r in pack.rows}
    for cell,(g,d,role,keys,ids) in EXPECTED.items():
        p=MapPosition(*cell)
        require(topo.is_valid_position(p) and topo.active_warp_at(p) is None and p not in reserved,"exact unreserved source cell")
        require({k for k,r in records.items() if fixed_cell(r)==cell}==set(keys),"complete same-cell source scope")
        for k in keys:
            s=src[k];r=records[k];raw=owner_path(Path(npc).resolve(),k[0]).read_bytes();pin=files[k[0]]
            require((len(raw),sha256(raw).hexdigest())==(pin[1],pin[2]) and sha256(raw[s[2]:s[3]]).hexdigest()==s[4]
                    and (r["graphic"],r["direction"],r["role"])==(g,d,role),"exact original source")
        seeds=[joins[k] for k in keys]
        require(tuple(s.placement_id for s in seeds)==ids and all(s.spawn_integrity_eligible and s.position==p and s.functionset==role for s in seeds),"exact original seed identities")
        objects=tuple(expected_object(s) for s in seeds)
        require(exact_occupants(registry.query(p).objects,objects),"exact startup source occupancy")
        require(not any((r["x"],r["y"])==cell[1:] and (tuple(r["key"]) in gate.seeds or tuple(r["key"]) in gate.additions or tuple(r["key"]) in gate.shared_appearances) for r in pack.by_floor.get(cell[0],())),"no competing reference")
        pair=pairs[(g,d)];require(pair["status"] in ("STATIC_STRICT","SPR_ACTION_0_STRICT") and pair["material"] is not None,"exact original material")
        key=("residual-shared-appearance/"+str(cell[0]),0)
        require(key not in known and all(key not in getattr(pack,n,{}) for n in ("texts","shops","exchanges","warps","services","enemies")),"disjoint noninteractive key")
        v=visual_row(dict(key=key,floor=cell[0],point=list(cell[1:]),graphic=g,direction=d,role=role,graphic_status="PAIR_REUSABLE_STRICT"),pair,pack.images)
        v["source_alternatives"]=keys
        rows[key]=v;groups[key]=(p,objects)
    require(len(rows)==5,"exact five shared references")
    pack.rows=[*pack.rows,*rows.values()]
    for row in rows.values():pack.by_floor[row["floor"]].append(row)
    gate.shared_appearances={**gate.shared_appearances,**groups}
    return groups
