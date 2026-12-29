"""Isolated courier room walks from the four M-door destination fixtures.

Only the initial indoor position is supplied. The two independent walks in
each room prove adjacency to indexed script sites and an ordinary exit.
They do not prove a timed entrance, NPC presence, interaction or delivery.
"""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_quest_courier_approach import (
    ROOT, distance, geometry, geometry_rows, near, placements, point, require,
)
from tools.stoneage_quest_courier_reference import INDEX, contract
from tools.stoneage_quest_courier_runtime import _issuers
from tools.stoneage_singleplayer_domain import MapPosition


def room_sites(graph, floor, roles):
    sites = {}
    for role, rows in roles.items():
        matches = [MapPosition(floor, r["x"], r["y"]) for r in rows.values() if r["floor"] == floor]
        require(len(matches) == 1 and graph.is_valid_position(matches[0]),
                "missing or ambiguous courier room site")
        sites[role] = matches[0]
    require(len(set(sites.values())) == 2, "overlapping courier room sites")
    return sites


def checked_room_paths(graph, landing, site, blocked, approach, back):
    """Check the actual command cells, even if another exit leads to the same exterior."""
    require(approach and back and back[-1] == landing and near(approach[-1], site),
            "wrong courier stop or exit")
    current = landing
    for step in (*approach, *back[:-1]):
        require(near(current, step) and graph.is_valid_position(step)
                and step != landing and step not in blocked and graph.active_warp_at(step) is None,
                "invalid room step, occupied site or other exit")
        current = step
    require(near(current, landing), "skipped return step")


def room_paths(coordinator, landing, site, blocked):
    graph = coordinator.topology

    def verdict(p, q):
        if p in blocked or q in blocked:
            return CollisionDecision(False, "excluded room site or exit")
        return collision(coordinator, p, q)

    goals = {MapPosition(site.floor_id, site.x + dx, site.y + dy)
             for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy}
    goals = {p for p in goals if p not in blocked and graph.is_valid_position(p)
             and graph.active_warp_at(p) is None}
    while goals:
        approach, _, _ = plan_directed_collision(graph, landing, goals, verdict, 2048)
        if not approach:
            break
        stop = approach[-1]
        require(stop in goals, "wrong planned room stop")
        # A legal approach need not be reversible. Plan the return separately.
        back, _, _ = plan_directed_collision(graph, stop, (landing,), verdict, 2048)
        if back:
            checked_room_paths(graph, landing, site, blocked, approach, back)
            return approach, back
        goals.remove(stop)
    raise ValueError(f"room round trip not witnessed on {landing.floor_id}")


def _rooms(graph, *, only=None):
    roles = dict(issuer=_issuers(), recipient=contract(ROOT / "research/recovered" / INDEX)[0])
    rows = geometry_rows(geometry())
    for ordinal, _, gate, _, _ in placements():
        if only is not None and ordinal != only:
            continue
        landing, exterior = MapPosition(*gate["target"]), MapPosition(*gate["source"])
        room = [r for r in rows if r["source"][0] == landing.floor_id]
        exits = [r for r in room if r["source"] == gate["target"]]
        edge = graph.active_warp_at(landing)
        require(len(exits) == 1 and not exits[0]["timed"] and exits[0]["target"] == gate["source"]
                and edge is not None and edge.active and edge.time_token is None
                and edge.source == landing and edge.destination == exterior
                and graph.active_warp_at(exterior) is None, "unexpected M-door reverse exit")
        sites = room_sites(graph, landing.floor_id, roles)
        portals = {MapPosition(*r["source"]) for r in room}
        require(portals.isdisjoint(sites.values()), "courier site on portal")
        blocked = (portals - {landing}) | set(sites.values())
        yield ordinal, gate["placement"], exits[0]["placement"], landing, exterior, sites, blocked


def plan_room(coordinator, ordinal, role):
    """Return (landing, site, exterior, approach, back) without creating or moving a session."""
    require(type(ordinal) is int and ordinal in range(1, 5)
            and role in ("issuer", "recipient"), "invalid courier room or role")
    room, = _rooms(coordinator.topology, only=ordinal)
    _, _, _, landing, exterior, sites, blocked = room
    site = sites[role]
    approach, back = room_paths(coordinator, landing, site, blocked)
    return landing, site, exterior, approach, back


def verify_rooms(facade, workspace):
    """Use a disposable facade. Reopen each role's walk from one snapshot per hometown."""
    store = facade.coordinator.persistence
    require(isinstance(workspace, TemporaryDirectory)
            and isinstance(store, LocalFilesystemPersistenceStore)
            and store.root == Path(workspace.name).resolve(strict=True),
            "a private temporary save directory is required")
    graph = facade.coordinator.topology
    require(len(graph.maps) == 1067, "courier rooms require full desktop stack")
    reports = []
    snapshots = {}

    def save(key, session):
        require(facade.save_revision(key) is None, "existing room slot")
        scene = facade.read_viewport(session, radius=1)
        facade.save_game(key, session)
        revision = facade.save_revision(key)
        require(revision is not None, "missing room checkpoint")
        snapshots[key] = session, scene, revision

    def reopen(key):
        expected, scene, revision = snapshots[key]
        state = facade.continue_game(key)
        require(state == expected and facade.read_viewport(state, radius=1) == scene
                and facade.save_revision(key) == revision, "room checkpoint drift")
        return state

    for ordinal, placement, exit_placement, landing, exterior, sites, blocked in _rooms(graph):
        birth = facade.new_game(ordinal)
        require(birth.hometown_ordinal == ordinal and birth.player_position.floor_id == ordinal*1000+6
                and birth.player_state.character.fields["gold"] == 10_000_000, "different starting profile")
        origin = f"courier-room-{ordinal}-origin"
        save(origin, replace(birth, player_position=landing))
        for role, site in sites.items():
            key = f"courier-room-{ordinal}-{role}"
            start = reopen(origin)
            approach, back = room_paths(facade.coordinator, landing, site, blocked)
            stop = walk(facade, start, approach)
            require(stop.player_position == approach[-1], "unexpected room stop")
            save(key + "-near", stop)
            outside = walk(facade, reopen(key + "-near"), back)
            require(outside.player_position == exterior and outside.hometown_ordinal == ordinal
                    and outside.player_state == birth.player_state and outside.world_flags == birth.world_flags,
                    "unexpected room return or progress change")
            save(key + "-outside", outside)
            end = reopen(key + "-outside")
            replay = walk(facade, reopen(origin), approach)
            require(replay == stop and walk(facade, replay, back) == end, "room replay drift")
            reports.append(dict(hometown=ordinal, role=role, placement=placement,
                                exit_placement=exit_placement, landing=point(landing),
                                site=point(site), stop=point(stop.player_position),
                                radius=distance(stop.player_position, site), approach_steps=len(approach),
                                return_steps=len(back), exterior=point(exterior),
                                save_reloads=4, replayed=True))
    require(len(reports) == 8 and all(facade.save_revision(k) == v[2] for k, v in snapshots.items()),
            "incomplete walks or altered room snapshots")
    return dict(rows=reports, position_substitutions=4, timed_entries=0,
                npc_presence_verified=False, npc_interactions=0, full_routes=0)
