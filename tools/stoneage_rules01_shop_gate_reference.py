#!/usr/bin/env python3
"""RULES-01: source-bounded successful shop-to-owned-item reference join.

This is a modern deterministic evidence adapter for the recovered25 scenario,
NOT a claim about Taiwan-v1/JSS1999 shop inventories, original quest rewards,
or original commercial-server durability. The historical normal buy function
has non-atomic abnormal allocation failures; this adapter deliberately covers
only complete normal success and the two pre-mutation rejection cases.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Any, Mapping

from tools.stoneage_item_shop_model import simulate_purchase
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, PlayerState,
)
from tools.stoneage_singleplayer_persistence import (
    _plain_mapping, decode_persistent_state, encode_persistent_state,
)


def _copy_item_view(view):
    """Use the same key, finite-value and deep-copy rules as a save/reload."""
    if not isinstance(view, Mapping):
        raise ValueError("item client-view values must be supplied as a mapping")
    return MappingProxyType(_plain_mapping(view, label="shop item view"))


@dataclass(frozen=True)
class BoundedOrdinaryShopOffer:
    """All concrete values are caller-supplied; no historical IDs are guessed."""

    source_profile: str
    evidence_role: str
    source_receipt: str
    offered_item_id: int
    selected_item_id: int
    item_view: Mapping[str, Any]
    base_cost: int
    buy_rate: float
    usable_slot_count: int
    override_cost: int | None = None

    def __post_init__(self) -> None:
        if self.source_profile != "recovered25" or self.evidence_role != "LATER_RECOVERED":
            raise ValueError("ordinary shop join requires explicit later recovered25 provenance")
        if not isinstance(self.source_receipt, str) or not self.source_receipt.strip():
            raise ValueError("source receipt or explicitly labeled test fixture is required")
        # JSON booleans, decimal numbers and numeric strings are not slot counts,
        # item identities or money. In particular, a real item ID of 0 is valid.
        if any(type(i) is not int or i < 0 for i in (self.offered_item_id, self.selected_item_id)):
            raise ValueError("item id must be a nonnegative integer")
        if self.offered_item_id != self.selected_item_id:
            raise ValueError("chosen item must match the supplied shop offer")
        costs = (self.base_cost,) if self.override_cost is None else (self.base_cost, self.override_cost)
        if any(type(cost) is not int or cost < 0 for cost in costs):
            raise ValueError("shop cost must be a nonnegative integer")
        if type(self.buy_rate) not in (float, int) or self.buy_rate < 0:
            raise ValueError("buy rate must be finite and nonnegative")
        try:
            rate = float(self.buy_rate)
            cost = self.base_cost if self.override_cost is None else self.override_cost
            if not math.isfinite(rate) or not math.isfinite(cost * rate):
                raise ValueError("buy rate or unit price is not finite")
        except OverflowError as exc:
            raise ValueError("buy rate or unit price overflow") from exc
        if type(self.usable_slot_count) is not int or not 1 <= self.usable_slot_count <= 20:
            raise ValueError("usable inventory capacity must be explicitly within 1..20")
        object.__setattr__(self, "item_view", _copy_item_view(self.item_view))


@dataclass(frozen=True)
class BoundedPurchaseResult:
    session: LocalRuntimeSessionState
    purchased: bool
    reason: str
    inventory_slot: int | None
    source_profile: str = "recovered25"
    evidence_role: str = "LATER_RECOVERED"
    original_commercial_save_proven: bool = False
    original_quest_award_proven: bool = False


def apply_normal_single_item_purchase(
    session: LocalRuntimeSessionState, offer: BoundedOrdinaryShopOffer
) -> BoundedPurchaseResult:
    """Join source-shaped normal buy outcome to modern persistent item ownership.

    The exact item, shop rate, capacity, item view and source/fixture identity
    must be supplied. No implicit reward, warp, fee payment or server save occurs.
    """
    if not isinstance(offer, BoundedOrdinaryShopOffer):
        raise TypeError("expected a validated ordinary shop offer")
    if session.world_profile != offer.source_profile:
        raise ValueError("purchase source profile differs from current world")
    persistent = session.player_state
    if persistent.character is None or "gold" not in persistent.character.fields:
        raise ValueError("current authoritative Stone/gold state is unavailable")
    gold = persistent.character.fields["gold"]
    if type(gold) is not int or gold < 0:
        raise ValueError("current Stone/gold must be a nonnegative integer")
    used = set()
    for slot, item in persistent.inventory.items():
        if not isinstance(slot, InventorySlot) or not isinstance(item, InventoryItem):
            raise ValueError("inventory contains an invalid occupied source slot")
        index = slot.value
        if not 0 <= index < offer.usable_slot_count or slot != item.slot:
            raise ValueError("inventory contains an invalid occupied source slot")
        used.add(index)
    free = [i for i in range(offer.usable_slot_count) if i not in used]
    outcome = simulate_purchase(
        gold=gold,
        base_cost=offer.base_cost,
        requested_quantity=1,
        empty_inventory_slots=len(free),
        buy_rate=float(offer.buy_rate),
        override_cost=offer.override_cost,
    )
    if not outcome["success"]:
        return BoundedPurchaseResult(
            session=session, purchased=False, reason=outcome["reason"], inventory_slot=None
        )
    if outcome["quantity"] != 1 or outcome["items_added"] != 1 or not free:
        raise AssertionError("normal single-item purchase invariant violated")

    # Clone before any mutation: an old-server partial-create case is not
    # representable as a successful modern inventory mutation.
    from dataclasses import replace

    state = decode_persistent_state(encode_persistent_state(persistent))
    slot = InventorySlot(free[0])
    state.inventory[slot] = InventoryItem(
        slot=slot,
        template_id=ItemTemplateId(offer.selected_item_id),
        # Detach each result, including nested lists and dictionaries.
        view=_copy_item_view(offer.item_view),
    )
    values = dict(state.character.fields)
    values["gold"] = int(outcome["gold_after"])
    state.character = PlayerState(MappingProxyType(values))
    return BoundedPurchaseResult(
        session=replace(session, player_state=state),
        purchased=True,
        reason="normal_purchase_complete",
        inventory_slot=slot.value,
    )
