#!/usr/bin/env python3
"""Versioned local persistence for the single-player historical domain.

This is a reconstruction DESIGN boundary, not a recovered historical save or
account format. It serializes only persistent player-owned state. Static master
data, transient world objects, active interaction sessions, battle sessions and
network/account-server concepts are intentionally excluded.
"""

from __future__ import annotations

import json
import math
from types import MappingProxyType
from typing import Any, Mapping

from tools.stoneage_singleplayer_domain import (
    EnemyVariantId,
    EquipmentSlot,
    EquippedItem,
    InventoryItem,
    InventorySlot,
    ItemTemplateId,
    PetActor,
    PetGrowthState,
    PetSkill,
    PetSlot,
    PetTemplateId,
    PersistentPlayerState,
    PlayerState,
    SinglePlayerHistoricalDomain,
)


LEGACY_PERSISTENCE_SCHEMA = "stoneage.singleplayer.persistence.r1"
PET_GROWTH_PERSISTENCE_SCHEMA = "stoneage.singleplayer.persistence.r2"
VARIABLE_AI_PERSISTENCE_SCHEMA = "stoneage.singleplayer.persistence.r3"
PERSISTENCE_SCHEMA = "stoneage.singleplayer.persistence.r4"
DEATH_COUNT_PERSISTENCE_SCHEMA = "stoneage.singleplayer.persistence.r5"
EQUIPMENT_PERSISTENCE_SCHEMA = "stoneage.singleplayer.persistence.r6"
_LEGACY_TOP_LEVEL_KEYS = {"schema", "character", "inventory", "pets"}
_R4_KEYS = _LEGACY_TOP_LEVEL_KEYS | {"default_pet_slot"}
_TOP_LEVEL_KEYS = _R4_KEYS | {"dead_pet_count"}
_R6_KEYS = _TOP_LEVEL_KEYS | {"equipment"}


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError(f"duplicate JSON field in save: {name!r}")
        fields[name] = value
    return fields


