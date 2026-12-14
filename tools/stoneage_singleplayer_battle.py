#!/usr/bin/env python3
"""Encounter-to-battle lifecycle boundary for the single-player reconstruction.

The recovered encounter chain selects identity and level. Exact enemy-count,
birth randoms, active allied pet selection, commands, AI, drops and final
battle result remain explicit caller inputs until their historical boundaries
are independently closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from tools.stoneage_battle_core_model import (
    BattleDropItem,
    early_action_value,
    effective_defense_newpower,
    effective_defense_preserved_old,
    physical_base_damage,
)
from tools.stoneage_player_growth_model import EXP_PROFILES
from tools.stoneage_singleplayer_domain import (
    EncounterRequest,
    GroupEncounterRequest,
    MapPosition,
    PetActor,
    PetGrowthState,
    PetSlot,
    PlayerState,
    SinglePlayerHistoricalDomain,
)
from tools.stoneage_tw10_25_bridge_model import (
    PetBirthBridgeState,
    PetTemplateBridge,
)
from tools.stoneage_tw10_25_encounter_bridge import EnemyVariantBridge


PLAYER_SIDE = "player"
ENEMY_SIDE = "enemy"
# Optional local provenance in the existing extensible state dictionaries.
# Never infer it from a threshold, slot number or historical field.
LOCAL_EXP_PROFILE = "_local_exp_profile"


@dataclass(frozen=True)
class BattleParticipant:
    participant_id: str
    side: str
    kind: str
    level: int
    hp: int
    max_hp: int
    attack: int
    defense: int
    quick: int
    name: str | None
    fixed_vital: int | None = None
    fixed_ai: int | None = None
    source_variant_id: int | None = None
    source_template_id: int | None = None
    source_pet_slot: int | None = None
    reward_exp: int | None = None
    reward_items: tuple[BattleDropItem, ...] = ()
    capturable: bool | None = None
    capture_default: int | None = None

    def __post_init__(self) -> None:
        # Identity must remain exact through battle placement and settlement.
        # Do not allow a numeric or string-like object to alias an actor ID.
        if type(self.participant_id) is not str:
            raise ValueError("battle participant IDs must be strings")
        if self.source_pet_slot is not None:
            PetSlot(self.source_pet_slot)

    def initiative(self, random_subtract: int) -> int:
        return early_action_value(self.quick, int(random_subtract))


@dataclass
class _PersistentSettlement:
    """One in-process commit per live encounter. Never part of save data."""

    committed: bool = False
    # Strong references distinguish even equal pets without a persistent ID.
    # Bare calculation fixtures can construct a session without an owning world.
    roster: dict[PetSlot, PetActor] | None = field(default=None, repr=False)
    replay: bool = False

    def verify_occupants(
        self, current: Mapping[PetSlot, PetActor], selected: set[PetSlot],
        updated: set[PetSlot],
    ) -> None:
        if self.roster is None:
            return
        # End-of-battle HP normalization visits newly captured pets too.
        # Empty slots had no former occupant whose updates could be misdirected.
        for slot in selected | updated.intersection(self.roster):
            if slot not in current:
                raise KeyError(f"battle outcome references missing pet slot {slot.value}")
            original = self.roster.get(slot)
            actual = current[slot]
            if actual is original:
                continue
            # The coordinator decodes a separate copy for each snapshot projection.
            if self.replay and original is not None and actual == original:
                continue
            raise ValueError(f"pet in slot {slot.value} changed since battle entry")


@dataclass(frozen=True)
class BattleSession:
    origin_position: MapPosition
    encounter: EncounterRequest | GroupEncounterRequest
    player: BattleParticipant
    allied_pets: tuple[BattleParticipant, ...]
    enemies: tuple[BattleParticipant, ...]
    evidence_profile: str = "DESCENDANT_BATTLE_CORE_R1"
    ride_pet: BattleParticipant | None = None
    # Ordinary round/capture replacements retain the same commit guard.
    _settlement: _PersistentSettlement = field(
        default_factory=_PersistentSettlement, compare=False, repr=False
    )

    # A roster selection can survive an entry rejection without becoming
    # an active battle default. Only explicit entry authorities may set this.
    retained_inactive_default_pet_slot: int | None = None

    def __post_init__(self) -> None:
        retained = self.retained_inactive_default_pet_slot
        if retained is None:
            return
        slot = PetSlot(retained)
        if any(p.source_pet_slot == slot.value for p in self.allied_pets):
            raise ValueError("retained inactive default cannot be an active ally")
        roster = self._settlement.roster
        if roster is None or slot not in roster or roster[slot].slot != slot:
            raise ValueError("retained inactive default requires exact owned roster snapshot")

    def for_snapshot_replay(self) -> BattleSession:
        """Isolate a projection onto a fresh copy of the pre-settlement player."""
        roster = self._settlement.roster
        return replace(self, _settlement=_PersistentSettlement(
            roster=None if roster is None else dict(roster), replay=True))


@dataclass(frozen=True)
class BattleOutcome:
    result: str
    player_updates: Mapping[str, Any]
    pet_updates: Mapping[int, Mapping[str, Any]]
    pet_growth_updates: Mapping[int, PetGrowthState] | None = None
    player_exp_profile: str | None = None
    pet_exp_profile: str | None = None


@dataclass(frozen=True)
class BattleReturn:
    result: str
    world_position: MapPosition
    player: PlayerState
    pets: Mapping[PetSlot, PetActor]


def _require_int(fields: Mapping[str, Any], name: str) -> int:
    if name not in fields:
        raise ValueError(f"battle participant requires field {name}")
    return int(fields[name])


def _require_name(fields: Mapping[str, Any]) -> str:
    value = fields.get("name")
    if value is None:
        raise ValueError("battle participant requires name")
    return str(value)


def player_participant(state: PlayerState) -> BattleParticipant:
    fields = state.fields
    return BattleParticipant(
        participant_id="player",
        side=PLAYER_SIDE,
        kind="player",
        level=_require_int(fields, "level"),
        hp=_require_int(fields, "hp"),
        max_hp=_require_int(fields, "max_hp"),
        attack=_require_int(fields, "attack"),
        defense=_require_int(fields, "defense"),
        quick=_require_int(fields, "quick"),
        name=_require_name(fields),
        fixed_vital=(
            int(fields["vital"]) if fields.get("vital") is not None else None
        ),
    )


def allied_pet_participant(pet: PetActor) -> BattleParticipant:
    fields = pet.state
    return BattleParticipant(
        participant_id=f"pet:{pet.slot.value}",
        side=PLAYER_SIDE,
        kind="pet",
        level=_require_int(fields, "level"),
        hp=_require_int(fields, "hp"),
        max_hp=_require_int(fields, "max_hp"),
        attack=_require_int(fields, "attack"),
        defense=_require_int(fields, "defense"),
        quick=_require_int(fields, "quick"),
        name=_require_name(fields),
        fixed_ai=(
            int(fields["ai"]) if fields.get("ai") is not None else None
        ),
        source_variant_id=pet.variant_id.value,
        source_template_id=pet.template_id.value,
        source_pet_slot=pet.slot.value,
    )


def enemy_participant_from_spawn_state(
    variant: EnemyVariantBridge,
    template: PetTemplateBridge,
    birth: PetBirthBridgeState,
    *,
    spawn_index: int,
    reward_items: Sequence[BattleDropItem] = (),
) -> BattleParticipant:
    spawn_index = int(spawn_index)
    if spawn_index < 0:
        raise ValueError("spawn_index must be >= 0")
    if variant.tempno != template.tempno:
        raise ValueError("enemy variant/template identity mismatch")
    if birth.template_ref.namespace != "enemybase.TEMPNO":
        raise ValueError("enemy birth uses unexpected template namespace")
    if int(birth.template_ref.template_id) != template.tempno:
        raise ValueError("enemy birth template does not match enemy template")
    reward_items=tuple(reward_items)
    if len(reward_items) > 10:
        raise ValueError("enemy reward items exceed ten source item slots")
    if len({item.instance_id for item in reward_items}) != len(reward_items):
        raise ValueError("enemy reward item instance ids must be unique")

    projection = birth.combat_projection()
    return BattleParticipant(
        participant_id=f"enemy:{variant.enemy_id}:{spawn_index}",
        side=ENEMY_SIDE,
        kind="enemy",
        level=int(projection["level"]),
        hp=int(projection["hp"]),
        max_hp=int(projection["max_hp"]),
        attack=int(projection["attack"]),
        defense=int(projection["defense"]),
        quick=int(projection["quick"]),
        name=(None if template.name is None else str(template.name)),
        fixed_vital=int(birth.internal_vital),
        fixed_ai=int(projection["ai"]),
        source_variant_id=variant.enemy_id,
        source_template_id=template.tempno,
        reward_exp=int(variant.exp_override),
        reward_items=reward_items,
        capturable=bool(variant.capturable),
        capture_default=(
            None if template.capture_default is None
            else int(template.capture_default)
        ),
    )


def enemy_participant_from_birth(
    encounter: EncounterRequest,
    variant: EnemyVariantBridge,
    template: PetTemplateBridge,
    birth: PetBirthBridgeState,
    *,
    spawn_index: int,
    reward_items: Sequence[BattleDropItem] = (),
) -> BattleParticipant:
    spawn_index = int(spawn_index)
    if not 0 <= spawn_index < encounter.max_enemy_count:
        raise ValueError("spawn_index outside encounter enemy-count boundary")
    if variant.enemy_id != encounter.enemy_variant_id.value:
        raise ValueError("enemy variant does not match EncounterRequest")
    if variant.tempno != encounter.pet_template_id.value:
        raise ValueError("enemy template identity does not match EncounterRequest")
    if template.tempno != encounter.pet_template_id.value:
        raise ValueError("pet template does not match EncounterRequest")
    if int(birth.template_ref.template_id) != encounter.pet_template_id.value:
        raise ValueError("enemy birth template does not match EncounterRequest")
    if birth.level != encounter.level:
        raise ValueError("enemy birth level does not match EncounterRequest")
    return enemy_participant_from_spawn_state(
        variant,
        template,
        birth,
        spawn_index=spawn_index,
        reward_items=reward_items,
    )


def _owned_participant(
    domain: SinglePlayerHistoricalDomain, slot: PetSlot, role: str
) -> BattleParticipant:
    pet = domain.persistent.pets.get(slot)
    if pet is None:
        raise KeyError(f"{role} pet slot {slot.value} is not populated")
    if pet.slot != slot:
        raise ValueError(f"{role} pet does not match roster slot {slot.value}")
    return allied_pet_participant(pet)


def _allied_battle_participants(
    domain: SinglePlayerHistoricalDomain,
    allied_pet_slots: Sequence[int],
) -> tuple[BattleParticipant, ...]:
    allies = []
    seen_slots: set[int] = set()
    for raw_slot in allied_pet_slots:
        slot = PetSlot(raw_slot)
        if slot.value in seen_slots:
            raise ValueError(f"duplicate allied pet slot {slot.value}")
        seen_slots.add(slot.value)
        allies.append(_owned_participant(domain, slot, "allied"))
    return tuple(allies)


def _ride_pet_reward_recipient(
    domain: SinglePlayerHistoricalDomain,
    ride_pet_slot: int | None,
) -> BattleParticipant | None:
    """Snapshot the owned pet selected by CHAR_RIDEPET for reward attribution.

    Stable BATTLE_getRidePet() resolves this pet through the player's owned-pet
    slot only after a player actor receives kill profit. It is therefore kept
    separate from the active allied battle-actor list.
    """
    if ride_pet_slot is None:
        return None
    return _owned_participant(domain, PetSlot(ride_pet_slot), "ride")


def begin_group_battle(
    domain: SinglePlayerHistoricalDomain,
    encounter: GroupEncounterRequest,
    *,
    enemies: Sequence[BattleParticipant],
    allied_pet_slots: Sequence[int] = (),
    ride_pet_slot: int | None = None,
) -> BattleSession:
    position = domain.world.player_position
    if position is None:
        raise ValueError("world position is required before battle")
    if position != encounter.position:
        raise ValueError(
            "GroupEncounterRequest position no longer matches world position"
        )
    if domain.persistent.character is None:
        raise ValueError("player state is required before battle")

    enemy_tuple = tuple(enemies)
    if not enemy_tuple:
        raise ValueError("battle requires at least one enemy spawn")
    if len(enemy_tuple) > encounter.max_enemy_count:
        raise ValueError("enemy spawn count exceeds group encounter boundary")

    participant_ids: set[str] = set()
    for enemy in enemy_tuple:
        if enemy.side != ENEMY_SIDE or enemy.kind != "enemy":
            raise ValueError("enemy list contains a non-enemy participant")
        if enemy.participant_id in participant_ids:
            raise ValueError(f"duplicate battle participant id {enemy.participant_id}")
        participant_ids.add(enemy.participant_id)

    return BattleSession(
        origin_position=position,
        encounter=encounter,
        player=player_participant(domain.persistent.character),
        allied_pets=_allied_battle_participants(domain, allied_pet_slots),
        enemies=enemy_tuple,
        ride_pet=_ride_pet_reward_recipient(domain, ride_pet_slot),
        _settlement=_PersistentSettlement(roster=dict(domain.persistent.pets)),
    )


def begin_battle(
    domain: SinglePlayerHistoricalDomain,
    encounter: EncounterRequest,
    *,
    enemies: Sequence[BattleParticipant],
    allied_pet_slots: Sequence[int] = (),
    ride_pet_slot: int | None = None,
) -> BattleSession:
    position = domain.world.player_position
    if position is None:
        raise ValueError("world position is required before battle")
    if position != encounter.position:
        raise ValueError("EncounterRequest position no longer matches world position")
    if domain.persistent.character is None:
        raise ValueError("player state is required before battle")

    enemy_tuple = tuple(enemies)
    if not enemy_tuple:
        raise ValueError("battle requires at least one explicit enemy spawn")
    if len(enemy_tuple) > encounter.max_enemy_count:
        raise ValueError("enemy spawn count exceeds EncounterRequest boundary")
    for enemy in enemy_tuple:
        if enemy.side != ENEMY_SIDE or enemy.kind != "enemy":
            raise ValueError("enemy list contains a non-enemy participant")
        if enemy.source_variant_id != encounter.enemy_variant_id.value:
            raise ValueError("battle enemy variant does not match EncounterRequest")
        if enemy.source_template_id != encounter.pet_template_id.value:
            raise ValueError("battle enemy template does not match EncounterRequest")
        if enemy.level != encounter.level:
            raise ValueError("battle enemy level does not match EncounterRequest")

    return BattleSession(
        origin_position=position,
        encounter=encounter,
        player=player_participant(domain.persistent.character),
        allied_pets=_allied_battle_participants(domain, allied_pet_slots),
        enemies=enemy_tuple,
        ride_pet=_ride_pet_reward_recipient(domain, ride_pet_slot),
        _settlement=_PersistentSettlement(roster=dict(domain.persistent.pets)),
    )


def preview_physical_damage(
    attacker: BattleParticipant,
    defender: BattleParticipant,
    *,
    random_value: int,
    defense_profile: str,
    stone: bool = False,
) -> int:
    """Apply the recovered descendant physical core with an explicit profile.

    The original JSS-era defense generation is unresolved, so callers must
    select either the compiled descendant newpower branch or the preserved old
    mixed-stat branch.
    """
    if defense_profile == "newpower_70pct":
        effective = effective_defense_newpower(defender.defense, stone=stone)
    elif defense_profile == "preserved_old_mixed":
        if defender.fixed_vital is None:
            raise ValueError(
                "preserved_old_mixed requires explicit defender fixed_vital"
            )
        effective = effective_defense_preserved_old(
            defender.defense,
            defender.quick,
            defender.fixed_vital,
            stone=stone,
        )
    else:
        raise ValueError(f"unknown defense profile: {defense_profile}")
    return physical_base_damage(attacker.attack, effective, int(random_value))


def _updated_existing_fields(
    current: Mapping[str, Any],
    updates: Mapping[str, Any],
    *,
    subject: str,
    exp_profile: str | None = None,
) -> Mapping[str, Any]:
    merged = dict(current)
    for key, value in updates.items():
        if key == LOCAL_EXP_PROFILE:
            raise ValueError(f"{subject} EXP profile cannot be patched directly")
        if key not in merged:
            raise ValueError(f"{subject} update introduces unknown field {key}")
        merged[key] = value
    if "exp" in updates and exp_profile is not None:
        if type(exp_profile) is not str or exp_profile not in EXP_PROFILES:
            raise ValueError(f"{subject} unknown EXP profile")
        if LOCAL_EXP_PROFILE in current and current[LOCAL_EXP_PROFILE] != exp_profile:
            raise ValueError(f"{subject} saved EXP profile differs from the requested profile")
        merged[LOCAL_EXP_PROFILE] = exp_profile
    return MappingProxyType(merged)


def apply_battle_outcome(
    domain: SinglePlayerHistoricalDomain,
    session: BattleSession,
    outcome: BattleOutcome,
) -> BattleReturn:
    """Return an explicit battle result to persistent world state.

    No victory, EXP, drop, death or healing rule is inferred here. Those values
    must already be present in the supplied outcome from a validated battle
    resolution layer.
    """
    if domain.world.player_position != session.origin_position:
        raise ValueError("world position changed while battle session was active")
    if domain.persistent.character is None:
        raise ValueError("player state disappeared during battle")

    player = PlayerState(
        _updated_existing_fields(
            domain.persistent.character.fields,
            outcome.player_updates,
            subject="player",
            exp_profile=outcome.player_exp_profile,
        )
    )

    # Validate before combining the maps. Coercion can collapse two keys.
    pet_state_updates = {
        PetSlot(raw_slot): updates
        for raw_slot, updates in outcome.pet_updates.items()
    }
    pet_growth_updates = {
        PetSlot(raw_slot): growth
        for raw_slot, growth in (outcome.pet_growth_updates or {}).items()
    }
    staged_pets = dict(domain.persistent.pets)
    updated = set(pet_state_updates) | set(pet_growth_updates)
    participants = (*session.allied_pets, session.ride_pet)
    selected = {PetSlot(p.source_pet_slot) for p in participants
                if p is not None and p.source_pet_slot is not None}
    session._settlement.verify_occupants(staged_pets, selected, updated)
    for slot in sorted(updated):
        if slot not in staged_pets:
            raise KeyError(f"battle outcome references missing pet slot {slot.value}")
        pet = staged_pets[slot]
        if pet.slot != slot:
            raise ValueError(f"battle outcome pet does not match roster slot {slot.value}")
        next_state = pet.state
        if slot in pet_state_updates:
            next_state = _updated_existing_fields(
                pet.state,
                pet_state_updates[slot],
                subject=f"pet slot {slot.value}",
                exp_profile=outcome.pet_exp_profile,
            )
        next_growth = pet_growth_updates.get(slot, pet.growth)
        if next_growth is not None and not isinstance(next_growth, PetGrowthState):
            raise TypeError("pet growth update must be PetGrowthState or null")
        staged_pets[slot] = replace(
            pet,
            state=next_state,
            growth=next_growth,
        )

    domain.persistent.character = player
    domain.persistent.pets.clear()
    domain.persistent.pets.update(staged_pets)
    # Direct outcome patches may legitimately update the same pet in stages.
    # Follow only our own replacements, never unrelated roster changes.
    if session._settlement.roster is not None:
        for slot in updated:
            session._settlement.roster[slot] = staged_pets[slot]

    return BattleReturn(
        result=str(outcome.result),
        world_position=session.origin_position,
        player=domain.persistent.character,
        pets=MappingProxyType(dict(domain.persistent.pets)),
    )
