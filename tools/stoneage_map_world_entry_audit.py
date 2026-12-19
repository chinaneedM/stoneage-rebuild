"""Screen remaining exits against existing landings without altering the game.

The reverse search reads collision verdicts only. It cannot grant an arrival.
Only forward walks, replayed and reopened through the existing smoke harness,
can extend the isolated reference chain.
"""
from collections import Counter, defaultdict, deque

from tools.stoneage_map_world_chatroom_approach import position, require
from tools.stoneage_map_world_mugen_reference import ordinary_return_reentry
from tools.stoneage_map_world_priority_ingress_walk import (
    STEPS, expand_priority_arrivals, replay_save,
)
from tools.stoneage_map_world_regional_replay import alternate_landing, audit_batch, reopen
from tools import stoneage_runtime_dynamic_occupancy as collision
from tools.stoneage_singleplayer_domain import MapPosition


def reverse_entries(topology, goal, probes, verdict, *, limit=65536):
    """Which prior entry coordinates have a directed terrain path to this exit?

    Every decision is for q -> p, including diagonal and destination occupancy.
    A different active warp may be a starting position but never a through tile.
    The goal itself is not a zero-command arrival.
    """
    require(type(limit) is int and limit > 0, "invalid reverse budget")
    require(topology.is_valid_position(goal), "exit out of bounds")
    points = set(probes)
    require(all(q.floor_id == goal.floor_id and topology.is_valid_position(q) for q in points),
            "landing outside exit map")
    distances = {goal: 0}
    queue = deque([goal])
    expanded = 0
    blocked = Counter()
    while queue and expanded < limit:
        p = queue.popleft()
        expanded += 1
        for dx, dy in STEPS:
            q = MapPosition(p.floor_id, p.x + dx, p.y + dy)
            if q in distances or not topology.is_valid_position(q):
                continue
            terminal = topology.active_warp_at(q) is not None
            if terminal and q not in points:
                continue
            decision = verdict(q, p)
            if not decision.allowed:
                if p == goal:
                    blocked[decision.reason or "UNSPECIFIED"] += 1
                continue
            distances[q] = distances[p] + 1
            if not terminal:
                queue.append(q)
    hits = {p: distances[p] for p in points if p != goal and p in distances}
    return hits, dict(expanded=expanded, limit=limit, search_exhausted=not queue,
                      goal_rejections=dict(blocked), distinct_probes=len(points),
                      goal_is_landing=goal in points, matched_landing_count=len(hits))


def screen_exits(coordinator, retained, pending):
    topology = coordinator.topology
    saved = set(retained.values())
    known = {p.floor_id for p in saved}
    active = [e for e in topology.legacy_warps if e.active and e.time_token is None]
    exits = [e for e in active if e.source.floor_id in known and e.destination.floor_id in pending]
    incoming = defaultdict(list)
    for e in active:
        incoming[e.destination.floor_id].append(e)

    def verdict(q, p):
        return collision.resolve_runtime_collision_with_occupancy(
            router=coordinator.stack.collision_router, origin=q, destination=p,
            destination_occupants=coordinator.occupancy_registry.query(p).occupants).decision

    trials = []
    screens = []
    for edge in exits:
        goal = edge.source
        landings = incoming[goal.floor_id]
        probes = {e.destination for e in landings} | {p for p in saved if p.floor_id == goal.floor_id}
        hits, stats = reverse_entries(topology, goal, probes, verdict)
        usable = [e for e in landings if e.source.floor_id in known and e.destination in hits
                  and e.destination not in saved]
        screens.append(dict(exit=position(goal), target=position(edge.destination), **stats,
                            retained_hits=sorted(position(p) for p in hits if p in saved),
                            candidate_landings=sorted({tuple(position(e.destination)) for e in usable}),
                            other_hits=sorted(position(p) for p in hits if p not in saved
                                              and not any(e.destination == p for e in usable))))
        for e in usable:
            for p in saved:
                if p.floor_id != e.source.floor_id:
                    continue
                length = max(abs(p.x - e.source.x), abs(p.y - e.source.y))
                trials.append((hits[e.destination] + (length or 2), edge.destination.floor_id, p, e))
    trials.sort(key=lambda item: (item[0], item[1], position(item[2]), position(item[3].source)))
    return screens, trials


def leave_and_return(facade, independent, saves, root, origin, landing, slot):
    """Re-enter the exact regular exit under the character using two real moves."""
    key = next(k for k, p in saves.items() if p == origin)
    state = reopen(facade, independent, key, origin, root)
    end, moves, _, status, attempts = ordinary_return_reentry(facade, state, landing)
    row = dict(origin_save=key, origin=position(origin), exit=position(origin), status=status,
               actual_commands=len(moves), reentry_attempts=attempts)
    if end is None:
        require(status != "REACHED" and not moves, "unverified reentry")
        return row
    require(status == "REACHED" and len(moves) == 2 and moves[-1] == origin
            and end.player_position == landing and slot not in saves, "wrong reentry")
    replay_save(facade, independent, key, moves, end, slot)
    reopen(facade, independent, slot, landing, root)
    saves[slot] = landing
    row.update(destination=position(landing), destination_save=slot, independent_replay_verified=True,
               independent_disk_reopen_verified=True, payload_verified=True)
    return row


