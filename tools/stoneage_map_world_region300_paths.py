"""Directed search for a continuous diagnostic walk, without changing runtime rules.

A command steps onto a source cell. Only its landing becomes the next state.
A source under a landing requires leaving and then stepping back onto it.
"""
from collections import defaultdict, deque
from dataclasses import dataclass

from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_map_world_preserved_corridors import adjacent, commands
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_regional_access import neighbors


@dataclass(frozen=True)
class Component:
    positions: frozenset
    triggers: frozenset
    floor_ids: frozenset


def next_cell(graph, command, forbidden):
    if command in forbidden:
        return None
    edge = graph.active_warp_at(command)
    if edge is None:
        return command
    if not edge.active or edge.time_token is not None or edge.destination in forbidden:
        return None
    return edge.destination


def explore(graph, start, region, terminal, forbidden, allowed):
    """Exhaust a finite set of floors; an external terminal has no successors."""
    require(start.floor_id in region and terminal.floor_id not in region
            and start not in forbidden and terminal not in forbidden, "invalid component boundary")
    queue = deque([start])
    seen, triggers = {start}, set()
    while queue:
        p = queue.popleft()
        if p == terminal:
            continue
        for cmd in adjacent(graph, p):
            q = next_cell(graph, cmd, forbidden)
            if q is None or (q in seen and (graph.active_warp_at(cmd) is None or cmd in triggers)):
                continue
            if not allowed(p, cmd):
                continue
            require(q.floor_id in region or q == terminal, "unreviewed regional egress")
            if graph.active_warp_at(cmd) is not None:
                triggers.add(cmd)
            if q not in seen:
                seen.add(q)
                queue.append(q)
    return Component(frozenset(seen), frozenset(triggers),
                     frozenset(p.floor_id for p in seen if p != terminal))


def reversible(graph, component, terminal, allowed):
    """Use the forward collision predicate even during reverse traversal."""
    require(terminal in component.positions, "no verified path to exit")
    incoming = defaultdict(list)
    for source in sorted(component.triggers, key=position_row):
        incoming[graph.active_warp_at(source).destination].append(source)
    queue = deque([terminal])
    seen = {terminal}
    while queue:
        q = queue.popleft()
        # Stepping on a portal leaves its tile. Only a warp landing can put us there.
        ordinary = [q] if q != terminal and graph.active_warp_at(q) is None else []
        for cmd in incoming[q] + ordinary:
            for p in adjacent(graph, cmd):
                if p in component.positions and p not in seen and allowed(p, cmd):
                    seen.add(p)
                    queue.append(p)
    return seen


def next_leg(graph, start, destinations, floors, permitted, terminal, forbidden, allowed):
    """Plan to the nearest pending stop. Do not leave the region prematurely."""
    queue = deque([start])
    parents = {start: None}
    while queue:
        p = queue.popleft()
        for cmd in adjacent(graph, p):
            q = next_cell(graph, cmd, forbidden)
            if q is None or q in parents or q not in permitted or not allowed(p, cmd):
                continue
            if q in destinations or q.floor_id in floors:
                return commands(parents, p, cmd), q
            if q != terminal:
                parents[q] = (p, cmd)
                queue.append(q)
    raise ValueError("no continuous walk to remaining stops")


def itinerary(graph, start, terminal, component, forbidden, allowed):
    """Visit every reachable floor and accessible cardinal approach in one walk.

    This greedy order is deterministic. If the current location cannot reach
    the rest, fail instead of resuming from another branch of a save tree.
    """
    permitted = reversible(graph, component, terminal, allowed)
    require(permitted == component.positions, "some positions lack a return path")
    sites = {gate: neighbors(graph, gate, forbidden) & permitted for gate in forbidden}
    pending = {g: choices for g, choices in sites.items() if choices}
    remaining = set(component.floor_ids)
    current = start
    segments = []
    while current != terminal:
        remaining.discard(current.floor_id)
        for g in list(pending):
            if current in pending[g]:
                del pending[g]
        goals = set().union(*pending.values()) if pending or remaining else {terminal}
        path, current = next_leg(graph, current, goals, remaining, permitted, terminal, forbidden, allowed)
        segments.append((path, current))
    require(not remaining and not pending, "incomplete itinerary")
    return segments, sites
