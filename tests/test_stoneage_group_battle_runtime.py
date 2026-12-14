import unittest
from dataclasses import replace
from types import MappingProxyType

from tools.stoneage_battle_command_model import ATTACK, WAIT
from tools.stoneage_battle_core_model import (
    BattleCaptureInputs,
    BattleDropItem,
    DropAllocationRoll,
)
from tools.stoneage_battle_round_model import (
    BATTLE_COM_ATTACK,
    BATTLE_COM_CAPTURE,
    BATTLE_COM_ESCAPE,
    BATTLE_COM_WAIT,
    BattleCombatProfile,
    BattleCommand,
    OrdinaryAttackRolls,
    OrdinaryCaptureContext,
    OrdinaryCaptureRolls,
    OrdinaryEscapeContext,
    OrdinaryEscapeRolls,
)
from tools.stoneage_battle_state_model import (
    ENEMY_WIN,
    FINISHED,
    PLAYER_ESCAPE,
    PLAYER_WIN,
)
from tools.stoneage_enemy_spawn_model import EnemyBirthRolls
from tools.stoneage_pet_growth_model import PetLevelGrowthRolls
from tools.stoneage_player_growth_model import (
    LEGACY_CUMULATIVE_EXP,
    PER_LEVEL_EXP,
)
from tools.stoneage_singleplayer_domain import (
    EnemyVariantId,
    HistoricalStaticData,
    InventorySlot,
    MapPosition,
    PetActor,
    PetGrowthState,
    PetSlot,
    PetTemplateId,
    PlayerState,
    SinglePlayerHistoricalDomain,
)
from tools.stoneage_singleplayer_persistence import (
    decode_persistent_state, encode_persistent_state,
)
from tools.stoneage_singleplayer_runtime import SinglePlayerHistoricalRuntime
from tools.stoneage_singleplayer_world import (
    HistoricalMapDefinition,
    HistoricalWorldTopology,
)
from tools.stoneage_tw10_25_bridge_model import PetTemplateBridge
from tools.stoneage_tw10_25_encounter_bridge import (
    EncounterAreaBridge,
    EnemyVariantBridge,
    GroupBridge,
)


def enemy(enemy_id, tempno, level):
    return EnemyVariantBridge.from_enemy(
        {
            "ID": enemy_id,
            "TEMPNO": tempno,
            "LV_MIN": level,
            "LV_MAX": level,
            "CREATEMAXNUM": 1,
            "CREATEMINNUM": 1,
            "TACTICS": 1,
            "EXP": 100,
            "DUELPOINT": 0,
            "STYLE": 0,
            "PETFLG": 1,
        }
    )


def template(tempno, name, size=0):
    return PetTemplateBridge.from_enemybase(
        {
            "NAME": name,
            "TEMPNO": tempno,
            "INITNUM": 100,
            "LVUPPOINT": 5,
            "GET": 11,
            "BASEVITAL": 20,
            "BASESTR": 20,
            "BASETGH": 20,
            "BASEDEX": 20,
            "IMGNUMBER": 10000 + tempno,
            "MODAI": 4,
            "EARTHAT": 50,
            "WATERAT": 50,
            "FIREAT": 0,
            "WINDAT": 0,
            "SLOT": 4,
            "SIZE": size,
        }
    )


def player_state():
    return PlayerState(
        MappingProxyType(
            {
                "hp": 100,
                "max_hp": 100,
                "mp": 50,
                "max_mp": 50,
                "vital": 40,
                "strength": 40,
                "toughness": 35,
                "dexterity": 30,
                "exp": 0,
                "max_exp": 1000,
                "level": 5,
                "attack": 100,
                "defense": 80,
                "quick": 60,
                "charm": 0,
                "free_stat_points": 0,
                "duel_point_like_state": 0,
                "gold": 1234,
                "luck": 7,
                "earth": 50,
                "water": 50,
                "fire": 0,
                "wind": 0,
                "name": "Hero",
            }
        )
    )


def allied_pet():
    return PetActor(
        slot=PetSlot(2),
        variant_id=EnemyVariantId(701),
        template_id=PetTemplateId(89),
        runtime_object_id=None,
        state=MappingProxyType(
            {
                "hp": 60,
                "max_hp": 60,
                "mp": 20,
                "max_mp": 20,
                "exp": 10,
                "max_exp": 500,
                "level": 4,
                "attack": 50,
                "defense": 45,
                "quick": 40,
                "name": "Ally",
            }
        ),
        skills=(),
        growth=PetGrowthState(
            pet_rank=4,
            alloc_point=0x12131516,
            internal_vital=1800,
            internal_strength=1900,
            internal_toughness=2100,
            internal_dexterity=2200,
            variable_ai=0,
        ),
    )


