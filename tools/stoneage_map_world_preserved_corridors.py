"""Directed corridor checks for the other 51 preserved records. Diagnostics only.

Each first approach starts at a synthetic neighbour. Every later command is
actually replayed, including re-entry after a landing on a portal. Only
unconditional ordinary warps are eligible. No NPC action or gate is dispatched.
"""
import argparse
from collections import Counter, deque
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_mapwarp_frontier import receipt
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST, digest, arguments
from tools.stoneage_map_world_priority_ingress_walk import floor_route, planned_walk
from tools.stoneage_map_world_priority_warpman import key_fields
from tools.stoneage_map_world_r3_probe_stack import FRONTIER_BLOB, probes, probes_with_arguments
from tools.stoneage_map_world_real_start_smoke import STEPS, position_row
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_regional_overlap import matched_rectangles
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets

REPORT = ROOT / "STONEAGE-MAP-WORLD-PRESERVED-CORRIDORS-20261221.json"
ACCESS = ROOT / "STONEAGE-MAP-WORLD-ACCESS-EVIDENCE-CI-20261220.json"
ACCESS_BLOB = "db6a36018fa76bbc7dcdcd2a26527c9c5d924381"


def adjacent(graph, p):
    for dx, dy in STEPS:
        q = MapPosition(p.floor_id, p.x+dx, p.y+dy)
        if graph.is_valid_position(q):
            yield q


def commands(parents, p, last):
    out = [last]
    while parents[p] is not None:
        p, issued = parents[p]
        out.append(issued)
    return tuple(reversed(out))


def ordinary_routes(graph, start, allowed, limit=65536):
    """Shortest positive approaches up to (and including) the first portal."""
    queue = deque([start])
    parents = {start: None}
    routes = {}
    while queue:
        p = queue.popleft()
        for q in adjacent(graph, p):
            edge = graph.active_warp_at(q)
            if edge is not None:
                # A landing is already at q but only a subsequent step onto q triggers.
                if edge.active and edge.time_token is None and q not in routes and allowed(p, q):
                    routes[q] = commands(parents, p, q)
            elif q not in parents and allowed(p, q):
                require(len(parents) < limit, "incomplete local component")
                parents[q] = (p, q)
                queue.append(q)
    return routes


def local_transfer_path(graph, start, target, allowed, limit=65536):
    """One-floor BFS. Store the landing as state, the stepped-on cell as input."""
    require(target != start.floor_id and limit > 0, "external goal and positive bound required")
    queue = deque([start])
    parents = {start: None}
    expanded = 0
    while queue and expanded < limit:
        p = queue.popleft()
        expanded += 1
        for q in adjacent(graph, p):
            edge = graph.active_warp_at(q)
            if edge is not None and (not edge.active or edge.time_token is not None
                                     or edge.destination.floor_id not in (start.floor_id, target)):
                continue
            end = edge.destination if edge else q
            if end in parents or not allowed(p, q):
                continue
            if end.floor_id == target:
                return commands(parents, p, q), expanded, "REACHED"
            parents[end] = (p, q)
            queue.append(end)
    return (), expanded, "LIMIT" if queue else "EXHAUSTED"


def escape(routes, start, terminals):
    """Minimum further transfers in the tested record graph; no floor-level shortcuts."""
    queue = deque([(start, ())])
    seen = {start}
    while queue:
        line, path = queue.popleft()
        if line in terminals:
            return path
        for nxt in sorted(routes[line]):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, path + (nxt,)))
    return None


def walk(facade, current, path):
    graph = facade.coordinator.topology
    for q in path:
        edge = graph.active_warp_at(q)
        require(edge is None or (edge.active and edge.time_token is None), "conditional command")
        step = facade.move_one_cell(current, destination=q)
        require(step.resolution.moved and step.resolution.warp_triggered == (edge is not None)
                and (not edge or step.resolution.encounter_suppressed)
                and step.session.player_position == (edge.destination if edge else q)
                and step.session.player_state == current.player_state
                and step.session.world_flags == current.world_flags, "canonical replay drift")
        current = step.session
    return current


