"""Check physical approaches, without dispatching gated interactions or vehicles."""
from hashlib import sha256

from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_airplane_approach import exact_field
from tools.stoneage_map_world_chatroom_approach import position, require
from tools.stoneage_map_world_entry_audit import reverse_entries
from tools.stoneage_map_world_priority_ingress_walk import (
    plan_directed_collision, replay_save,
)
from tools.stoneage_map_world_regional_replay import ROOT_SAVE, TARGET, audit_batch, reopen
from tools.stoneage_map_world_regional_transport_frontier import TRANSIT, WARP, pinned_json
from tools.stoneage_runtime_dynamic_occupancy import resolve_runtime_collision_with_occupancy
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_transport_usage_probe import assigned_file, iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields, _template_functionsets


BUS_FILE = "giiru/banam.arg"
CREATE = "giiru/event/sink/sink.create"
CREATE_SHA = "2a2506a766194a7e203b78f8057814e0152ef7be0c9394b546b20240c99c5ab0"


def bus_endpoints(npc_dir):
    """Bind only the two endpoints and the bus placement to the existing PC records."""
    catalog = pinned_json(TRANSIT)
    ref, = (r for r in catalog["original_CREATE_refs"] if r["source_parameter_path"] == BUS_FILE)
    param, = (r for r in catalog["original_parameter_source_receipts"] if r["source_parameter_path"] == BUS_FILE)
    numeric = param["original_derived_numeric"]
    src, arg = npc_dir / CREATE, npc_dir / BUS_FILE
    require(ref["source_CREATE_path"] == CREATE and ref["source_CREATE_ordinal"] == 0
            and ref["source_floorid_integer"] == 300 and ref["source_FUNCTION_literal"] == "bus"
            and sha256(src.read_bytes()).hexdigest() == CREATE_SHA
            and sha256(arg.read_bytes()).hexdigest() == param["source_member_sha256"],
            "regional bus source identity drift")
    block = next(iter_blocks(src))
    funcs = _template_functionsets(npc_dir)
    files = []
    for key, value in block:
        if key == b"enemy":
            name, sep, assignment = value.partition(b"|")
            if sep and funcs.get(name.strip().lower()) == b"bus":
                files.append(assigned_file(assignment))
    require(files == [BUS_FILE] and [v for k, v in block if k == b"floorid"] == [b"300"],
            "regional bus placement binding drift")
    rect = _rect_from_fields(dict(block), center_key=b"borncenter", corner_key=b"borncorner")
    require(rect is not None, "missing bus rectangle")
    raw = merge_file(arg)
    points = [tuple(int(v) for v in pair.split(b",")) for pair in exact_field(raw, b"routeto1").split(b";")
              if pair.strip()]
    require(len(points) == numeric["original_routeto_count"] == 11
            and all(len(p) == 2 for p in points)
            and list(points[0]) == numeric["first_route_word_tuple"]
            and list(points[-1]) == numeric["last_route_word_tuple"], "regional bus endpoint drift")
    return dict(create_sha256=CREATE_SHA, argument_sha256=param["source_member_sha256"],
                source_rect=list(rect), endpoints=[[300, *points[0]], [300, *points[-1]]],
                route_point_count=len(points), transport_executed=False, boarding_verified=False)


def neighbors(topology, source, forbidden):
    """Only a cardinal neighbor, never the source or an active portal."""
    return {p for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))
            if (p := MapPosition(source.floor_id, source.x + dx, source.y + dy)) not in forbidden
            and topology.is_valid_position(p) and topology.active_warp_at(p) is None}


def collision(coordinator, p, q):
    return resolve_runtime_collision_with_occupancy(
        router=coordinator.stack.collision_router, origin=p, destination=q,
        destination_occupants=coordinator.occupancy_registry.query(q).occupants).decision


def endpoint_relations(coordinator, endpoints):
    """Static, directed comparisons only. No session is created at an endpoint."""
    topology = coordinator.topology
    probes = set()
    for raw in endpoints:
        p = MapPosition(*raw)
        require(topology.is_valid_position(p), "endpoint outside map")
        probes.add(p)
        probes.update(neighbors(topology, p, set()))
    rows = []
    for e in topology.legacy_warps:
        if (not e.active or e.time_token is not None or e.source.floor_id != 300
                or e.destination.floor_id not in (30501, 30504)):
            continue
        hits, stats = reverse_entries(topology, e.source, probes, lambda p, q: collision(coordinator, p, q))
        rows.append(dict(source=position(e.source), target=position(e.destination), **stats,
                         probe_distances=sorted([position(q), length] for q, length in hits.items())))
    return rows


