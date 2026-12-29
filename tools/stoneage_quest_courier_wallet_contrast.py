"""Offline comparison of two documented balances, never a player save path.

Only the balance and birth ordinal are projected onto independent test actors.
The bag, names, ordinary offer at rate 1.0, NPC presence and all positions are
fixtures. No shop UI, navigation, login, original service or live character.
"""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_map_world_shop as shop
from tools import stoneage_quest_request_courier_roundtrip as lab
from tools import stoneage_quest_request_hometown as home
from tools import stoneage_quest_request_two_birth as birth
from tools.stoneage_map_world_initial_stone import SETUP_SHA256
from tools.stoneage_quest_courier_journal import entries
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_rules01_shop_gate_reference import (
    BoundedOrdinaryShopOffer, apply_normal_single_item_purchase,
)
from tools.stoneage_singleplayer_domain import InventorySlot, InventoryItem, ItemTemplateId, MapPosition, PlayerState

require = lab.require
CAP = lab.runtime.COURIER_WALLET_CAP
# Published public projection, including the terminal newline. See
# STONEAGE-QUEST-REQUEST-TWO-BIRTH-20261226.md.
DRAFT_SHA = "f5255e2c2ccd95d1b6b4ceaa1ac61beec4a17740a3aa1282ba2c45357b8fe134"
BASKETS = (("control", ()), ("short", (110,)), ("exact", (110, 620)),
           ("surplus", (20,)), ("four_routes", (20, 220, 20, 220)))


def _sources():
    world = _load(home.BASE, home.PIN)["result"]
    draft = birth.report()
    require(sha256((serialize(draft) + "\n").encode()).hexdigest() == DRAFT_SHA
            and draft["setup_sha256"] == SETUP_SHA256 and not any(draft["limits"].values())
            and world["temporary_saves_only"] and not world["native_execution_verified"]
            and world["initial_stone"] == draft["setup"]["GOLD"] == 10_000_000
            and draft["setup"]["TRANS"] == 0 and CAP == 1_000_000, "different wallet evidence")
    actors = {}
    for row in draft["drafts"]:
        ordinal = row["birth"]
        starts = [t["start"] for t in world["trips"] if t["birth"] == ordinal]
        require(starts == [row["start"]] * 2 and ordinal not in actors
                and row["gold"] == CAP and row["level"] == 1, "birth projection drift")
        actors[ordinal] = row["gold"]
    require(set(actors) == {1, 2, 3, 4}, "missing birth control")
    return {"map_setup": dict.fromkeys(actors, world["initial_stone"]), "creation_draft": actors}


def _stock():
    # _numeric_rows authenticates the public index, station, argument and
    # inventory order. No private labels, item effects or shop binding.
    rows = {r.item_id: r for r in shop._numeric_rows()}
    require(len(rows) == 17 and (shop.SHOP.floor_id, shop.SHOP.x, shop.SHOP.y) == (1001, 17, 13)
            and shop.CARRIED_SLOTS == 15 and max(r.raw_cost for r in rows.values()) == 6500
            and [rows[i].raw_cost for i in (110, 620, 20, 220)] == [200, 800, 1040, 960],
            "different counter controls")
    return rows


def _gold(session):
    return session.player_state.character.fields["gold"]


def _with_gold(player, amount):
    """Expected comparison value only. Never used as a transaction input."""
    return replace(player, character=PlayerState({**player.character.fields, "gold": amount}))


def _purchase(session, row):
    before = lab.encode(session)
    item = row.item_id
    view = dict(name=f"fixture-{item}", image_alias=row.image_alias,
                source_row_sha256=row.source_row_sha256, raw_type=row.raw_type,
                raw_level=row.raw_level, raw_six=list(row.raw_six))
    offer = BoundedOrdinaryShopOffer(
        source_profile="recovered25", evidence_role="LATER_RECOVERED",
        source_receipt="fixture:INTEGRATION59:" + row.source_row_sha256,
        offered_item_id=item, selected_item_id=item, item_view=view,
        base_cost=row.raw_cost, buy_rate=1.0, usable_slot_count=shop.CARRIED_SLOTS)
    result = apply_normal_single_item_purchase(session, offer)
    inventory = dict(session.player_state.inventory)
    slot = next(InventorySlot(i) for i in range(shop.CARRIED_SLOTS) if InventorySlot(i) not in inventory)
    inventory[slot] = InventoryItem(slot, ItemTemplateId(item), view)
    expected = _with_gold(session.player_state, _gold(session) - row.raw_cost)
    require(result.purchased and result.inventory_slot == slot.value and lab.encode(session) == before
            and result.session == replace(session, player_state=replace(expected, inventory=inventory)),
            "unexpected purchase, debit or inventory")
    return result.session