def replay(first, second, session, path):
    end = walk(first, session, path)
    require(end == walk(second, session, path), "independent corridor replay")
    return end


def save(first, second, slot, current):
    first.save_game(slot, current)
    reopened = second.continue_game(slot)
    scene = first.read_viewport(current, radius=0)
    definition = first.coordinator.topology.maps[current.player_position.floor_id]
    require(current == reopened and scene == second.read_viewport(reopened, radius=0)
            and scene.payload.payload_sha256 == definition.provenance.payload_sha256, "disk or payload drift")
    return reopened


def ordinary_neighbor(coord, p):
    for q in adjacent(coord.topology, p):
        if (coord.topology.active_warp_at(q) is None
                and collision(coord, q, p).allowed and collision(coord, p, q).allowed):
            return q
    raise ValueError("no safe bidirectional non-portal neighbour")


def crossings(base, trial, other, rows):
    graph = trial.coordinator.topology
    sources = unique((MapPosition(*r["origin"]), r["line"]) for r in rows)
    source_floors = {p.floor_id for p in sources}
    records, sessions, routes = {}, {}, {}
    cache = {}
    seed = trial.new_game(1)
    for row in rows:
        line = row["line"]
        source, target = MapPosition(*row["origin"]), MapPosition(*row["destination"])
        start = ordinary_neighbor(trial.coordinator, source)
        initial = replace(seed, player_position=start)
        require(walk(base, initial, (source,)).player_position == source, "control already transfers")
        end = replay(trial, other, initial, (source,))
        require(end.player_position == target, "unexpected landing")
        landing = save(trial, other, f"landing-{line}", end)
        sessions[line] = landing
        off = ordinary_neighbor(trial.coordinator, target)
        back = replay(trial, other, landing, (off, target))
        reverse = sources.get(target)
        if reverse is None:
            require(graph.active_warp_at(target) is None and back.player_position == target, "unexpected warp")
            result = "NO_TRIGGER"
        else:
            result = "RECIPROCAL" if back.player_position == source else "OTHER_DESTINATION"
        save(trial, other, f"reentry-{line}", back)
        if target.floor_id not in source_floors:
            cache[target] = {}
        elif target not in cache:
            paths = ordinary_routes(graph, target, lambda p, q: collision(trial.coordinator, p, q).allowed)
            cache[target] = {sources[q]: path for q, path in paths.items() if q in sources}
        routes[line] = cache[target]
        records[line] = dict(line=line, origin=position_row(source), landing=position_row(target),
                             seed=position_row(start), leave=position_row(off), reentry=result,
                             triggered_line=reverse, reentry_position=position_row(back.player_position),
                             next_steps=[[k, len(path)] for k, path in sorted(routes[line].items())])
    return records, sessions, routes


def onward(trial, other, records, sessions, routes):
    source_ids = {r["origin"][0] for r in records.values()}
    terminals = {i for i, r in records.items() if r["landing"][0] not in source_ids}
    exits = {}
    for line, record in records.items():
        for nxt, path in routes[line].items():
            require(replay(trial, other, sessions[line], path) == sessions[nxt], "continuation mismatch")
        chain = escape(routes, line, terminals)
        require(chain is not None, "closed corridor")
        current = sessions[line]
        steps = []
        at = line
        for nxt in chain:
            path = routes[at][nxt]
            current = replay(trial, other, current, path)
            require(current == sessions[nxt], "intermediate session changed")
            steps.extend(path)
            at = nxt
        terminal = current.player_position.floor_id
        require(exits.setdefault(terminal, current) == current, "different terminal landing or state")
        save(trial, other, f"exit-{line}", current)
        record.update(further_lines=list(chain), further_commands=len(steps), terminal=terminal)
    return exits