def approach(facade, independent, saves, root, source, blocked, slot, *, search_limit=32768):
    coordinator = facade.coordinator
    goals = neighbors(coordinator.topology, source, blocked)
    keys = [k for k, p in saves.items() if p.floor_id == source.floor_id]
    report = dict(source=position(source), status="NO_VERIFIED_ORIGIN", attempts=[])
    for k in sorted(keys, key=lambda k: (max(abs(saves[k].x-source.x), abs(saves[k].y-source.y)), k)):
        start = reopen(facade, independent, k, saves[k], root)
        if saves[k] in goals:
            report.update(status="ALREADY_ADJACENT", origin_save=k, adjacent=position(saves[k]), actual_commands=0)
            return report

        def verdict(p, q):
            if q in blocked:
                return CollisionDecision(False, "unresolved_interaction_cell")
            return collision(coordinator, p, q)

        commands, status, stats = plan_directed_collision(coordinator.topology, saves[k], goals, verdict, search_limit)
        row = dict(origin_save=k, status=status, expanded=stats["forward_expanded"] + stats["reverse_expanded"])
        report["attempts"].append(row)
        report["status"] = "NO_VERIFIED_APPROACH"
        if not commands:
            continue
        require(commands[-1] in goals and not blocked.intersection(commands), "approach crosses a gated cell")
        current = start
        for q in commands:
            step = facade.move_one_cell(current, destination=q)
            if not step.resolution.moved:
                require(step.session == current, "blocked approach changed state")
                row["status"] = "REPLAY_REFUSED"
                break
            current = step.session
            require(not step.resolution.warp_triggered and current.player_position == q
                    and current.player_state == root.player_state and current.world_flags == root.world_flags,
                    "approach crossed a portal or changed state")
        else:
            require(slot not in saves, "approach slot reused")
            replay_save(facade, independent, k, commands, current, slot)
            reopen(facade, independent, slot, commands[-1], root)
            row.update(status="ADJACENT_REACHED", actual_commands=len(commands))
            report.update(status="ADJACENT_REACHED", origin_save=k, approach_save=slot,
                          adjacent=position(commands[-1]), actual_commands=len(commands),
                          independent_replay_verified=True, independent_disk_reopen_verified=True,
                          payload_verified=True, player_state_preserved=True)
            return report
    return report


def retained_saves(facade, independent, continuation):
    """Reuse the last ordered set of live seed saves and audited destinations."""
    outer = continuation["alternate_wave"]["outer_return"]
    require(outer["return_leg"]["status"] == "REACHED" and outer["shared_gate_dependency"] is True
            and outer["native_precedence_verified"] is False, "unverified outer return")
    entry = outer.get("entry_audit", {})
    passages = entry.get("passages", {})
    batches = passages.get("batches", [])
    batch = batches[-1] if batches else entry.get("expansion", outer["expansion"])
    recheck = passages.get("return_check", {})
    batch = recheck.get("expansion", batch)
    seeds = {r["save_key"]: MapPosition(*r["position"]) for r in batch["seed_arrivals"]}
    require(seeds.get(ROOT_SAVE) == TARGET and len(seeds) == len(batch["seed_arrivals"]),
            "invalid regional root or repeated seed")
    root = facade.continue_game(ROOT_SAVE)
    reopen(facade, independent, ROOT_SAVE, TARGET, root)
    region = set(continuation["reference_region_floor_ids"])
    remaining = region - {p.floor_id for p in seeds.values()}
    prefix = "entry-audit-walk" if "expansion" in entry else "regional-30301-walk"
    if batches:
        prefix = f"passage-wave-{len(batches)}"
    if "expansion" in recheck:
        prefix = "passage-return-walk"
    saves, _ = audit_batch(facade, independent, batch, seeds, root, remaining, prefix)
    known = {p.floor_id for p in saves.values()}
    require(known <= region and sorted(region - known) == (recheck or passages or entry).get(
        "remaining_candidate_floor_ids", outer["remaining_candidate_floor_ids"]), "landing inventory drift")
    return saves, root


