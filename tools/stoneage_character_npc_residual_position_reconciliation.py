"""Reconcile residual fixed and nonfixed NPC positions on the actual world stack.

No winner selection, object insertion, new interaction or source correction.
A shared appearance is a review candidate only when all original sources,
exact live occupants and strict same-carrier material agree.
"""
import argparse,json
from pathlib import Path
from collections import Counter,defaultdict
from hashlib import sha256
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_character_npc_unified_reference import facade_from_stack,bind,attach,load_functions,stack_run,apply_expansion_admissions,NpcVisualPack
from tools.stoneage_character_npc_visual_layer import exact,require,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_text_reference import load_texts
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_character_npc_fifth_invariant_static_position import fixed_cell
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_world_census import ROOT,PINS,read
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_nonfixed_frontier import run as frontier
from tools.stoneage_character_npc_overlap_shared_visual import exact_occupants
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_shop import SHOP

LEDGER="5e680bf99a7721767d36db951c32cba41057f096"
def classify_group(valid,reserved,warp,peer_count,strict,identical_pair,identical_role,all_seeds,exact_live,already_visible):
    if not valid:return "OUTSIDE_TOPOLOGY"
    if already_visible:return "EXISTING_VISUAL_REVIEW"
    if reserved:return "RESERVED"
    if warp:return "ACTIVE_WARP_CELL"
    if not strict:return "MATERIAL_HELD"
    if peer_count>1:
        if not identical_role:return "DIFFERENT_ROLE_HELD"
        if not identical_pair:return "DIFFERENT_APPEARANCE_HELD"
        if not all_seeds or not exact_live:return "SOURCE_OCCUPANCY_HELD"
        return "SHARED_APPEARANCE_REVIEW"
    return "SINGLE_SOURCE_POSITION_REVIEW"