def _case(pack, routes, stock, ordinal, balance, label, basket):
    # No path, user session or save key accepted from the caller. Each test
    # owns a separate directory. Reopen from a fresh store on each transition.
    with TemporaryDirectory(prefix="courier-wallet-") as tmp:
        folder = Path(tmp)
        last, checkpoints = None, 0

        def save(state):
            nonlocal last, checkpoints
            # Every replacement first fails once, then retries against an
            # unchanged previous file via the existing courier harness.
            last = lab.checkpoint(folder, state, last)
            checkpoints += 1
            return last

        order = routes[ordinal-1:] + routes[:ordinal-1]
        initial = lab.start(order[0][0], ordinal, 1, balance)
        state = save(replace(initial, player_position=MapPosition(1001, 16, 13)))
        for item in basket:
            state = save(_purchase(state, stock[item]))
        spent = sum(stock[i].raw_cost for i in basket)
        require(_gold(state) == balance - spent and state.world_flags == initial.world_flags,
                "different total purchase debit")
        paid = state
        deliveries = []
        sequence = order if label == "four_routes" else order[:1]
        for issuer, receiver in sequence:
            front = lab.near(state, issuer)
            offer = lab.offer(pack, issuer, front)
            require(offer.status == "available" and offer.item == issuer["item"], "issuer not available")
            lab.attempt(lab.grant.receive, pack, front, offer, "cancelled", False)
            issued = save(lab.attempt(lab.grant.receive, pack, front, offer, "received"))
            slot = InventorySlot(offer.slot)
            expected = dict(front.player_state.inventory)
            expected[slot] = InventoryItem(slot, ItemTemplateId(offer.item), issuer["item_view"])
            require(issued == replace(front, player_state=replace(front.player_state, inventory=expected)),
                    "unexpected grant side effect")
            arrived = save(lab.near(issued, receiver))
            request = lab.offer(pack, receiver, arrived)
            if _gold(arrived) > CAP:
                require(request is None and lab.runtime.actor_issue(arrived)[0] == "石币超限",
                        "over-cap actor admitted")
                state, outcome = arrived, "above_cap"
                break
            require(request.status == "available" and request.gold == 1000, "different courier reward")
            pending = save(lab.attempt(lab.runtime.accept, pack, arrived, request, "accepted"))
            require(pending == replace(arrived, world_flags=arrived.world_flags | {request.flag + ":accepted"}),
                    "unexpected acceptance effect")
            ready = lab.offer(pack, receiver, pending)
            require(ready.carried_slot == slot.value, "different courier slot")
            if _gold(pending) + request.gold > CAP:
                lab.attempt(lab.runtime.submit, pack, pending, ready, "wallet_cap")
                state, outcome = pending, "wallet_cap"
                break
            lab.attempt(lab.runtime.submit, pack, pending, ready, "cancelled", False)
            state = save(lab.attempt(lab.runtime.submit, pack, pending, ready, "completed"))
            deliveries.append(offer.item)
            require(state == replace(pending, player_state=_with_gold(front.player_state, _gold(front)+1000),
                                     world_flags=pending.world_flags | {request.flag + ":completed"}),
                    "purchased items, parcel, flags or reward changed")
            lab.attempt(lab.runtime.submit, pack, state, ready, "stale_or_unavailable")
            lab.attempt(lab.runtime.submit, pack, state, lab.offer(pack, receiver, state), "completed")
        else:
            outcome = "completed"
        rows = entries(pack, state)
        carried = sum(e.carried for e in rows)
        pending_count = sum(e.accepted and not e.completed for e in rows)
        require(len(rows) == 12 and sum(e.completed for e in rows) == len(deliveries)
                and carried == int(outcome != "completed") and pending_count == int(outcome == "wallet_cap")
                and _gold(state) == balance - spent + 1000 * len(deliveries)
                and lab.reopen(folder) == state and _gold(initial) == balance,
                "journal, wallet or saved state drift")
        return dict(birth=ordinal, basket=label, purchases=list(basket), spent=spent,
                    after_purchase=_gold(paid), outcome=outcome, delivered=deliveries,
                    parcels_retained=carried, pending=pending_count,
                    final_gold=_gold(state), checkpoints=checkpoints, failed_replacements=checkpoints-1)


def report():
    sources, stock, pack = _sources(), _stock(), lab.bind_fixture()
    routes = lab.routes(pack)
    rows = [dict(source=source, initial=balance,
                 **_case(pack, routes, stock, ordinal, balance, label, basket))
            for source, balances in sources.items() for ordinal, balance in sorted(balances.items())
            for label, basket in BASKETS]
    upper = max(r.raw_cost for r in stock.values()) * (shop.CARRIED_SLOTS - 1)
    return dict(schema="stoneage.quest.courier.wallet-contrast.r1",
                evidence=dict(map_blob=home.PIN, draft_sha256=DRAFT_SHA, setup_sha256=SETUP_SHA256,
                              counter_sha256=shop.INDEX_PIN[1], courier_cap=CAP),
                first_delivery_max_balance=CAP-1000,
                # A generous bound for this one stock list, starting empty
                # and reserving one slot. It excludes any reuse of slots.
                empty_bag_single_counter_no_reuse_max_spend=upper,
                cases=rows, checkpoints=sum(r["checkpoints"] for r in rows),
                failed_replacements=sum(r["failed_replacements"] for r in rows),
                limits=dict(temporary_saves=True, synthetic_actors=True, initial_unrelated_items=1, synthetic_offers=True,
                            synthetic_positions=True, npc_presence_fixture=True, ordinary_rate=1.0,
                            travel_verified=False, live_shop=False, native_execution=False,
                            character_creation=False, user_save_modified=False, original_assets=False))


if __name__ == "__main__":
    print(serialize(report()))