class GroupEncounterBattleRuntimeTests(unittest.TestCase):
    def setUp(self):
        area = EncounterAreaBridge.from_encount(
            {
                "INDEX": 21,
                "FLOOR": 2000,
                "X1": 0,
                "Y1": 0,
                "X2": 20,
                "Y2": 20,
                "PROB_MIN": 10,
                "PROB_MAX": 20,
                "ENEMY_MAX": 2,
                "ZORDER": 1,
                "GROUP_ID1": 100,
                "GROUP_PROB1": 100,
            }
        )
        group = GroupBridge.from_group(
            {
                "GROUP_ID": 100,
                "ENEMY_ID1": 700,
                "CREATE_PROB1": 50,
                "ENEMY_ID2": 701,
                "CREATE_PROB2": 50,
            }
        )
        enemies = {
            700: enemy(700, 88, 4),
            701: enemy(701, 89, 5),
        }
        self.templates = {
            88: template(88, "Wolf"),
            89: template(89, "Tiger"),
        }
        self.domain = SinglePlayerHistoricalDomain(
            static=HistoricalStaticData(
                encounter_areas=(area,),
                encounter_groups={100: group},
                enemy_variants=enemies,
            )
        )
        self.domain.persistent.character = player_state()
        self.domain.move_player(floor_id=2000, x=10, y=11)
        self.runtime = SinglePlayerHistoricalRuntime(
            self.domain,
            HistoricalWorldTopology(
                maps={2000: HistoricalMapDefinition(2000, 30, 30)}
            ),
        )

    def birth_rolls(self):
        return (
            EnemyBirthRolls(
                level_roll=0,
                birth_offsets=(-2, -1, 0, 1),
                spawn_allocation_rolls=(0, 0, 1, 1, 2, 2, 3, 3, 0, 1),
            ),
            EnemyBirthRolls(
                level_roll=0,
                birth_offsets=(2, 1, 0, -1),
                spawn_allocation_rolls=(3, 3, 2, 2, 1, 1, 0, 0, 3, 2),
            ),
        )

    def test_group_request_preserves_group_before_enemy_slot_generation(self):
        request = self.domain.request_encounter_group(group_roll=0)
        self.assertEqual(request.group_id, 100)
        self.assertEqual(request.area_index, 21)
        self.assertEqual(request.max_enemy_count, 2)
        self.assertEqual(request.position, MapPosition(2000, 10, 11))

    def test_group_spawn_can_create_mixed_enemy_battle(self):
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=2,
            selection_rolls=(0, 50),
            birth_rolls=self.birth_rolls(),
        )
        self.assertEqual(
            tuple(x.participant.source_variant_id for x in spawned),
            (700, 701),
        )
        self.assertEqual(
            tuple(x.participant.level for x in spawned),
            (4, 5),
        )
        self.assertEqual(
            tuple(x.participant.reward_exp for x in spawned),
            (100, 100),
        )

        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        self.assertEqual(len(battle.enemies), 2)
        self.assertEqual(
            tuple(enemy.name for enemy in battle.enemies),
            ("Wolf", "Tiger"),
        )

    def test_first_round_player_command_is_engine_facing_not_wire_server_state(self):
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=2,
            selection_rolls=(0, 50),
            birth_rolls=self.birth_rolls(),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )

        attack = self.runtime.prepare_player_action(
            battle,
            "H|0A",
            initiative_random_subtract=12,
        )
        self.assertEqual(attack.command.kind, ATTACK)
        self.assertEqual(attack.command.target_slot, 10)
        self.assertEqual(attack.initiative, 68)

        fallback = self.runtime.prepare_player_action(
            battle,
            "G",
            initiative_random_subtract=0,
            error_status=True,
        )
        self.assertEqual(fallback.command.kind, WAIT)

    def test_group_battle_runtime_resolves_one_ordinary_attack_round(self):
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=2,
            selection_rolls=(0, 50),
            birth_rolls=self.birth_rolls(),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy_ids = [enemy.participant_id for enemy in battle.enemies]
        commands = {
            "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
            **{
                enemy_id: BattleCommand(BATTLE_COM_WAIT)
                for enemy_id in enemy_ids
            },
        }
        profiles = {
            participant_id: BattleCombatProfile(
                fixed_dex=100,
                fixed_luck=0,
                earth=0,
                water=0,
                fire=0,
                wind=0,
            )
            for participant_id in ("player", *enemy_ids)
        }
        result = self.runtime.resolve_ordinary_battle_round(
            battle,
            commands=commands,
            initiative_random_subtracts={
                participant_id: 0
                for participant_id in ("player", *enemy_ids)
            },
            slots={
                "player": 0,
                enemy_ids[0]: 10,
                enemy_ids[1]: 11,
            },
            profiles=profiles,
            attack_rolls={
                "player": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                    minimum_damage_roll_0_1=1,
                )
            },
            defense_profile="newpower_70pct",
            tie_break_order=("player", *enemy_ids),
        )
        player_event = next(
            event for event in result.events
            if event.participant_id == "player"
        )
        self.assertEqual(player_event.resolved_target_slot, 10)
        self.assertIn(player_event.result, ("normal", "miss"))
        self.assertLessEqual(
            result.hp_by_slot[10],
            battle.enemies[0].hp,
        )

    def test_runtime_persistent_state_carries_hp_across_rounds_to_victory(self):
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy = replace(
            battle.enemies[0],
            hp=150,
            max_hp=150,
            defense=70,
            quick=40,
        )
        battle = replace(battle, enemies=(enemy,))
        enemy_id = enemy.participant_id
        profiles = self.runtime.build_group_battle_combat_profiles(
            battle,
            spawned_enemies=spawned,
            player_weapon_critical=0,
        )
        self.assertEqual(profiles["player"].fixed_dex, 30)
        self.assertEqual(profiles["player"].fixed_luck, 7)
        self.assertEqual(profiles["player"].elements, (50, 50, 0, 0))
        self.assertEqual(
            profiles[enemy_id].fixed_dex,
            spawned[0].participant.quick,
        )
        self.assertNotEqual(
            profiles[enemy_id].fixed_dex,
            battle.enemies[0].quick,
        )
        state = self.runtime.start_persistent_battle_state(
            battle,
            slots={"player": 0, enemy_id: 10},
        )

        def advance(current):
            return self.runtime.resolve_persistent_battle_round(
                current,
                commands={
                    "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                    enemy_id: BattleCommand(BATTLE_COM_WAIT),
                },
                initiative_random_subtracts={"player": 0, enemy_id: 0},
                profiles=profiles,
                attack_rolls={
                    "player": OrdinaryAttackRolls(
                        dodge_roll_1_10000=10000,
                        critical_roll_1_10000=10000,
                        damage_roll=0,
                    )
                },
                defense_profile="newpower_70pct",
            )

        first = advance(state)
        self.assertEqual(first.after.turn, 1)
        self.assertGreater(first.after.hp_by_participant_id[enemy_id], 0)
        self.assertLess(first.after.hp_by_participant_id[enemy_id], 150)

        second = advance(first.after)
        self.assertEqual(second.after.turn, 2)
        self.assertEqual(second.after.hp_by_participant_id[enemy_id], 0)
        self.assertEqual(second.after.phase, FINISHED)
        self.assertEqual(second.after.result, PLAYER_WIN)
        self.assertEqual(second.after.winning_side, 0)
        self.assertEqual(
            dict(second.after.pending_exp_by_participant_id),
            {"player": 100},
        )

    def test_player_kill_ride_pet_exp_settles_without_active_pet_entry(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            ride_pet_slot=2,
        )
        self.assertEqual(battle.allied_pets, ())
        self.assertEqual(battle.ride_pet.source_pet_slot, 2)

        enemy = replace(
            battle.enemies[0],
            hp=30,
            max_hp=30,
            defense=20,
            quick=20,
        )
        battle = replace(battle, enemies=(enemy,))
        enemy_id = enemy.participant_id
        state = self.runtime.start_persistent_battle_state(
            battle,
            slots={"player": 0, enemy_id: 10},
        )
        result = self.runtime.resolve_persistent_battle_round(
            state,
            commands={
                "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                enemy_id: BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player": 0, enemy_id: 0},
            profiles={
                "player": BattleCombatProfile(
                    fixed_dex=100,
                    fixed_luck=0,
                    earth=0,
                    water=0,
                    fire=0,
                    wind=0,
                ),
                enemy_id: BattleCombatProfile(
                    fixed_dex=100,
                    fixed_luck=0,
                    earth=0,
                    water=0,
                    fire=0,
                    wind=0,
                ),
            },
            attack_rolls={
                "player": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.phase, FINISHED)
        self.assertEqual(
            dict(result.after.pending_exp_by_participant_id),
            {"player": 100, "pet:2": 60},
        )
        self.assertNotIn("pet:2", result.after.hp_by_participant_id)

        self.runtime.finish_persistent_battle_without_level_crossing(result.after)
        pet=self.domain.persistent.pets[PetSlot(2)]
        self.assertEqual(pet.state["exp"],70)
        self.assertEqual(pet.state["hp"],60)
        self.assertEqual(pet.growth.variable_ai,0)

    def test_invalid_pet_selection_and_growth_keys_fail_before_settlement(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request, templates=self.templates, entry_count_roll=1,
            selection_rolls=(0,), birth_rolls=(self.birth_rolls()[0],))
        battle = self.runtime.start_group_battle(
            request, spawned_enemies=spawned, allied_pet_slots=(2,))
        enemy = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle, slots={"player": 0, "pet:2": 1, enemy: 10})
        terminal = replace(state, phase=FINISHED, result=PLAYER_WIN, winning_side=0,
                           default_pet_slot=2, hp_by_participant_id=MappingProxyType(
                               {"player": 73, "pet:2": 21, enemy: 0}))
        before = encode_persistent_state(self.domain.persistent)
        for bad in ("2", 2.0, 2.9):
            with self.subTest(default=bad), self.assertRaises(ValueError):
                replace(state, default_pet_slot=bad)
            for target in ("next_pet_max_exp_by_slot", "pet_level_growth_rolls_by_slot"):
                with self.subTest(target=target, key=bad), self.assertRaises(ValueError):
                    self.runtime.finish_persistent_battle_with_progression(
                        terminal, player_exp_profile=LEGACY_CUMULATIVE_EXP,
                        next_player_max_exp_by_level={}, pet_exp_profile=LEGACY_CUMULATIVE_EXP,
                        **{target: {bad: {}}})
                self.assertEqual(encode_persistent_state(self.domain.persistent), before)
        self.runtime.finish_persistent_battle_with_progression(
            terminal, player_exp_profile=LEGACY_CUMULATIVE_EXP,
            next_player_max_exp_by_level={}, pet_exp_profile=LEGACY_CUMULATIVE_EXP,
            next_pet_max_exp_by_slot={2: {}}, pet_level_growth_rolls_by_slot={2: ()})
        self.assertEqual(self.domain.persistent.default_pet_slot, PetSlot(2))
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["hp"], 21)

    def test_terminal_ride_pet_hp_settles_from_nonentry_runtime(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            ride_pet_slot=2,
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                **dict(state.hp_by_participant_id),
                enemy_id:0,
            }),
            ride_pet_runtime=replace(state.ride_pet_runtime,hp=17),
            phase=FINISHED,
            result=PLAYER_WIN,
            winning_side=0,
        )
        # The new occupant even has the same template and the same current HP.
        slot = PetSlot(2)
        original = self.domain.persistent.pets[slot]
        self.domain.persistent.pets[slot] = replace(original)
        before = encode_persistent_state(self.domain.persistent)
        with self.assertRaisesRegex(ValueError, "changed since battle entry"):
            self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(encode_persistent_state(self.domain.persistent), before)
        self.domain.persistent.pets[slot] = original
        self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].state["hp"],
            17,
        )

    def test_terminal_fallen_ride_pet_recovers_to_one_hp(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            ride_pet_slot=2,
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                **dict(state.hp_by_participant_id),
                enemy_id:0,
            }),
            ride_pet_runtime=replace(
                state.ride_pet_runtime,
                hp=0,
                mounted=False,
                petfall=True,
            ),
            phase=FINISHED,
            result=PLAYER_WIN,
            winning_side=0,
        )
        self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].state["hp"],
            1,
        )

    def test_terminal_persistent_battle_settlement_updates_only_direct_hp(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            allied_pet_slots=(2,),
        )
        enemy_id = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle,
            slots={"player": 0, "pet:2": 1, enemy_id: 10},
        )

        with self.assertRaisesRegex(ValueError, "before termination"):
            self.runtime.finish_persistent_battle(state)

        terminal = replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {
                    "player": 73,
                    "pet:2": 21,
                    enemy_id: 0,
                }
            ),
            phase=FINISHED,
            result=PLAYER_WIN,
            winning_side=0,
        )
        returned = self.runtime.finish_persistent_battle(terminal)

        self.assertEqual(returned.result, PLAYER_WIN)
        self.assertEqual(returned.world_position, battle.origin_position)
        self.assertEqual(self.domain.world.player_position, battle.origin_position)
        self.assertEqual(self.domain.persistent.character.fields["hp"], 73)
        self.assertEqual(self.domain.persistent.character.fields["exp"], 0)
        self.assertEqual(self.domain.persistent.character.fields["gold"], 1234)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["hp"], 21)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["exp"], 10)

    def _retained_inactive_default_fixture(self, *, active=False):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        self.domain.persistent.default_pet_slot = PetSlot(2)
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request, templates=self.templates, entry_count_roll=1,
            selection_rolls=(0,), birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request, spawned_enemies=spawned,
            allied_pet_slots=(2,) if active else (),
        )
        return battle

    def test_explicit_retained_inactive_default_survives_battle_settlement(self):
        battle = replace(self._retained_inactive_default_fixture(),
                         retained_inactive_default_pet_slot=2)
        enemy_id = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle, slots={"player":0,enemy_id:10},
        )
        self.assertIsNone(state.default_pet_slot)
        self.assertEqual(state.session.allied_pets, ())
        terminal = replace(
            state, hp_by_participant_id=MappingProxyType({"player":73,enemy_id:0}),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )
        before = self.domain.persistent.pets[PetSlot(2)]
        self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(self.domain.persistent.default_pet_slot, PetSlot(2))
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)], before)
        self.assertEqual(self.domain.persistent.character.fields["hp"],73)

    def test_retained_inactive_default_rejects_stale_selection_or_actor_atomically(self):
        battle = replace(self._retained_inactive_default_fixture(),
                         retained_inactive_default_pet_slot=2)
        enemy_id = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle, slots={"player":0,enemy_id:10},
        )
        terminal = replace(
            state,hp_by_participant_id=MappingProxyType({"player":73,enemy_id:0}),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )
        self.domain.persistent.default_pet_slot = None
        with self.assertRaisesRegex(ValueError,"selection changed"):
            self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(self.domain.persistent.character.fields["hp"],100)
        self.domain.persistent.default_pet_slot = PetSlot(2)
        self.domain.persistent.pets[PetSlot(2)] = replace(
            self.domain.persistent.pets[PetSlot(2)])
        with self.assertRaisesRegex(ValueError,"changed since battle entry"):
            self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(self.domain.persistent.character.fields["hp"],100)
        self.assertEqual(self.domain.persistent.default_pet_slot,PetSlot(2))

    def test_inactive_selection_requires_owned_slot_and_excludes_active_ally(self):
        battle = self._retained_inactive_default_fixture()
        for value in (True, 2.0, 1, 5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replace(battle, retained_inactive_default_pet_slot=value)
        active = self._retained_inactive_default_fixture(active=True)
        with self.assertRaisesRegex(ValueError,"cannot be an active ally"):
            replace(active,retained_inactive_default_pet_slot=2)

    def test_nonlevel_exp_settlement_applies_only_below_current_thresholds(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            allied_pet_slots=(2,),
        )
        enemy_id = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle,
            slots={"player": 0, "pet:2": 1, enemy_id: 10},
        )
        terminal = replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {"player": 73, "pet:2": 21, enemy_id: 0}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {"player": 100, "pet:2": 200}
            ),
            pending_pet_variable_ai_by_participant_id=MappingProxyType(
                {"pet:2": 20}
            ),
            phase=FINISHED,
            result=PLAYER_WIN,
            winning_side=0,
        )

        returned = self.runtime.finish_persistent_battle_without_level_crossing(
            terminal
        )

        self.assertEqual(returned.result, PLAYER_WIN)
        self.assertEqual(self.domain.persistent.character.fields["hp"], 73)
        self.assertEqual(self.domain.persistent.character.fields["exp"], 100)
        self.assertEqual(self.domain.persistent.character.fields["level"], 5)
        self.assertEqual(self.domain.persistent.character.fields["max_exp"], 1000)
        self.assertEqual(self.domain.persistent.character.fields["gold"], 1234)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["hp"], 21)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["exp"], 210)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["level"], 4)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].state["max_exp"],
            500,
        )
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].growth.variable_ai,
            20,
        )

    def test_nonlevel_exp_settlement_blocks_threshold_crossing_atomically(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            allied_pet_slots=(2,),
        )
        enemy_id = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle,
            slots={"player": 0, "pet:2": 1, enemy_id: 10},
        )
        terminal = replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {"player": 73, "pet:2": 21, enemy_id: 0}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {"player": 1000, "pet:2": 200}
            ),
            phase=FINISHED,
            result=PLAYER_WIN,
            winning_side=0,
        )

        with self.assertRaisesRegex(ValueError, "unresolved level-up threshold"):
            self.runtime.finish_persistent_battle_without_level_crossing(
                terminal
            )

        self.assertEqual(self.domain.persistent.character.fields["hp"], 100)
        self.assertEqual(self.domain.persistent.character.fields["exp"], 0)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["hp"], 60)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["exp"], 10)

    def test_defeat_does_not_apply_owned_pet_pending_exp(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request = self.domain.request_encounter_group(group_roll=0)
        spawned = self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle = self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            allied_pet_slots=(2,),
        )
        enemy_id = battle.enemies[0].participant_id
        state = self.runtime.start_persistent_battle_state(
            battle,
            slots={"player": 0, "pet:2": 1, enemy_id: 10},
        )
        terminal = replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {"player": 0, "pet:2": 21, enemy_id: 10}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {"player": 50, "pet:2": 200}
            ),
            pending_pet_variable_ai_by_participant_id=MappingProxyType(
                {"pet:2": 1}
            ),
            phase=FINISHED,
            result="defeat",
            winning_side=1,
        )

        self.runtime.finish_persistent_battle_without_level_crossing(terminal)

        self.assertEqual(self.domain.persistent.character.fields["hp"], 1)
        self.assertEqual(self.domain.persistent.character.fields["exp"], 0)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["hp"], 21)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["exp"], 10)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].growth.variable_ai,
            1,
        )

    def test_explicit_legacy_player_level_crossing_settles_growth_side_effects(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,spawned_enemies=spawned,allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={'player':0,'pet:2':1,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {'player':73,'pet:2':21,enemy_id:0}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {'player':1100,'pet:2':100}
            ),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )

        self.runtime.finish_persistent_battle_with_player_progression(
            terminal,
            player_exp_profile=LEGACY_CUMULATIVE_EXP,
            next_player_max_exp_by_level={6:1500},
        )

        fields=self.domain.persistent.character.fields
        self.assertEqual((fields['level'],fields['exp'],fields['max_exp']),(6,1100,1500))
        self.assertEqual(fields['free_stat_points'],3)
        self.assertEqual(fields['charm'],2)
        self.assertEqual(fields['duel_point_like_state'],60)
        self.assertEqual(fields['hp'],73)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state['exp'],110)

    def test_explicit_per_level_player_crossing_consumes_requirement(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(request,spawned_enemies=spawned)
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={'player':0,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({'player':80,enemy_id:0}),
            pending_exp_by_participant_id=MappingProxyType({'player':1100}),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )

        self.runtime.finish_persistent_battle_with_player_progression(
            terminal,
            player_exp_profile=PER_LEVEL_EXP,
            next_player_max_exp_by_level={6:500},
        )

        fields=self.domain.persistent.character.fields
        self.assertEqual((fields['level'],fields['exp'],fields['max_exp']),(6,100,500))
        self.assertEqual(fields['free_stat_points'],3)
        self.assertEqual(fields['charm'],2)
        self.assertEqual(fields['duel_point_like_state'],60)

    def test_pet_level_crossing_remains_atomic_unresolved_boundary(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,spawned_enemies=spawned,allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={'player':0,'pet:2':1,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {'player':73,'pet:2':21,enemy_id:0}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {'player':1100,'pet:2':490}
            ),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )

        with self.assertRaisesRegex(ValueError,'unresolved pet level-up threshold'):
            self.runtime.finish_persistent_battle_with_player_progression(
                terminal,
                player_exp_profile=LEGACY_CUMULATIVE_EXP,
                next_player_max_exp_by_level={6:1500},
            )

        fields=self.domain.persistent.character.fields
        self.assertEqual((fields['hp'],fields['level'],fields['exp']),(100,5,0))
        self.assertEqual(fields['free_stat_points'],0)
        self.assertEqual(fields['charm'],0)
        self.assertEqual(fields['duel_point_like_state'],0)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state['hp'],60)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state['exp'],10)
    def test_explicit_pet_level_crossing_updates_hidden_growth_and_derived_state(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,spawned_enemies=spawned,allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={'player':0,'pet:2':1,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {'player':73,'pet:2':21,enemy_id:0}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {'player':0,'pet:2':490}
            ),
            pending_pet_variable_ai_by_participant_id=MappingProxyType(
                {'pet:2':1}
            ),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )

        self.runtime.finish_persistent_battle_with_progression(
            terminal,
            player_exp_profile=LEGACY_CUMULATIVE_EXP,
            next_player_max_exp_by_level={},
            pet_exp_profile=LEGACY_CUMULATIVE_EXP,
            next_pet_max_exp_by_slot={2:{5:900}},
            pet_level_growth_rolls_by_slot={
                2:(
                    PetLevelGrowthRolls(
                        (0,0,0,1,1,2,2,2,3,3),
                        530,
                    ),
                )
            },
        )

        pet=self.domain.persistent.pets[PetSlot(2)]
        self.assertEqual(
            (pet.state['level'],pet.state['exp'],pet.state['max_exp']),
            (5,500,900),
        )
        self.assertEqual(
            (pet.state['hp'],pet.state['max_hp']),
            (21,142),
        )
        self.assertEqual(
            (pet.state['attack'],pet.state['defense'],pet.state['quick']),
            (25,27,23),
        )
        self.assertIsNotNone(pet.growth)
        self.assertEqual(
            (
                pet.growth.internal_vital,
                pet.growth.internal_strength,
                pet.growth.internal_toughness,
                pet.growth.internal_dexterity,
            ),
            (1911,2011,2227,2327),
        )
        self.assertEqual(pet.growth.variable_ai,501)
        self.assertEqual(pet.growth.pet_rank,4)
        self.assertEqual(pet.growth.alloc_point,0x12131516)

    def test_explicit_pet_crossing_without_growth_rolls_is_atomic(self):
        self.domain.persistent.pets[PetSlot(2)] = allied_pet()
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,spawned_enemies=spawned,allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={'player':0,'pet:2':1,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType(
                {'player':73,'pet:2':21,enemy_id:0}
            ),
            pending_exp_by_participant_id=MappingProxyType(
                {'player':100,'pet:2':490}
            ),
            phase=FINISHED,result=PLAYER_WIN,winning_side=0,
        )

        with self.assertRaisesRegex(ValueError,'explicit level-up growth rolls'):
            self.runtime.finish_persistent_battle_with_progression(
                terminal,
                player_exp_profile=LEGACY_CUMULATIVE_EXP,
                next_player_max_exp_by_level={},
                pet_exp_profile=LEGACY_CUMULATIVE_EXP,
                next_pet_max_exp_by_slot={2:{5:900}},
                pet_level_growth_rolls_by_slot={},
            )

        self.assertEqual(self.domain.persistent.character.fields['hp'],100)
        self.assertEqual(self.domain.persistent.character.fields['exp'],0)
        pet=self.domain.persistent.pets[PetSlot(2)]
        self.assertEqual((pet.state['hp'],pet.state['exp'],pet.state['level']),(60,10,4))
        self.assertEqual(pet.growth.variable_ai,0)

    def test_old_single_variant_encounter_projection_remains_compatible(self):
        request = self.domain.request_encounter(
            group_roll=0,
            enemy_roll=0,
            level_roll=0,
        )
        self.assertEqual(request.group_id, 100)
        self.assertEqual(request.enemy_variant_id.value, 700)
        self.assertEqual(request.pet_template_id.value, 88)
        self.assertEqual(request.level, 4)


    def _earned_drop_terminal(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        drop=BattleDropItem(
            "enemy-drop:501",
            501,
            {"name":"Recovered Drop","graphic_id":12345},
        )
        enemy_actor=replace(
            battle.enemies[0],
            hp=30,
            max_hp=30,
            defense=20,
            quick=20,
            reward_items=(drop,),
        )
        battle=replace(battle,enemies=(enemy_actor,))
        enemy_id=enemy_actor.participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        result=self.runtime.resolve_persistent_battle_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                enemy_id:BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,enemy_id:0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=100,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
                enemy_id:BattleCombatProfile(
                    fixed_dex=100,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            drop_rolls_by_enemy_id={
                enemy_id:(DropAllocationRoll(0),),
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],
            (drop,),
        )
        return result.after

    def test_persistent_drop_buffer_settles_into_first_empty_inventory_slot(self):
        self.runtime.finish_persistent_battle_without_level_crossing(self._earned_drop_terminal())
        stored=self.domain.persistent.inventory[InventorySlot(0)]
        self.assertEqual(stored.template_id.value,501)
        self.assertEqual(stored.view["name"],"Recovered Drop")



    def test_failed_drop_validation_is_atomic_and_retry_pays_once(self):
        terminal = self._earned_drop_terminal()
        before = encode_persistent_state(self.domain.persistent)
        self.runtime.first_carried_slot = 20
        with self.assertRaisesRegex(ValueError, "first carried slot"):
            self.runtime.finish_persistent_battle_without_level_crossing(terminal)
        self.assertEqual(encode_persistent_state(self.domain.persistent), before)
        self.runtime.first_carried_slot = 5
        self.runtime.finish_persistent_battle_without_level_crossing(terminal)
        self.assertEqual(self.domain.persistent.character.fields["exp"], 100)
        self.assertEqual(list(self.domain.persistent.inventory), [InventorySlot(5)])

    def test_position_failure_does_not_commit_staged_drop_or_consume_battle(self):
        terminal = self._earned_drop_terminal()
        before = encode_persistent_state(self.domain.persistent)
        self.domain.move_player(floor_id=2000, x=11, y=11)
        with self.assertRaisesRegex(ValueError, "world position changed"):
            self.runtime.finish_persistent_battle_without_level_crossing(terminal)
        self.assertEqual(encode_persistent_state(self.domain.persistent), before)
        self.domain.move_player(floor_id=2000, x=10, y=11)
        self.runtime.finish_persistent_battle_without_level_crossing(terminal)
        self.assertEqual(len(self.domain.persistent.inventory), 1)

    def test_earned_drop_and_exp_are_once_per_battle_across_finish_paths(self):
        first = self._earned_drop_terminal()
        copied = replace(first, session=replace(first.session))
        self.runtime.finish_persistent_battle_without_level_crossing(first)
        after = encode_persistent_state(self.domain.persistent)
        other = SinglePlayerHistoricalRuntime(self.domain, self.runtime.topology)
        for finish in (other.finish_persistent_battle_without_level_crossing,
                       other.finish_persistent_battle,
                       lambda state: other.finish_persistent_battle_with_progression(
                           state, player_exp_profile=LEGACY_CUMULATIVE_EXP,
                           next_player_max_exp_by_level={})):
            with self.assertRaisesRegex(ValueError, "already settled"):
                finish(copied)
            self.assertEqual(encode_persistent_state(self.domain.persistent), after)
        # Another actual encounter with the same rolls and reward is payable.
        second = self._earned_drop_terminal()
        self.runtime.finish_persistent_battle_without_level_crossing(second)
        self.assertEqual(self.domain.persistent.character.fields["exp"], 200)
        self.assertEqual([i.template_id.value for i in self.domain.persistent.inventory.values()],
                         [501, 501])
        restored = decode_persistent_state(encode_persistent_state(self.domain.persistent))
        fresh = SinglePlayerHistoricalDomain(static=self.domain.static, persistent=restored)
        fresh.move_player(floor_id=2000, x=10, y=11)
        before = encode_persistent_state(restored)
        with self.assertRaisesRegex(ValueError, "already settled"):
            SinglePlayerHistoricalRuntime(fresh, self.runtime.topology).finish_persistent_battle(first)
        self.assertEqual(encode_persistent_state(restored), before)

    def test_runtime_capture_installs_complete_pet_and_does_not_award_kill_profit(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy_actor=replace(
            battle.enemies[0],
            hp=10,
            max_hp=100,
            capturable=True,
            capture_default=11,
        )
        battle=replace(battle,enemies=(enemy_actor,))
        enemy_id=enemy_actor.participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        captured=PetActor(
            slot=PetSlot(0),
            variant_id=EnemyVariantId(enemy_actor.source_variant_id),
            template_id=PetTemplateId(enemy_actor.source_template_id),
            runtime_object_id=None,
            state=MappingProxyType({
                "level":enemy_actor.level,
                "hp":10,
                "max_hp":100,
                "exp":0,
                "max_exp":500,
                "attack":enemy_actor.attack,
                "defense":enemy_actor.defense,
                "quick":enemy_actor.quick,
                "name":enemy_actor.name,
            }),
            skills=(),
            growth=None,
        )
        for invalid in (False, 0.0, 0.9, "0"):
            with self.subTest(assigned=invalid), self.assertRaises(ValueError):
                self.runtime._validated_captured_pet(
                    target=enemy_actor, assigned_slot=invalid,
                    captured_pet=captured, staged_pets=self.domain.persistent.pets)
            self.assertEqual(self.domain.persistent.pets, {})
        result=self.runtime.resolve_persistent_capture(
            state,
            attacker_id="player",
            target_id=enemy_id,
            inputs=BattleCaptureInputs(
                attacker_level=battle.player.level,
                attacker_charm=50,
                attacker_fixed_dex=30,
                attacker_fixed_luck=7,
                target_level=enemy_actor.level,
                target_hp=10,
                target_max_hp=100,
                target_fixed_dex=20,
                target_capture_default=11,
                target_capturable=True,
                occupied_pet_slots=(),
            ),
            roll_1_100=1,
            captured_pet=captured,
        )
        self.assertTrue(result.resolution.success)
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)
        self.assertIn(PetSlot(0),self.domain.persistent.pets)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(0)].variant_id.value,
            enemy_actor.source_variant_id,
        )
        self.assertEqual(
            dict(result.after.pending_exp_by_participant_id),
            {"player":0},
        )
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],
            (),
        )


    def test_capture_command_round_persists_pet_through_runtime(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy_actor=replace(
            battle.enemies[0],
            hp=10,
            max_hp=100,
            quick=20,
            capturable=True,
            capture_default=11,
        )
        battle=replace(battle,enemies=(enemy_actor,))
        enemy_id=enemy_actor.participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        captured=PetActor(
            slot=PetSlot(0),
            variant_id=EnemyVariantId(enemy_actor.source_variant_id),
            template_id=PetTemplateId(enemy_actor.source_template_id),
            runtime_object_id=None,
            state=MappingProxyType({
                "level":enemy_actor.level,
                "hp":10,
                "max_hp":100,
                "exp":0,
                "max_exp":500,
                "attack":enemy_actor.attack,
                "defense":enemy_actor.defense,
                "quick":enemy_actor.quick,
                "name":enemy_actor.name,
            }),
            skills=(),
            growth=None,
        )
        result=self.runtime.resolve_persistent_battle_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_CAPTURE,command2=10),
                enemy_id:BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,enemy_id:0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=30,fixed_luck=7,
                    earth=0,water=0,fire=0,wind=0,
                ),
                enemy_id:BattleCombatProfile(
                    fixed_dex=20,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={},
            defense_profile="newpower_70pct",
            capture_contexts={
                "player":OrdinaryCaptureContext(
                    attacker_charm=50,
                    occupied_pet_slots=(),
                ),
            },
            capture_rolls={
                "player":OrdinaryCaptureRolls(capture_roll_1_100=1),
            },
            captured_pets_by_target_id={enemy_id:captured},
        )
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)
        self.assertEqual(result.round.exited_participant_ids,(enemy_id,))
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(0)].variant_id.value,
            enemy_actor.source_variant_id,
        )
        self.assertEqual(dict(result.after.pending_exp_by_participant_id),{"player":0})
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],()
        )

    def test_capture_command_round_is_atomic_when_captured_pet_mapping_is_missing(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(request,spawned_enemies=spawned)
        enemy_actor=replace(
            battle.enemies[0],
            hp=10,max_hp=100,quick=20,capturable=True,capture_default=11,
        )
        battle=replace(battle,enemies=(enemy_actor,))
        enemy_id=enemy_actor.participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={"player":0,enemy_id:10},
        )
        with self.assertRaisesRegex(ValueError,"captured pet mapping mismatch"):
            self.runtime.resolve_persistent_battle_round(
                state,
                commands={
                    "player":BattleCommand(BATTLE_COM_CAPTURE,command2=10),
                    enemy_id:BattleCommand(BATTLE_COM_WAIT),
                },
                initiative_random_subtracts={"player":0,enemy_id:0},
                profiles={
                    "player":BattleCombatProfile(
                        fixed_dex=30,fixed_luck=7,
                        earth=0,water=0,fire=0,wind=0,
                    ),
                    enemy_id:BattleCombatProfile(
                        fixed_dex=20,fixed_luck=0,
                        earth=0,water=0,fire=0,wind=0,
                    ),
                },
                attack_rolls={},
                defense_profile="newpower_70pct",
                capture_contexts={
                    "player":OrdinaryCaptureContext(
                        attacker_charm=50,occupied_pet_slots=(),
                    ),
                },
                capture_rolls={"player":OrdinaryCaptureRolls(1)},
            )
        self.assertEqual(self.domain.persistent.pets,{})


    def test_escape_terminal_is_rejected_by_profit_settlement_paths(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        escaped=self.runtime.resolve_persistent_battle_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ESCAPE),
                enemy_id:BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,enemy_id:0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=30,fixed_luck=3,
                    earth=0,water=0,fire=0,wind=0,
                ),
                enemy_id:BattleCombatProfile(
                    fixed_dex=20,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={},
            defense_profile="newpower_70pct",
            escape_contexts={
                "player":OrdinaryEscapeContext(
                    stored_escape_count_before=0,
                ),
            },
            escape_rolls={
                "player":OrdinaryEscapeRolls(1),
            },
        )
        self.assertEqual(escaped.after.phase,FINISHED)
        self.assertEqual(escaped.after.result,PLAYER_ESCAPE)

        finishers=(
            lambda: self.runtime.finish_persistent_battle(escaped.after),
            lambda: self.runtime.finish_persistent_battle_without_level_crossing(
                escaped.after
            ),
            lambda: self.runtime.finish_persistent_battle_with_progression(
                escaped.after,
                player_exp_profile=LEGACY_CUMULATIVE_EXP,
                next_player_max_exp_by_level={},
            ),
        )
        for index,finish in enumerate(finishers):
            with self.subTest(finisher=index):
                with self.assertRaisesRegex(
                    ValueError,
                    "dedicated escape/recovery settlement seam",
                ):
                    finish()

        self.assertEqual(self.domain.persistent.character.fields["exp"],0)
        self.assertEqual(self.domain.persistent.inventory,{})



    def test_finish_escape_persists_hp_revives_carried_pets_and_discards_profit(self):
        active=allied_pet()
        reserve=replace(
            allied_pet(),
            slot=PetSlot(3),
            variant_id=EnemyVariantId(702),
            template_id=PetTemplateId(90),
            state=MappingProxyType({
                **dict(allied_pet().state),
                "hp":0,
                "name":"Reserve",
            }),
        )
        self.domain.persistent.pets[PetSlot(2)]=active
        self.domain.persistent.pets[PetSlot(3)]=reserve

        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
            allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,"pet:2":1,enemy_id:10},
        )
        state=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                "player":73,
                "pet:2":0,
                enemy_id:battle.enemies[0].hp,
            }),
            pending_exp_by_participant_id=MappingProxyType({
                "player":100,
                "pet:2":50,
            }),
            pending_pet_variable_ai_by_participant_id=MappingProxyType({
                "pet:2":1,
            }),
            pending_drop_items_by_player_entry_id=MappingProxyType({
                "player":(BattleDropItem("escaped:drop",501),),
            }),
        )
        escaped=self.runtime.resolve_persistent_battle_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ESCAPE),
                enemy_id:BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,enemy_id:0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=30,fixed_luck=3,
                    earth=0,water=0,fire=0,wind=0,
                ),
                enemy_id:BattleCombatProfile(
                    fixed_dex=20,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={},
            defense_profile="newpower_70pct",
            escape_contexts={
                "player":OrdinaryEscapeContext(
                    stored_escape_count_before=0,
                ),
            },
            escape_rolls={"player":OrdinaryEscapeRolls(1)},
        )
        returned=self.runtime.finish_persistent_escape(escaped.after)
        self.assertEqual(returned.result,PLAYER_ESCAPE)
        with self.assertRaisesRegex(ValueError, "already settled"):
            self.runtime.finish_persistent_escape(escaped.after)
        self.assertEqual(self.domain.persistent.character.fields["hp"],73)
        self.assertEqual(self.domain.persistent.character.fields["exp"],0)
        self.assertEqual(self.domain.persistent.inventory,{})
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["hp"],1)
        self.assertEqual(self.domain.persistent.pets[PetSlot(2)].state["exp"],10)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].growth.variable_ai,
            1,
        )
        self.assertEqual(self.domain.persistent.pets[PetSlot(3)].state["hp"],1)

    def test_player_ultimate_exit_discards_profit_and_uses_explicit_elder_return(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                "player":1,
                enemy_id:int(state.hp_by_participant_id[enemy_id]),
            }),
            pending_exp_by_participant_id=MappingProxyType({
                "player":500,
            }),
            pending_drop_items_by_player_entry_id=MappingProxyType({
                "player":(
                    BattleDropItem("ultimate:unsettled",501),
                ),
            }),
            ultimate_exited_participant_ids=("player",),
            phase=FINISHED,
            result=ENEMY_WIN,
            winning_side=1,
        )

        with self.assertRaisesRegex(
            ValueError,
            "dedicated ultimate-exit settlement seam",
        ):
            self.runtime.finish_persistent_battle_without_level_crossing(
                terminal
            )

        elder=MapPosition(
            battle.origin_position.floor_id+1,
            battle.origin_position.x+2,
            battle.origin_position.y+3,
        )
        returned=self.runtime.finish_persistent_player_ultimate_exit(
            terminal,
            elder_return_position=elder,
        )
        self.assertEqual(returned.result,ENEMY_WIN)
        self.assertEqual(returned.world_position,elder)
        with self.assertRaisesRegex(ValueError, "already settled"):
            self.runtime.finish_persistent_player_ultimate_exit(terminal, elder_return_position=None)
        self.assertEqual(self.domain.world.player_position,elder)
        self.assertEqual(self.domain.persistent.character.fields["hp"],1)
        self.assertEqual(self.domain.persistent.character.fields["exp"],0)
        self.assertEqual(self.domain.persistent.inventory,{})

    def test_player_ultimate_exit_none_elder_lookup_keeps_origin(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,
            spawned_enemies=spawned,
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,
            slots={"player":0,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                "player":1,
                enemy_id:int(state.hp_by_participant_id[enemy_id]),
            }),
            ultimate_exited_participant_ids=("player",),
            phase=FINISHED,
            result=ENEMY_WIN,
            winning_side=1,
        )
        returned=self.runtime.finish_persistent_player_ultimate_exit(
            terminal,
            elder_return_position=None,
        )
        self.assertEqual(returned.world_position,battle.origin_position)
        self.assertEqual(
            self.domain.world.player_position,
            battle.origin_position,
        )

    def test_finish_escape_rejects_non_escape_terminal(self):
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,
            templates=self.templates,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(request,spawned_enemies=spawned)
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={"player":0,enemy_id:10},
        )
        terminal=replace(
            state,
            phase=FINISHED,
            result=PLAYER_WIN,
            winning_side=0,
        )
        with self.assertRaisesRegex(ValueError,"terminal escape state"):
            self.runtime.finish_persistent_escape(terminal)



    def test_defeat_settlement_applies_death_penalties_hp_floor_and_hidden_count(self):
        self.domain.persistent.character=PlayerState(
            MappingProxyType({
                **dict(self.domain.persistent.character.fields),
                "charm":5,
            })
        )
        self.domain.persistent.pets[PetSlot(2)]=allied_pet()
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,spawned_enemies=spawned,allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={"player":0,"pet:2":1,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                "player":0,"pet:2":0,enemy_id:10,
            }),
            pending_exp_by_participant_id=MappingProxyType({
                "player":500,"pet:2":200,
            }),
            pending_pet_variable_ai_by_participant_id=MappingProxyType({
                "pet:2":-600,
            }),
            pending_player_charm_delta=-2,
            pending_player_dead_pet_count_delta=1,
            phase=FINISHED,result="defeat",winning_side=1,
        )
        before = encode_persistent_state(self.domain.persistent)
        self.runtime.first_carried_slot = 20
        with self.assertRaisesRegex(ValueError, "first carried slot"):
            self.runtime.finish_persistent_battle_without_level_crossing(terminal)
        self.assertEqual(encode_persistent_state(self.domain.persistent), before)
        self.runtime.first_carried_slot = 0
        returned=self.runtime.finish_persistent_battle_without_level_crossing(
            terminal
        )
        with self.assertRaisesRegex(ValueError, "already settled"):
            self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(returned.result,"defeat")
        self.assertEqual(self.domain.persistent.character.fields["hp"],1)
        self.assertEqual(self.domain.persistent.character.fields["exp"],0)
        self.assertEqual(self.domain.persistent.character.fields["charm"],3)
        pet=self.domain.persistent.pets[PetSlot(2)]
        self.assertEqual(pet.state["hp"],1)
        self.assertEqual(pet.state["exp"],10)
        self.assertEqual(pet.growth.variable_ai,-600)
        self.assertEqual(self.domain.persistent.dead_pet_count,1)
        restored=decode_persistent_state(encode_persistent_state(self.domain.persistent))
        self.assertEqual(restored.dead_pet_count,1)
        self.assertEqual(restored.pets[PetSlot(2)].growth.variable_ai,-600)

    def test_plain_finish_also_flushes_immediate_death_side_effects(self):
        self.domain.persistent.character=PlayerState(
            MappingProxyType({
                **dict(self.domain.persistent.character.fields),
                "charm":1,
            })
        )
        self.domain.persistent.pets[PetSlot(2)]=allied_pet()
        request=self.domain.request_encounter_group(group_roll=0)
        spawned=self.runtime.spawn_group_enemies(
            request,templates=self.templates,entry_count_roll=1,
            selection_rolls=(0,),birth_rolls=(self.birth_rolls()[0],),
        )
        battle=self.runtime.start_group_battle(
            request,spawned_enemies=spawned,allied_pet_slots=(2,),
        )
        enemy_id=battle.enemies[0].participant_id
        state=self.runtime.start_persistent_battle_state(
            battle,slots={"player":0,"pet:2":1,enemy_id:10},
        )
        terminal=replace(
            state,
            hp_by_participant_id=MappingProxyType({
                "player":0,"pet:2":20,enemy_id:10,
            }),
            pending_pet_variable_ai_by_participant_id=MappingProxyType({
                "pet:2":-100,
            }),
            pending_player_charm_delta=-2,
            phase=FINISHED,result="defeat",winning_side=1,
        )
        self.runtime.finish_persistent_battle(terminal)
        self.assertEqual(self.domain.persistent.character.fields["hp"],1)
        self.assertEqual(self.domain.persistent.character.fields["charm"],0)
        self.assertEqual(
            self.domain.persistent.pets[PetSlot(2)].growth.variable_ai,
            -100,
        )



if __name__ == "__main__":
    unittest.main()