def village_site(npc_dir):
    """Independently verify the indexed floor and placement, never a dispatch."""
    from tools.stoneage_map_world_regional_overlap import placement_rectangle
    data = pinned_json(WARP)
    script = "poru/wpm_500_470_470"
    row, = (c for c in data["source_create_references"] if c["original_source_script_path"] == script)
    segment, = (s for s in data["source_control_segments"] if s["script_path"] == script)
    require(row["floor_id"] == 1000 and row["source_borncenter_numbers"] == [71, 48, 1, 1]
            and segment["source_warp_coordinate_triples"] == [[500, 274, 369]]
            and segment["source_item_numbers_by_operation"]["condition_ITEM"] == [2414]
            and sorted(segment["source_condition_keywords"]) == ["ITEM", "LV"], "Poru index drift")
    create = npc_dir / row["source_create_path"]
    param = npc_dir / script
    if not (create.is_file() and param.is_file()):
        return dict(status="SOURCE_ABSENT", placement_verified=False)
    require(sha256(create.read_bytes()).hexdigest() == row["source_create_sha256"]
            and sha256(param.read_bytes()).hexdigest() == row["original_source_script_sha256"]
            == segment["original_file_sha256"], "Poru file identity drift")
    matches = []
    for ordinal, block in enumerate(iter_blocks(create)):
        if [v for k, v in block if k == b"floorid"] != [b"1000"]:
            continue
        centers = [v for k, v in block if k == b"borncenter"]
        if len(centers) != 1 or placement_rectangle(block) != (71, 48, 71, 48):
            continue
        values = [v.strip() for v in centers[0].split(b",")]
        if len(values) != 4 or not all(v.isdigit() for v in values):
            continue
        if [int(v) for v in values] != row["source_borncenter_numbers"]:
            continue
        matches.append(ordinal)
    ok = matches == [row["source_create_brace_ordinal"]]
    return dict(status="INDEXED_POINT_MATCHED" if ok else "PLACEMENT_UNRESOLVED",
                placement_verified=ok, matched_ordinals=matches, index_ordinal=row["source_create_brace_ordinal"])


def verify_access(facade, independent, continuation, gates, starts, npc_dir):
    report = dict(schema="stoneage.map-world.regional-access.r1", new_active_edges=0,
                  newly_verified_floor_ids=[], native_execution_verified=False,
                  dialogue_dispatched=False, predicates_evaluated=False, synthetic_relocation=False)
    if continuation["alternate_wave"]["outer_return"]["return_leg"]["status"] != "REACHED":
        return dict(report, status="NO_VERIFIED_OUTER_RETURN")
    saves, root = retained_saves(facade, independent, continuation)
    known = {p.floor_id for p in saves.values()}
    bus = bus_endpoints(npc_dir)
    bus["directed_terrain_only"] = endpoint_relations(facade.coordinator, bus["endpoints"])
    rows = [r for r in gates["rows"] if r["source_verified"] is True]
    require(all(r["source_rect"][:2] == r["source_rect"][2:] for r in rows),
            "non-point regional source needs separate approach review")
    blocked = {MapPosition(r["floor"], *r["source_rect"][:2]) for r in rows}
    stops = [MapPosition(*p) for p in bus["endpoints"]]
    bus["approaches"] = [approach(facade, independent, saves, root, p, blocked | set(stops),
                                  f"regional-bus-check-{i}") for i, p in enumerate(stops)]
    checks = []
    for i, row in enumerate(rows):
        if row["target"][0] in known or row["floor"] not in known:
            continue
        p = MapPosition(row["floor"], *row["source_rect"][:2])
        result = approach(facade, independent, saves, root, p, blocked, f"regional-gate-check-{i}")
        checks.append(dict(result, script=row["script"], target=row["target"],
                           conditions=row["condition_keywords"]))

    # The separate ordinary village origin must never inherit the paid reference state.
    from tools.stoneage_map_world_regional_overlap import screen_region
    from tools.stoneage_map_world_gate_sources import audit_gate_sources
    report["source_controls"] = audit_gate_sources(npc_dir)
    village = screen_region(npc_dir, facade.coordinator.topology, {1000})
    poru, = (r for r in village["rows"] if r["script"] == "poru/wpm_500_470_470")
    key = "map-world-village-1"
    entry = dict(status="NO_VERIFIED_ORIGIN_OR_GATE", source_verified=poru["source_verified"])
    site = village_site(npc_dir)
    if poru["source_verified"]:
        require(list(poru["source_rect"]) == [71, 48, 71, 48] and poru["target"] == [500, 274, 369]
                and poru["condition_keywords"] == ["ITEM", "LV"], "Poru source gate drift")
    if site["placement_verified"] and starts.get(key) == MapPosition(1000, 98, 46):
        origin = facade.continue_game(key)
        p = MapPosition(1000, 71, 48)
        # The neighboring ExChangeMan is a separate actor in CREATE block 0.
        result = approach(facade, independent, {key: starts[key]}, origin, p,
                          {p, MapPosition(1000, 72, 48)}, "village-poru-approach")
        entry = dict(result, source_verified=poru["source_verified"], script=poru["script"],
                     indexed_target=[500, 274, 369], indexed_conditions=["ITEM", "LV"], item_supplied=False)
    entry.update(placement=site, gate_source_status=poru["status"],
                 matched_gate_rectangles=poru.get("matched_rectangles"), admission_verified=False)
    from tools.stoneage_map_world_gate_approaches import verify_control_approaches
    report["control_approaches"] = verify_control_approaches(
        facade, independent, starts, saves, root, npc_dir, blocked)
    return dict(report, status="CHECKED", bus=bus, regional_gate_approaches=checks,
                village_500_approach=entry)