def audit(stack,pack,a):
    ledger=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-CLOSURE-LEDGER-20261225.json",LEDGER)
    fixed=[r for r in ledger["fixed"]["rows"] if r["reason"] not in ("ROLE_NOT_CLOSED","GRAPHIC_NOT_QUALIFIED")]
    require(len(fixed)==8,"exact fixed position gap")
    raw=pack.archive.read("npc-spawn-report.json")
    spawn=exact(raw,SPAWN_BYTES,SPAWN_SHA)
    ix={(r["source_ref"],r["ordinal"]):r for r in spawn["candidates"]+spawn["held"]}
    require(len(ix)==4985,"complete source denominator")
    with TemporaryDirectory(prefix="stoneage-npc-position-reconcile-") as tmp:
        p=Path(tmp)/"spawn.json";p.write_bytes(raw);fr=frontier(p)
        serialized=json.dumps(fr,sort_keys=True,separators=(",",":")).encode()
        require((len(serialized),sha256(serialized).hexdigest())==(117481,"e5ef9684dceaf865884d2259fd44a1fcc8f42574423ee4dbf876918534319155"),"exact accepted frontier")
        nonfixed=[r for r in fr["rows"] if r["lane"]=="PLACEMENT_EVIDENCE"]
        require(len(nonfixed)==21,"exact nonfixed position gap")
        keys={tuple(r["key"]):"FIXED" for r in fixed}
        require(not keys.keys() & {tuple(r["key"]) for r in nonfixed},"distinct source lanes")
        keys.update({tuple(r["key"]):"NONFIXED" for r in nonfixed})
        require(len(keys)==29,"exact position scope")
        cells=defaultdict(list)
        for k,r in ix.items():
            c=fixed_cell(r)
            if c is not None:cells[c].append(k)
        pairs={}
        for report,field in ((exact(pack.archive.read("npc-graphics-report.json"),GRAPHICS_BYTES,GRAPHICS_SHA),"rows"),(pack.generation_graphics,"pairs"),(pack.template_graphics,"pairs")):
            for r in report[field]:
                pair=(r["graphic"],r["direction"]);v=(r["status"],r["material"])
                if pair in pairs:require(pairs[pair]==v,"exact same prior material")
                pairs[pair]=v
        facade=facade_from_stack(stack,SimpleNamespace(npc_dir=a.npc,saves=Path(tmp)/"saves"))
        bind(pack,a.npc,a.server,lambda:facade.coordinator.occupancy_registry)
        pack.texts,_=load_texts(a.npc,pack.rows,expanded=True,boards=True)
        attach(facade,pack)
        load_functions(facade,pack,a.npc,a.setup,a.itemset,a.activity,enemy_data=a.data)
        facade.new_game(1);reg=facade.coordinator.occupancy_registry;before=dict(reg.objects)
        require(len(before)==4312,"exact formal baseline")
        joins=replay_source_keys(a.npc,a.server,stack.npc_initial_occupancy,read(next(iter(PINS))))
        reverse={s.object_id:k for k,s in joins.items()}
        reverse.update({o.object_id:k for k,o in pack.live_gate.additions.items()})
        topo=facade.coordinator.topology
        reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5))}
        wanted=defaultdict(list);outside=[]
        for key,lane in keys.items():
            c=fixed_cell(ix[key])
            if c is None:outside.append(dict(key=list(key),lane=lane,disposition="NON_FIXED_SOURCE_HELD"))
            else:wanted[c].append(key)
        out=[]
        for c,targets in sorted(wanted.items()):
            p=MapPosition(*c);valid=topo.is_valid_position(p);actual=reg.query(p).objects if valid else ()
            peer_keys=cells[c];peer_rows=[];materials=[];roles=set();appearance=set();expected=[]
            for k in peer_keys:
                r=ix[k];role=r["role"];pair=(r["graphic"],r["direction"]);roles.add(role);appearance.add(pair)
                status,m=pairs.get(pair,("PAIR_NOT_IN_ACCEPTED_PACK",None))
                ids=[] if m is None else [m["index"]] if m.get("kind")=="STATIC_ADRN" else [x["index"] for x in m.get("frames",[])]
                strict=status in ("STATIC_STRICT","SPR_ACTION_0_STRICT") and bool(ids) and all(str(i) in pack.images for i in ids)
                if strict:
                    for i in set(ids):pack.image(i)
                materials.append(strict)
                seed=joins.get(k)
                if seed is not None and seed.spawn_integrity_eligible and seed.position==p:
                    expected.append(expected_object(seed))
                peer_rows.append(dict(key=list(k),role=role,graphic=pair[0],direction=pair[1],issues=r["issues"],graphic_status=status,private_material_read=strict,seed_id=seed.object_id if seed else None))
            visible=[list(r["key"]) for r in pack.by_floor.get(c[0],()) if (r["x"],r["y"])==c[1:] and pack.source_present(r["key"])]
            warp=topo.active_warp_at(p) is not None if valid else False
            d=classify_group(valid,p in reserved,warp,len(peer_keys),all(materials),len(appearance)==1,len(roles)==1,len(expected)==len(peer_keys),exact_occupants(actual,expected),bool(visible))
            out.append(dict(cell=list(c),target_keys=[dict(key=list(k),lane=keys[k]) for k in targets],peers=peer_rows,
                            current_occupants=[dict(id=o.object_id,source_key=list(reverse[o.object_id]) if o.object_id in reverse else None,overable=o.overable) for o in actual],
                            current_visible_keys=visible,valid=valid,reserved=p in reserved,active_warp=warp,disposition=d))
        require(sum(len(r["target_keys"]) for r in out)+len(outside)==29 and reg.objects==before,"complete read-only reconciliation")
        return dict(schema="stoneage.character-npc.residual-position-reconciliation.r1",fixed_source_rows=8,nonfixed_source_rows=21,
                    unique_target_cells=len(out),outside_or_nonfixed=outside,rows=out,dispositions=dict(Counter(r["disposition"] for r in out)),
                    baseline_objects=len(before),registry_unchanged=True,new_runtime_admissions=0,new_interactions=0,quest_unlocked=False,raw_assets_published=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","pack","activity","itemset","data"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();pack=NpcVisualPack(a.pack)
    try:
        result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
            include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
            owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
            inspect_stack=lambda s:audit(apply_expansion_admissions(s,a.server/"mapwarp.txt"),pack,a))
        print(json.dumps(result["runtime_viewport"],sort_keys=True))
    finally:pack.close()
if __name__=="__main__":main()
