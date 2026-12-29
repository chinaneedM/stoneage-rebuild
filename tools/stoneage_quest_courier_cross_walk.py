"""Outdoor-only connection between courier gates, with real save readbacks.

Start from a witnessed exterior save. The actor never enters the issuer's
room, receives a parcel or crosses a timed gate. No user-selected save key.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision
from tools.stoneage_map_world_timed_warp_inventory import geometry_rows
from tools.stoneage_runtime_dynamic_occupancy import resolve_runtime_collision_with_occupancy
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_quest_courier_approach import (
    ROOT, geometry, placements, near, point, require, outdoor_path,
)
from tools.stoneage_quest_courier_grant import _recipient
from tools.stoneage_quest_courier_reference import INDEX, contract
from tools.stoneage_quest_courier_runtime import _issuers


def links():
    receivers, _ = contract(ROOT / "research/recovered" / INDEX)
    pack = SimpleNamespace(quest_references=receivers)
    rooms = {gate["target"][0]: n for n, _, gate, _, _ in placements()}
    pairs = {}
    for row in _issuers().values():
        target = _recipient(pack, row["item"])
        require(target is not None, "unmatched parcel")
        pairs[rooms[row["floor"]]] = rooms[target[0]["floor"]]
    require(pairs == {1: 2, 2: 1, 3: 4, 4: 3}, "unexpected courier room pairing")
    return pairs


def leg(facade, state, target, geometry_index):
    c = facade.coordinator
    graph = c.topology
    origin = state.player_position
    require(origin.floor_id != target, "a crossing must change floors")
    forbidden = {MapPosition(*r["source"]) for r in geometry_index
                 if r["source"][0] == origin.floor_id}
    ordinary = {(MapPosition(*r["source"]), MapPosition(*r["target"])) for r in geometry_index
                if r["source"][0] == origin.floor_id and r["target"][0] == target and not r["timed"]}
    timed = {MapPosition(*r["source"]) for r in geometry_index if r["timed"]}
    goals = {src for src, dst in ordinary
             if src != origin and src not in timed and dst not in timed
             and (edge := graph.active_warp_at(src)) is not None and edge.active
             and edge.time_token is None and edge.destination == dst}
    require(goals and origin not in timed, "missing ordinary inter-village crossing")

    def verdict(p, q):
        if (p in forbidden and p != origin) or (q in forbidden and q not in goals):
            return CollisionDecision(False, "other entrance")
        return resolve_runtime_collision_with_occupancy(
            router=c.stack.collision_router, origin=p, destination=q,
            destination_occupants=c.occupancy_registry.query(q).occupants).decision

    commands, status, _ = plan_directed_collision(graph, origin, goals, verdict, 98304)
    require(commands and commands[-1] in goals, f"unwitnessed {origin.floor_id} to {target}: {status}")
    here = origin
    for q in commands[:-1]:
        require(near(here, q) and q not in forbidden and graph.active_warp_at(q) is None,
                "intervening warp or skipped cell")
        here = q
    require(near(here, commands[-1]), "invalid portal approach")
    after = walk(facade, state, commands)
    require(after.player_position.floor_id == target and after.player_position not in timed,
            "incorrect arrival")
    return after, commands


def walk_between(facade, start, i, destination, excluded, physical):
    field = 100 if i in (1, 2) else 200
    first, field_steps = leg(facade, start, field, physical)
    second, next_steps = leg(facade, first, destination.floor_id, physical)
    end, last = outdoor_path(facade, second.player_position, destination, excluded)
    arrived = walk(facade, second, last)
    require(arrived.player_position == end and arrived.player_state == start.player_state
            and arrived.world_flags == start.world_flags, "unexpected crossing changes")
    return arrived, field, (field_steps, next_steps, last)


def cross(facade, workspace, exterior):
    store = facade.coordinator.persistence
    require(isinstance(workspace, TemporaryDirectory)
            and isinstance(store, LocalFilesystemPersistenceStore)
            and store.root == Path(workspace.name).resolve(strict=True),
            "private disposable save directory required")
    require(len(facade.coordinator.topology.maps) == 1067 and len(exterior["rows"]) == 4
            and exterior["position_substitutions"] == exterior["timed_entries"] == 0,
            "birth exterior witnesses required")
    locations = {i: (MapPosition(*r["source"]), forbidden) for i, _, r, _, forbidden in placements()}
    physical = geometry_rows(geometry())
    rows = []
    for i, j in sorted(links().items()):
        old = f"courier-approach-{i}-outside"
        new = f"courier-crossing-{i}-{j}"
        old_revision = facade.save_revision(old)
        require(old_revision is not None and facade.save_revision(new) is None,
                "missing or occupied crossing slot")
        start = facade.continue_game(old)
        source = locations[i][0]
        destination, excluded = locations[j]
        record = exterior["rows"][i-1]
        require(start.hometown_ordinal == record["hometown"] == i
                and record["stop"] == point(start.player_position) and record["replayed"] is True
                and near(start.player_position, source) and start.player_position not in locations[i][1],
                "different exterior checkpoint")
        arrived, field, segments = walk_between(facade, start, i, destination, excluded, physical)
        end = arrived.player_position
        field_steps, next_steps, last = segments
        facade.save_game(new, arrived)
        revision = facade.save_revision(new)
        require(revision is not None and facade.continue_game(new) == arrived,
                "different destination save")
        loaded = facade.continue_game(old)
        require(start == loaded and walk(facade, loaded, (*field_steps, *next_steps, *last)) == arrived
                and facade.save_revision(old) == old_revision and facade.save_revision(new) == revision,
                "different inter-village replay")
        rows.append(dict(hometown=i, target=j, via=field, start=point(start.player_position), stop=point(end),
                         steps=[len(field_steps), len(next_steps), len(last)], ordinary_exits=2,
                         save_reloads=3, replayed=True))
    return dict(rows=rows, timed_entries=0, position_substitutions=0, parcels=0, full_deliveries=0)
