"""Exercise all observed ordinary exits from a verified hub save, by source cell.

Only freshly replayed and independently reopened saves may be used as origins
for subsequent legs. Never manufacture a landing on the far side of a portal.
"""
from collections import Counter, defaultdict


def require(condition, message):
    if not condition:
        raise ValueError(message)


def xyz(point):
    return point.floor_id, point.x, point.y


def partition(edges, hub, children):
    outward, inward = [], []
    for e in edges:
        if not e.active or e.time_token is not None:
            continue
        if e.source.floor_id == hub and e.destination.floor_id in children:
            outward.append(e)
        if e.destination.floor_id == hub and e.source.floor_id in children:
            inward.append(e)
    require(len({xyz(e.source) for e in outward + inward}) == len(outward) + len(inward),
            "more than one active landing at the same source")
    return (sorted(outward, key=lambda e: xyz(e.source)), sorted(inward, key=lambda e: xyz(e.source)))


def reenter(facade, start, edge, neighbors):
    """An arrival on a portal cannot count as a return without moving."""
    require(start.player_position == edge.source, "reentry must start on the return portal")
    for q in neighbors:
        first = facade.move_one_cell(start, destination=q)
        if not first.resolution.moved:
            require(first.session == start, "blocked step changed state")
            continue
        require(not first.resolution.warp_triggered and first.session.player_position == q,
                "leaving a portal triggered another transfer")
        second = facade.move_one_cell(first.session, destination=edge.source)
        if not second.resolution.moved:
            require(second.session == first.session, "blocked reentry changed state")
            continue
        require(second.resolution.warp_triggered and second.session.player_position == edge.destination,
                "return landing mismatch")
        return second.session, (q, edge.source), "REACHED"
    return None, (), "NO_TWO_STEP_REENTRY"


def verify(facade, independent, key, hub_landing, children):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk, replay_save
    from tools.stoneage_map_world_real_start_smoke import STEPS
    from tools.stoneage_singleplayer_domain import MapPosition

    topology = facade.coordinator.topology
    hub = hub_landing.floor_id
    outward, inward = partition(topology.legacy_warps, hub, children)
    require(Counter(e.destination.floor_id for e in outward) == {400: 7, 6004: 2, 6005: 1, 6006: 2, 6009: 2}
            and Counter(e.source.floor_id for e in inward) == {400: 7, 6004: 2, 6005: 2, 6006: 2, 6009: 2},
            "hub exit inventory drift")
    back = topology.active_warp_at(hub_landing)
    require(back is not None and back.time_token is None and xyz(back.destination) == (40, 6, 3),
            "return to floor 40 missing")
    roots = {key: hub_landing}

    def leg(start_key, edge, slot):
        start = facade.continue_game(start_key)
        point = start.player_position
        require(point == roots[start_key] and point.floor_id == edge.source.floor_id
                and independent.continue_game(start_key) == start, "leg origin drift")
        same = point == edge.source
        if same:
            neighbors = (q for dx, dy in STEPS
                         if topology.is_valid_position(q := MapPosition(point.floor_id, point.x+dx, point.y+dy))
                         and topology.active_warp_at(q) is None)
            end, moves, status = reenter(facade, start, edge, neighbors)
        else:
            end, moves, _, status, _ = planned_walk(facade, start, target_floor=edge.destination.floor_id,
                                                    exact_source=edge.source, limit=32768)
        row = dict(origin_save=start_key, origin=xyz(point), source=xyz(edge.source),
                   expected=xyz(edge.destination), status=status, explicit_reentry=same, commands=len(moves))
        if end is None:
            require(status != "REACHED" and not moves, "contradictory failed leg")
            return row
        require(status == "REACHED" and moves and moves[-1] == edge.source
                and end.player_position == edge.destination, "wrong active source or destination")
        require(end.player_state == start.player_state and end.world_flags == start.world_flags,
                "ordinary travel changed unrelated state")
        require(slot not in roots and facade.save_revision(slot) is None, "destination slot already exists")
        replay_save(facade, independent, start_key, moves, end, slot)
        require(independent.continue_game(start_key) == start, "source slot overwritten")
        roots[slot] = end.player_position
        row.update(destination_save=slot, destination=xyz(end.player_position),
                   independent_replay_verified=True, independent_disk_reopen_verified=True)
        return row

    starts = defaultdict(list)
    outbound, returns, exits = [], [], []
    for i, edge in enumerate(outward):
        row = leg(key, edge, f"hub-out-{i}")
        outbound.append(row)
        if row["status"] == "REACHED":
            starts[edge.destination.floor_id].append(row["destination_save"])
    for i, edge in enumerate(inward):
        p = edge.source
        def rank(k):
            return max(abs(p.x-roots[k].x), abs(p.y-roots[k].y)), k
        options = sorted(starts[p.floor_id], key=rank)
        record = dict(source=xyz(p), attempts=[], status="NO_VERIFIED_CHILD_SAVE")
        returns.append(record)
        for child in options:
            row = leg(child, edge, f"hub-in-{i}")
            record["attempts"].append(row)
            record["status"] = row["status"]
            if row["status"] == "REACHED":
                exits.append(leg(row["destination_save"], back, f"hub-exit-{i}"))
                break

    def reached(rows):
        return sum(r["status"] == "REACHED" for r in rows)

    return dict(schema="stoneage.map-world.hub-roundtrips.r1", origin_save=key,
                outward_sources=len(outward), return_sources=len(inward), outward=outbound,
                returns=returns, exits_to_40=exits, outward_verified=reached(outbound),
                returns_verified=reached(returns), onward_verified=reached(exits),
                synthetic_relocation=False, new_active_edges=0, native_retrigger_verified=False)
