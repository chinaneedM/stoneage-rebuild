"""947-floor isolated full stack; actual original DATs and floor-scoped collision.

No global later metadata substitution. Compare all 101 reconstructed hit maps
to prior actual CI receipts. Preserve original 826 and verified 20 routes;
no artificial transfer, save, or production bootstrap change.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from tools.stoneage_map_world_four_collision_candidate import (
    ROOT,ACQUISITION,RECEIPT,CAT,CAT_BLOB,DUAL,HELD,SINGLE,require,pinned,
    extract,qualify_carrier,consensus,exact_patch_attrs,
)
from tools.stoneage_map_world_sixteen_stack_extension import (
    RECEIPT as TWENTY, EXPECTED, HELD as FIRST_HELD, SERVER_FLOORS, select,
    extend_adapter, _npc_floor_counts, _encounter_floor_counts, VersionedWorldFloor,
    VersionedWorldSemanticCoverage, load_runtime_bootstrap_file,
    Recovered25WorldProfileAdapter, Recovered25LocalRuntimeStack,
    load_initial_stone, player_state, WorldRegionRequest, MapPosition,
    parse_dat, SERVER_PROVIDER_KIND, CLIENT_PROVIDER_KIND,
)
from tools.stoneage_map_world_twenty_stack_extension import inspect_held
from tools.stoneage_map_world_inventory_audit import by_floor, ci_result, physical_aliases, read
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_client_hitmap_core import ClientCollisionAttr
from tools.stoneage_recovered25_client_collision_provider import _profile_from_recovered25_adrn

FOUR = "research/recovered/STONEAGE-MAP-WORLD-FOUR-COLLISION-CI-20261219.json"
TWENTY_STACK = "research/recovered/STONEAGE-MAP-WORLD-TWENTY-STACK-CI-20261219.json"


def floor_evidence(selected, hitrows):
    """Every cited report must cover this floor. Keep visual and collision sources distinct."""
    require(set(selected) - set(hitrows) == EXPECTED | FIRST_HELD and set(hitrows) <= set(selected)
            and len(hitrows) == 101 and HELD <= set(hitrows), "per-floor receipt partition")
    return {f: ((TWENTY, TWENTY_STACK) if f not in hitrows else
                (RECEIPT, FOUR if f in HELD else DUAL)) for f in selected}


def load_candidate_data():
    first = json.loads(read(Path(TWENTY).name.removeprefix("STONEAGE-")))
    select(first)  # Retain the existing visual/collision checks.
    selected = by_floor(first["result"])
    require(set(selected) == set(by_floor(ci_result("TWENTY-STACK"))) == EXPECTED | FIRST_HELD,
            "twenty receipt scope")
    mixedrows = by_floor(ci_result("MIXED-101-VISUAL"))
    dual = by_floor(ci_result("DUAL-COLLISION"))
    four = ci_result("FOUR-COLLISION")
    held = by_floor(four)
    require(set(held) == HELD and len(dual) == 97 and not held.keys() & dual.keys(),
            "independent collision groups")
    hitrows = dual | held
    require(hitrows.keys() == mixedrows.keys() and not selected.keys() & mixedrows.keys(),
            "candidate partition")
    late = ci_result("TW85-155-PIXELS")
    catalog=json.loads(pinned(ROOT/CAT,CAT_BLOB))["result"]
    attrs=consensus(catalog,late)
    physical, absent = physical_aliases()
    require(absent == SINGLE and set(attrs) == physical - absent, "CN50 physical scope drift")
    refs={r["alias"]:r["candidates"][0] for r in catalog["tw85_patch_join"]["rows"]}
    single=exact_patch_attrs(SINGLE,refs)
    require(list(single.values())==four["single_later_attrs"],"single source receipt drift")
    attrs.update(single)
    require(len(attrs)==155,"attribute inventory")
    extra={}
    for f,row in mixedrows.items():
        hit=hitrows[f]
        require(hit["source_sha256"]==row["source_sha256"] and hit["geometry"]==row["geometry"] and
                row["sample_frames"] and not row["missing_visual_aliases"],"visual/collision identity")
        missing = set(row["original_collision_missing"])
        require(missing == set(row["late_visual_aliases"]) and bool(missing & SINGLE) == (f in HELD),
                "missing-alias evidence class")
        extra[f]={k:ClientCollisionAttr(map_number=k,**{name:attrs[k][name] for name in
            ("bitmapno","atari_x","atari_y","hit_raw","height_flag")})
            for k in row["original_collision_missing"]}
    selected.update(mixedrows)
    return selected,extra,hitrows


FIVE_RECEIPT = "research/recovered/STONEAGE-MAP-WORLD-FIVE-RESIDUAL-VISUAL-CI-20261219.json"
FIVE_BLOB = "f58eb264f842beb7224d6ca83c46cf23ee66534e"


def load_five():
    from tools.stoneage_map_world_five_residual_visual import candidate_rows, FLOORS
    prior = candidate_rows(ci_result("SOURCE-CENSUS"))
    receipt = json.loads(pinned(ROOT/FIVE_RECEIPT,FIVE_BLOB))
    require(receipt["checks_passed"] == 5 and receipt["job_id"] == 155826518626, "five receipt identity")
    result = receipt["result"]
    visual = result["visual"]
    rows = by_floor(visual)
    require(rows.keys() == FLOORS == prior.keys() and
            set(visual["complete_same_source_sampled_floors"]) == FLOORS and
            set(visual["collision_candidate_floors"]) == FLOORS and
            not result["selected_server_variants"] and not result["new_arrivals"], "five source scope")
    require(all(r["hit_sha256"] == prior[f]["client_hit_sha256"] and
                not r["missing_same_source_pixels"] and not r["collision_missing"] and
                not r["collision_conflicts"] and len(r["sample_frames"]) == 2 for f,r in rows.items()),
            "five visual or collision qualification")
    return rows, result["server_comparisons"]


def owner_dat_paths(client):
    paths={}
    for p in Path(client).iterdir():
        if p.is_file() and p.suffix.casefold()==".dat":
            key=p.name.casefold()
            require(key not in paths,"ambiguous owner DAT filename: "+key)
            paths[key]=p
    return paths


def read_owner_dat(paths,pins):
    result={}
    for name,pin in pins.items():
        require(name in paths,"owner DAT missing: "+name)
        raw=paths[name].read_bytes()
        require((len(raw),sha256(raw).hexdigest())==pin,"owner DAT source identity: "+name)
        result[name]=raw
    return result


def run(bundle,client,npc,server,setup,mapset,adrn,*,include_five=False,include_server=False,include_residual_server=False,include_residual_client=False,inspect_stack=None,owner_direct=False,floor40_ingress=False,regional_floor40_ingress=False,floor40_pair=False):
    require(not floor40_pair or floor40_ingress,"pair requires isolated floor40 ingress")
    require(not regional_floor40_ingress or floor40_ingress,"regional ingress requires first ingress isolation")
    require(not floor40_ingress or (include_residual_client and callable(inspect_stack)),
            "floor40 ingress only in observed full isolated candidate")
    require(not owner_direct or (include_residual_client and inspect_stack is not None),
            "owner direct mode requires complete candidate and observer")
    require(inspect_stack is None or (callable(inspect_stack) and include_residual_client),
            "runtime viewport observer requires full 1067 candidate")
    require(not include_residual_server or include_server,"residual server requires server stack")
    require(not include_residual_client or include_residual_server,"residual client requires residual server stack")
    require(not include_server or include_five,"server candidate requires 952 DAT stack")
    qualify_carrier(bundle)
    selected,extra,hitrows=load_candidate_data()
    acq=json.loads(pinned(ROOT/ACQUISITION,"0dc27e9528a48847f9d9b8cbfff09c9921ab7daf"))
    pins={}
    for f,r in selected.items():
        name=str(f)+".dat";d=acq["members"][name]
        require(d["sha256"]==r["source_sha256"],"DAT identity")
        pins[name]=(d["bytes"],d["sha256"])
    owner_paths=owner_dat_paths(client) if owner_direct else None
    # Exact archive-member length/SHA pins plus whole original RAR identity
    # suffice for the owner-local read. No libarchive/DLL needed at launch.
    original=read_owner_dat(owner_paths,pins) if owner_direct else extract(bundle,pins)
    audit,policy,extra_server=inspect_held(server,original)
    evidence = floor_evidence(selected, hitrows)
    unresolved_candidates = {}
    if include_five:
        from tools.stoneage_map_world_inventory_audit import dat_inventory, server_hashes
        from tools.stoneage_map_world_five_residual_visual import server_comparisons
        five, comparisons = load_five()
        require(not selected.keys() & five.keys(), "five overlaps previous candidate")
        dat, _, _, _ = dat_inventory()
        five_pins = {str(f)+".dat": dat[f][:2] for f in five}
        paths = {p.name.casefold():p for p in client.iterdir() if p.is_file()}
        five_raw = {name:paths[name].read_bytes() for name in five_pins}
        require(all((len(raw),sha256(raw).hexdigest()) == five_pins[name]
                    for name,raw in five_raw.items()), "five original DAT identity")
        require(server_comparisons(server,five_raw,server_hashes()) == comparisons, "five server comparison drift")
        for r in comparisons:
            if r["copies"]:
                require(all(c["valid"] for c in r["copies"]), "unexpected rejected server copy")
                policy[r["floor"]] = tuple(sorted(c["sha256"] for c in r["copies"]))
        original.update(five_raw)
        pins.update(five_pins)
        selected.update(five)
        evidence.update({f:(FIVE_RECEIPT,) for f in five})
        # 130 is the sole pre-existing unresolved supplemental server floor.
        # Both original server copies remain preserved, not selected.
        unresolved_candidates = {130:policy[130]}
    prior_ids=set(selected)
    if include_residual_client:
        from tools.stoneage_map_world_1067_stack_candidate import load_client_candidates,VISUAL,COLLISION
        residual,newextra,newhits=load_client_candidates()
        require(not set(residual)&set(selected),"residual DAT overlap")
        from tools.stoneage_map_world_inventory_audit import dat_inventory
        dat,_,_,_=dat_inventory()
        paths=owner_paths if owner_direct else {p.name.casefold():p for p in client.iterdir() if p.is_file()}
        for f,r in residual.items():
            name=f"{f}.dat"; raw=paths[name].read_bytes()
            require((len(raw),sha256(raw).hexdigest())==dat[f][:2],"residual DAT identity")
            pins[name]=dat[f][:2];original[name]=raw
        selected.update(residual);extra.update(newextra);hitrows.update(newhits)
        evidence.update({f:(VISUAL,COLLISION) for f in residual})
    servers=set(SERVER_FLOORS)|extra_server
    expected=set(selected)
    npc_counts,warp_counts=_npc_floor_counts(npc,expected)
    if owner_direct:
        from tools.stoneage_map_world_owner_encount import read_owner_encount
        read_owner_encount(server.parent/"encount.txt")
    _,enc,active=_encounter_floor_counts(server.parent,setup)
    rows=[]
    for f,row in sorted(selected.items()):
        w,h=row["geometry"]
        sem=VersionedWorldSemanticCoverage("recovered25",f in servers,
            npc_counts[f],warp_counts[f],enc[f],active[f])
        rows.append(VersionedWorldFloor(f,str(f)+".dat",w,h,row["source_sha256"],sem))
    profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    base=Recovered25WorldProfileAdapter.from_repository(profile)
    for f in unresolved_candidates:
        evidence[f] += (base.runtime.base.extension.audit_report_ref,)
    candidate=extend_adapter(base,rows,expected_ids=expected,evidence_ref=evidence,
        evidence_kind="RECOVERED25_ORIGINAL_DAT_EXPLICIT_COLLISION_SOURCE_CANDIDATE",
        unresolved_client_candidates=unresolved_candidates)
    require(set(base.runtime.base.extension.unresolved_by_floor)=={130},
            "original unresolved server scope changed")
    server_rows={}
    if include_server:
        from tools.stoneage_map_world_1000_stack_candidate import load_server_rows, extend_server_adapter
        server_rows=load_server_rows(include_mixed=include_residual_server)
        candidate=extend_server_adapter(candidate,server_rows)
    if floor40_ingress:
        from tools.stoneage_map_world_floor40_first_ingress import admit_two
        candidate=admit_two(candidate,npc,include_regional=regional_floor40_ingress,include_pair=floor40_pair)
    # Keep verified owner-local files live for the desktop, without symlinks.
    if owner_direct:
        paths=owner_paths
        require(all(name in paths and paths[name].read_bytes()==raw for name,raw in original.items()),
                "owner direct DAT source differs from accepted archive")
    scope=nullcontext(str(client)) if owner_direct else tempfile.TemporaryDirectory(prefix="stoneage-947-stack-")
    with scope as tmp:
        root=Path(tmp)
        if not owner_direct:
            for path in client.rglob("*"):
                if not path.is_file() or path.name.lower() in pins:continue
                target=root/path.relative_to(client)
                target.parent.mkdir(parents=True,exist_ok=True)
                target.symlink_to(path.resolve())
            for name,raw in original.items():(root/name).write_bytes(raw)
        stone=load_initial_stone(setup)
        s=Recovered25LocalRuntimeStack.from_verified_bundle(profile=candidate.profile,
            world_adapter=candidate,player_state_factory=lambda n:player_state(n,initial_stone=stone),
            client_dat_dir=root,npc_dir=npc,setup=setup,server_map_root=server,mapset_path=mapset,
            client_adrn_path=adrn,client_dat_source_policy=policy,supplemental_floor_attrs=extra)
        require(s.collision_router.floor_ids==frozenset(candidate.topology.maps) and
                len(candidate.topology.maps)==(1067 if include_residual_client else 1017 if include_residual_server else 1000 if include_server else 952 if include_five else 947),"stack closure")
        require(s.client_collision_provider.collision_profile.by_map_number==
                _profile_from_recovered25_adrn(adrn).by_map_number,"original collision metadata changed")
        out=[]
        for r in rows:
            f=r.floor_id
            w,h,t,p,e=parse_dat(owner_paths[r.path.casefold()] if owner_direct else root/r.path)
            materialized=s.region_provider.materialize_region(WorldRegionRequest(
                floor_id=f,x1=0,y1=0,x2=w-1,y2=h-1,world_profile="recovered25"))
            require(materialized.provenance["evidence_refs"] == evidence[f], "region source binding")
            region = materialized.payload
            require((region.tile_ids,region.object_ids,region.event_ids)==(tuple(t),tuple(p),tuple(e)),"DAT replay")
            route=s.collision_router.route_for_floor(f)
            require(route.provider_kind==(SERVER_PROVIDER_KIND if f in servers else CLIENT_PROVIDER_KIND),"source route")
            hit_hash=None
            if f in servers:
                chosen = s.collision_provider.floors[f].selected_source
                server_map = parse_ls2map(chosen.path.read_bytes())
                require(server_map.floor_id == f and (server_map.width, server_map.height) == (w, h)
                        and server_map.tile_ids == tuple(t) and server_map.object_ids == tuple(p),
                        "server/client static layers differ")
            elif f not in extra:
                grid = s.client_collision_provider._hit_map(f)
                require(sha256(bytes(grid.cells)).hexdigest() == selected[f]["hit_sha256"],
                        "same-source client grid differs from visual receipt")
            if f in extra:
                require(route.evidence_class=="CROSS_VERSION_ATTR_RECONSTRUCTION_CANDIDATE_NOT_NATIVE25",
                        "candidate route must be labelled")
                hit=s.client_collision_provider._hit_map(f)
                hit_hash=sha256(bytes(hit.cells)).hexdigest()
                require(hit_hash==hitrows[f]["hit_sha256"],"hit grid differs from actual prior receipt")
            else:
                require(route.evidence_class!="CROSS_VERSION_ATTR_RECONSTRUCTION_CANDIDATE_NOT_NATIVE25",
                        "ordinary route mislabeled")
            allowed=blocked=0
            for y in range(min(h,8)):
                for x in range(min(w-1,8)):
                    verdict=s.collision_router.routed_step_verdict(origin=MapPosition(f,x,y),
                        destination=MapPosition(f,x+1,y)).decision
                    if verdict.allowed:allowed+=1
                    else:blocked+=1
            out.append(dict(floor=f,full_DAT_planes=True,source_kind=route.provider_kind,
                evidence_class=route.evidence_class,hit_sha256=hit_hash,allowed=allowed,blocked=blocked))
        server_out=[]
        if include_server:
            from tools.stoneage_map_world_1000_stack_candidate import verify_server_stack, verify_prior_dat_rows
            verify_prior_dat_rows([r for r in out if r['floor'] in prior_ids])
            server_out=verify_server_stack(s,server_rows,server)
        births=[s.fresh_start_factory.create_fresh_start(candidate.profile,n) for n in range(1,5)]
        require([b.position for b in births]==list(base.hometown_positions().values()),"birth regression")
        require(all(s.collision_router.route_for_floor(f).evidence_class!="CROSS_VERSION_ATTR_RECONSTRUCTION_CANDIDATE_NOT_NATIVE25"
                    for f in base.topology.maps),"base route affected")
        inspection=inspect_stack(s) if inspect_stack is not None else None
    result=dict(schema=("stoneage.map-world.952-stack-candidate.r1" if include_five else "stoneage.map-world.947-stack-candidate.r1"),base_count=826,
        candidate_count=(952 if include_five else 947),actual_stack_constructed=True,original_metadata_unchanged=True,
        old_maps_and_warps_unchanged=True,birth_seeds_verified=4,rows=out,
        region_evidence_bindings_verified=len(evidence), exact_static_pairs_replayed=len(servers),
        same_source_hit_grids_replayed=len(rows)-len(servers)-len(extra),
        exact_prior_hit_grids_replayed=len(extra),cross_version_native25_proof=False,
        production_bootstrap_changed=False,actual_arrivals=[],raw_assets_published=False)
    if include_server:
        result.update(schema="stoneage.map-world.1000-stack-candidate.r1",candidate_count=1000,
                      region_evidence_bindings_verified=len(evidence)+len(server_rows),
                      server_only_rows=server_out,prior_952_DAT_rows_replayed=True,
                      server_event_planes_fabricated=False)
    if include_residual_server:
        result.update(schema=("stoneage.map-world.1067-stack-candidate.r1" if include_residual_client
                              else "stoneage.map-world.1017-stack-candidate.r1"),
                      candidate_count=1067 if include_residual_client else 1017,
                      residual_server_count=17,residual_client_count=50 if include_residual_client else 0,
                      floor147_selected_variant=None,
                      residual_client_original_native_collision_proof=False,
                      residual_client_cn50_physical_recheck_pending=include_residual_client)
    if floor40_ingress:
        result["isolated_floor40_candidate_edge_count"]=(3 if regional_floor40_ingress else 2)+(2 if floor40_pair else 0)
        result["old_maps_and_warps_unchanged"]=True  # original edges preserved; two candidate-only additions
    if inspect_stack is not None:
        result["runtime_viewport"]=inspection
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--include-five",action="store_true")
    p.add_argument("--include-server",action="store_true")
    p.add_argument("--include-residual-server",action="store_true")
    p.add_argument("--include-residual-client",action="store_true")
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,include_five=a.include_five,include_server=a.include_server,include_residual_server=a.include_residual_server,include_residual_client=a.include_residual_client),sort_keys=True))
