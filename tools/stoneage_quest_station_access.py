"""Walk from birth to the four screened WarpMan sites; never enable a new edge.

Only the two already bound level references can be dispatched. The two item
conditions get exterior walks only. The independent exit searches describe
this session and bounded planner, not permanent map reachability.
"""
from functools import cache

from tools import stoneage_quest_exchange_station_routes as routes
from tools.stoneage_character_npc_live_source_binding import expected_object
from tools.stoneage_character_npc_text_reference import can_read
from tools.stoneage_character_npc_warp_reference import dispatch_level, level_quote
from tools.stoneage_local_runtime_core import encode_local_runtime_session
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_quest_courier_approach import outdoor_path, point, require
from tools.stoneage_quest_courier_cross_walk import leg
from tools.stoneage_quest_exchange_runtime import _live_key
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_runtime_occupancy_registry import CHARACTER, LiveRuntimeObject
from tools.stoneage_singleplayer_domain import MapPosition


@cache
def _references():
    physical, plan = routes.plan_routes()
    actors = routes.indexed(routes.read(routes.NPC)["create_rows"])
    return physical, {tuple(g["key"]): (g, actors[tuple(g["key"])][6]) for g in plan["excluded_gates"]}


def _identity(gate):
    key = gate.get("key")
    require(type(key) is list and len(key) == 2 and type(key[0]) is str and type(key[1]) is int,
            "unknown gate key")
    known = _references()[1].get(tuple(key))
    require(known is not None and all(_same(gate.get(k), known[0][k]) for k in
            ("source", "landing", "condition", "station_floor", "dispatched", "approaches")),
            "different screened gate or approach")
    return tuple(key), known[1]


def _live(facade, pack, gate):
    key, graphic = _identity(gate)
    live = getattr(pack, "live_gate", None)
    registry = facade.coordinator.occupancy_registry
    require(live is not None and registry is not None and live.registry_provider() is registry
            and _live_key(live, key), "missing or ambiguous gate binding")
    expected = live.additions[key] if key in live.additions else expected_object(live.seeds[key])
    require(isinstance(expected, LiveRuntimeObject) and expected.kind == CHARACTER
            and _same(point(expected.position), gate["source"]), "misplaced gate actor")
    actors = tuple(obj for obj in registry.query(expected.position).objects if obj.kind == CHARACTER)
    require(actors == (expected,), "missing or overlapping gate actor")
    row = pack.warps.get(key)
    require(row is not None and pack.source_present(key) is True and row.get("indexed") is True
            and row.get("role") == "WarpMan" and _same(row.get("graphic"), graphic)
            and _same(list(row.get("key", ())), gate["key"])
            and _same([row.get(k) for k in ("floor", "x", "y")], gate["source"]),
            "missing or changed live WarpMan")
    # A seed gives a fresh value on each lookup. Keep the actual registered
    # object for identity checks across cancellation and confirmation.
    return row, registry, actors[0]


def _cardinal(p, q):
    return p.floor_id == q.floor_id and abs(p.x-q.x) + abs(p.y-q.y) == 1


def check_leg(origin, state, commands, target, expected):
    require(commands and state.player_position.floor_id == target
            and state.hometown_ordinal == origin.hometown_ordinal, "different ordinary landing")
    if expected is not None:
        source, landing = expected
        require(origin.player_position.floor_id == source[0] and commands[-1] == MapPosition(*source)
                and state.player_position == MapPosition(*landing), "different directed station gate")


def approach_gate(facade, pack, physical, gate, hometown, *, expected_gates=None):
    """Return the walked exterior session and one length per leg, including the final approach."""
    require(type(hometown) is int and 1 <= hometown <= 4, "invalid hometown")
    _identity(gate)
    require(physical == _references()[0], "changed physical warp index")
    route = gate["approaches"][hometown-1]
    require(route["status"] == routes.CANDIDATE and route["leg_targets"], "no screened approach")
    require(expected_gates is None or len(expected_gates) == len(route["leg_targets"]),
            "different station gate count")
    state = facade.new_game(hometown)
    require(state.hometown_ordinal == hometown and state.world_profile == "recovered25"
            and state.player_position.floor_id == route["start"] == routes.HOME[hometown-1],
            "wrong birth session")
    origin = state
    lengths = []
    for i, target in enumerate(route["leg_targets"]):
        before = state
        state, commands = leg(facade, state, target, physical)
        check_leg(before, state, commands, target, expected_gates[i] if expected_gates is not None else None)
        lengths.append(len(commands))
    center = MapPosition(*gate["source"])
    forbidden = {MapPosition(*r["source"]) for r in physical if r["source"][0] == center.floor_id}
    forbidden.add(center)
    forbidden.update(MapPosition(center.floor_id, center.x+dx, center.y+dy)
                     for dx in (-1, 1) for dy in (-1, 1))
    stop, path = outdoor_path(facade, state.player_position, center, forbidden)
    at = walk(facade, state, path)
    require(at.player_position == stop and stop not in forbidden and _cardinal(stop, center)
            and at.hometown_ordinal == hometown and at.player_state == origin.player_state
            and at.world_flags == origin.world_flags, "incorrect gate stop or changed actor")
    _live(facade, pack, gate)
    return at, [*lengths, len(path)]


