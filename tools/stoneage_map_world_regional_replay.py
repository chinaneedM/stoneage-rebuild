"""Audit successive waves of ordinary walks from the isolated 5100 fixture.

A floor is counted once. A second position on it can still expose different
exits. All input saves are produced within the same temporary smoke run.
"""
from collections import deque

from tools.stoneage_map_world_airplane_return_reference import TARGET, FEE
from tools.stoneage_map_world_chatroom_approach import position, require
from tools.stoneage_map_world_priority_ingress_walk import (
    expand_priority_arrivals, ordinary_reachable, planned_walk, replay_save,
)
from tools.stoneage_singleplayer_domain import MapPosition

ROOT_SAVE = "airplane-reverse-reference-5100"
RETURN_SAVE = "reverse5100-reentry-300"
# Pinned geometry placement 3949. Both sides must agree with current topology.
LAST_ROOM = MapPosition(30205, 39, 9)
EXIT = MapPosition(30205, 10, 4)
LANDING = MapPosition(300, 272, 134)
VERIFIED = ("independent_replay_verified", "independent_disk_reopen_verified", "payload_verified")


def reopen(facade, independent, key, expected, root):
    state = facade.continue_game(key)
    require(state.player_position == expected and state == independent.continue_game(key),
            "regional saved arrival drift")
    require(state.world_profile == root.world_profile == "recovered25"
            and state.contract_id == root.contract_id and state.hometown_ordinal == root.hometown_ordinal
            and state.player_state == root.player_state and state.world_flags == root.world_flags,
            "regional paid state drift")
    return state


def audit_batch(facade, independent, batch, seeds, root, scope, prefix, excluded=frozenset()):
    """Check ordered ancestry and independently reopen every retained arrival."""
    expected = [dict(save_key=k, position=position(p), independent_reopen_verified=True)
                for k, p in sorted(seeds.items())]
    require(batch["synthetic_relocation"] is False and batch["complete_world_verified"] is False
            and batch["seed_arrivals"] == expected
            and all(r.get("independent_reopen_verified") is True for r in batch["seed_arrivals"])
            and batch["graph_additional_candidate_floor_ids"] == sorted(scope),
            "regional scope or seed drift")
    saves = dict(seeds)
    reached = set()
    tried = set(excluded)
    for index, row in enumerate(batch["attempts"], 1):
        origin = saves.get(row["origin_save"])
        target = row["target_floor"]
        require(origin is not None and position(origin) == row["origin"]
                and target in scope and target not in reached, "regional ancestry drift")
        attempt = (*position(origin), target)
        require(attempt not in tried, "repeated regional attempt")
        tried.add(attempt)
        if row["status"] != "REACHED":
            require(row["actual_commands"] == 0 and "destination_save" not in row
                    and "destination" not in row, "unverified regional save")
            continue
        key = row["destination_save"]
        dest = MapPosition(*row["destination"])
        require(key == f"{prefix}-{index}-{target}" and key not in saves
                and dest.floor_id == target and all(row.get(k) is True for k in VERIFIED)
                and type(row["actual_commands"]) is int and row["actual_commands"] > 0
                and row["actual_commands"] == row["collision_planning"]["planned_commands"],
                "regional walk evidence drift")
        reopen(facade, independent, key, dest, root)
        saves[key] = dest
        reached.add(target)
    require(sorted(reached) == batch["newly_verified_floor_ids"], "regional inventory drift")
    return saves, tried


