"""Audit three blocked branches using current-run saves. Never execute a gate.

A floor in the ordinary graph can contain several disconnected components.
Keep distinct landings and separate approach, ordinary return and admission.
"""
from hashlib import sha256


# Expected source -> indexed, conditional target. No permission to transfer.
SITES = {
    (811, 30, 20): (800, 14, 26),
    (851, 29, 20): (840, 14, 26),
    (20301, 200, 39): (20301, 200, 41),
}
RESET = (20301, 200, 40)
LANDING = (20301, 200, 37)
FAILED = {
    (811, 30, 29): 800, (811, 28, 29): 800,
    (851, 30, 29): 840, (851, 28, 29): 840,
    (20301, 18, 6): 20302, LANDING: 20302, (20301, 281, 125): 20302,
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def actual_origins(attempts):
    """Only prior exhausted searches in this same replay identify usable slots."""
    found = {}
    for row in attempts:
        origin = tuple(row.get("origin", ()))
        if origin not in FAILED or row.get("target_floor") != FAILED[origin]:
            continue
        if row["status"] != "DIRECTED_FRONTIER_EXHAUSTED":
            continue
        key = row["origin_save"]
        require(key and found.setdefault(origin, key) == key, "conflicting origin slots")
    require(found.keys() == FAILED.keys() and len(set(found.values())) == len(FAILED),
            "expected seven distinct live saves across all waves")
    return found


def gate_records(npc):
    from tools.stoneage_map_world_airplane_approach import exact_field
    from tools.stoneage_map_world_gate_approaches import active_point
    from tools.stoneage_map_world_gate_sources import char_index, strict_terms
    from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
    from tools.stoneage_singleplayer_domain import MapPosition
    from tools.stoneage_transport_usage_probe import iter_blocks, merge_file
    from tools.stoneage_versioned_world_geometry_probe import _template_functionsets

    char, index = char_index(), pinned_json(WARP)
    files = {r[0]: r[2] for r in char["source_files"]}
    functions = _template_functionsets(npc)
    records = {}
    for point, target in SITES.items():
        scripts = {r["original_source_script_path"] for r in index["source_create_references"]
                   if r["floor_id"] == point[0]}
        segment, = (s for s in index["source_control_segments"]
                    if s["source_warp_coordinate_triples"] == [list(target)] and s["script_path"] in scripts)
        script = segment["script_path"]
        ref, = (r for r in index["source_create_references"] if r["original_source_script_path"] == script)
        row, = (r for r in char["create_rows"] if any(item[0] == script for item in r[15]))
        file = npc / row[0]
        raw = file.read_bytes()
        require(row[0] == ref["source_create_path"] and row[1] == ref["source_create_brace_ordinal"]
                and sha256(raw).hexdigest() == files[row[0]] == ref["source_create_sha256"]
                and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "CREATE provenance")
        source = active_point(iter_blocks(file), functions, row, script, b"warpman")
        require(source == MapPosition(*point), "active gate placement")
        path = npc / script
        require(sha256(path.read_bytes()).hexdigest() == files[script] == ref["original_source_script_sha256"]
                == segment["original_file_sha256"], "gate script provenance")
        merged = merge_file(path)
        free = exact_field(merged, b"FREE")
        dest = exact_field(merged, b"WARP")
        require(free and sha256(free).hexdigest() == segment["original_FREE_decoded_cp950_utf8_sha256"]
                and dest and tuple(int(v) for v in dest.rstrip(b";").split(b",")) == target,
                "gate control or destination drift")
        records[source.floor_id] = dict(point=list(point), conditional_target=list(target),
            script=script, script_sha256=files[script], create=row[0], create_ordinal=row[1],
            control_keywords=segment["source_condition_keywords"], simple_terms=strict_terms(free),
            money_is_negative_one=exact_field(merged, b"MONEY") == b"-1")
    return records


def validate_reset(origin, commands, end):
    require(origin[0] == RESET[0] and commands and commands[-1] == RESET and RESET not in commands[:-1],
            "wrong reset trigger")
    require(end == LANDING, "reset must return to the configured side")
    previous = origin
    for point in commands:
        require(point[0] == origin[0] and max(abs(point[1] - previous[1]), abs(point[2] - previous[2])) == 1,
                "nonlocal command in return")
        previous = point


def verify(facade, independent, npc, attempts):
    from tools.stoneage_map_world_chatroom_approach import position
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk, replay_save
    from tools.stoneage_map_world_regional_access import approach
    from tools.stoneage_singleplayer_domain import MapPosition

    origins = actual_origins(attempts)
    gates = gate_records(npc)
    topology = facade.coordinator.topology
    trigger = MapPosition(*RESET)
    edge = topology.active_warp_at(trigger)
    require(edge is not None and edge.time_token is None and edge.destination == MapPosition(*LANDING),
            "ordinary return missing")
    obstacles = {MapPosition(*p) for p in SITES}
    rows = []
    for i, (origin, key) in enumerate(sorted(origins.items())):
        root = facade.continue_game(key)
        require(independent.continue_game(key) == root and root.player_position == MapPosition(*origin),
                "incorrect live origin")
        site = MapPosition(*gates[origin[0]]["point"])
        report = approach(facade, independent, {key: root.player_position}, root, site,
                          obstacles, f"gate-walk-{i}")
        record = dict(origin=list(origin), origin_save=key, approach=report)
        rows.append(record)
        if origin[0] == RESET[0]:
            end, moves, _, status, _ = planned_walk(facade, root, target_floor=RESET[0],
                                                     exact_source=trigger, limit=32768)
            require(status == "REACHED" and end is not None, "actual reset not reproduced")
            validate_reset(origin, [tuple(position(p)) for p in moves],
                           tuple(position(end.player_position)))
            require(root.player_state == end.player_state and root.world_flags == end.world_flags,
                    "ordinary return changed unrelated state")
            slot = f"gate-return-{i}"
            replay_save(facade, independent, key, moves, end, slot)
            record["ordinary_return"] = dict(source=list(RESET), destination=list(LANDING),
                actual_commands=len(moves), destination_save=slot,
                independent_replay_verified=True, independent_disk_reopen_verified=True)
        require(facade.continue_game(key) == root == independent.continue_game(key), "origin overwritten")
    return dict(schema="stoneage.map-world.blocked-gate-walk.r1", rows=rows,
                gates=list(gates.values()), predicates_evaluated=False, conditional_transfers=0,
                new_floors=[], synthetic_relocation=False, native_execution_verified=False)
