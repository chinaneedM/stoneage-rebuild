"""Test positions upstream and downstream of the three held map entries.

No event evaluation, player creation, inventory modification or new travel.
Distinguish ordinary saves, the existing transport reference and map-only anchors.
"""
from collections import deque
from hashlib import sha256

ISSUER = {2020: "quiz/uketuke", 4020: "quiz/uketuke2"}
SINK = "giiru/event/sink/sink"
ADULT = "jaruga/event/event04_"
SITES = {
    ISSUER[2020]: {(2020, 18, 13), (2020, 18, 11)},
    ISSUER[4020]: {(4020, 18, 13), (4020, 18, 11)},
    ADULT + "1": {(10204, 14, 6)}, ADULT + "2": {(10204, 188, 13)},
    SINK + "07": {(5106, 26, 15)}, SINK + "01": {(20309, 46, 45)},
    SINK + "02": {(30016, 26, 30)},
}
ORIGINS = {(2020, 4, 12), (4020, 4, 12), (5106, 16, 49)}
STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def arrivals(retained):
    """Bind every seed to a successful independent walk in the current job."""
    result = {}
    for floor, x, y in sorted(ORIGINS):
        paid = floor == 5106
        batch = retained["airplane_5100_expansion"] if paid else retained
        row, = (r for r in batch["attempts"] if r["status"] == "REACHED"
                and r["target_floor"] == floor and r["destination"] == [floor, x, y])
        require(all(row.get(k) is True for k in ("independent_replay_verified",
                    "independent_disk_reopen_verified", "payload_verified")), "unqualified arrival")
        result[floor] = (row["destination_save"], (floor, x, y),
                         "transport_reference" if paid else "ordinary")
    require(len({v[0] for v in result.values()}) == len(result), "duplicated source slot")
    return result


def bindings(npc):
    from tools.stoneage_map_world_gate_approaches import exchange_index
    from tools.stoneage_map_world_gate_sources import char_index
    from tools.stoneage_map_world_regional_overlap import placement_rectangle
    from tools.stoneage_transport_usage_probe import iter_blocks

    chars = char_index()
    events = exchange_index()["source_event_blocks"]
    files = {row[0]: row[2] for row in chars["source_files"]}
    records = []
    for path, expected in SITES.items():
        digest = sha256((npc / path).read_bytes()).hexdigest()
        rows = [r for r in chars["create_rows"] if any(x[0] == path for x in r[15])]
        script = {r["source_file_sha"] for r in events if r["script_path"] == path}
        require(script == {digest} and digest == files[path] and len(rows) == len(expected),
                "script or placement count drift")
        found = set()
        for row in rows:
            cfg = npc / row[0]
            raw = cfg.read_bytes()
            require(sha256(raw).hexdigest() == files[row[0]]
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                    and [path, "EXACT_SAME_NPC_SUBTREE_PATH", digest] in row[15],
                    "script and placement linkage")
            block = list(iter_blocks(cfg))[row[1]]
            rect = placement_rectangle(block)
            require(rect and rect[:2] == rect[2:] and list(rect) == row[7]
                    and [v for k, v in block if k == b"floorid"] == [str(row[5]).encode()]
                    and [int(v) for k, v in block if k == b"dir"] == [row[10]], "site coordinates")
            point = (row[5], *rect[:2])
            found.add(point)
            records.append(dict(point=point, direction=row[10], script=path, script_sha256=digest,
                                create=row[0], ordinal=row[1], slice_sha256=row[4]))
        require(found == expected, "expected control sites")
    return records


def distances(width, height, start, terminal, blocked, allowed):
    """Exhaust the local component, including no continuation past an active portal."""
    require(0 <= start[0] < width and 0 <= start[1] < height and width * height <= 262144,
            "component bounds")
    todo, seen = deque([start]), {start: 0}
    while todo:
        p = todo.popleft()
        for dx, dy in STEPS:
            q = p[0]+dx, p[1]+dy
            if (q in seen or q in blocked or not (0 <= q[0] < width and 0 <= q[1] < height)
                    or not allowed(p, q)):
                continue
            seen[q] = seen[p] + 1
            if q not in terminal:
                todo.append(q)
    return seen