def revisit_blocked(base):
    attempts = receipt("BLOCKED-ORDINARY-FRONTIER-CI-20261220")["attempts"]
    targets = {r["origin_floor"]: r["target_floor"] for r in attempts}
    anchors = json.loads(pinned(ACCESS, ACCESS_BLOB))["gate_walk"]["rows"]
    require(targets == {811: 800, 851: 840, 20301: 20302} and len(anchors) == 7, "ordinary control set")
    out = []
    for row in anchors:
        p = MapPosition(*row["origin"])
        target = targets[p.floor_id]
        path, expanded, status = local_transfer_path(
            base.coordinator.topology, p, target, lambda a, b: collision(base.coordinator, a, b).allowed)
        require(not path and status == "EXHAUSTED", "ordinary control changed")
        out.append(dict(origin=position_row(p), target=target, expanded=expanded, outcome=status))
    return out


def approach_117(args, base, independent, start):
    """Follow the placement and script, without guessing the meaning of FREE or MONEY."""
    from tools.stoneage_shadowed_branch_fresh_start_dialogue_warp_bridge_probe import _collect_dialogue_warps
    graph = base.coordinator.topology
    require(not any(e.active and e.time_token is None and e.source.floor_id == 117
                    for e in graph.legacy_warps), "new ordinary departure")
    create = args.npc_dir / "genout/manmoshall.create"
    ref = "genout/wpm_117_6_5"
    script = args.npc_dir / ref
    matches = matched_rectangles(iter_blocks(create), _template_functionsets(args.npc_dir), 117, ref)
    require(matches == [(18, (6, 5, 6, 5))], "117 source")
    data = merge_file(script)
    fields = key_fields(data)
    edges, *_ = _collect_dialogue_warps(args.npc_dir)
    edge, = [e for e in edges if e.source_floor == 117]
    target = MapPosition(edge.destination_floor, edge.destination_x, edge.destination_y)
    require(edge.kind == "WarpMan" and edge.source_rect == matches[0][1] and edge.argument_data == data
            and target == MapPosition(110, 23, 27) and graph.is_valid_position(target)
            and fields[b"warp"] == [b"110,23,27"] and fields[b"free"] == [b""]
            and fields[b"money"] == [b"1"], "117 script fields or collector")
    end, path, expanded, status, _ = planned_walk(base, start, rect=(5, 4, 7, 6), limit=65536)
    require(status == "REACHED_SOURCE_RECT" and end == walk(independent, start, path)
            and not any((p.x, p.y) in {(6, 5), (234, 12), (234, 14)} for p in path),
            "117 approach crossed a placement")
    p = end.player_position
    if abs(p.x-6) + abs(p.y-5) == 2:
        for q in (MapPosition(117, 6, p.y), MapPosition(117, p.x, 5)):
            if collision(base.coordinator, p, q).allowed:
                end = replay(base, independent, end, (q,))
                path = tuple(path) + (q,)
                break
    p = end.player_position
    require(max(abs(p.x-6), abs(p.y-5)) == 1 and p.floor_id == 117, "expected adjacent position")
    save(base, independent, "near-117", end)
    return dict(create_sha256=sha256(create.read_bytes()).hexdigest(), create_ordinal_zero_based=18,
                script_sha256=sha256(script.read_bytes()).hexdigest(), placement=[117, 6, 5],
                script_target=position_row(target), empty_free_field=True, money_literal=1,
                ordinary_departures=0, commands=len(path), expanded=expanded,
                command_sha256=digest([position_row(q) for q in path]), adjacent=position_row(p),
                independent_replay=True, disk_reopened=True, dialogue_dispatched=False,
                predicate_evaluated=False, charged=False, target_reached=False)