def _finite_number(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("non-finite number in save")
    return value


def parse_save_json(data: str) -> Any:
    """Use the same lossless field checks at every save envelope boundary."""
    # parse_constant alone misses valid-looking exponents that overflow float.
    return json.loads(
        str(data), object_pairs_hook=_unique_fields,
        parse_constant=_finite_number, parse_float=_finite_number,
    )


def _copy_save_value(value: Any) -> Any:
    """Detach validated JSON containers in both directions without changing field names."""
    if isinstance(value, dict):
        # json.dumps silently converts numeric, boolean and null keys to strings.
        if any(not isinstance(key, str) for key in value):
            raise ValueError("save object keys must be strings")
        return {key: _copy_save_value(child) for key, child in value.items()}
    if isinstance(value, list):
        return [_copy_save_value(child) for child in value]
    if isinstance(value, tuple):
        return tuple(_copy_save_value(child) for child in value)
    return value


def _plain_mapping(value: Mapping[str, Any], *, label: str) -> dict[str, Any]:
    out = dict(value)
    try:
        # Validate cycles, finite numbers and supported types before descending.
        json.dumps(out, ensure_ascii=False, allow_nan=False)
        return _copy_save_value(out)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError(f"{label} contains non-JSON state") from exc


def _json_integer(value: Any, *, label: str) -> int:
    """Reject silent truncation/coercion of persisted numeric pet/item state."""
    if type(value) is not int:  # bool, float and string are not JSON integers.
        raise ValueError(f"{label} must be a JSON integer")
    return value


def _death_count(value: Any) -> int:
    value = _json_integer(value, label="dead_pet_count")
    if value < 0:
        raise ValueError("dead_pet_count cannot be negative")
    return value


def dump_persistent_state(
    state: PersistentPlayerState,
) -> dict[str, Any]:
    # A default battle pet is a selection of an owned pet, never a free slot.
    if state.default_pet_slot is not None and state.default_pet_slot not in state.pets:
        raise ValueError("default pet slot must reference an owned pet")

    character = None
    if state.character is not None:
        character = _plain_mapping(state.character.fields, label="character")

    inventory = []
    for slot, item in sorted(state.inventory.items()):
        if slot != item.slot:
            raise ValueError("inventory dictionary key does not match item slot")
        inventory.append(
            {
                "slot": slot.value,
                "template_id": _json_integer(item.template_id.value, label="item template ID"),
                "view": _plain_mapping(item.view, label=f"inventory slot {slot.value}"),
            }
        )

    equipment = []
    for slot, item in sorted(state.equipment.items()):
        if not isinstance(slot, EquipmentSlot) or not isinstance(item, EquippedItem) or slot != item.slot:
            raise ValueError("equipment dictionary key does not match equipment slot")
        template_id = _json_integer(item.template_id.value, label="equipment template ID")
        if template_id < 0:
            raise ValueError("equipment template ID cannot be negative")
        equipment.append({"slot":slot.value,"template_id":template_id,
                          "view":_plain_mapping(item.view,label=f"equipment slot {slot.value}")})

    pets = []
    for slot, pet in sorted(state.pets.items()):
        if slot != pet.slot:
            raise ValueError("pet dictionary key does not match pet slot")
        pets.append(
            {
                "slot": slot.value,
                "variant_id": _json_integer(pet.variant_id.value, label="pet variant ID"),
                "template_id": _json_integer(pet.template_id.value, label="pet template ID"),
                "state": _plain_mapping(pet.state, label=f"pet slot {slot.value}"),
                "growth": (
                    None
                    if pet.growth is None
                    else {
                        "pet_rank": _json_integer(
                            pet.growth.pet_rank, label="pet rank"
                        ),
                        "alloc_point": _json_integer(
                            pet.growth.alloc_point, label="pet alloc point"
                        ),
                        "internal_vital": _json_integer(
                            pet.growth.internal_vital, label="pet internal_vital"
                        ),
                        "internal_strength": _json_integer(
                            pet.growth.internal_strength, label="pet internal_strength"
                        ),
                        "internal_toughness": _json_integer(
                            pet.growth.internal_toughness, label="pet internal_toughness"
                        ),
                        "internal_dexterity": _json_integer(
                            pet.growth.internal_dexterity, label="pet internal_dexterity"
                        ),
                        "variable_ai": _json_integer(
                            pet.growth.variable_ai, label="pet variable AI"
                        ),
                    }
                ),
                "skills": [
                    {
                        "template_id": _json_integer(skill.template_id, label="pet skill template ID"),
                        "view": _plain_mapping(
                            skill.view,
                            label=f"pet slot {slot.value} skill {skill.template_id}",
                        ),
                    }
                    for skill in pet.skills
                ],
            }
        )

    # Keep the established R4 byte contract for the zero baseline.
    # Only the extra counter requires an R5 reader.
    deaths = _death_count(state.dead_pet_count)
    return {
        "schema": (EQUIPMENT_PERSISTENCE_SCHEMA if equipment else
                   DEATH_COUNT_PERSISTENCE_SCHEMA if deaths else PERSISTENCE_SCHEMA),
        "character": character,
        **({"dead_pet_count": deaths} if deaths or equipment else {}),
        **({"equipment":equipment} if equipment else {}),
        "inventory": inventory,
        "pets": pets,
        "default_pet_slot": (
            None
            if state.default_pet_slot is None
            else _json_integer(state.default_pet_slot.value, label="default pet slot")
        ),
    }


def _require_exact_top_level(
    payload: Mapping[str, Any],
    *,
    schema: str,
) -> None:
    expected = _LEGACY_TOP_LEVEL_KEYS
    if schema == PERSISTENCE_SCHEMA:
        expected = _R4_KEYS
    elif schema == DEATH_COUNT_PERSISTENCE_SCHEMA:
        expected = _TOP_LEVEL_KEYS
    elif schema == EQUIPMENT_PERSISTENCE_SCHEMA:
        expected = _R6_KEYS
    keys = set(payload)
    if any(not isinstance(key, str) for key in keys):
        raise ValueError("persistent payload keys must be strings")
    missing = expected - keys
    extra = keys - expected
    if missing:
        raise ValueError(f"persistent payload missing keys: {sorted(missing)}")
    if extra:
        raise ValueError(f"persistent payload has unknown keys: {sorted(extra)}")


def load_persistent_state(payload: Mapping[str, Any]) -> PersistentPlayerState:
    schema = payload.get("schema")
    if schema not in {
        LEGACY_PERSISTENCE_SCHEMA,
        PET_GROWTH_PERSISTENCE_SCHEMA,
        VARIABLE_AI_PERSISTENCE_SCHEMA,
        PERSISTENCE_SCHEMA,
        DEATH_COUNT_PERSISTENCE_SCHEMA,
        EQUIPMENT_PERSISTENCE_SCHEMA,
    }:
        raise ValueError(f"unsupported persistence schema: {schema}")
    _require_exact_top_level(payload, schema=str(schema))

    default_pet_slot = (
        None
        if payload.get("default_pet_slot") is None
        else PetSlot(_json_integer(payload["default_pet_slot"], label="default pet slot"))
    )
    # R1–R4 did not carry this counter. Preserve their old zero baseline.
    state = PersistentPlayerState(
        default_pet_slot=default_pet_slot,
        dead_pet_count=_death_count(payload.get("dead_pet_count", 0)),
    )

    character = payload["character"]
    if character is not None:
        if not isinstance(character, Mapping):
            raise ValueError("character payload must be an object or null")
        state.character = PlayerState(MappingProxyType(_plain_mapping(character, label="character")))

    seen_inventory: set[int] = set()
    inventory = payload["inventory"]
    if not isinstance(inventory, list):
        raise ValueError("inventory payload must be a list")
    for row in inventory:
        if not isinstance(row, Mapping):
            raise ValueError("inventory entry must be an object")
        if set(row) != {"slot", "template_id", "view"}:
            raise ValueError("inventory entry has unexpected shape")
        slot = InventorySlot(_json_integer(row["slot"], label="inventory slot"))
        if slot.value in seen_inventory:
            raise ValueError(f"duplicate inventory slot {slot.value}")
        seen_inventory.add(slot.value)
        if not isinstance(row["view"], Mapping):
            raise ValueError("inventory view must be an object")
        item = InventoryItem(
            slot=slot,
            template_id=ItemTemplateId(_json_integer(row["template_id"], label="item template ID")),
            view=MappingProxyType(_plain_mapping(row["view"], label="inventory item")),
        )
        state.inventory[slot] = item

    # Earlier schemas carry no equipment field. Never infer it from carried slots.
    if schema == EQUIPMENT_PERSISTENCE_SCHEMA:
        rows = payload["equipment"]
        if not isinstance(rows,list) or not rows:
            raise ValueError("R6 equipment must be a nonempty list")
        for row in rows:
            if not isinstance(row,Mapping) or set(row)!={"slot","template_id","view"}:
                raise ValueError("equipment entry has unexpected shape")
            slot=EquipmentSlot(_json_integer(row["slot"],label="equipment slot"))
            template_id=_json_integer(row["template_id"],label="equipment template ID")
            if slot in state.equipment or template_id<0 or not isinstance(row["view"],Mapping):
                raise ValueError("invalid or duplicate equipment entry")
            state.equipment[slot]=EquippedItem(slot,ItemTemplateId(template_id),
                MappingProxyType(_plain_mapping(row["view"],label="equipment item")))

    seen_pets: set[int] = set()
    pets = payload["pets"]
    if not isinstance(pets, list):
        raise ValueError("pets payload must be a list")
    for row in pets:
        if not isinstance(row, Mapping):
            raise ValueError("pet entry must be an object")
        expected_pet_keys = {
            "slot",
            "variant_id",
            "template_id",
            "state",
            "skills",
        }
        if schema != LEGACY_PERSISTENCE_SCHEMA:
            expected_pet_keys.add("growth")
        if set(row) != expected_pet_keys:
            raise ValueError("pet entry has unexpected shape")
        slot = PetSlot(_json_integer(row["slot"], label="pet slot"))
        if slot.value in seen_pets:
            raise ValueError(f"duplicate pet slot {slot.value}")
        seen_pets.add(slot.value)
        if not isinstance(row["state"], Mapping):
            raise ValueError("pet state must be an object")
        if not isinstance(row["skills"], list):
            raise ValueError("pet skills must be a list")

        skills = []
        for skill_row in row["skills"]:
            if not isinstance(skill_row, Mapping):
                raise ValueError("pet skill entry must be an object")
            if set(skill_row) != {"template_id", "view"}:
                raise ValueError("pet skill entry has unexpected shape")
            if not isinstance(skill_row["view"], Mapping):
                raise ValueError("pet skill view must be an object")
            skills.append(
                PetSkill(
                    template_id=_json_integer(skill_row["template_id"], label="pet skill template ID"),
                    view=MappingProxyType(_plain_mapping(skill_row["view"], label="pet skill")),
                )
            )

        growth = None
        if schema != LEGACY_PERSISTENCE_SCHEMA and row["growth"] is not None:
            growth_row = row["growth"]
            if not isinstance(growth_row, Mapping):
                raise ValueError("pet growth must be an object or null")
            expected_growth_keys = {
                "pet_rank",
                "alloc_point",
                "internal_vital",
                "internal_strength",
                "internal_toughness",
                "internal_dexterity",
            }
            if schema not in {LEGACY_PERSISTENCE_SCHEMA, PET_GROWTH_PERSISTENCE_SCHEMA}:
                expected_growth_keys.add("variable_ai")
            if set(growth_row) != expected_growth_keys:
                raise ValueError("pet growth entry has unexpected shape")
            growth = PetGrowthState(
                pet_rank=_json_integer(growth_row["pet_rank"], label="pet rank"),
                alloc_point=_json_integer(growth_row["alloc_point"], label="pet alloc point"),
                internal_vital=_json_integer(growth_row["internal_vital"], label="pet internal_vital"),
                internal_strength=_json_integer(growth_row["internal_strength"], label="pet internal_strength"),
                internal_toughness=_json_integer(growth_row["internal_toughness"], label="pet internal_toughness"),
                internal_dexterity=_json_integer(growth_row["internal_dexterity"], label="pet internal_dexterity"),
                variable_ai=(
                    _json_integer(growth_row["variable_ai"], label="pet variable AI")
                    if schema not in {LEGACY_PERSISTENCE_SCHEMA, PET_GROWTH_PERSISTENCE_SCHEMA}
                    else 0
                ),
            )

        pet = PetActor(
            slot=slot,
            variant_id=EnemyVariantId(_json_integer(row["variant_id"], label="pet variant ID")),
            template_id=PetTemplateId(_json_integer(row["template_id"], label="pet template ID")),
            runtime_object_id=None,
            state=MappingProxyType(_plain_mapping(row["state"], label="pet state")),
            skills=tuple(skills),
            growth=growth,
        )
        state.pets[slot] = pet

    # Reject a selection pointing at an empty roster slot before battle use.
    if state.default_pet_slot is not None and state.default_pet_slot not in state.pets:
        raise ValueError("default pet slot must reference an owned pet")

    return state


def encode_persistent_state(state: PersistentPlayerState) -> str:
    return json.dumps(
        dump_persistent_state(state),
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def decode_persistent_state(data: str) -> PersistentPlayerState:
    try:
        payload = parse_save_json(data)
    except json.JSONDecodeError as exc:
        raise ValueError("invalid persistence JSON") from exc
    if not isinstance(payload, Mapping):
        raise ValueError("persistent payload root must be an object")
    return load_persistent_state(payload)


def restore_domain_persistent_state(
    domain: SinglePlayerHistoricalDomain,
    payload: Mapping[str, Any],
) -> PersistentPlayerState:
    restored = load_persistent_state(payload)
    domain.persistent = restored
    return restored