def walk(facade, independent, origin, record, obstacles, slot):
    from tools.stoneage_map_world_chatroom_approach import position, front_cell
    from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision, replay_save
    from tools.stoneage_map_world_regional_access import collision
    from tools.stoneage_map_collision_model import CollisionDecision
    from tools.stoneage_singleplayer_domain import MapPosition

    key, start, scope = origin
    root = facade.continue_game(key)
    require(root == independent.continue_game(key) and root.player_position == MapPosition(*start),
            "arrival storage drift")
    topology = facade.coordinator.topology
    f, x, y = record["point"]
    require(f == start[0], "source floor mismatch")

    def verdict(p, q):
        if q in obstacles:
            return CollisionDecision(False, "held_control_cell")
        return collision(facade.coordinator, p, q)

    result = dict(origin_save=key, origin=start, scope=scope, site=record["point"], attempts=[])
    for distance in (1, 2):
        xy = front_cell(dict(xy=(x, y), direction=record["direction"]), distance)
        goal = MapPosition(f, *xy)
        require(topology.is_valid_position(goal), "approach outside floor")
        if goal in obstacles or topology.active_warp_at(goal) is not None:
            result["attempts"].append(dict(goal=position(goal), status="HELD_CELL"))
            continue
        moves, status, _ = plan_directed_collision(topology, root.player_position, (goal,), verdict, 32768)
        result["attempts"].append(dict(goal=position(goal), status=status))
        if moves is None:
            continue
        end = root
        for p in moves:
            step = facade.move_one_cell(end, destination=p)
            end = step.session
            require(step.resolution.moved and not step.resolution.warp_triggered and p not in obstacles
                    and end.player_position == p and end.world_flags == root.world_flags
                    and end.player_state == root.player_state, "unreproducible site approach")
        require(end.player_position == goal and facade.save_revision(slot) is None, "approach drift or slot reuse")
        replay_save(facade, independent, key, moves, end, slot)
        require(independent.continue_game(key) == root, "overwrote source")
        result.update(status="WALKED", commands=len(moves), destination_save=slot,
                      standing_cell=position(goal), ray_distance=distance, independent_replay_verified=True,
                      independent_disk_reopen_verified=True)
        return result
    result.update(status="NO_FRONT_CELL_VERIFIED")
    return result


def static_checks(facade, records, retained):
    """Check held landings without making any player or granting a condition."""
    from tools.stoneage_map_world_chatroom_approach import front_cell
    from tools.stoneage_singleplayer_domain import MapPosition

    coordinator = facade.coordinator
    topology = coordinator.topology
    gate, = (r for r in retained["regional_access"]["control_approaches"]["sites"]
             if r["script"] == "genout/wpm_10202_31_13")
    require(gate["indexed_target"] == [10204, 2, 6] and gate["numeric_terms"] == [["LV", ">", 29]]
            and gate["parsed_target_match"] and gate["placement_verified"], "10204 held target")
    rows = []
    for f, external in ((10204, set()), (20309, {20304, 20305, 20307, 20308}), (30016, {30008})):
        sites = [r for r in records if r["point"][0] == f]
        excluded = {r["point"][1:] for r in sites}
        m = topology.maps[f]
        portals = {(e.source.x, e.source.y): e.destination.floor_id for e in topology.legacy_warps
                   if e.active and e.source.floor_id == f}
        anchors = {tuple(gate["indexed_target"][1:])} if f == 10204 else {
            (e.destination.x, e.destination.y) for e in topology.legacy_warps
            if e.active and e.time_token is None and e.destination.floor_id == f and e.source.floor_id in external}
        require(anchors and all(topology.is_valid_position(MapPosition(*r["point"])) for r in sites),
                "no analytical anchor or invalid target")
        def allowed(a, b):
            return coordinator.stack.collision_router.routed_step_verdict(
                origin=MapPosition(f, *a), destination=MapPosition(f, *b)).decision.allowed

        def local(p):
            return distances(m.width, m.height, p, portals, excluded, allowed)

        def candidate_cells(site, seen):
            _, x, y = site["point"]
            rays = [front_cell(dict(xy=(x, y), direction=site["direction"]), n) for n in (1, 2)]
            adjacent = [(x+dx, y+dy) for dx, dy in STEPS]
            return {p: seen[p] for p in adjacent + rays if p in seen and p not in portals}

        cache = {}
        def from_control(p):
            if p not in cache:
                cache[p] = local(p)
            return cache[p]

        for start in sorted(anchors):
            seen = local(start)
            checks = []
            for site in sites:
                cells = candidate_cells(site, seen)
                checks.append(dict(point=site["point"], cells=[[*p, n] for p, n in sorted(cells.items())],
                                   minimum_steps=min(cells.values(), default=None)))
            row = dict(origin=(f, *start), geometry=[m.width, m.height], controls=checks,
                       encountered_portals=[[*p, portals[p]] for p in sorted(portals) if p in seen],
                       static_only=True, dynamic_occupancy_verified=False)
            if f == 10204:
                first, second = sorted(sites, key=lambda r: r["point"])
                # Require a directed path in each direction, with the same
                # intermediate point and the same return point as the start.
                cycles = []
                for p, n in candidate_cells(first, seen).items():
                    for q, out in candidate_cells(second, from_control(p)).items():
                        back = from_control(q).get(p)
                        if back is not None:
                            cycles.append((n + out + back, p, q, n, out, back))
                row["shortest_observed_cycle"] = min(cycles) if cycles else None
            rows.append(row)
    return rows


def verify(facade, independent, npc, retained):
    from tools.stoneage_singleplayer_domain import MapPosition

    records = bindings(npc)
    seeds = arrivals(retained)
    blocked = {MapPosition(*r["point"]) for r in records}
    walks = []
    for r in records:
        f = r["point"][0]
        if f in seeds:
            walks.append(walk(facade, independent, seeds[f], r, blocked, f"prereq-{len(walks)}"))
    require(len(walks) == 5, "four issuer sites and one transport reference required")
    return dict(schema="stoneage.map-world.gate-prerequisites.r1", records=records, walks=walks,
                screens=static_checks(facade, records, retained), conditional_transfers=0,
                ticket_issued=False, event_state_changed=False, new_floor_ids=[], new_active_edges=0,
                dialogue_dispatched=False, synthetic_relocation=False)