def follow(base, independent, start, target, *, record_path=None):
    graph = base.coordinator.topology
    origin = start.player_position.floor_id
    route = floor_route(graph, origin, target)
    require(route, "no baseline route to trial goal")
    current = start
    commands_used = []
    legs = []
    for hop in route:
        end, path, expanded, status, _ = planned_walk(base, current, target_floor=hop)
        row = dict(origin=current.player_position.floor_id, target=hop, planner_status=status,
                   planner_expanded=expanded)
        if status == "DIRECTED_FRONTIER_EXHAUSTED":
            path, count, outcome = local_transfer_path(
                graph, current.player_position, hop, lambda p, q: collision(base.coordinator, p, q).allowed)
            require(outcome == "REACHED", "unresolved local transfer")
            end = walk(base, current, path)
            row.update(transfer_search_expanded=count)
        else:
            require(status == "REACHED", "baseline search failed")
        require(path and end.player_position.floor_id == hop and walk(independent, current, path) == end,
                "independent leg replay")
        row.update(commands=len(path), local_transfers=sum(graph.active_warp_at(q) is not None for q in path[:-1]))
        legs.append(row)
        commands_used.extend(path)
        current = save(base, independent, f"leg-{origin}-{hop}", end)
    if record_path is not None:
        record_path(tuple(commands_used))
    return dict(start=position_row(start.player_position), end=position_row(current.player_position),
                commands=len(commands_used), command_sha256=digest([position_row(q) for q in commands_used]),
                legs=legs)


def beyond(args, records, exits):
    """Reopen the test slots twice on the unchanged 826-floor graph."""
    base, independent = make_facade(args), make_facade(args)
    require(len(base.coordinator.topology.maps) == 826 and len(exits) == 4, "baseline or exits")
    paths = []
    for terminal, expected in sorted(exits.items()):
        slots = [f"exit-{i}" for i, row in records.items() if row["terminal"] == terminal]
        for slot in slots:
            require(base.continue_game(slot) == independent.continue_game(slot) == expected, "baseline reopen")
        start = base.continue_game(slots[0])
        if terminal == 117:
            gate = approach_117(args, base, independent, start)
        else:
            paths.append(follow(base, independent, start, {1000: 1006, 5106: 300, 30016: 300}[terminal]))
    return dict(baseline_floors=826, reopened_slots=len(records), unique_terminal_positions=len(exits),
                continuations=paths, approach_117=gate, previous_ordinary_controls=revisit_blocked(base))


def run_with_arguments(args, tmp, *, runtime_sha256):
    args, rows, base, trial, other = probes_with_arguments(args, tmp)
    group = [r for r in rows if r["destination"][0] != 817]
    require(len(group) == 51, "corridor count")
    records, sessions, routes = crossings(base, trial, other, group)
    exits = onward(trial, other, records, sessions, routes)
    tail = beyond(args, records, exits)
    require(len(base.coordinator.topology.legacy_warps) == 2724
            and all(base.coordinator.topology.active_warp_at(MapPosition(*r["origin"])) is None
                    for r in rows), "control mutated")
    return dict(schema="stoneage.map-world.preserved-corridors.r1", runtime_sha256=runtime_sha256,
                frontier_blob=FRONTIER_BLOB, isolated_floors=1067, test_only_edges=len(rows),
                tested=len(records), rows=list(records.values()), onward=tail,
                distinct_landings=len({s.player_position for s in sessions.values()}),
                same_floor=sum(r["origin"][0] == r["destination"][0] for r in group),
                reentries=dict(Counter(r["reentry"] for r in records.values())),
                continuation_replays=sum(map(len, routes.values())),
                terminal_counts=dict(Counter(str(r["terminal"]) for r in records.values())),
                independent_replay=True, temporary_saves_only=True, synthetic_test_origins=True,
                birth_route_verified=False, official_deployment_verified=False,
                native_collision_verified=False, historical_encounters_verified=False,
                production_topology_changed=False, new_active_edges=0, actual_arrivals=[])


def run(runtime):
    with TemporaryDirectory(prefix="preserved-51-") as folder:
        tmp=Path(folder)
        return run_with_arguments(arguments(runtime,tmp/"trial"),tmp,runtime_sha256=INPUT_DIGEST)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    result = run(options.runtime)
    if options.check:
        require(result == json.loads(REPORT.read_bytes()), "corridor regression")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
