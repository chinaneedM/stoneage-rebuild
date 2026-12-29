"""Visit the two event 1 speakers and return home, without accepting a task.

Both routes keep the original fresh actor and wallet. Each next walk departs
from the preceding save readback. Only the existing parameter viewer is used.
"""
from itertools import pairwise

from tools import stoneage_quest_two_station_walk as shared
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_courier_approach import point, require
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_exchange_runtime import CONTRACT
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_singleplayer_domain import MapPosition


from tools.stoneage_quest_one_runtime import CREATE, STANDS, SPEAKERS, SECTIONS, stations

STARTS = {3: (3006, 21, 16), 4: (4006, 14, 20)}
# Birth 3/4 and station 1/2 are distinct nodes. The field gates differ by direction.
ROUTES = {
    (3, 1): (4257, 1071, 1105, 4340),
    (4, 1): (4303, 1089, 1105, 4340),
    (1, 2): (4341, 1109, 1768, 1772, 1776, 1780, 1782),
    (2, 1): (1783, 1781, 1777, 1773, 1769, 1105, 4340),
    (1, 3): (4341, 1109, 1067, 4256),
    (1, 4): (4341, 1109, 1087, 4302),
}


def approach(facade, state, number):
    """Target station 1, station 2 or the actor's own numbered birth point."""
    home = state.hometown_ordinal
    require(type(home) is int and home in STARTS and type(number) is int and number in (1, 2, home),
            "unknown event 1 direction")
    places = {home: STARTS[home], **{n: pos for n, (pos, _) in STANDS.items()}}
    origin = next((n for n, pos in places.items() if state.player_position == MapPosition(*pos)), None)
    require((origin, number) in ROUTES, "wrong event 1 departure")
    return shared.walk_route(facade, state, ROUTES[origin, number], places[number], SPEAKERS.values())


def verify(app, facade, pack, workspace):
    _disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack and len(facade.coordinator.topology.maps) == 1067
            and pack.quest_runtime_enabled is True and pack.quest_exchange_transactions is not None,
            "event 1 requires the isolated combined desktop")
    sites = stations()
    revisions = {SAVE_KEY: facade.save_revision(SAVE_KEY)}
    rows, returns = [], []
    for home in (3, 4):
        state = birth = facade.new_game(home)
        fields = state.player_state.character.fields
        require(state.hometown_ordinal == home and state.player_position == MapPosition(*STARTS[home])
                and state.contract_id == CONTRACT and state.world_profile == "recovered25"
                and not state.player_state.inventory and not state.world_flags
                and fields["gold"] == 10_000_000 and fields["level"] == 1, "different event 1 birth")
        original = encode(birth)
        order = (home, 1, 2, 1, home)
        for index, (origin, number) in enumerate(pairwise(order)):
            at, lengths = approach(facade, state, number)
            if number in sites:
                shared._visit(app, facade, pack, at, number, sites[number],
                              stands=STANDS, sections=SECTIONS[number])
            slot = f"quest-one-station-{home}-{index}"
            _disposable_only(app, facade, workspace)
            state = readback(facade, slot, at)
            revisions[slot] = facade.save_revision(slot)
            if number in sites:
                shared._visit(app, facade, pack, state, number, sites[number],
                              stands=STANDS, sections=SECTIONS[number])
            require(revisions[slot] is not None and encode(birth) == original
                    and all(facade.save_revision(k) == v for k, v in revisions.items()),
                    "event 1 birth or saved state drift")
            row = dict(birth=home, stop=point(state.player_position),
                       placements=list(ROUTES[origin, number]), steps=lengths)
            if number in sites:
                rows.append(dict(row, station=number))
            else:
                require(encode(state) == original, "event 1 walk did not restore the original birth")
                returns.append(row)
    return dict(rows=rows, returns=returns, reference_views=2*len(rows), save_reloads=len(revisions)-1,
                position_substitutions=0, actor_changes=0, timed_entries=0, requests=0, deliveries=0)
