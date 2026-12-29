"""Event 2 station visits from both births. No issue, delivery or game progress.

Use the existing directed movement, live visual bindings and read-only
parameter window. The cross-village departure is the first disk readback.
"""
from dataclasses import replace
from unittest.mock import patch

from tools import stoneage_character_npc_exchange_reference as reference
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_character_npc_world_census import indexed, read
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_desktop import DIRECTIONS, SAVE_KEY
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision
from tools.stoneage_map_world_timed_warp_inventory import geometry_rows
from tools.stoneage_quest_courier_approach import geometry, near, point, require
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_station_walk import _frame
from tools.stoneage_runtime_dynamic_occupancy import resolve_runtime_collision_with_occupancy
from tools.stoneage_runtime_occupancy_registry import CHARACTER
from tools.stoneage_singleplayer_domain import MapPosition


CREATE = "sainasu/event/event02.create"
STARTS = {1: (1006, 15, 22), 2: (2006, 20, 16)}
STANDS = {21: ((2000, 55, 93), "q"), 22: ((1000, 56, 124), "e")}
ROUTES = {(1, 22): (4054,), (2, 21): (4184,), (1, 21): (861, 866), (2, 22): (870, 856)}
SECTIONS = ((1, "CLEAN", 9), (2, "ACCEPT", 18), (3, "REQUEST", 30))


