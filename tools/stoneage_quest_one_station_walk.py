"""Visit the two event 1 speakers and return home, without accepting a task.

Both routes keep the original fresh actor and wallet. Each next walk departs
from the preceding save readback. Only the existing parameter viewer is used.
"""
from itertools import pairwise

from tools import stoneage_quest_two_station_walk as shared
from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_character_npc_world_census import indexed, read
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import DIRECTIONS, SAVE_KEY
from tools.stoneage_quest_courier_approach import point, require
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_exchange_runtime import CONTRACT, NPC, Site
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_singleplayer_domain import MapPosition


CREATE = "jaruga/event/event.create"
STARTS = {3: (3006, 21, 16), 4: (4006, 14, 20)}
STANDS = {1: ((3110, 15, 15), "e"), 2: ((20105, 15, 20), "e")}
SPEAKERS = {1: (3110, 16, 15), 2: (20105, 16, 20)}
SECTIONS = {
    1: ((1, "ACCEPT", 4), (2, "REQUEST", 16), (3, "MESSAGE", 27)),
    2: ((1, "MESSAGE", 5), (2, "MESSAGE", 11), (3, "ACCEPT", 18), (4, "ACCEPT", 29)),
}
# Birth 3/4 and station 1/2 are distinct nodes. The field gates differ by direction.
ROUTES = {
    (3, 1): (4257, 1071, 1105, 4340),
    (4, 1): (4303, 1089, 1105, 4340),
    (1, 2): (4341, 1109, 1768, 1772, 1776, 1780, 1782),
    (2, 1): (1783, 1781, 1777, 1773, 1769, 1105, 4340),
    (1, 3): (4341, 1109, 1067, 4256),
    (1, 4): (4341, 1109, 1087, 4302),
}


def stations():
    """Match the exact CREATE and the original ordered script sections."""
    source = read(NPC)
    actors = indexed(source["create_rows"])
    create_sha, = [r[2] for r in source["source_files"] if r[0] == CREATE]
    catalogue = frozen_catalogue()
    sites = {}
    for number, graphic, events in ((1, 16065, [1, 1, -1]), (2, 16024, [-1]*4)):
        key = CREATE, number-1
        actor = actors[key]
        script = f"jaruga/event/event01_{number}"
        link, = [r for r in catalogue["source_creation_references"] if r["original_script_path"] == script]
        blocks = [b for b in catalogue["source_event_blocks"] if b["script_path"] == script]
        floor, x, y = SPEAKERS[number]
        (f, sx, sy), pose = STANDS[number]
        require((link["create_source_path"], link["create_brace_ordinal"]) == key
                and link["create_source_sha"] == create_sha and link["floorid"] == f == floor
                and link["graphic_alias_numeric"] == graphic and DIRECTIONS[pose] == (x-sx, y-sy)
                and actor[5:8] == [floor, graphic, [x, y, x, y]]
                and actor[9:12] == [1, 6, "changeevent"]
                and actor[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", link["original_script_sha"]]]
                and all(b["source_file_sha"] == link["original_script_sha"] for b in blocks)
                and [b["event_number"] for b in blocks] == events
                and tuple((b["script_block_ordinal"]+1, b["raw_type"], b["source_type_line"])
                          for b in blocks) == SECTIONS[number], "different event 1 source or station")
        sites[number] = Site(key, create_sha, actor[4], floor, x, y, graphic)
    return sites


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
