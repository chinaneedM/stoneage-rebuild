"""Isolated 3/5 task-side transaction projection; not a production handler."""
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_request_chain as evidence
from tools import stoneage_quest_request_lab as chain
from tools import stoneage_quest_request_sites as sites_evidence
from tools import stoneage_quest_request_villages as villages
from tools import stoneage_quest_three_five_items as items_evidence
from tools import stoneage_quest_two_runtime as actor
from tools import stoneage_quest_two_station_walk as shared
from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, decode_local_runtime_session
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot, ItemTemplateId, MapPosition

PREFIX = "quest:three-five-trial"
STATIONS = (0, 1, 1, 0)
REPLIES = (4, 1)


def flags(state):
    return frozenset(f"{PREFIX}:{kind}:{n}" for kind, ids in
                     (("NOWEV", state.now), ("ENDEV", state.end)) for n in ids)


def view(items, n):
    return dict(items[n], quest_three_five_trial=True)


def stage(items, state):
    if (type(state) is not LocalRuntimeSessionState or state.contract_id != actor.exchange.CONTRACT
            or state.world_profile != "recovered25" or type(state.hometown_ordinal) is not int
            or state.hometown_ordinal != 1 or not actor.eligible_actor(state, (10_000_000,))):
        return None
    for i, expected in enumerate(chain.STATES):
        if state.world_flags == flags(expected) and (
                actor.only_item(state, expected.ids[0], view(items, expected.ids[0]))
                if expected.ids else not state.player_state.inventory):
            return i
    return None


def transition(items, state, index, replies):
    """Only the exact four observed successful offer/reply pairs are projected."""
    if (type(index) is not int or index not in range(4)
            or type(replies) is not tuple or any(type(n) is not int for n in replies)
            or replies != REPLIES or stage(items, state) != index):
        return None
    step = chain._chain()[index]
    before, after = step.before, step.after
    if state.player_position != MapPosition(step.site.floor, step.site.x + 1, step.site.y):
        return None
    encoded = shared.encode(state)
    player = clone_transaction_state(state.player_state)
    slot = InventorySlot(0)
    if before.ids:
        shared.require(player.inventory.pop(slot).template_id.value == before.ids[0],
                       "different handoff input")
    shared.require(not player.inventory, "unexpected trial inventory")
    if after.ids:
        n = after.ids[0]
        player.inventory[slot] = InventoryItem(slot, ItemTemplateId(n), view(items, n))
    successor = replace(state, player_state=player, world_flags=flags(after))
    shared.require(stage(items, successor) == index + 1
                   and shared.encode(state) == encoded
                   and decode_local_runtime_session(shared.encode(successor)) == successor
                   and replace(successor, world_flags=state.world_flags,
                               player_state=replace(player, inventory=state.player_state.inventory)) == state,
                   "trial transaction did not preserve unrelated state")
    return successor