def inspect_remaining(facade, independent, retained, tried, root, region, birth_floors, *,
                      after_passages=False):
    """One bounded pass over the current graph boundary, then the ordinary walker."""
    saves = dict(retained)
    prior = {p.floor_id for p in saves.values()}
    pending = region - prior
    screens, trials = screen_exits(facade.coordinator, saves, pending)
    label = "passage-return" if after_passages else "entry-audit"
    attempts, seen = [], set()
    for _, _, origin, edge in trials:
        pair = (origin, edge.source)
        if pair in seen or edge.destination in saves.values():
            continue
        if len(attempts) >= 48:
            break
        seen.add(pair)
        slot = f"{label}-{len(attempts) + 1}-{edge.destination.floor_id}"
        if origin == edge.source:
            row = leave_and_return(facade, independent, saves, root, origin, edge.destination, slot)
        else:
            row = alternate_landing(facade, independent, saves, root, origin, edge.source, edge.destination, slot)
        attempts.append(row)
    report = dict(schema="stoneage.map-world.entry-audit.r1", screens=screens,
                  alternate_attempts=attempts, alternate_budget_reached=len(attempts) == 48,
                  reference_seed=True, synthetic_relocation=False, native_precedence_verified=False,
                  new_active_edges=0, desktop_enabled=False, complete_world_verified=False,
                  remaining_candidate_floor_ids=sorted(pending), newly_verified_floor_ids=[])
    new_slots = set(saves) - set(retained)
    if not new_slots:
        return report
    # A candidate is an additional starting position on a known floor only.
    require({p.floor_id for p in saves.values()} == prior, "screen credited an unwalked floor")
    prefix = f"{label}-walk"
    batch = expand_priority_arrivals(facade, independent, saves, birth_floors, max_attempts=64,
                                     save_prefix=prefix, excluded_attempts=tried)
    for row in batch["attempts"]:
        require(row["origin_save"] in new_slots, "unrelated saved origin in entry audit")
        if row["status"] == "REACHED":
            new_slots.add(row["destination_save"])
    final, tried = audit_batch(facade, independent, batch, saves, root, pending, prefix, tried)
    walked = {p.floor_id for p in final.values()}
    report.update(expansion=batch, newly_verified_floor_ids=sorted(walked - prior),
                  remaining_candidate_floor_ids=sorted(region - walked),
                  retained_position_count=len(set(final.values())))
    cave = set(range(30501, 30512))
    if not after_passages and cave & (region - walked) and cave & walked and len(batch["attempts"]) < batch["max_attempts"]:
        report["passages"] = verify_passages(facade, independent, final, tried, root, region, birth_floors, cave)
    return report


def verify_passages(facade, independent, retained, tried, root, region, birth_floors, cave):
    """Exhaust distinct landings between reached cave rooms, then test new exits.

    Preserve each original seed and every earlier failed position/target pair.
    Each pass must add a true landing. Never enter the same landing twice.
    """
    topo = facade.coordinator.topology
    saves = dict(retained)
    first = {p.floor_id for p in saves.values()}
    edges = [e for e in topo.legacy_warps if e.active and e.time_token is None
             and e.source.floor_id in cave and e.destination.floor_id in cave]
    attempts, batches, checked = [], [], set()
    budget = False
    while True:
        before = {p.floor_id for p in saves.values()}
        newly_saved = set()
        queue = deque(saves.values())
        while queue and not budget:
            p = queue.popleft()
            for e in edges:
                if (e.source.floor_id != p.floor_id or e.destination.floor_id not in before
                        or e.destination in saves.values() or (p, e.source) in checked):
                    continue
                if len(attempts) >= 64:
                    budget = True
                    break
                checked.add((p, e.source))
                slot = f"passage-{len(attempts) + 1}-{e.destination.floor_id}"
                if p == e.source:
                    row = leave_and_return(facade, independent, saves, root, p, e.destination, slot)
                else:
                    row = alternate_landing(facade, independent, saves, root, p, e.source, e.destination, slot)
                attempts.append(row)
                if row["status"] == "REACHED":
                    newly_saved.add(slot)
                    queue.append(e.destination)
        if not newly_saved:
            break
        prefix = f"passage-wave-{len(batches) + 1}"
        batch = expand_priority_arrivals(facade, independent, saves, birth_floors, max_attempts=48,
                                         save_prefix=prefix, excluded_attempts=tried)
        for row in batch["attempts"]:
            require(row["origin_save"] in newly_saved and row["target_floor"] in cave,
                    "unrelated origin or target in cave replay")
            if row["status"] == "REACHED":
                newly_saved.add(row["destination_save"])
        saves, tried = audit_batch(facade, independent, batch, saves, root, region - before, prefix, tried)
        batches.append(batch)
        if len(batch["attempts"]) == batch["max_attempts"]:
            budget = True
        if budget or not batch["newly_verified_floor_ids"]:
            break
    reached = {p.floor_id for p in saves.values()}
    record = dict(alternate_attempts=attempts, batches=batches, budget_reached=budget,
                newly_verified_floor_ids=sorted(reached - first), remaining_candidate_floor_ids=sorted(region - reached),
                retained_position_count=len(set(saves.values())), reference_seed=True, synthetic_relocation=False,
                native_precedence_verified=False, new_active_edges=0, desktop_enabled=False, complete_world_verified=False)
    # A formerly circular pair of exits can gain a real origin via the cave.
    # Recompute once, with fresh save names and the complete attempted set.
    if reached - first and region - reached and not budget:
        record["return_check"] = inspect_remaining(
            facade, independent, saves, tried, root, region, birth_floors, after_passages=True)
    return record
