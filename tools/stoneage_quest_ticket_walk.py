"""Disposable desktop ticket walks. No native service, gate or user save.

Each ordinary birth walks to its own counter and is refused. Only then
does a detached 99-stone test branch request a ticket. Two of these saved
branches walk to the other village with their actual single-ticket bags.
"""
from dataclasses import replace

from tools.stoneage_character_npc_exchange_reference import exchange_tag
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_timed_warp_inventory import geometry_rows
from tools.stoneage_quest_courier_approach import geometry, require
from tools.stoneage_quest_courier_cross_walk import leg
from tools.stoneage_quest_exchange_empty_tickets import observations
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_singleplayer_domain import InventorySlot, MapPosition, PlayerState


def _approach(facade, start, floors, physical, *, gates=None):
    require(gates is None or len(gates) == len(floors), "different ticket gate count")
    original = encode(start)
    here, steps = start, []
    for i, floor in enumerate(floors):
        origin = here.player_position
        here, path = leg(facade, here, floor, physical)
        require(path and here.player_position.floor_id == floor, "different ticket crossing")
        if gates is not None:
            source, landing = gates[i]
            require(source[0] == origin.floor_id and path[-1] == MapPosition(*source)
                    and here.player_position == MapPosition(*landing), "different directed ticket gate")
            require(encode(replace(here, player_position=start.player_position)) == original,
                    "ticket leg changed actor, bag or flags")
        steps.append(len(path))
    arrived, path, _, status, _ = planned_walk(facade, here, rect=(16, 16, 16, 16))
    require(path and status == "REACHED_SOURCE_RECT"
            and arrived.player_position == MapPosition(floors[-1], 16, 16)
            and encode(start) == original
            and encode(replace(arrived, player_position=start.player_position)) == original,
            "ticket walk changed actor, bag or flags")
    return arrived, [*steps, len(path)]


def _show(app, facade, pack, state, record):
    pos, site = state.player_position, record.site
    require(pos == MapPosition(*record.reference_counter) == MapPosition(site.floor, 16, 16)
            and (site.x, site.y) == (18, 16), "different ticket approach")
    region = facade.read_viewport(state, radius=8).request
    rect = region.x1, region.y1, region.x2, region.y2
    require(region.floor_id == site.floor and region.x1 <= 16 < 18 <= region.x2
            and region.y1 <= 16 <= region.y2, "ticket counter outside viewport")
    app.session, app.ready, app.dirty, app.pose_key = state, True, False, "e"
    app.frame_receipt = {"local_reference_rectangle": rect}
    app.canvas.delete("all")
    app.npc_visible_keys = set(pack.draw(app.canvas, pos, rect, app.size))
    tag = exchange_tag(site.key)
    require(site.key in app.npc_visible_keys and app.canvas.find_withtag(tag)
            and app.canvas.tag_bind(tag, "<Button-1>"), "missing live ticket counter")


def _refuse(app, state, key, reason):
    from tools.stoneage_quest_exchange_joint_smoke import _click
    before = encode(state)
    app.status.set("")
    require(_click(app, key, None, []) == (0, 0, 0)
            and app.session is state and encode(state) == before and not app.dirty
            and reason in app.status.get(),
            "ticket refusal missing or changed state")


def _settle(app, facade, pack, workspace, state, record, slot):
    from tools.stoneage_quest_exchange_joint_smoke import _click, _disposable_only
    key, n = record.site.key, record.item
    before = encode(state)
    _show(app, facade, pack, state, record)
    require(_click(app, key, None, [True, True]) == (0, 2, 0), "ticket confirmation failed")
    done = app.session
    bag = done.player_state.inventory
    first = InventorySlot(0)
    require(app.dirty and done is not state and encode(state) == before
            and encode(replace(done, player_state=replace(done.player_state,
                                                         inventory=state.player_state.inventory))) == before
            and set(bag) == {first} and bag[first].slot == first and bag[first].template_id.value == n
            and bag[first].view == dict(pack.quest_exchange_transactions._views[n],
                                        quest_exchange_reference_only=True)
            and bag[first].view["source_row_sha256"] == record.item_row_sha256,
            "unexpected ticket result")
    _disposable_only(app, facade, workspace)
    loaded = readback(facade, slot, done)
    revision = facade.save_revision(slot)
    _show(app, facade, pack, loaded, record)
    _refuse(app, loaded, key, "已持有本村票")
    require(revision is not None and facade.save_revision(slot) == revision, "ticket repeat changed save")
    return loaded


def verify(app, facade, pack, workspace):
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
    _disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack and len(facade.coordinator.topology.maps) == 1067,
            "ticket check requires the isolated combined desktop")
    primary = facade.save_revision(SAVE_KEY)
    physical = geometry_rows(geometry())
    tickets = observations()
    require(len(tickets) == 4 and all((r.site.floor, r.item, r.level, r.gold)
            == (1000*i+12, 2520+i, 1, 99) for i, r in enumerate(tickets, 1)), "ticket source drift")
    rows, crossings = [], []
    for i, record in enumerate(tickets, 1):
        village = i * 1000
        start = facade.new_game(i)
        require(start.hometown_ordinal == i and start.player_position.floor_id == village+6
                and not start.player_state.inventory and not start.world_flags
                and start.player_state.character.fields.get("gold") == 10_000_000,
                "different ticket birth")
        at, steps = _approach(facade, start, (village, record.site.floor), physical)
        original = encode(at)
        _show(app, facade, pack, at, record)
        _refuse(app, at, record.site.key, "测试余额")
        # The sole synthetic change is the measured 99-stone test input.
        player = at.player_state
        changed = PlayerState({**player.character.fields, "gold": record.gold})
        fixture = replace(at, player_state=replace(player, character=changed))
        slot = f"ticket-walk-{i}-issued"
        loaded = _settle(app, facade, pack, workspace, fixture, record, slot)
        require(encode(at) == original, "changed original ticket actor")
        rows.append(dict(hometown=i, floor=record.site.floor, item=record.item, steps=steps))
        if i in (1, 2):
            revision = facade.save_revision(slot)
            j = 3-i
            target = tickets[j-1]
            require(target.site.floor in record.matching_input_floors, "unverified second ticket input")
            floors = (village, 100, j*1000, target.site.floor)
            reached, legs = _approach(facade, loaded, floors, physical)
            _settle(app, facade, pack, workspace, reached, target, f"ticket-walk-{i}-exchanged")
            require(facade.save_revision(slot) == revision, "crossing changed original ticket save")
            crossings.append(dict(hometown=i, target=j, via=100, item=target.item, steps=legs))
    require(facade.save_revision(SAVE_KEY) == primary, "ticket trial changed primary save")
    count = len(rows) + len(crossings)
    return dict(rows=rows, crossings=crossings, birth_refusals=len(rows), wallet_fixtures=len(rows),
                issued=len(rows), exchanged=len(crossings), duplicate_refusals=count, save_reloads=count,
                position_substitutions=0, injected_items=0, timed_entries=0, natural_issuances=0)
