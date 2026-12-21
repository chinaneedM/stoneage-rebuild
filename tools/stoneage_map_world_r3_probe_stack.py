"""Read-only diagnostic for the pinned R3 runtime. No launch, archive or release claim.

Keep all original 826 routes and construct two independent in-memory variants:
the 1067 candidate with no new warps, and the same stack with 56 preserved
records. The R3 runtime has no encounter input. No user save path is accepted.
"""
from dataclasses import replace
from hashlib import sha256
import json

from tools.stoneage_map_world_947_stack_candidate import (
    CLIENT_PROVIDER_KIND, FIVE_RECEIPT, ROOT, SERVER_FLOORS, SERVER_PROVIDER_KIND,
    Recovered25LocalRuntimeStack, Recovered25WorldProfileAdapter,
    VersionedWorldFloor, VersionedWorldSemanticCoverage, _npc_floor_counts,
    extend_adapter, floor_evidence, inspect_held, load_candidate_data, load_five,
    load_initial_stone, load_runtime_bootstrap_file, owner_dat_paths, parse_dat,
    parse_ls2map, player_state, read_owner_dat,
)
from tools.stoneage_map_world_1000_stack_candidate import (
    extend_server_adapter, load_server_rows, verify_server_stack,
)
from tools.stoneage_map_world_1067_stack_candidate import COLLISION, VISUAL, load_client_candidates
from tools.stoneage_map_world_five_residual_visual import server_comparisons
from tools.stoneage_map_world_inventory_audit import dat_inventory, require, server_hashes, unique
from tools.stoneage_map_world_mapwarp_frontier import PLAIN, REPORT as FRONTIER, preserved, receipt
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_preserved_817 import arguments, select
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology, LegacyWarpEdge

FRONTIER_BLOB = "78f71a4084b535ad223202beb6095dad4cd6627e"


def incident_rows(rows):
    wanted = json.loads(pinned(FRONTIER, FRONTIER_BLOB))["preserved_incident_pairs"]
    origins = unique((r["line"], r) for r in rows)
    chosen = []
    for line, _, source, target, signature in wanted:
        row = origins[line]
        require((row["origin"][0], row["destination"][0], row["line_sha256"], row["flags"])
                == (source, target, signature, PLAIN), "preserved direction or source drift")
        chosen.append(row)
    sources = {r["origin"] for r in chosen}
    require(len(chosen) == len(sources) == sum(r["origin"] in sources for r in rows) == 56
            and select(chosen) == select(rows), "preserved source conflict")
    return chosen


