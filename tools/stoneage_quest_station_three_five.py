"""3/5 station-side observation and hometown guard diagnostic.

This is a private joint-test extension, not a runtime admission. Keep source
callback evidence, actual modern walking and artificial starting positions
separate. No battle, guard removal, new warp or quest transition is enabled.
"""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from tools import stoneage_quest_request_crossing as crossing
from tools import stoneage_quest_request_hometown as hometown
from tools import stoneage_quest_request_lab as chain
from tools import stoneage_quest_request_villages as villages
from tools import stoneage_quest_two_station_walk as shared
from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_quest_exchange_runtime import _live_object

GUARD = (100, 472, 297)
SOUTH = (100, 472, 298)


def guard_probe(facade, pack, state):
    """One ordinary movement diagnostic from a genuine south arrival.

    A locally open tile is NOT evidence of original guard clearance. Never
    continue from the diagnostic session or save it. Do not activate battle.
    """
    pos = shared.MapPosition(*GUARD)
    origin = shared.MapPosition(*SOUTH)
    c = facade.coordinator
    registry = c.occupancy_registry
    shared.require(state.player_position == origin and
                   c.topology.active_warp_at(pos) is None,
                   "guard diagnostic must start south without a warp")
    before = shared.encode(state)
    occupants = tuple(registry.query(pos).objects)
    prior_south = tuple(registry.query(origin).objects)
    actor = _live_object(pack.live_gate, SimpleNamespace(
        key=crossing.CREATE, floor=100, x=472, y=297))
    matched = actor is not None and actor in occupants
    result = shared.resolve_runtime_collision_with_occupancy(
        router=c.stack.collision_router, origin=origin, destination=pos,
        destination_occupants=registry.query(pos).occupants)
    step = facade.move_one_cell(state, destination=pos)
    moved = step.resolution.moved
    shared.require(type(moved) is bool and moved == result.decision.allowed
                   and not step.resolution.warp_triggered
                   and step.session.player_position == (pos if moved else origin),
                   "guard collision and ordinary movement disagree")
    shared.require(shared.encode(state) == before and
                   shared.encode(replace(step.session, player_position=origin)) == before
                   and tuple(registry.query(pos).objects) == occupants
                   and tuple(registry.query(origin).objects) == prior_south,
                   "guard diagnostic mutated actor, inventory, flags or occupancy")
    return dict(local_step_allowed=moved, source_actor_present=matched,
                occupants=len(occupants), reason=str(result.decision.reason),
                original_clearance_verified=False, battle_run=False,
                diagnostic_saved=False)


def verify(app, facade, pack, workspace, npc):
    """Run against the exact preserved source and existing combined desktop."""
    shared._disposable_only(app, facade, workspace)
    shared.require(app.npc_visuals is pack and pack.quest_runtime_enabled is True
                   and len(facade.coordinator.topology.maps) == 1067,
                   "3/5 observation requires the isolated combined desktop")
    primary = facade.save_revision(shared.SAVE_KEY)
    guard = crossing.private_check(Path(npc).resolve().parent.parent)
    shared.require(guard["source"] == list(GUARD) and guard["destination"] is None
                   and not any(guard["limits"].values()),
                   "guard source not an admitted warp")
    origin_report = hometown.source_scope()
    route_report = villages.source_scope()
    steps = chain._chain()
    sites = (steps[0].site, steps[1].site)
    shared.require(steps[2].site == sites[1] and steps[3].site == sites[0],
                   "3/5 owner sequence changed")
    speakers = tuple((s.floor, s.x, s.y) for s in sites)
    stands = {i: (p, "z") for i, p in enumerate(villages.STANDS)}
    shared.require(all((s.floor, s.x + 1, s.y) == stands[i][0]
                       for i, s in enumerate(sites)), "wrong speaker facing")
    catalogue = frozen_catalogue()
    sections = {}
    for i, site in enumerate(sites):
        link, = [r for r in catalogue["source_creation_references"]
                 if (r["create_source_path"], r["create_brace_ordinal"]) == site.key]
        blocks = [b for b in catalogue["source_event_blocks"]
                  if b["script_path"] == link["original_script_path"]]
        sections[i] = tuple((b["script_block_ordinal"] + 1, b["raw_type"],
                             b["source_type_line"]) for b in blocks)
        shared.require(sections[i] and sections[i][0][1] == "ACCEPT"
                       and sections[i][1][1] == "REQUEST",
                       "different original station sections")

    arrivals, revisions = [], {}
    for row in origin_report["approaches"]:
        home = row["birth"]
        state = facade.new_game(home)
        shared.require(home in (1, 2) and shared.point(state.player_position) == row["start"]
                       and not state.player_state.inventory and not state.world_flags
                       and state.player_state.character.fields["level"] == 1,
                       "unexpected new-game guard departure")
        at, lengths = shared.walk_route(facade, state, row["placements"], SOUTH,
                                        (*speakers, GUARD))
        slot = f"quest-three-five-guard-{home}"
        restored = shared.readback(facade, slot, at)
        revisions[slot] = facade.save_revision(slot)
        result = guard_probe(facade, pack, restored)
        arrivals.append(dict(birth=home, steps=sum(lengths), legs=lengths,
                             stop=list(SOUTH), probe=result))
    shared.require([r["birth"] for r in arrivals] == [1, 2], "missing guard approaches")

    # Independent task-side fixture, explicitly NOT reached from a birthplace.
    # Only the first position is substituted; both directions use real moves.
    state = replace(facade.new_game(1), player_position=shared.MapPosition(*stands[0][0]))
    visits = []
    for index, row in enumerate(route_report["routes"]):
        other = 1-index
        shared.require(shared.point(state.player_position) == row["start"]
                       and row["stand"] == list(stands[other][0])
                       and row["placements"] == list(villages.PRIMARY[index]),
                       "different directed task-side route")
        shared._visit(app, facade, pack, state, index, sites[index],
                      stands=stands, sections=sections[index])
        at, lengths = shared.walk_route(facade, state, row["placements"],
                                        stands[other][0], speakers)
        slot = f"quest-three-five-side-{index}"
        state = shared.readback(facade, slot, at)
        revisions[slot] = facade.save_revision(slot)
        shared._visit(app, facade, pack, state, other, sites[other],
                      stands=stands, sections=sections[other])
        visits.append(dict(start=row["start"], end=row["stand"], steps=sum(lengths),
                           legs=lengths, placements=row["placements"]))
    shared.require(len(visits) == 2 and len(revisions) == 4
                   and state.player_position == shared.MapPosition(*stands[0][0])
                   and not state.player_state.inventory and not state.world_flags
                   and facade.save_revision(shared.SAVE_KEY) == primary
                   and all(facade.save_revision(k) == v for k, v in revisions.items()),
                   "3/5 observation changed task progress or existing saves")
    return dict(guard_source_rechecked=True, birth_arrivals=arrivals, task_side_trips=visits,
                readbacks=4, readonly_visits=4, task_side_position_substitutions=1,
                birth_to_task_verified=False, native_guard_clearance_verified=False,
                battle_run=False, requests=0, deliveries=0, user_save_modified=False)