def stations():
    """Cross-check the two exact fixed positions and script anchors in public indexes."""
    source = read(exchange.NPC)
    actors = indexed(source["create_rows"])
    catalogue = reference.frozen_catalogue()
    create_sha, = [r[2] for r in source["source_files"] if r[0] == CREATE]
    sites = {}
    for number, x, y, graphic, direction in ((21, 55, 92, 16027, 4), (22, 57, 124, 16030, 6)):
        key = CREATE, number-21
        actor = actors[key]
        script = f"sainasu/event/event02_{number-20}"
        link, = [r for r in catalogue["source_creation_references"] if r["original_script_path"] == script]
        blocks = [b for b in catalogue["source_event_blocks"] if b["script_path"] == script]
        (floor, sx, sy), pose = STANDS[number]
        require((link["create_source_path"], link["create_brace_ordinal"]) == key
                and link["create_source_sha"] == create_sha and link["floorid"] == floor
                and link["graphic_alias_numeric"] == graphic and DIRECTIONS[pose] == (x-sx, y-sy)
                and actor[5:8] == [floor, graphic, [x, y, x, y]]
                and actor[9:12] == [1, direction, "changeevent"]
                and actor[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", link["original_script_sha"]]]
                and all(b["source_file_sha"] == link["original_script_sha"] for b in blocks)
                and [b["event_number"] for b in blocks] == [-1, 2, 2]
                and tuple((b["script_block_ordinal"]+1, b["raw_type"], b["source_type_line"])
                          for b in blocks) == SECTIONS, "different event 2 source or physical station")
        sites[number] = exchange.Site(key, create_sha, actor[4], floor, x, y, graphic)
    return sites


def _step(facade, state, goal, landing, excluded):
    c = facade.coordinator
    graph = c.topology
    origin = state.player_position
    edge = graph.active_warp_at(goal)
    require(origin.floor_id == goal.floor_id and origin != goal, "wrong event 2 departure")
    if landing is None:
        require(edge is None and goal not in excluded, "occupied event 2 stand")
    else:
        require(edge is not None and edge.active and edge.time_token is None and edge.destination == landing,
                "missing or changed ordinary event 2 gate")

    def verdict(p, q):
        # The birth exit lands on the ordinary return gate. Only leaving it is allowed.
        if (p in excluded and p != origin) or (q in excluded and q != goal):
            return CollisionDecision(False, "unrelated entrance or speaker")
        return resolve_runtime_collision_with_occupancy(
            router=c.stack.collision_router, origin=p, destination=q,
            destination_occupants=c.occupancy_registry.query(q).occupants).decision

    commands, _, _ = plan_directed_collision(graph, origin, (goal,), verdict, 98304)
    require(commands and commands[-1] == goal and not excluded.intersection(commands[:-1]),
            "unwitnessed event 2 route")
    here = origin
    for q in commands:
        require(near(here, q) and (q == goal or graph.active_warp_at(q) is None),
                "intervening warp or skipped event 2 cell")
        here = q
    arrived = walk(facade, state, commands)
    require(arrived.player_position == (landing or goal), "different event 2 landing")
    return arrived, len(commands)


def approach(facade, state, number):
    """Walk from the actual birth or other station. Never edit the session."""
    home = state.hometown_ordinal
    require(type(home) is int and type(number) is int and (home, number) in ROUTES,
            "unknown event 2 direction")
    route = ROUTES[home, number]
    origin = STARTS[home] if len(route) == 1 else STANDS[43-number][0]
    require(state.player_position == MapPosition(*origin), "different event 2 start")
    physical = geometry_rows(geometry())
    timed = {MapPosition(*r["source"]) for r in physical if r["timed"]}
    excluded = {MapPosition(*r["source"]) for r in physical}
    excluded.update((MapPosition(1000, 57, 124), MapPosition(2000, 55, 92)))
    original = encode(state)
    here, lengths = state, []
    moves = []
    for ref in route:
        row, = [r for r in physical if r["placement"] == ref]
        gate, landing = MapPosition(*row["source"]), MapPosition(*row["target"])
        require(not row["timed"] and gate not in timed and landing not in timed, "timed event 2 gate")
        moves.append((gate, landing))
    moves.append((MapPosition(*STANDS[number][0]), None))
    for goal, landing in moves:
        here, steps = _step(facade, here, goal, landing, excluded)
        require(encode(state) == original and encode(replace(here, player_position=state.player_position)) == original,
                "event 2 walk changed actor, wallet, items or flags")
        lengths.append(steps)
    return here, lengths


def _live(facade, pack, site):
    key, gate = site.key, pack.live_gate
    registry = facade.coordinator.occupancy_registry
    actor = exchange._live_object(gate, site)
    require(gate.registry_provider() is registry and actor is not None and pack.source_present(key)
            and tuple(o for o in registry.query(actor.position).objects if o.kind == CHARACTER) == (actor,),
            "absent, ambiguous or foreign event 2 actor")
    row = pack.exchanges.get(key)
    require(row is not None and all(type(row.get(k)) is int for k in ("floor", "x", "y", "graphic"))
            and type(row["key"][1]) is int and exchange._row_signature(row, site)[-1] == SECTIONS
            and all(type(s[k]) is int for s in row["sections"] for k in ("number", "source_line")),
            "different live event 2 metadata")
    return row


def _visit(app, facade, pack, state, number, site):
    stand, pose = STANDS[number]
    require(state.player_position == MapPosition(*stand), "different event 2 stand")
    row = _live(facade, pack, site)
    before = encode(state)
    _frame(app, pack, state, site.key)
    app.pose_key = pose
    original = reference.show_exchange
    seen = []

    def inspect(root, actual):
        require(root is app.root and actual is row and _live(facade, pack, site) is row,
                "different event 2 inspector")
        win, text = original(root, actual)
        try:
            require(str(text.cget("state")) == "disabled"
                    and text.get("1.0", "end-1c") == reference.exchange_text(row),
                    "wrong or editable event 2 reference")
            seen.append(number)
        finally:
            win.destroy()

    reject = AssertionError("unexpected action during read-only event 2 visit")
    with patch.object(reference, "show_exchange", side_effect=inspect), \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno", side_effect=reject), \
            patch("tools.stoneage_map_world_desktop.simpledialog.askstring", side_effect=reject), \
            patch.object(facade, "save_game", side_effect=reject):
        app._open_original_exchange(site.key)
    require(seen == [number] and app.session is state and not app.dirty and encode(state) == before
            and _live(facade, pack, site) is row, "missing event 2 window or changed session")


def verify(app, facade, pack, workspace):
    _disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack and len(facade.coordinator.topology.maps) == 1067
            and pack.quest_runtime_enabled is True and pack.quest_exchange_transactions is not None,
            "event 2 requires the isolated combined desktop")
    sites = stations()
    revisions = {SAVE_KEY: facade.save_revision(SAVE_KEY)}
    rows = []
    for home, order in ((1, (22, 21)), (2, (21, 22))):
        state = birth = facade.new_game(home)
        fields = state.player_state.character.fields
        require(state.hometown_ordinal == home and state.contract_id == exchange.CONTRACT
                and state.world_profile == "recovered25" and not state.player_state.inventory
                and not state.world_flags and fields["gold"] == 10_000_000 and fields["level"] == 1,
                "different event 2 birth")
        original = encode(birth)
        for number in order:
            site = sites[number]
            at, lengths = approach(facade, state, number)
            _visit(app, facade, pack, at, number, site)
            slot = f"quest-two-station-{home}-{number}"
            _disposable_only(app, facade, workspace)
            state = readback(facade, slot, at)
            revisions[slot] = facade.save_revision(slot)
            _visit(app, facade, pack, state, number, site)
            require(revisions[slot] is not None and encode(birth) == original
                    and all(facade.save_revision(k) == v for k, v in revisions.items()),
                    "event 2 birth or saved state drift")
            rows.append(dict(birth=home, station=number, stop=point(state.player_position),
                             placements=list(ROUTES[home, number]), steps=lengths))
    return dict(rows=rows, reference_views=2*len(rows), save_reloads=len(rows), position_substitutions=0,
                actor_changes=0, timed_entries=0, requests=0, deliveries=0)