def verify(app, facade, pack, workspace, npc, setup, itemset, *, north_side=False):
    shared.require(type(north_side) is bool, "invalid conditional route mode")
    shared._disposable_only(app, facade, workspace)
    shared.require(app.npc_visuals is pack and pack.quest_runtime_enabled
                   and len(facade.coordinator.topology.maps) == 1067,
                   "isolated combined desktop required")
    original_revision = facade.save_revision(shared.SAVE_KEY)
    sites_evidence.verify_private(sites_evidence.private_check(Path(npc).resolve().parent.parent))
    steps = chain._chain()
    receipt = evidence.load_report()
    evidence.verify(receipt)
    shared.require([tuple(row["replies"]) for row in receipt["observation"]["main"][:4]]
                   == [REPLIES] * 4, "different observed original replies")
    items = MappingProxyType({n: MappingProxyType(v) for n, v in
                              items_evidence.views(setup, itemset).items()})
    sites = (steps[0].site, steps[1].site)
    speakers = tuple((s.floor, s.x, s.y) for s in sites)
    north_legs = []
    if north_side:
        from tools import stoneage_quest_station_three_five_north as north
        speakers += (north.guard.GUARD,)
        guard_pos = MapPosition(*north.guard.GUARD)
        registry = facade.coordinator.occupancy_registry
        guard_occupants = tuple(registry.query(guard_pos).objects)
        shared.require(guard_occupants and facade.coordinator.topology.active_warp_at(guard_pos) is None,
                       "guard fixture missing")
    stands = {n: (p, "z") for n, p in enumerate(villages.STANDS)}
    catalog = frozen_catalogue()
    sections = {}
    for i, site in enumerate(sites):
        link, = [r for r in catalog["source_creation_references"]
                 if (r["create_source_path"], r["create_brace_ordinal"]) == site.key]
        sections[i] = tuple((b["script_block_ordinal"] + 1, b["raw_type"], b["source_type_line"])
                            for b in catalog["source_event_blocks"]
                            if b["script_path"] == link["original_script_path"])
        shared.require((site.floor, site.x + 1, site.y) == stands[i][0], "incorrect stand")
    birth = facade.new_game(1)
    initial = shared.encode(birth)
    state = replace(birth, player_position=MapPosition(*(north.NORTH if north_side else stands[0][0])))
    shared.require(stage(items, state) == 0, "incorrect task-side initial state")
    if north_side:
        state, lengths = shared.walk_route(facade, state, (north.FORWARD,), stands[0][0], speakers)
        north_legs.append(dict(steps=sum(lengths), placements=[north.FORWARD]))
        shared.require(stage(items, state) == 0, "north approach altered transaction state")
    route_rows = villages.source_scope()["routes"]
    previous = 0
    legs, transitions, revisions = [], [], {}
    for index, step in enumerate(steps):
        number = STATIONS[index]
        site = sites[number]
        shared.require(step.site == site, "incorrect fixed contact order")
        if previous != number:
            row = route_rows[previous]
            shared.require(row["placements"] == list(villages.PRIMARY[previous])
                           and row["stand"] == list(stands[number][0]), "changed directed route")
            state, lengths = shared.walk_route(facade, state, row["placements"],
                                               stands[number][0], speakers)
            legs.append(dict(steps=sum(lengths), placements=row["placements"]))
        previous = number
        shared._visit(app, facade, pack, state, number, site,
                      stands=stands, sections=sections[number])
        original = shared.encode(state)
        for replies in ((), (4,), (1,), (1, 4), (4, True)):
            shared.require(transition(items, state, index, replies) is None,
                           "incorrect reply accepted")
        wrong = replace(state, player_position=MapPosition(site.floor, site.x, site.y))
        shared.require(transition(items, wrong, index, REPLIES) is None, "wrong stand accepted")
        shared._live(facade, pack, site, sections=sections[number])
        result = transition(items, state, index, REPLIES)
        shared.require(result is not None and shared.encode(state) == original,
                       "missing successor or mutated input")
        slot = f"quest-three-five-{'north-chain' if north_side else 'trial'}-{index}"
        shared._disposable_only(app, facade, workspace)
        state = shared.readback(facade, slot, result)
        revisions[slot] = facade.save_revision(slot)
        shared.require(stage(items, state) == index + 1
                       and transition(items, state, index, REPLIES) is None,
                       "reloaded successor or repeat mismatch")
        transitions.append(dict(event=step.event, section=step.ordinal, input=list(step.before.ids),
                                output=list(step.after.ids), now=list(step.after.now),
                                end=list(step.after.end)))
    if north_side:
        shared.require(stage(items, state) == 4, "incomplete north-side transaction chain")
        state, lengths = shared.walk_route(facade, state, (north.BACK,), north.NORTH, speakers)
        north_legs.append(dict(steps=sum(lengths), placements=[north.BACK]))
        shared._disposable_only(app, facade, workspace)
        slot = "quest-three-five-north-chain-return"
        state = shared.readback(facade, slot, state)
        revisions[slot] = facade.save_revision(slot)
        shared.require(state.player_position == MapPosition(*north.NORTH)
                       and tuple(registry.query(guard_pos).objects) == guard_occupants,
                       "north return or guard occupancy changed")
    shared.require(stage(items, state) == 4 and len(legs) == 2 and len(revisions) == (5 if north_side else 4)
                   and all(transition(items, state, i, REPLIES) is None for i in range(4))
                   and shared.encode(birth) == initial
                   and facade.save_revision(shared.SAVE_KEY) == original_revision
                   and all(v is not None and facade.save_revision(k) == v for k,v in revisions.items()),
                   "incomplete chain or changed protected save")
    result = dict(transitions=transitions, route_legs=legs, save_reloads=len(revisions),
                readonly_contacts=4, incomplete_reply_refusals=20, wrong_stand_refusals=4,
                repeat_refusals=4, terminal_refusals=4, position_substitutions=1,
                original_source_verified=True, native_callback_receipt_verified=True,
                modern_projection=True, production_handler_enabled=False,
                original_ui_verified=False, native_insertion_verified=False,
                birth_to_task_verified=False, guard_clearance_verified=False,
                battle_run=False, user_save_modified=False)
    if north_side:
        result.update(north_route_legs=north_legs, north_position_substitution=True,
                      returned_to_north=True, guard_removed=False,
                      total_walk_steps=sum(r["steps"] for r in (*legs,*north_legs)))
    return result
