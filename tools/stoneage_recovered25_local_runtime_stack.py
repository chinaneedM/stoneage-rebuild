#!/usr/bin/env python3
"""Concrete recovered25 local runtime composition.

This DESIGN layer composes the already-versioned runtime bootstrap contract,
provenance-bearing recovered25 world adapter, concrete map-plane provider,
state-gated transition resolver/evaluator, fresh-start factory, and local
session model behind one engine-neutral entry point.

It does not choose a rendering engine and does not recreate legacy MMO
transport or account services.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import MappingProxyType
from pathlib import Path
from typing import Callable, Sequence

from tools.stoneage_enemy_spawn_model import (
    EnemyBirthRolls,
    SpawnedEnemy,
    materialize_spawn_plan,
    plan_enemy_spawns,
)
from tools.stoneage_local_runtime_core import (
    FreshStartSeed,
    LocalRuntimeSessionState,
    MaterializedWorldRegion,
    ResolvedTransitionBinding,
    RuntimeBootstrapProfile,
    StateGatedTransitionContract,
    TransitionGateDecision,
    WorldRegionRequest,
)
from tools.stoneage_recovered25_region_payload import (
    Recovered25RegionPayloadSource,
)
from tools.stoneage_recovered25_client_collision_provider import (
    Recovered25ClientCollisionProvider,
)
from tools.stoneage_recovered25_collision_router import (
    Recovered25CollisionRouter,
)
from tools.stoneage_recovered25_npc_initial_occupancy import (
    Recovered25NpcInitialOccupancyManifest,
    load_recovered25_npc_initial_occupancy_manifest,
)
from tools.stoneage_recovered25_encounter_runtime import (
    load_recovered25_encounter_runtime,
)
from tools.stoneage_recovered25_enemybase_runtime import (
    Recovered25EnemybaseRuntime,
    load_recovered25_enemybase_runtime,
)
from tools.stoneage_recovered25_petskill_runtime import (
    Recovered25PetSkillRuntime,
    load_recovered25_petskill_runtime,
)
from tools.stoneage_recovered25_attack_magic_runtime import (
    Recovered25AttackMagicRuntime,
    Recovered25EnemyAttackMagicPlan,
    load_recovered25_attack_magic_runtime,
)
from tools.stoneage_recovered25_server_collision_provider import (
    Recovered25ServerCollisionProvider,
)
from tools.stoneage_recovered25_world_profile_adapter import (
    Recovered25FreshStartFactory,
    Recovered25TransitionBindingResolver,
    Recovered25TransitionGateEvaluator,
    Recovered25WorldProfileAdapter,
    derive_recovered25_transition_bindings,
)
from tools.stoneage_singleplayer_domain import (
    EncounterRequest,
    GroupEncounterRequest,
    PersistentPlayerState,
    SinglePlayerHistoricalDomain,
)
from tools.stoneage_recovered25_capture_up import (
    Recovered25SelfCaptureUpItems, load_recovered25_self_capture_up_items,
)
from tools.stoneage_recovered25_capture_items import (
    Recovered25CaptureItems, load_recovered25_capture_items,
)
from tools.stoneage_recovered25_enemy_exp_runtime import (
    Recovered25EnemyExpRuntime, load_recovered25_enemy_exp_runtime,
)
from tools.stoneage_recovered25_exp_runtime import (
    Recovered25ExpRuntime, load_recovered25_exp_runtime,
)
from tools.stoneage_versioned_encounter_runtime import (
    VersionedEncounterRuntimeAdapter,
)


@dataclass(frozen=True)
class Recovered25LocalRuntimeStack:
    profile: RuntimeBootstrapProfile
    world_adapter: Recovered25WorldProfileAdapter
    region_provider: Recovered25RegionPayloadSource
    transition_resolver: Recovered25TransitionBindingResolver
    transition_evaluator: Recovered25TransitionGateEvaluator
    fresh_start_factory: Recovered25FreshStartFactory
    collision_provider: Recovered25ServerCollisionProvider | None = None
    client_collision_provider: Recovered25ClientCollisionProvider | None = None
    collision_router: Recovered25CollisionRouter | None = None
    npc_initial_occupancy: Recovered25NpcInitialOccupancyManifest | None = None
    encounter_runtime: VersionedEncounterRuntimeAdapter | None = None
    enemybase_runtime: Recovered25EnemybaseRuntime | None = None
    petskill_runtime: Recovered25PetSkillRuntime | None = None
    attack_magic_runtime: Recovered25AttackMagicRuntime | None = None
    exp_runtime: Recovered25ExpRuntime | None = None
    enemy_exp_runtime: Recovered25EnemyExpRuntime | None = None
    capture_items: Recovered25CaptureItems | None = None
    self_capture_up_items: Recovered25SelfCaptureUpItems | None = None

    @classmethod
    def from_verified_bundle(
        cls,
        *,
        profile: RuntimeBootstrapProfile,
        player_state_factory: Callable[[int], PersistentPlayerState],
        client_dat_dir: Path,
        npc_dir: Path,
        setup: Path,
        server_map_root: Path,
        mapset_path: Path,
        server_data_dir: Path | None = None,
        client_adrn_path: Path | None = None,
        server_exe: Path | None = None,
        world_adapter: Recovered25WorldProfileAdapter | None = None,
        client_dat_source_policy: dict[int, tuple[str, ...]] | None = None,
        supplemental_floor_attrs: dict | None = None,
    ) -> "Recovered25LocalRuntimeStack":
        adapter = (Recovered25WorldProfileAdapter.from_repository(profile)
                   if world_adapter is None else world_adapter)
        if adapter.profile != profile:
            raise ValueError("explicit world adapter/profile mismatch")
        adapter._validate()
        if (client_dat_source_policy or supplemental_floor_attrs) and (world_adapter is None or client_adrn_path is None):
            raise ValueError("explicit source policy requires explicit adapter and client ADRN")
        region_provider = Recovered25RegionPayloadSource(
            profile=profile,
            adapter=adapter,
            client_dat_dir=client_dat_dir,
            server_map_root=server_map_root,
        )
        bindings = derive_recovered25_transition_bindings(
            profile=profile,
            npc_dir=npc_dir,
            setup=setup,
            server_map_root=server_map_root,
            mapset_path=mapset_path,
        )
        resolver = Recovered25TransitionBindingResolver(
            profile=profile,
            adapter=adapter,
            bindings=bindings,
        )
        evaluator = Recovered25TransitionGateEvaluator(profile)
        factory = Recovered25FreshStartFactory(adapter, player_state_factory)
        collision_provider = Recovered25ServerCollisionProvider(
            profile=profile,
            adapter=adapter,
            server_map_root=server_map_root,
            mapset_path=mapset_path,
            client_dat_source_policy=client_dat_source_policy,
        )
        client_collision_provider = (
            None
            if client_adrn_path is None
            else Recovered25ClientCollisionProvider(
                profile=profile,
                adapter=adapter,
                region_provider=region_provider,
                fallback_floor_ids=collision_provider.unsupported_floor_ids,
                client_adrn_path=client_adrn_path,
                supplemental_floor_attrs=supplemental_floor_attrs,
            )
        )
        collision_router = (
            None
            if client_collision_provider is None
            else Recovered25CollisionRouter(
                adapter=adapter,
                server_provider=collision_provider,
                client_provider=client_collision_provider,
            )
        )
        npc_initial_occupancy = (
            load_recovered25_npc_initial_occupancy_manifest()
        )
        encounter_runtime = (
            None
            if server_data_dir is None
            else load_recovered25_encounter_runtime(
                data_dir=server_data_dir,
                setup=setup,
            )
        )
        enemybase_runtime = (
            None
            if server_data_dir is None
            else load_recovered25_enemybase_runtime(
                data_dir=server_data_dir,
                setup=setup,
            )
        )
        petskill_runtime = (
            None
            if server_data_dir is None
            else load_recovered25_petskill_runtime(
                data_dir=server_data_dir,
                setup=setup,
            )
        )
        attack_magic_runtime = (
            None
            if server_data_dir is None
            else load_recovered25_attack_magic_runtime(
                data_dir=server_data_dir,
                setup=setup,
            )
        )
        exp_runtime = (None if server_data_dir is None else
                       load_recovered25_exp_runtime(data_dir=server_data_dir, setup=setup))
        if server_exe is None and server_data_dir is not None:
            sibling = Path(setup).with_name("gmsv.exe")
            if sibling.is_file():
                server_exe = sibling
        enemy_exp_runtime = (
            None if server_exe is None
            else load_recovered25_enemy_exp_runtime(server_exe)
        )
        stack = cls(
            profile=profile,
            world_adapter=adapter,
            region_provider=region_provider,
            transition_resolver=resolver,
            transition_evaluator=evaluator,
            fresh_start_factory=factory,
            collision_provider=collision_provider,
            client_collision_provider=client_collision_provider,
            collision_router=collision_router,
            npc_initial_occupancy=npc_initial_occupancy,
            encounter_runtime=encounter_runtime,
            enemybase_runtime=enemybase_runtime,
            petskill_runtime=petskill_runtime,
            attack_magic_runtime=attack_magic_runtime,
            exp_runtime=exp_runtime,
            enemy_exp_runtime=enemy_exp_runtime,
            capture_items=(
                None if server_exe is None else load_recovered25_capture_items(server_exe)
            ),
            self_capture_up_items=(
                None if server_exe is None or server_data_dir is None
                else load_recovered25_self_capture_up_items(server_data_dir, setup)
            ),
        )
        stack._validate()
        return stack

    def _validate(self) -> None:
        if self.world_adapter.profile.contract_id != self.profile.contract_id:
            raise ValueError("runtime stack adapter/profile contract drift")
        if self.region_provider.profile.contract_id != self.profile.contract_id:
            raise ValueError("runtime stack region-provider contract drift")
        if set(self.transition_resolver.bindings) != set(self.profile.transitions):
            raise ValueError("runtime stack transition-set drift")
        if self.region_provider.plan.floor_ids != frozenset(self.world_adapter.topology.maps):
            raise ValueError("runtime stack payload/topology floor-set drift")
        if self.collision_provider is not None:
            if self.collision_provider.profile.contract_id != self.profile.contract_id:
                raise ValueError("runtime stack collision-provider contract drift")
            if frozenset(self.collision_provider.floors) != frozenset(
                self.world_adapter.topology.maps
            ):
                raise ValueError("runtime stack collision/topology floor-set drift")
        if self.client_collision_provider is not None:
            if self.collision_provider is None:
                raise ValueError(
                    "client collision provider requires server collision provider"
                )
            server = self.collision_provider.supported_floor_ids
            client = self.client_collision_provider.supported_floor_ids
            topology = frozenset(self.world_adapter.topology.maps)
            if server & client:
                raise ValueError("server/client collision floor sets overlap")
            if server | client != topology:
                raise ValueError(
                    "server/client collision floor sets do not close topology"
                )
            if self.collision_router is None:
                raise ValueError(
                    "client collision provider requires collision router"
                )
            if self.collision_router.floor_ids != topology:
                raise ValueError("collision router/topology floor-set drift")
        elif self.collision_router is not None:
            raise ValueError(
                "collision router requires client collision provider"
            )
        if self.npc_initial_occupancy is not None:
            manifest = self.npc_initial_occupancy
            if manifest.source_version != "recovered25":
                raise ValueError("runtime stack NPC occupancy source-version drift")
            invalid_seed_positions = tuple(
                row.placement_id
                for row in manifest.seedable_rows
                if not self.world_adapter.topology.is_valid_position(row.position)
            )
            if invalid_seed_positions:
                raise ValueError(
                    "runtime stack NPC occupancy contains invalid seed positions"
                )
        if self.encounter_runtime is not None:
            encounter = self.encounter_runtime
            if encounter.source_version != "recovered25":
                raise ValueError(
                    "runtime stack encounter source-version drift"
                )
            invalid_encounter_floors = tuple(
                sorted({
                    int(area.floor)
                    for area in encounter.encounter_areas
                    if int(area.floor) not in self.world_adapter.topology.maps
                })
            )
            if invalid_encounter_floors:
                raise ValueError(
                    "runtime stack encounter areas lie outside topology"
                )
        if self.enemybase_runtime is not None:
            enemybase = self.enemybase_runtime
            if enemybase.source_version != "recovered25":
                raise ValueError(
                    "runtime stack enemybase source-version drift"
                )
            if self.encounter_runtime is None:
                raise ValueError(
                    "runtime stack enemybase requires encounter runtime"
                )
            unresolved_templates = enemybase.unresolved_template_ids(
                self.encounter_runtime
            )
            if unresolved_templates:
                raise ValueError(
                    "runtime stack stable encounter template gaps: "
                    + ",".join(str(x) for x in unresolved_templates[:10])
                )
        if self.petskill_runtime is not None:
            petskill = self.petskill_runtime
            if petskill.source_version != "recovered25":
                raise ValueError(
                    "runtime stack pet-skill source-version drift"
                )
            if self.enemybase_runtime is None:
                raise ValueError(
                    "runtime stack pet-skill index requires enemybase runtime"
                )
            referenced_skill_ids = {
                int(skill_id)
                for template in self.enemybase_runtime.templates.values()
                for skill_id in (
                    template.skill_slot_ids
                    if template.skill_slot_ids
                    else template.skill_ids
                )
                if int(skill_id) > 0
            }
            unresolved_skill_ids = petskill.unresolved_skill_ids(
                referenced_skill_ids
            )
            if unresolved_skill_ids:
                raise ValueError(
                    "runtime stack enemybase pet-skill gaps: "
                    + ",".join(str(x) for x in unresolved_skill_ids[:10])
                )
        if self.attack_magic_runtime is not None:
            attack_magic = self.attack_magic_runtime
            if attack_magic.source_version != "recovered25":
                raise ValueError(
                    "runtime stack AttackMagic source-version drift"
                )
            if self.petskill_runtime is None:
                raise ValueError(
                    "runtime stack AttackMagic index requires pet-skill runtime"
                )
            expected_attack_skill_ids = {
                int(entry.skill_id)
                for entry in self.petskill_runtime.skills.values()
                if entry.function_name == "PETSKILL_AttackMagic"
            }
            if set(attack_magic.entries) != expected_attack_skill_ids:
                raise ValueError(
                    "runtime stack AttackMagic/pet-skill population drift"
                )

    def resolve_enemy_attack_magic_footprint(
        self,
        *,
        skill_id: int,
        actor_slot: int,
        target_slot: int,
        alive_player_slots: Sequence[int],
        retarget_rolls_0_9: Sequence[int] = (),
        require_exact_source_order: bool = True,
    ) -> Recovered25EnemyAttackMagicPlan:
        """Resolve one recovered25 enemy AttackMagic target footprint."""
        if self.attack_magic_runtime is None:
            raise ValueError("runtime stack has no AttackMagic runtime index")
        return self.attack_magic_runtime.resolve_enemy_footprint(
            skill_id=int(skill_id),
            actor_slot=int(actor_slot),
            target_slot=int(target_slot),
            alive_player_slots=tuple(int(x) for x in alive_player_slots),
            retarget_rolls_0_9=tuple(int(x) for x in retarget_rolls_0_9),
            require_exact_source_order=bool(require_exact_source_order),
        )

    def create_fresh_start(self, hometown_ordinal: int) -> FreshStartSeed:
        seed = self.fresh_start_factory.create_fresh_start(
            self.profile,
            int(hometown_ordinal),
        )
        if self.exp_runtime is None:
            return seed
        # Only initialize a new seed, never migrate an existing save or infer
        # rebirth/level caps. The recovered table is shared with settlement.
        if (seed.contract_id != self.profile.contract_id
                or seed.world_profile != self.profile.runtime_world_profile
                or seed.world_profile != "recovered25"):
            raise ValueError("recovered25 EXP fresh-start world-profile mismatch")
        state = seed.player_state
        if state.character is None:
            raise ValueError("fresh-start EXP requires a player character")
        fields = dict(state.character.fields)
        threshold = self.exp_runtime.threshold(fields["level"])
        current = fields.get("exp")
        if type(current) is not int or not 0 <= current < threshold:
            raise ValueError("fresh-start current EXP is outside configured threshold")
        supplied = fields.get("max_exp")
        if supplied is not None and (type(supplied) is not int or supplied != threshold):
            raise ValueError("fresh-start EXP threshold differs from recovered25 table")
        fields["max_exp"] = threshold
        return replace(seed, player_state=replace(
            state, character=replace(state.character, fields=MappingProxyType(fields))))

    def materialize_region(
        self,
        request: WorldRegionRequest,
    ) -> MaterializedWorldRegion:
        if request.world_profile != self.profile.runtime_world_profile:
            raise ValueError("runtime stack region world-profile mismatch")
        return self.region_provider.materialize_region(request)

    def materialize_player_position(
        self,
        session: LocalRuntimeSessionState,
    ) -> MaterializedWorldRegion:
        if session.contract_id != self.profile.contract_id:
            raise ValueError("runtime stack session contract mismatch")
        if session.world_profile != self.profile.runtime_world_profile:
            raise ValueError("runtime stack session world-profile mismatch")
        p = session.player_position
        return self.materialize_region(
            WorldRegionRequest(
                floor_id=int(p.floor_id),
                x1=int(p.x),
                y1=int(p.y),
                x2=int(p.x),
                y2=int(p.y),
                world_profile=self.profile.runtime_world_profile,
            )
        )

    def transition_contract(
        self,
        transition_id: str,
    ) -> StateGatedTransitionContract:
        try:
            return self.profile.transitions[str(transition_id)]
        except KeyError as exc:
            raise KeyError(f"unknown state-gated transition: {transition_id}") from exc

    def resolve_transition(
        self,
        transition_id: str,
    ) -> ResolvedTransitionBinding:
        contract = self.transition_contract(transition_id)
        return self.transition_resolver.resolve_transition(contract)

    def evaluate_transition(
        self,
        transition_id: str,
        session: LocalRuntimeSessionState,
    ) -> TransitionGateDecision:
        contract = self.transition_contract(transition_id)
        binding = self.transition_resolver.resolve_transition(contract)
        return self.transition_evaluator.evaluate_transition(
            contract,
            binding,
            session,
        )

    def historical_domain_for_session(
        self,
        session: LocalRuntimeSessionState,
    ) -> SinglePlayerHistoricalDomain:
        """Compose current session state with versioned encounter data."""

        if session.contract_id != self.profile.contract_id:
            raise ValueError("runtime stack session contract mismatch")
        if session.world_profile != self.profile.runtime_world_profile:
            raise ValueError("runtime stack session world-profile mismatch")
        if not self.world_adapter.topology.is_valid_position(
            session.player_position
        ):
            raise ValueError("runtime stack session position outside topology")
        if self.encounter_runtime is None:
            raise ValueError("runtime stack has no encounter runtime")

        domain = SinglePlayerHistoricalDomain(
            static=self.encounter_runtime.static_data,
            persistent=session.player_state,
        )
        domain.move_player(
            floor_id=session.player_position.floor_id,
            x=session.player_position.x,
            y=session.player_position.y,
        )
        return domain

    def request_encounter_group(
        self,
        session: LocalRuntimeSessionState,
        *,
        group_roll: int,
    ) -> GroupEncounterRequest | None:
        """Resolve one explicit group roll at the current world position."""

        return self.historical_domain_for_session(
            session
        ).request_encounter_group(
            group_roll=int(group_roll),
        )

    def request_encounter(
        self,
        session: LocalRuntimeSessionState,
        *,
        group_roll: int,
        enemy_roll: int,
        level_roll: int,
    ) -> EncounterRequest | None:
        """Resolve explicit group/enemy/level rolls without inventing RNG."""

        return self.historical_domain_for_session(
            session
        ).request_encounter(
            group_roll=int(group_roll),
            enemy_roll=int(enemy_roll),
            level_roll=int(level_roll),
        )


    def spawn_group_enemies(
        self,
        encounter: GroupEncounterRequest,
        *,
        entry_count_roll: int,
        selection_rolls: Sequence[int],
        birth_rolls: Sequence[EnemyBirthRolls],
    ) -> tuple[SpawnedEnemy, ...]:
        """Materialize explicit recovered group-spawn/birth rolls.

        Enemy-count selection, weighted variant selection and birth randoms
        remain explicit. This method does not choose AI commands or outcomes.
        """
        if self.encounter_runtime is None:
            raise ValueError("runtime stack has no encounter runtime")
        if self.enemybase_runtime is None:
            raise ValueError("runtime stack has no enemybase runtime")

        areas = tuple(
            area
            for area in self.encounter_runtime.encounter_areas
            if int(area.index) == int(encounter.area_index)
        )
        if len(areas) != 1:
            raise ValueError(
                f"group encounter area {encounter.area_index} is not uniquely loaded"
            )
        area = areas[0]
        position = encounter.position
        if int(area.floor) != int(position.floor_id):
            raise ValueError("group encounter floor does not match encounter area")
        if not (
            int(area.min_x) <= int(position.x) <= int(area.max_x)
            and int(area.min_y) <= int(position.y) <= int(area.max_y)
        ):
            raise ValueError("group encounter position lies outside encounter area")
        if int(encounter.max_enemy_count) != int(area.enemy_max_num):
            raise ValueError("group encounter enemy-count boundary drift")
        group_id = int(encounter.group_id)
        if group_id not in self.encounter_runtime.groups:
            raise KeyError(f"group encounter references missing group {group_id}")

        plan = plan_enemy_spawns(
            area,
            self.encounter_runtime.groups[group_id],
            self.encounter_runtime.enemies,
            self.enemybase_runtime.templates,
            entry_count_roll=int(entry_count_roll),
            selection_rolls=tuple(int(x) for x in selection_rolls),
        )
        if plan.actual_count > int(encounter.max_enemy_count):
            raise ValueError("spawn plan exceeds GroupEncounterRequest boundary")
        spawned = materialize_spawn_plan(
            plan,
            self.enemybase_runtime.templates,
            birth_rolls=tuple(birth_rolls),
        )
        if self.enemy_exp_runtime is None:
            return spawned
        return tuple(
            replace(spawn, participant=replace(
                spawn.participant, reward_exp=self.enemy_exp_runtime.spawn_reward(spawn)
            )) if spawn.variant.exp_override == -1 and spawn.variant.duel_point <= 0
            else spawn
            for spawn in spawned
        )