def extended(args):
    """Recheck every added DAT against its indexed member and collision evidence."""
    selected, extra, hits = load_candidate_data()
    five, comparisons = load_five()
    residual, supplements, mixed = load_client_candidates()
    evidence = floor_evidence(selected, hits)
    evidence.update({f: (FIVE_RECEIPT,) for f in five})
    evidence.update({f: (VISUAL, COLLISION) for f in residual})
    selected.update(five | residual)
    extra.update(supplements)
    hits.update(mixed)
    require(len(selected) == 176 and len(extra) == 151 and extra.keys() == hits.keys(), "DAT partition")
    dat, _, _, _ = dat_inventory()
    paths = owner_dat_paths(args.client_dat_dir)
    raw = read_owner_dat(paths, {f"{f}.dat": dat[f][:2] for f in selected})
    _, policy, more_servers = inspect_held(args.server_map_root, raw)
    five_raw = {f"{f}.dat": raw[f"{f}.dat"] for f in five}
    require(not more_servers and server_comparisons(args.server_map_root, five_raw, server_hashes()) == comparisons,
            "server copies changed")
    for row in comparisons:
        if row["copies"]:
            require(all(c["valid"] for c in row["copies"]), "invalid server copy")
            policy[row["floor"]] = tuple(sorted(c["sha256"] for c in row["copies"]))
    profile = load_runtime_bootstrap_file(ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    base = Recovered25WorldProfileAdapter.from_repository(profile)
    evidence[130] += (base.runtime.base.extension.audit_report_ref,)
    creates, warps = _npc_floor_counts(args.npc_dir, set(selected))
    floors = []
    for f, row in sorted(selected.items()):
        require((row["source_sha256"], row["geometry"]) == (dat[f][1], dat[f][3]), "DAT provenance")
        coverage = VersionedWorldSemanticCoverage("recovered25", f in SERVER_FLOORS,
                                                  creates[f], warps[f], 0, 0)
        floors.append(VersionedWorldFloor(f, f"{f}.dat", *row["geometry"], row["source_sha256"], coverage))
    adapter = extend_adapter(base, floors, expected_ids=set(selected), evidence_ref=evidence,
                             evidence_kind="RECOVERED25_ORIGINAL_DAT_EXPLICIT_COLLISION_SOURCE_CANDIDATE",
                             unresolved_client_candidates={130: policy[130]})
    servers = load_server_rows(include_mixed=True)
    adapter = extend_server_adapter(adapter, servers)
    stone = load_initial_stone(args.setup)
    stack = Recovered25LocalRuntimeStack.from_verified_bundle(
        profile=adapter.profile, world_adapter=adapter,
        player_state_factory=lambda n: player_state(n, initial_stone=stone),
        client_dat_dir=args.client_dat_dir, npc_dir=args.npc_dir, setup=args.setup,
        server_map_root=args.server_map_root, mapset_path=args.mapset, client_adrn_path=args.client_adrn,
        client_dat_source_policy=policy, supplemental_floor_attrs=extra)
    require(len(adapter.topology.maps) == 1067 and len(base.topology.maps) == 826
            and len(base.topology.legacy_warps) == 2724 and stack.encounter_runtime is None
            and adapter.topology.legacy_warps == base.topology.legacy_warps
            and stack.collision_router.floor_ids == frozenset(adapter.topology.maps), "probe baseline")
    prior = receipt("1067-STACK-CI-20261219")["result"]
    old = unique((r["floor"], r) for r in prior["rows"])
    require(old.keys() == selected.keys() and len(servers) == 65
            and verify_server_stack(stack, servers, args.server_map_root) == prior["server_only_rows"],
            "server-only candidate drift")
    for f, row in selected.items():
        route = stack.collision_router.route_for_floor(f)
        require(route.evidence_class == old[f]["evidence_class"]
                and route.provider_kind == old[f]["source_kind"], "collision class")
        if f in SERVER_FLOORS:
            w, h, tiles, objects, _ = parse_dat(paths[f"{f}.dat"])
            source = stack.collision_provider.floors[f].selected_source
            server = parse_ls2map(source.path.read_bytes())
            require(route.provider_kind == SERVER_PROVIDER_KIND
                    and (server.floor_id, server.width, server.height) == (f, w, h)
                    and (server.tile_ids, server.object_ids) == (tuple(tiles), tuple(objects)), "server DAT layers")
        else:
            grid = stack.client_collision_provider._hit_map(f)
            expected = hits[f]["hit_sha256"] if f in hits else row["hit_sha256"]
            require(route.provider_kind == CLIENT_PROVIDER_KIND and sha256(bytes(grid.cells)).hexdigest() == expected
                    and (f not in hits or expected == old[f]["hit_sha256"]), "client grid")
    return stack


def overlay(stack, rows):
    original = stack.world_adapter
    graph = original.topology
    edges = []
    for row in rows:
        source, target = MapPosition(*row["origin"]), MapPosition(*row["destination"])
        require(graph.is_valid_position(source) and graph.is_valid_position(target)
                and graph.active_warp_at(source) is None, "bounds or active conflict")
        edges.append(LegacyWarpEdge(source=source, destination=target, active=True, time_token=None))
    topology = HistoricalWorldTopology.from_provenance_maps(
        graph.maps, legacy_warps=graph.legacy_warps + tuple(edges))
    raw = dict(original.profile.raw)
    raw["world"] = dict(raw["world"], active_classic_warp_count=len(topology.legacy_warps))
    adapter = replace(original, profile=replace(original.profile, raw=raw),
                      runtime=replace(original.runtime, topology=topology))
    adapter._validate()
    require(len(graph.legacy_warps) == 2724 and topology.legacy_warps[:2724] == graph.legacy_warps
            and all(topology.active_warp_at(e.source) == e for e in edges), "test edge precedence")
    return replace(stack, profile=adapter.profile, world_adapter=adapter)


def probes(runtime, tmp):
    return probes_with_arguments(arguments(runtime, tmp / "trial"), tmp)


def probes_with_arguments(args, tmp):
    require(args.saves == tmp / "trial", "isolated save path")
    rows = incident_rows(preserved(args.server_map_root / "mapwarp.txt"))
    stack = extended(args)
    base = facade_from_stack(stack, type(args)(**(vars(args) | {"saves": tmp / "baseline"})))
    trial = facade_from_stack(overlay(stack, rows), args)
    other = facade_from_stack(overlay(extended(args), rows), args)
    require(trial.coordinator.stack.collision_router is not other.coordinator.stack.collision_router,
            "shared replay router")
    return args, rows, base, trial, other