def alternate_landing(facade, independent, saves, root, origin, exit_cell, landing, slot):
    """Try the far exit of an already reached passage, without synthesizing a save."""
    key = next((k for k, p in saves.items() if p == origin), None)
    if key is None or not any(p.floor_id == landing.floor_id for p in saves.values()):
        return {"status": "NO_VERIFIED_PAIR"}
    if landing in saves.values():
        return {"status": "ALREADY_RETAINED"}
    edge = facade.coordinator.topology.active_warp_at(exit_cell)
    require(edge is not None and edge.active and edge.time_token is None and edge.destination == landing,
            "regional return edge drift")
    state = reopen(facade, independent, key, origin, root)
    end, commands, count, status, diagnostics = planned_walk(
        facade, state, target_floor=landing.floor_id, exact_source=exit_cell)
    row = dict(origin_save=key, origin=position(origin), exit=position(exit_cell), status=status,
               actual_commands=len(commands), expanded=count, collision_planning=diagnostics)
    if end is None:
        require(status != "REACHED" and not commands, "unverified alternate landing")
        return row
    require(status == "REACHED" and commands and commands[-1] == exit_cell and end.player_position == landing
            and diagnostics["planned_commands"] == len(commands)
            and end.player_state == root.player_state and end.world_flags == root.world_flags
            and slot not in saves, "regional return replay drift")
    replay_save(facade, independent, key, commands, end, slot)
    reopen(facade, independent, slot, landing, root)
    saves[slot] = landing
    row.update(destination=position(landing), destination_save=slot,
               independent_replay_verified=True, independent_disk_reopen_verified=True, payload_verified=True)
    return row


def continue_region(facade, independent, receipt, first, birth_floors):
    report = dict(schema="stoneage.map-world.regional-replay.r1", reference_seed=True,
                  synthetic_relocation=False, native_transport_execution=False, desktop_enabled=False,
                  new_active_edges=0, complete_world_verified=False, newly_verified_floor_ids=[])
    if receipt["status"] != "REVERSE_REFERENCE_ENDPOINT":
        require(not first["seed_arrivals"] and not first["attempts"] and not first["newly_verified_floor_ids"]
                and not receipt["reference_arrival_floor_ids"], "unqualified reverse fixture")
        return dict(report, status="NO_VERIFIED_SEED")
    require(receipt["arrival_save"] == ROOT_SAVE and receipt["arrival"] == position(TARGET)
            and receipt["reference_arrival_floor_ids"] == [TARGET.floor_id] and receipt["fee"] == FEE
            and all(receipt.get(k) is True for k in (*VERIFIED, "only_gold_changed"))
            and receipt["native_transport_execution"] is False and receipt["desktop_enabled"] is False
            and receipt["new_active_edges"] == 0 and first["reference_seed"] is True,
            "reverse reference evidence drift")
    root = facade.continue_game(ROOT_SAVE)
    reopen(facade, independent, ROOT_SAVE, TARGET, root)
    topology = facade.coordinator.topology
    ordinary = ordinary_reachable(topology, birth_floors)
    region = ordinary_reachable(topology, {TARGET.floor_id}) - ordinary
    saves, tried = audit_batch(facade, independent, first, {ROOT_SAVE: TARGET}, root,
                               region - {TARGET.floor_id}, "reverse5100-frontier")
    prior = {p.floor_id for p in saves.values()}
    alternate = alternate_landing(facade, independent, saves, root, LAST_ROOM, EXIT, LANDING, RETURN_SAVE)
    batch = expand_priority_arrivals(facade, independent, saves, birth_floors, max_attempts=96,
                                     save_prefix="regional5100", excluded_attempts=tried)
    final, tried = audit_batch(facade, independent, batch, saves, root, region - prior, "regional5100", tried)
    reached = {p.floor_id for p in final.values()}
    require(reached <= region and reached.isdisjoint(ordinary), "regional scope escaped")
    further = alternate_wave(facade, independent, final, tried, root, region, birth_floors)
    return dict(report, status="AUDITED", alternate_return=alternate, expansion=batch,
                alternate_wave=further,
                reference_region_floor_ids=sorted(region), prior_reference_floor_ids=sorted(prior),
                newly_verified_floor_ids=sorted(reached - prior), verified_reference_floor_ids=sorted(reached),
                remaining_candidate_floor_ids=sorted(region - reached), retained_position_count=len(set(final.values())),
                attempt_limit_reached=len(batch["attempts"]) == batch["max_attempts"])


