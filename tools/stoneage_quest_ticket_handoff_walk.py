"""Eight nonempty ticket handoffs via ordinary gates in a disposable desktop.

Two fresh actors walk empty to their own counters. Only there do four isolated
test branches per actor receive a measured bag and 99 stones. The second
counter always receives the first transaction's disk readback after walking.
"""
from dataclasses import replace

from tools import stoneage_quest_ticket_walk as trial
from tools.stoneage_quest_courier_approach import require
from tools.stoneage_quest_ticket_directions import COUNTER, ISSUER, gates
from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot, ItemTemplateId, PlayerState


def _pairs(records):
    from tools.stoneage_quest_exchange_joint_smoke import _handoff_pairs, plans
    rows = plans()
    pairs = _handoff_pairs(rows)
    selected = {}
    for home in (1, 2):
        source, target = records[home-1], records[2-home]
        require((source.site.floor, source.item, source.level, source.gold)
                == (1000*home+12, 2520+home, 1, 99)
                and source.reference_counter == (source.site.floor, *COUNTER)
                and (source.site.x, source.site.y) == ISSUER
                and target.site.floor in source.matching_input_floors, "different ticket station")
        matches = [(rows[i], rows[j]) for i, j in pairs
                   if rows[i].site == source.site and rows[j].site == target.site]
        other = target.item
        require([p.ids for p, _ in matches] == [(other,), (other, other),
                (other, 2523, 2524, *range(2597, 2603)), (2597,)], "different nonempty ticket inputs")
        for first, second in matches:
            for plan, record in ((first, source), (second, target)):
                require(plan.script_sha == record.script_sha256 and plan.section == record.section_sha256
                        and plan.removed == tuple(range(len(plan.ids))) and plan.inserted == (0,)
                        and plan.requested == (record.item,) and not plan.keyword, "different ticket plan")
            require(first.requested == second.ids, "partial ticket handoff")
        selected[home] = tuple(p for p, _ in matches)
    return selected


def _walk(facade, state, physical, *, crossing):
    route = gates(state.hometown_ordinal, crossing=crossing)
    floors = tuple(dst[0] for _, dst in route)
    return trial._approach(facade, state, floors, physical, gates=route)


def _fixture(arrived, ids, runtime):
    player = arrived.player_state
    slots = {InventorySlot(i): InventoryItem(InventorySlot(i), ItemTemplateId(n),
             dict(runtime._views[n], quest_exchange_reference_only=True)) for i, n in enumerate(ids)}
    character = PlayerState({**player.character.fields, "gold": 99})
    return replace(arrived, player_state=replace(player, character=character, inventory=slots))


def verify(app, facade, pack, workspace):
    """Return public counts and measured lengths only. No original names or views."""
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
    _disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack and len(facade.coordinator.topology.maps) == 1067,
            "ticket handoffs require the isolated combined desktop")
    records = trial.observations()
    groups = _pairs(records)
    physical = trial.geometry_rows(trial.geometry())
    revisions = {trial.SAVE_KEY: facade.save_revision(trial.SAVE_KEY)}
    births, crossings = [], []
    sizes = []
    for home, plans in groups.items():
        source, target = records[home-1], records[2-home]
        start = facade.new_game(home)
        require(start.hometown_ordinal == home and start.player_position.floor_id == 1000*home+6
                and not start.player_state.inventory and not start.world_flags
                and start.player_state.character.fields.get("gold") == 10_000_000, "different ticket birth")
        at, steps = _walk(facade, start, physical, crossing=False)
        births.append(steps)
        original = trial.encode(at)
        trial._show(app, facade, pack, at, source)
        trial._refuse(app, at, source.site.key, "测试余额")
        for index, plan in enumerate(plans):
            slot = f"ticket-handoff-{home}-{index}"
            final = slot + "-second"
            require(facade.save_revision(slot) is None and facade.save_revision(final) is None,
                    "ticket handoff slot already exists")
            state = _fixture(at, plan.ids, pack.quest_exchange_transactions)
            player = state.player_state
            old = at.player_state
            fields = {**player.character.fields, "gold": old.character.fields["gold"]}
            require(trial.encode(replace(state, player_state=replace(player, inventory=old.inventory,
                    character=PlayerState(fields)))) == original and player.character.fields["gold"] == 99
                    and tuple(v.template_id.value for _, v in sorted(player.inventory.items())) == plan.ids,
                    "ticket fixture changed more than balance and bag")
            loaded = trial._settle(app, facade, pack, workspace, state, source, slot)
            revisions[slot] = facade.save_revision(slot)
            before = trial.encode(loaded)
            reached, legs = _walk(facade, loaded, physical, crossing=True)
            trial._settle(app, facade, pack, workspace, reached, target, final)
            revisions[final] = facade.save_revision(final)
            require(trial.encode(at) == original and trial.encode(loaded) == before
                    and facade.save_revision(slot) == revisions[slot], "ticket handoff changed source")
            crossings.append(legs)
            sizes.append(len(player.inventory))
    require(all(facade.save_revision(k) == v for k, v in revisions.items()), "ticket save revision drift")
    return dict(walked_pairs=len(crossings), birth_refusals=len(births), wallet_fixtures=len(sizes),
                bag_fixtures=len(sizes), injected_items=sum(sizes), nine_item_inputs=sizes.count(9),
                save_reloads=len(revisions)-1, duplicate_refusals=2*len(sizes), position_substitutions=0,
                mid_route_bag_replacements=0, timed_entries=0, natural_acquisitions=0,
                birth_steps=births, crossing_steps=crossings)