def _ready(facade, pack, gate, at, visible):
    row, registry, actor = _live(facade, pack, gate)
    require(gate["condition"] == "LV>0", "item gate not enabled")
    key, landing = tuple(gate["key"]), tuple(gate["landing"])
    require(key in visible and can_read(row, at.player_position, visible)
            and _cardinal(at.player_position, MapPosition(*gate["source"]))
            and facade.coordinator.topology.is_valid_position(MapPosition(*landing)),
            "gate not visible, off axis or invalid destination")
    config = row.get("level_route")
    require(type(config) is dict and type(config.get("target")) is tuple
            and _same(dict(config, target=list(config["target"])), dict(
                target=gate["landing"], operator=">", operand=0, maxlevel=160, allowed_level_count=160,
                source_kind="EXACT_BATCH_NEGATIVE_FREE_REFERENCE"))
            and not any(row.get(k) for k in ("paid_return_site", "multiplier_route", "wallet117_reference",
                                             "held_simple_literal")), "changed level reference")
    sections = row.get("sections", ())
    require(len(sections) == 1 and sections[0].get("conditions") == ("LV",)
            and sections[0].get("source_has_money") is True
            and sections[0].get("targets") == [(landing, "COORDINATE_IN_BOUNDS_ONLY")]
            and level_quote(at, row) == "AVAILABLE", "level reference unavailable")
    return row, registry, actor


def cross_level(facade, pack, gate, at, visible):
    """Check cancellation then confirm the existing reference, returning only its actual result."""
    row, registry, actor = _ready(facade, pack, gate, at, visible)
    before = encode_local_runtime_session(at)
    cancelled, status = dispatch_level(facade, at, row, confirmed=False)
    require(cancelled is at and status == "CANCELLED" and encode_local_runtime_session(at) == before,
            "level cancellation changed session")
    current, owner, occupant = _ready(facade, pack, gate, at, visible)
    require(current is row and owner is registry and occupant is actor, "level reference rebound")
    after, status = dispatch_level(facade, at, row, confirmed=True)
    require(status == "REFERENCE_COMPLETE" and after is not at
            and after.player_position == MapPosition(*gate["landing"])
            and after.player_state == at.player_state and after.world_flags == at.world_flags
            and after.hometown_ordinal == at.hometown_ordinal and after.world_profile == at.world_profile
            and after.contract_id == at.contract_id and encode_local_runtime_session(at) == before,
            "level arrival or actor drift")
    return after


def screened_exit(facade, after20711):
    """Attempt four ordinary sources independently from the actual level-gate arrival."""
    start = after20711
    require(start.world_profile == "recovered25" and start.player_position == MapPosition(20711, 4, 3),
            "not the level-gate landing")
    before = encode_local_runtime_session(start)
    graph = facade.coordinator.topology
    result = []
    for x, y in ((12, 29), (21, 3), (21, 4), (21, 5)):
        source = MapPosition(20711, x, y)
        target = MapPosition(20712, 21, 27) if x == 12 else MapPosition(20711, 17, 5)
        edge = graph.active_warp_at(source)
        require(edge is not None and edge.active and edge.time_token is None
                and edge.source == source and edge.destination == target, "changed ordinary exit")
        arrived, path, expanded, status, _ = planned_walk(
            facade, start, exact_source=source, target_floor=target.floor_id, limit=98304)
        require(encode_local_runtime_session(start) == before, "exit trial changed initial session")
        if arrived is not None:
            require(status == "REACHED" and path and path[-1] == source and arrived.player_position == target
                    and arrived.player_state == start.player_state and arrived.world_flags == start.world_flags,
                    "different ordinary exit arrival")
        result.append(dict(source=point(source), target=point(target), status=status, steps=len(path),
                           expanded=expanded, arrival=point(arrived.player_position) if arrived is not None else None))
    return result