def alternate_wave(facade, independent, retained, tried, root, region, birth_floors):
    """Follow existing cross-passage exits and distinct landings inside the split cave."""
    saves = dict(retained)
    prior = {p.floor_id for p in saves.values()}
    attempts = []
    pairs = {(30703, 300), (30306, 30305), (30305, 30306)}
    edges = [e for e in facade.coordinator.topology.legacy_warps
             if e.active and e.time_token is None and (e.source.floor_id, e.destination.floor_id) in pairs]
    # For each real arrival, try every different existing exit of interest once.
    # A successful return can expose another exit, but never earns another floor.
    queue = deque(saves.values())
    visited = set()
    while queue:
        p = queue.popleft()
        if p in visited:
            continue
        visited.add(p)
        for e in edges:
            if p.floor_id != e.source.floor_id or p == e.source or e.destination in saves.values():
                continue
            if e.destination.floor_id not in prior:
                continue
            require(len(attempts) < 24, "review alternate passage budget")
            key = f"regional-via-{len(attempts)+1}-{e.destination.floor_id}"
            row = alternate_landing(facade, independent, saves, root, p, e.source, e.destination, key)
            attempts.append(row)
            if row["status"] == "REACHED":
                queue.append(e.destination)
    batch = expand_priority_arrivals(facade, independent, saves, birth_floors, max_attempts=96,
                                     save_prefix="regional-via-walk", excluded_attempts=tried)
    final, tried = audit_batch(facade, independent, batch, saves, root, region - prior, "regional-via-walk", tried)
    reached = {p.floor_id for p in final.values()}
    outer = outer_return(facade, independent, final, tried, root, region, birth_floors)
    return dict(reference_seed=True, alternate_attempts=attempts, expansion=batch, outer_return=outer,
                prior_reference_floor_ids=sorted(prior), newly_verified_floor_ids=sorted(reached - prior),
                verified_reference_floor_ids=sorted(reached), remaining_candidate_floor_ids=sorted(region - reached),
                retained_position_count=len(set(final.values())), synthetic_relocation=False, new_active_edges=0,
                desktop_enabled=False, native_transport_execution=False, complete_world_verified=False,
                attempt_limit_reached=len(batch["attempts"]) == batch["max_attempts"])


def outer_return(facade, independent, retained, tried, root, region, birth_floors):
    """Keep the contested 30301 return separate, including every resulting walk."""
    saves = dict(retained)
    prior = {p.floor_id for p in saves.values()}
    slot = "regional-30301-return"
    # Placement 3952 ends at a shared Warp/WarpMan cell on 300. Even a
    # successful smoke cannot establish original selection order on entry.
    leg = alternate_landing(facade, independent, saves, root, MapPosition(30301, 40, 3),
                            MapPosition(30301, 23, 37), MapPosition(300, 247, 222), slot)
    record = dict(reference_seed=True, shared_gate_dependency=True, native_precedence_verified=False,
                  return_leg=leg, new_active_edges=0, complete_world_verified=False, desktop_enabled=False,
                  newly_verified_floor_ids=[], remaining_candidate_floor_ids=sorted(region - prior))
    if leg["status"] != "REACHED":
        return record
    # Retry only from the new landing and its descendants. Prior attempts
    # from unrelated origins must not get relabelled as gate-dependent.
    prefix = "regional-30301-walk"
    batch = expand_priority_arrivals(facade, independent, saves, birth_floors, max_attempts=96,
                                     save_prefix=prefix, excluded_attempts=tried)
    lineage = {slot}
    for row in batch["attempts"]:
        require(row["origin_save"] in lineage, "unrelated origin in shared-gate expansion")
        if row["status"] == "REACHED":
            lineage.add(row["destination_save"])
    final, tried = audit_batch(facade, independent, batch, saves, root, region - prior, prefix, tried)
    reached = {p.floor_id for p in final.values()}
    record.update(expansion=batch, newly_verified_floor_ids=sorted(reached - prior),
                  remaining_candidate_floor_ids=sorted(region - reached),
                  retained_position_count=len(set(final.values())),
                  attempt_limit_reached=len(batch["attempts"]) == batch["max_attempts"])
    if region - reached and not record["attempt_limit_reached"]:
        from tools.stoneage_map_world_entry_audit import inspect_remaining
        record["entry_audit"] = inspect_remaining(facade, independent, final, tried, root, region, birth_floors)
    return record
