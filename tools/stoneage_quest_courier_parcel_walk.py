"""A parcel carried from an isolated indoor landing to the other village's gate.

Use the disposable indoor snapshot created by the room walk. Never place
an actor next to an NPC, bypass a timed entrance, change an initial balance,
silently inject the requested item or claim successful delivery.
"""
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_regional_access import collision
from tools.stoneage_map_world_timed_warp_inventory import geometry_rows
from tools.stoneage_quest_courier_approach import geometry, near, placements, point, require
from tools.stoneage_quest_courier_cross_walk import links, walk_between
from tools.stoneage_quest_courier_grant import quote, receive
from tools.stoneage_quest_courier_journal import entries
from tools.stoneage_quest_courier_room_walk import plan_room
from tools.stoneage_singleplayer_domain import MapPosition


def egress(coordinator, door, excluded):
    """Step off an ordinary outbound landing, never onto another door."""
    graph = coordinator.topology
    require(door in excluded and graph.active_warp_at(door) is None, "changed door activation")
    for dx, dy in ((0, -1), (-1, 0), (0, 1), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        q = MapPosition(door.floor_id, door.x+dx, door.y+dy)
        if (q not in excluded and graph.is_valid_position(q) and graph.active_warp_at(q) is None
                and collision(coordinator, door, q).allowed):
            return q
    raise ValueError("no verified step off the exit landing")


def check_parcel(pack, state, destination):
    held = [r for r in entries(pack, state) if r.carried]
    require(len(held) == 1 and held[0].recipient == destination and held[0].stage == 4
            and not held[0].completed and not held[0].accepted and held[0].status == "石币超限",
            "parcel history or receiver drift")


def verify_parcels(facade, workspace, pack, issue):
    store = facade.coordinator.persistence
    require(isinstance(workspace, TemporaryDirectory)
            and isinstance(store, LocalFilesystemPersistenceStore)
            and store.root == Path(workspace.name).resolve(strict=True),
            "a private temporary save directory is required")
    physical = geometry_rows(geometry())
    gates = {i: (MapPosition(*g["source"]), excluded) for i, _, g, _, excluded in placements()}
    rows = []
    for i, j in sorted(links().items()):
        origin = f"courier-room-{i}-origin"
        parcel_key, arrival_key = f"carried-{i}-issued", f"carried-{i}-arrival"
        revision = facade.save_revision(origin)
        require(revision is not None and all(facade.save_revision(k) is None for k in (parcel_key, arrival_key)),
                "missing indoor snapshot or occupied parcel slot")
        birth = facade.continue_game(origin)
        landing, site, door, approach, back = plan_room(facade.coordinator, i, "issuer")
        require(birth.hometown_ordinal == i and birth.player_position == landing
                and birth.player_state.character.fields["gold"] == 10_000_000
                and not birth.player_state.inventory and not birth.world_flags,
                "unexpected indoor fixture")
        reached = walk(facade, birth, approach)
        require(near(reached.player_position, site), "walked to wrong issuer")
        keys = [key for key, r in pack.quest_grants.items()
                if (r["floor"], r["x"], r["y"]) == (site.floor_id, site.x, site.y)]
        require(len(keys) == 1, "ambiguous issuer")
        key = keys[0]
        expected = quote(pack, key, reached, {key})
        require(expected is not None and expected.status == "available"
                and expected.destination[0] == j*1000+11, "unavailable parcel")
        raw = encode_local_runtime_session(reached)
        changed, reason = receive(pack, key, reached, {key}, confirmed=True, expected=expected)
        require(reason == "received" and changed is not reached, "missing reference transaction")
        issued = issue(key, site, reached)
        require(issued == changed and encode_local_runtime_session(reached) == raw
                and issued.player_position == reached.player_position and not issued.world_flags
                and issued.player_state.character == birth.player_state.character,
                "issuer result differs from isolated transaction")
        facade.save_game(parcel_key, issued)
        saved = facade.save_revision(parcel_key)
        loaded = facade.continue_game(parcel_key)
        require(saved is not None and loaded == issued, "issued parcel reload")
        check_parcel(pack, loaded, expected.destination)
        outside = walk(facade, loaded, back)
        require(outside.player_position == door == gates[i][0], "different issuer exterior")
        departure = egress(facade.coordinator, door, gates[i][1])
        depart = walk(facade, outside, (departure,))
        arrived, via, legs = walk_between(facade, depart, i, *gates[j], physical)
        require(arrived.player_state == loaded.player_state and not arrived.world_flags
                and near(arrived.player_position, gates[j][0]), "changed bag or premature delivery")
        facade.save_game(arrival_key, arrived)
        end_revision = facade.save_revision(arrival_key)
        end = facade.continue_game(arrival_key)
        require(end_revision is not None and end == arrived, "different carried arrival")
        check_parcel(pack, end, expected.destination)
        reopened = facade.continue_game(parcel_key)
        commands = (*back, departure, *legs[0], *legs[1], *legs[2])
        require(reopened == loaded and walk(facade, reopened, commands) == end
                and all(facade.save_revision(k) == rev for k, rev in
                        ((origin, revision), (parcel_key, saved), (arrival_key, end_revision))),
                "parcel walk or checkpoint drift")
        rows.append(dict(hometown=i, target=j, via=via, item=expected.item,
                         approach_steps=len(approach), carried_steps=len(commands),
                         stop=point(end.player_position), save_reloads=4, replayed=True))
    return dict(rows=rows, indoor_fixture_origins=4, timed_entries=0, receiver_interactions=0,
                parcels_preserved=4, deliveries=0, full_routes=0)
