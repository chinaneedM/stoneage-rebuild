"""Invented full-state capture/save/reentry fixtures; no original game executes."""
import multiprocessing
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
import tests.test_stoneage_local_runtime_session_coordinator as fixtures
from tools.stoneage_battle_core_model import BattleCaptureInputs, BattleDropItem, DropAllocationRoll
from tools.stoneage_battle_round_model import (
    BATTLE_COM_ATTACK, BATTLE_COM_CAPTURE, BATTLE_COM_WAIT, BattleCommand,
    BattleCombatProfile, OrdinaryAttackRolls, OrdinaryCaptureContext, OrdinaryCaptureRolls,
)
from tools.stoneage_enemy_spawn_model import EnemyBirthRolls, build_ordinary_spawn_capture
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_singleplayer_domain import (
    EnemyVariantId, InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PetActor, PetGrowthState, PetSkill,
    PetSlot, PetTemplateId, SinglePlayerHistoricalDomain,
)
from tools.stoneage_singleplayer_runtime import SinglePlayerHistoricalRuntime
from tools.stoneage_pet_growth_model import PetLevelGrowthRolls
from tools.stoneage_player_growth_model import LEGACY_CUMULATIVE_EXP


def _restart_coordinator(root):
    profile = load_runtime_bootstrap_file(
        fixtures.ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
    return LocalRuntimeSessionCoordinator(
        fixtures._FakeStack(profile), LocalFilesystemPersistenceStore(Path(root)))


def _read_saved_players(root, keys):
    from tools.stoneage_singleplayer_persistence import encode_persistent_state

    coordinator = _restart_coordinator(root)
    return {key: encode_persistent_state(coordinator.continue_game(key).player_state) for key in keys}


def _select_and_save_grown_pet(root):
    coordinator = _restart_coordinator(root)
    loaded = coordinator.continue_game("configured-grown")
    # Exercise R4 -> R5 with a controlled prior count and an explicit selection.
    player = replace(loaded.player_state, default_pet_slot=PetSlot(0), dead_pet_count=3)
    coordinator.save_game("selected", replace(loaded, player_state=player))


def _resume_selected_pet(root):
    coordinator = _restart_coordinator(root)
    loaded = coordinator.continue_game("selected")
    slot = loaded.player_state.default_pet_slot
    request = coordinator.stack.request_encounter_group(loaded, group_roll=0)
    battle = coordinator.start_group_battle(
        loaded, request, entry_count_roll=1, selection_rolls=(0,),
        birth_rolls=(_fixture_birth_rolls(),), allied_pet_slots=(slot.value,))
    (active,) = battle.battle.allied_pets
    coordinator.save_game("reopened", loaded)
    return (active.source_pet_slot, active.source_template_id, active.source_variant_id,
            active.name, active.level, active.hp, active.fixed_ai)


def _fixture_birth_rolls():
    return EnemyBirthRolls(1, (0, 0, 0, 0), (0, 1, 2, 3, 0, 1, 2, 3, 0, 1))


class CaptureStateLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.profile = load_runtime_bootstrap_file(
            fixtures.ROOT / 'game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json')
        self.stack = fixtures._FakeStack(self.profile)
        self.coordinator = LocalRuntimeSessionCoordinator(
            self.stack, LocalFilesystemPersistenceStore(Path(self.tmp.name)))
        self.session = LocalRuntimeSessionState(
            contract_id=self.profile.contract_id,
            world_profile=self.profile.runtime_world_profile,
            hometown_ordinal=1, player_position=MapPosition(1, 0, 0),
            player_state=fixtures._battle_player_state(),
            world_flags=frozenset({'invented-capture-test'}))
        self.rolls = _fixture_birth_rolls()
        request = self.stack.request_encounter_group(self.session, group_roll=0)
        context = self.coordinator.start_group_battle(
            self.session, request, entry_count_roll=1,
            selection_rolls=(0,), birth_rolls=(self.rolls,))
        self.enemy = replace(context.battle.enemies[0], hp=10, max_hp=100,
                             quick=20, name='Invented Wild Pet',
                             capturable=True, capture_default=99)
        context = replace(context, battle=replace(context.battle, enemies=(self.enemy,)))
        self.context = self.coordinator.begin_persistent_group_battle(
            context, slots={'player': 0, self.enemy.participant_id: 10})
        birth = context.spawned_enemies[0].birth
        # This ordinary fixture has no intervening raw-stat transformation.
        # Remaining MP/EXP/UI/skill values are explicit invented source inputs.
        self.pet = PetActor(
            PetSlot(0), EnemyVariantId(self.enemy.source_variant_id),
            PetTemplateId(self.enemy.source_template_id), None,
            MappingProxyType({
                'update_mask': 1, 'graphic_id': birth.graphic_id,
                'level': self.enemy.level, 'hp': 10, 'max_hp': 100,
                'mp': 17, 'max_mp': 31, 'exp': 0, 'max_exp': 500,
                'attack': self.enemy.attack, 'defense': self.enemy.defense,
                'quick': self.enemy.quick, 'ai': 42,
                'earth': 25, 'water': 25, 'fire': 25, 'wind': 25,
                'max_skill_slots': 2, 'rename_flag': 0,
                'name': self.enemy.name, 'free_name': 'Explicit free name',
                'poison': 2, 'capture_source': 'INVENTED_CURRENT_STATE',
            }),
            (PetSkill(701, MappingProxyType({'name': 'Invented skill', 'mp': 3})),),
            PetGrowthState(birth.pet_rank, birth.alloc_point,
                           birth.internal_vital, birth.internal_strength,
                           birth.internal_toughness, birth.internal_dexterity, 0))

    def capture(self, pet=None, *, factory=None, roll=1):
        enemy_id = self.enemy.participant_id
        profile = BattleCombatProfile(100, 7, 0, 0, 0, 0)
        return self.coordinator.resolve_persistent_capture_round(
            self.context,
            commands={'player': BattleCommand(BATTLE_COM_CAPTURE, command2=10),
                      enemy_id: BattleCommand(BATTLE_COM_WAIT)},
            initiative_random_subtracts={'player': 0, enemy_id: 0},
            profiles={'player': profile, enemy_id: profile}, attack_rolls={},
            capture_context=OrdinaryCaptureContext(attacker_charm=100, occupied_pet_slots=()),
            capture_rolls=OrdinaryCaptureRolls(roll),
            captured_pets_by_target_id=(None if pet is None else {enemy_id: pet}),
            captured_pet_factory=factory, defense_profile='newpower_70pct')

    def assert_atomic(self):
        self.assertEqual(self.session.player_state.pets, {})
        self.assertIsNone(self.context.working_persistent_state_payload)

    def test_malformed_live_capture_cannot_replace_a_good_disk_save(self):
        captured, _ = self.capture(self.pet)
        valid = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        valid.player_state.dead_pet_count = 3
        self.coordinator.save_game("capture", valid)
        store = LocalFilesystemPersistenceStore(Path(self.tmp.name))
        original = store.load("capture")
        slot = PetSlot(0)
        pet = valid.player_state.pets[slot]
        for bad_pet in (replace(pet, variant_id=EnemyVariantId(700.9)),
                        replace(pet, skills=(replace(pet.skills[0], template_id=True),)),
                        replace(pet, growth=replace(pet.growth, internal_vital="2"))):
            bad = replace(valid, player_state=replace(valid.player_state, pets={slot: bad_pet}))
            with self.assertRaisesRegex(ValueError, "must be a JSON integer"):
                self.coordinator.save_game("capture", bad)
            self.assertEqual(store.load("capture"), original)
        restored = LocalRuntimeSessionCoordinator(
            fixtures._FakeStack(self.profile), store).continue_game("capture")
        self.assertEqual(restored.player_state.dead_pet_count, 3)
        self.assertEqual(restored.player_state.pets[slot].growth, pet.growth)

    def test_nonfinite_pet_hp_does_not_replace_a_playable_disk_save(self):
        captured, _ = self.capture(self.pet)
        valid = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.coordinator.save_game("safe", valid)
        original = self.coordinator.persistence.load("safe")
        slot = PetSlot(0)
        pet = valid.player_state.pets[slot]
        for value in (float("nan"), float("inf"), float("-inf")):
            invalid = replace(pet, state={**pet.state, "hp": value})
            bad = replace(valid, player_state=replace(valid.player_state, pets={slot: invalid}))
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.coordinator.save_game("safe", bad)
            self.assertEqual(self.coordinator.persistence.load("safe"), original)
        fresh = LocalRuntimeSessionCoordinator(
            fixtures._FakeStack(self.profile), LocalFilesystemPersistenceStore(Path(self.tmp.name)))
        restored = fresh.continue_game("safe")
        battle = fresh.start_group_battle(
            restored, fresh.stack.request_encounter_group(restored, group_roll=0),
            entry_count_roll=1, selection_rolls=(0,), birth_rolls=(self.rolls,),
            allied_pet_slots=(0,))
        self.assertEqual(battle.battle.allied_pets[0].hp, pet.state["hp"])

    def test_ambiguous_or_nonfinite_save_rejected_before_session_restore(self):
        from tools.stoneage_local_runtime_core import (
            decode_local_runtime_session, encode_local_runtime_session,
        )
        from tools.stoneage_local_runtime_save import decode_local_runtime_save, local_runtime_payload_schema

        self.session.player_state.dead_pet_count = 3
        self.coordinator.save_game("good", self.session)
        current = self.coordinator.persistence.load("good")
        legacy = encode_local_runtime_session(self.session)
        registry = self.coordinator.occupancy_registry
        frequency = self.coordinator.encounter_frequency
        for valid, decode in ((current, decode_local_runtime_save), (legacy, decode_local_runtime_session)):
            self.assertIn('"dead_pet_count":3', valid)
            hp = '"hp":' + str(self.session.player_state.character.fields["hp"])
            self.assertIn(hp, valid)
            for fields, raw in (
                ("duplicate", valid.replace(
                    '"dead_pet_count":3', r'"dead_pet_count":3,"dead_pet_cou\u006et":0')),
                ("infinity", valid.replace(hp, '"hp":-Infinity', 1)),
                ("overflow", valid.replace(hp, '"hp":1e999', 1)),
            ):
                self.coordinator.persistence.save("broken", raw)
                for read in (decode, local_runtime_payload_schema,
                             lambda _: self.coordinator.continue_game("broken")):
                    with self.subTest(decoder=read, fields=fields), self.assertRaises(ValueError):
                        read(raw)
                self.assertIs(self.coordinator.occupancy_registry, registry)
                self.assertIs(self.coordinator.encounter_frequency, frequency)
        self.assertEqual(self.coordinator.continue_game("good").player_state.dead_pet_count, 3)

    def _capture_and_reload(self):
        # Synthetic version-bound table; no original EXP values reproduced.
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        level = self.pet.state['level']
        values = [0] + [900] * (level + 2)
        values[level] = 100
        self.stack.exp_runtime = Recovered25ExpRuntime(tuple(values), 'synthetic-test')
        fields = dict(self.pet.state)
        del fields['exp']
        del fields['max_exp']
        supplied = replace(self.pet, state=fields)
        captured, result = self.capture(supplied)
        self.assertEqual(result.after.pending_exp_by_participant_id['player'], 0)
        self.assertEqual(result.round.exited_participant_ids, (self.enemy.participant_id,))
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.coordinator.save_game('capture', settled)
        # A fresh coordinator/store instance must read actual temporary disk bytes.
        coordinator = LocalRuntimeSessionCoordinator(
            fixtures._FakeStack(self.profile), LocalFilesystemPersistenceStore(Path(self.tmp.name)))
        restored = coordinator.continue_game('capture')
        pet = restored.player_state.pets[PetSlot(0)]
        self.assertEqual(dict(pet.state), {**supplied.state, 'exp': 0, 'max_exp': 100})
        self.assertNotIn('exp', supplied.state)
        self.assertNotIn('max_exp', supplied.state)
        self.assertEqual(pet.skills, self.pet.skills)
        self.assertEqual(pet.growth, self.pet.growth)
        self.assertIsNone(restored.player_state.default_pet_slot)
        self.assert_atomic()
        return coordinator, restored

    def _earn(self, coordinator, restored, *, award=None, drops=()):
        pet = restored.player_state.pets[PetSlot(0)]
        request = coordinator.stack.request_encounter_group(restored, group_roll=0)
        battle = coordinator.start_group_battle(
            restored, request, entry_count_roll=1, selection_rolls=(0,),
            birth_rolls=(self.rolls,), allied_pet_slots=(0,))
        self.assertEqual(battle.battle.allied_pets[0].hp, 10)
        # The original test uses the fixture's default 100 EXP without overrides.
        # A low-HP opponent makes one deterministic nonlethal-to-pet attack
        # enough to test the real kill/profit pipeline.
        enemy = replace(battle.battle.enemies[0], hp=1, max_hp=1, defense=0, quick=1)
        if award is not None:
            enemy = replace(enemy, reward_exp=award, reward_items=drops)
        enemy_id = enemy.participant_id
        battle = coordinator.begin_persistent_group_battle(
            replace(battle, battle=replace(battle.battle, enemies=(enemy,))),
            slots={'player': 0, 'pet:0': 1, enemy_id: 10})
        battle, reward = coordinator.resolve_persistent_attack_wait_round(
            battle,
            commands={'player': BattleCommand(BATTLE_COM_WAIT),
                      'pet:0': BattleCommand(BATTLE_COM_ATTACK, command2=10),
                      enemy_id: BattleCommand(BATTLE_COM_WAIT)},
            initiative_random_subtracts={'player': 0, 'pet:0': 0, enemy_id: 0},
            profiles={'player': BattleCombatProfile(100, 0, 0, 0, 0, 0),
                      'pet:0': BattleCombatProfile(20, 0, 0, 0, 0, 0),
                      enemy_id: BattleCombatProfile(1, 0, 0, 0, 0, 0)},
            attack_rolls={'pet:0': OrdinaryAttackRolls(
                critical_roll_1_10000=10000, damage_roll=0,
                dodge_roll_1_10000=10000, minimum_damage_roll_0_1=1)},
            drop_rolls_by_enemy_id=({enemy_id: tuple(DropAllocationRoll(0) for _ in drops)}
                                    if drops else None),
            defense_profile='newpower_70pct')
        terminal = reward.after
        self.assertEqual((terminal.phase, terminal.result), ('finished', 'victory'))
        self.assertEqual(terminal.pending_exp_by_participant_id['pet:0'], 100 if award is None else award)
        self.assertEqual(terminal.pending_exp_by_participant_id['player'], 0)
        self.assertEqual(terminal.pending_pet_variable_ai_by_participant_id['pet:0'], 1)
        rank_roll = (450, 470, 490, 510, 530, 550)[pet.growth.pet_rank]
        return battle, rank_roll

    def test_full_capture_disk_reload_reentry_and_earned_growth(self):
        coordinator, restored = self._capture_and_reload()
        battle, rank_roll = self._earn(coordinator, restored)
        pet = restored.player_state.pets[PetSlot(0)]
        grown = coordinator.settle_persistent_group_battle_with_progression(
            battle,
            player_exp_profile=LEGACY_CUMULATIVE_EXP, next_player_max_exp_by_level={},
            pet_exp_profile=LEGACY_CUMULATIVE_EXP,
            next_pet_max_exp_by_slot={0: {pet.state['level'] + 1: 900}},
            pet_level_growth_rolls_by_slot={0: (PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), rank_roll),)})
        coordinator.save_game('grown', grown)
        grown_pet = coordinator.continue_game('grown').player_state.pets[PetSlot(0)]
        self.assertEqual(grown_pet.growth.pet_rank, pet.growth.pet_rank)
        self.assertEqual(grown_pet.growth.alloc_point, pet.growth.alloc_point)
        self.assertEqual(grown_pet.growth.variable_ai, 501)
        self.assertEqual(grown_pet.state['exp'], 100)
        self.assertEqual(grown_pet.state['max_exp'], 900)
        self.assertNotEqual(grown_pet.growth, pet.growth)
        self.assertEqual(grown_pet.state['level'], pet.state['level'] + 1)
        self.assertEqual(grown_pet.state['hp'], 10)  # no automatic healing
        self.assertEqual((grown_pet.state['mp'], grown_pet.state['max_mp']), (17, 31))
        self.assertEqual(grown_pet.skills, pet.skills)

        # Same earned terminal battle, but select a synthetic per-level table
        # through the new configuration-bound API, never the legacy profile.
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        level = pet.state['level']
        values = [0] + [900] * (level + 2)
        values[level] = 99
        coordinator.stack.exp_runtime = Recovered25ExpRuntime(tuple(values), 'synthetic-test')
        rolls = {0: (PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), rank_roll),)}
        with self.assertRaisesRegex(ValueError, 'saved EXP threshold differs'):
            coordinator.settle_persistent_group_battle_with_recovered25_exp(
                battle, pet_level_growth_rolls_by_slot=rolls)
        values[level] = 100
        coordinator.stack.exp_runtime = Recovered25ExpRuntime(tuple(values), 'synthetic-test')
        configured = coordinator.settle_persistent_group_battle_with_recovered25_exp(
            battle, pet_level_growth_rolls_by_slot=rolls)
        configured_pet = configured.player_state.pets[PetSlot(0)]
        self.assertEqual(configured_pet.state['level'], level + 1)
        self.assertEqual(configured_pet.state['exp'], 0)
        self.assertEqual(configured_pet.state['max_exp'], 900)
        self.assertEqual(configured_pet.growth, grown_pet.growth)
        coordinator.save_game('configured-grown', configured)
        # A snapshot may be independently replayed. It must never add the
        # previous payout to the reloaded player or write back automatically.
        disk = coordinator.persistence.load('configured-grown')
        fresh = LocalRuntimeSessionCoordinator(
            fixtures._FakeStack(self.profile), LocalFilesystemPersistenceStore(Path(self.tmp.name)))
        fresh.stack.exp_runtime = coordinator.stack.exp_runtime
        restored_session = fresh.continue_game('configured-grown')
        reloaded = restored_session.player_state.pets[PetSlot(0)]
        replayed = fresh.settle_persistent_group_battle_with_recovered25_exp(
            battle, pet_level_growth_rolls_by_slot=rolls)
        self.assertIsNot(replayed.player_state, restored_session.player_state)
        self.assertEqual(replayed.player_state, restored_session.player_state)
        self.assertEqual(fresh.persistence.load('configured-grown'), disk)
        self.assertEqual(dict(reloaded.state), dict(configured_pet.state))
        self.assertEqual(reloaded.growth, configured_pet.growth)
        self.assertEqual(pet.state['exp'], 0)
        self.assertEqual(pet.state['level'], level)

        self._assert_saved_pet_restart(configured, disk)

    def test_pet_experience_and_inventory_survive_failed_write_and_retry(self):
        from unittest.mock import patch
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        from tools.stoneage_singleplayer_persistence import encode_persistent_state

        reopens = {}
        for award in (99, 100, 101):
            with self.subTest(award=award):
                carried = {InventorySlot(k): InventoryItem(InventorySlot(k), ItemTemplateId(200 + k),
                                                           {"name": f"held-{k}"}) for k in (5, 7)}
                item = BattleDropItem("fixture", 501, {"name": "test drop"})
                app, captured = self._capture_and_reload()
                original = replace(captured.player_state, inventory=carried)
                baseline = replace(captured, player_state=original)
                battle, rank = self._earn(app, baseline, award=award, drops=(item,))
                pet = original.pets[PetSlot(0)]
                level = pet.state["level"]
                key = f"same-slot-{award}"
                app.save_game(key, baseline)
                clean = app.persistence.load(key)
                old_player = encode_persistent_state(original)
                pending = battle.persistent_battle_state
                self.assertEqual(pending.pending_drop_items_by_player_entry_id["player"], (item,))
                self.assertEqual(original.character.fields["gold"], 101)
                self.assertEqual(original.character.fields["exp"], 0)
                self.assertEqual(pet.state["exp"], 0)
                self.assertEqual(set(original.inventory), {InventorySlot(5), InventorySlot(7)})

                rolls = {0: (PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), rank),)} if award >= 100 else {}
                legacy = app.settle_persistent_group_battle_with_progression(
                    battle, player_exp_profile=LEGACY_CUMULATIVE_EXP,
                    next_player_max_exp_by_level={}, pet_exp_profile=LEGACY_CUMULATIVE_EXP,
                    next_pet_max_exp_by_slot={0: {level + 1: 900}},
                    pet_level_growth_rolls_by_slot=rolls)
                self.assertEqual(legacy.player_state.pets[PetSlot(0)].state["exp"], award)

                def settle(threshold):
                    values = [0] + [900] * (level + 2)
                    values[level] = threshold
                    app.stack.exp_runtime = Recovered25ExpRuntime(tuple(values), "synthetic-test")
                    return app.settle_persistent_group_battle_with_recovered25_exp(
                        battle, pet_level_growth_rolls_by_slot=rolls)

                with self.assertRaisesRegex(ValueError, "saved EXP threshold differs"):
                    settle(99)
                self.assertEqual(app.persistence.load(key), clean)
                self.assertEqual(encode_persistent_state(original), old_player)
                earned = settle(100)
                result = earned.player_state
                self.assertEqual(result.character.fields["gold"], 101)
                self.assertEqual(result.character.fields["exp"], 0)
                self.assertEqual(set(result.inventory), {InventorySlot(k) for k in (5, 6, 7)})
                for slot in carried:
                    self.assertEqual(result.inventory[slot], carried[slot])
                self.assertEqual(result.inventory[InventorySlot(6)].template_id.value, 501)
                current = result.pets[PetSlot(0)]
                self.assertEqual((current.state["level"], current.state["exp"], current.state["max_exp"]),
                                 (level, 99, 100) if award == 99 else (level + 1, award - 100, 900))
                self.assertEqual(current.skills, pet.skills)
                self.assertEqual(current.growth, legacy.player_state.pets[PetSlot(0)].growth)
                self.assertEqual((current.variant_id, current.template_id), (pet.variant_id, pet.template_id))
                self.assertEqual((current.state["hp"], current.state["mp"]), (10, 17))
                self.assertEqual(current.growth.variable_ai, 1 if award == 99 else 501)
                self.assertEqual(encode_persistent_state(original), old_player)

                # Fail after the temporary file was flushed, before replacing the previous save.
                files = set(Path(self.tmp.name).iterdir())
                with patch("tools.stoneage_local_filesystem_persistence.os.replace",
                           side_effect=OSError("fixture interruption")):
                    with self.assertRaisesRegex(OSError, "fixture interruption"):
                        app.save_game(key, earned)
                self.assertEqual(set(Path(self.tmp.name).iterdir()), files)
                self.assertEqual(app.persistence.load(key), clean)
                self.assertEqual(_restart_coordinator(self.tmp.name).continue_game(key).player_state, original)
                self.assertEqual(pending.pending_drop_items_by_player_entry_id["player"], (item,))
                replay = settle(100)
                self.assertEqual(replay.player_state, result)
                app.save_game(key, replay)
                fresh = _restart_coordinator(self.tmp.name)
                restored = fresh.continue_game(key)
                self.assertEqual(restored.player_state, result)
                reopens[key] = encode_persistent_state(result)
                self.assertEqual(encode_persistent_state(restored.player_state), reopens[key])
                request = fresh.stack.request_encounter_group(restored, group_roll=0)
                again = fresh.start_group_battle(restored, request, entry_count_roll=1, selection_rolls=(0,),
                                                 birth_rolls=(self.rolls,), allied_pet_slots=(0,))
                active, = again.battle.allied_pets
                self.assertEqual((active.source_pet_slot, active.source_variant_id, active.level, active.hp),
                                 (0, current.variant_id.value, current.state["level"], 10))

        # One new process sees only a directory and the slot names.
        with ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn")) as reader:
            states = reader.submit(_read_saved_players, self.tmp.name, tuple(reopens)).result(timeout=30)
        self.assertEqual(states, reopens)

    def test_gold_loss_drop_and_pet_exp_share_working_snapshot_and_disk_retry(self):
        """Synthetic inputs; exercise real Steal and ordinary kill/settlement seams."""
        import json
        from unittest.mock import patch
        from tools.stoneage_battle_round_model import OrdinaryStealRolls
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime

        app, captured = self._capture_and_reload()
        fields = dict(captured.player_state.character.fields)
        fields["gold"] = 1000
        inventory = {InventorySlot(k): InventoryItem(InventorySlot(k), ItemTemplateId(200 + k),
                                                       {"name": f"held-{k}"}) for k in (5, 7)}
        original = replace(captured.player_state, character=replace(
            captured.player_state.character, fields=fields), inventory=inventory)
        baseline = replace(captured, player_state=original)
        app.save_game("combined", baseline)
        clean = app.persistence.load("combined")
        request = app.stack.request_encounter_group(baseline, group_roll=0)
        context = app.start_group_battle(
            baseline, request, entry_count_roll=2, selection_rolls=(0, 0),
            birth_rolls=(self.rolls, self.rolls), allied_pet_slots=(0,))
        thief, victim = context.battle.enemies
        thief_id, victim_id = thief.participant_id, victim.participant_id
        first, second = context.spawned_enemies
        item = BattleDropItem("fixture", 501, {"name": "test drop"})
        context = replace(context, battle=replace(
            context.battle, player=replace(context.battle.player, quick=10),
            enemies=(replace(thief, quick=200),
                     replace(victim, hp=1, max_hp=1, defense=0, quick=1,
                             reward_exp=100, reward_items=(item,)))),
            spawned_enemies=(
                replace(first, template=replace(first.template,
                    skill_ids=(130,20,30,40,50,60,70),
                    skill_slot_ids=(130,20,30,40,50,60,70)),
                    variant=replace(first.variant,
                        tactics_option="at:0;1;1|gu:0|es:0|wa:1;0;0;0;0;0;0")),
                replace(second, variant=replace(second.variant,
                        tactics_option="at:0;1;1|gu:1|es:0|wa:0;0;0;0;0;0;0"))))
        context = app.begin_persistent_group_battle(
            context, slots={"player": 0, "pet:0": 1, thief_id: 10, victim_id: 11})
        profiles = {"player": BattleCombatProfile(10,0,0,0,0,0),
                    "pet:0": BattleCombatProfile(20,0,0,0,0,0),
                    thief_id: BattleCombatProfile(100,0,0,0,0,0),
                    victim_id: BattleCombatProfile(1,0,0,0,0,0)}
        context, first_round = app.resolve_persistent_attack_guard_escape_wait_round_with_enemy_ai(
            context, player_side_commands={"player": BattleCommand(BATTLE_COM_WAIT),
                                           "pet:0": BattleCommand(BATTLE_COM_WAIT)},
            enemy_mode_rolls={thief_id: 0, victim_id: 0},
            enemy_target_rolls={thief_id: 0},
            enemy_escape_rolls={}, opponent_abio_by_participant_id={},
            initiative_random_subtracts={key: 0 for key in profiles},
            profiles=profiles, attack_rolls={},
            steal_rolls_by_attack_id={thief_id: OrdinaryStealRolls(
                success_roll_1_100=1, mode_roll_1_100=1, gold_percent_roll_8_12=10)},
            defense_profile="newpower_70pct")
        event = next(e for e in first_round.round.events if e.participant_id == thief_id)
        self.assertEqual(event.result, "steal_success_gold")
        self.assertEqual(event.steal_resolution.defender_gold_loss, 100)
        self.assertEqual(first_round.after.phase, "active")
        self.assertEqual(json.loads(context.working_persistent_state_payload)["character"]["gold"], 900)
        self.assertEqual(original.character.fields["gold"], 1000)
        self.assertEqual(app.persistence.load("combined"), clean)

        remaining = {k: v for k, v in profiles.items() if k != thief_id}
        context, reward = app.resolve_persistent_attack_wait_round(
            context, commands={"player": BattleCommand(BATTLE_COM_WAIT),
                               "pet:0": BattleCommand(BATTLE_COM_ATTACK, command2=11),
                               victim_id: BattleCommand(BATTLE_COM_WAIT)},
            initiative_random_subtracts={key: 0 for key in remaining},
            profiles=remaining, attack_rolls={"pet:0": OrdinaryAttackRolls(
                critical_roll_1_10000=10000, damage_roll=0,
                dodge_roll_1_10000=10000, minimum_damage_roll_0_1=1)},
            drop_rolls_by_enemy_id={victim_id: (DropAllocationRoll(0),)},
            defense_profile="newpower_70pct")
        self.assertEqual((reward.after.phase, reward.after.result), ("finished", "victory"))
        self.assertEqual(reward.after.pending_exp_by_participant_id["pet:0"], 100)
        self.assertEqual(reward.after.pending_drop_items_by_player_entry_id["player"], (item,))
        pet = original.pets[PetSlot(0)]
        level = pet.state["level"]
        values = [0] + [900] * (level + 2)
        values[level] = 100
        app.stack.exp_runtime = Recovered25ExpRuntime(tuple(values), "synthetic-test")
        rank = (450,470,490,510,530,550)[pet.growth.pet_rank]
        rolls = {0: (PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), rank),)}
        def settle():
            return app.settle_persistent_group_battle_with_recovered25_exp(
                context, pet_level_growth_rolls_by_slot=rolls)
        earned = settle()
        self.assertEqual(earned.player_state.character.fields["gold"], 900)
        self.assertEqual(earned.player_state.inventory[InventorySlot(6)].template_id.value, 501)
        for slot, held in inventory.items():
            self.assertEqual(earned.player_state.inventory[slot], held)
        grown = earned.player_state.pets[PetSlot(0)]
        self.assertEqual((grown.state["level"], grown.state["exp"], grown.state["max_exp"]),
                         (level + 1, 0, 900))
        with patch("tools.stoneage_local_filesystem_persistence.os.replace",
                   side_effect=OSError("fixture interruption")):
            with self.assertRaisesRegex(OSError, "fixture interruption"):
                app.save_game("combined", earned)
        self.assertEqual(app.persistence.load("combined"), clean)
        self.assertEqual(_restart_coordinator(self.tmp.name).continue_game("combined").player_state, original)
        retried = settle()
        self.assertEqual(retried.player_state, earned.player_state)
        app.save_game("combined", retried)
        self.assertEqual(_restart_coordinator(self.tmp.name).continue_game("combined").player_state,
                         earned.player_state)

    def test_identical_thresholds_do_not_authorize_a_different_saved_exp_profile(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        from tools.stoneage_player_growth_model import PER_LEVEL_EXP
        from tools.stoneage_singleplayer_battle import LOCAL_EXP_PROFILE

        app, start = self._capture_and_reload()
        old_bytes = app.persistence.load("capture")
        slot = PetSlot(0)
        level = start.player_state.pets[slot].state["level"]
        values = [0] + [900] * (level + 2)
        values[level] = 100
        table = Recovered25ExpRuntime(tuple(values), "synthetic-test")
        battle, rank = self._earn(app, start, award=100)
        rolls = {0: (PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), rank),)}

        def settle(coordinator, context, profile, growth):
            if profile == PER_LEVEL_EXP:
                coordinator.stack.exp_runtime = table
                return coordinator.settle_persistent_group_battle_with_recovered25_exp(
                    context, pet_level_growth_rolls_by_slot=growth)
            return coordinator.settle_persistent_group_battle_with_progression(
                context, player_exp_profile=LEGACY_CUMULATIVE_EXP, next_player_max_exp_by_level={},
                pet_exp_profile=LEGACY_CUMULATIVE_EXP,
                next_pet_max_exp_by_slot={0: {level + 1: 900}}, pet_level_growth_rolls_by_slot=growth)

        for profile, other, initial in ((LEGACY_CUMULATIVE_EXP, PER_LEVEL_EXP, 100),
                                        (PER_LEVEL_EXP, LEGACY_CUMULATIVE_EXP, 0)):
            with self.subTest(profile=profile):
                first = settle(app, battle, profile, rolls)
                app.save_game(profile, first)
                saved = app.persistence.load(profile)
                fresh = _restart_coordinator(self.tmp.name)
                loaded = fresh.continue_game(profile)
                current = loaded.player_state.pets[slot].state
                self.assertEqual((current["level"], current["exp"], current["max_exp"]),
                                 (level + 1, initial, 900))
                self.assertEqual(current[LOCAL_EXP_PROFILE], profile)
                self.assertNotIn(LOCAL_EXP_PROFILE, loaded.player_state.character.fields)
                second, _ = self._earn(fresh, loaded, award=1)
                with self.assertRaisesRegex(ValueError, "pet slot 0.*EXP profile"):
                    settle(fresh, second, other, {})
                self.assertEqual(fresh.persistence.load(profile), saved)
                self.assertEqual(loaded.player_state, first.player_state)
                retried = settle(fresh, second, profile, {})
                self.assertEqual(retried.player_state.pets[slot].state["exp"], initial + 1)
                self.assertEqual(retried.player_state.character, first.player_state.character)
        # Original unlabelled data remains readable and untouched after both projections.
        self.assertEqual(app.persistence.load("capture"), old_bytes)
        self.assertEqual(app.continue_game("capture").player_state, start.player_state)

    def test_recovered_exp_refuses_lossy_fields_from_reopened_pet(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime

        app, session = self._capture_and_reload()
        original = session.player_state.pets[PetSlot(0)]
        level = original.state["level"]
        thresholds = [0] + [900] * (level + 2)
        thresholds[level] = 100
        app.stack.exp_runtime = Recovered25ExpRuntime(tuple(thresholds), "synthetic-test")
        for field, value in (("max_exp", 100.9), ("max_exp", "100"), ("level", level + 0.9),
                             ("level", str(level)), ("exp", 0.9), ("exp", False)):
            with self.subTest(field=field, value=value):
                changed = replace(original, state={**original.state, field: value})
                player = replace(session.player_state, pets={PetSlot(0): changed})
                app.save_game("bad-number", replace(session, player_state=player))
                disk = app.persistence.load("bad-number")
                reopened = app.continue_game("bad-number")
                battle, rank = self._earn(app, reopened, award=100)
                rolls = {0: (PetLevelGrowthRolls((0,1,2,3,0,1,2,3,0,1), rank),)}
                with self.assertRaisesRegex(ValueError, f"pet slot 0.*{field}.*integer"):
                    app.settle_persistent_group_battle_with_recovered25_exp(
                        battle, pet_level_growth_rolls_by_slot=rolls)
                self.assertEqual(app.persistence.load("bad-number"), disk)
                self.assertEqual(reopened.player_state, player)
        self.assertEqual(app.continue_game("capture").player_state, session.player_state)

    def _assert_saved_pet_restart(self, configured, disk):
        # The children receive only the temporary directory. The writer
        # exits before the reader starts, even on platforms supporting fork.
        fresh = _restart_coordinator(self.tmp.name)
        pet = configured.player_state.pets[PetSlot(0)]
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=1, mp_context=ctx) as writer:
            writer.submit(_select_and_save_grown_pet, self.tmp.name).result(timeout=30)
        selected_bytes = fresh.persistence.load("selected")
        with ProcessPoolExecutor(max_workers=1, mp_context=ctx) as reader:
            active = reader.submit(_resume_selected_pet, self.tmp.name).result(timeout=30)
        self.assertEqual(active, (
            0, self.pet.template_id.value, self.pet.variant_id.value, self.pet.state["name"],
            self.pet.state["level"] + 1, 10, pet.state["ai"]))
        self.assertEqual(fresh.persistence.load("reopened"), selected_bytes)
        self.assertEqual(fresh.persistence.load("configured-grown"), disk)
        self.assertEqual(fresh.continue_game("reopened").player_state, replace(
            configured.player_state, default_pet_slot=PetSlot(0), dead_pet_count=3))

    def test_loaded_exp_capture_derives_threshold_and_rejects_conflict(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        level = self.pet.state["level"]
        values = [0] + [900] * (level + 2)
        values[level] = 500
        self.stack.exp_runtime = Recovered25ExpRuntime(tuple(values), "synthetic-test")
        for wrong in (499, "500", True):
            with self.subTest(wrong=wrong):
                invalid = replace(self.pet, state={**self.pet.state, "max_exp": wrong})
                with self.assertRaisesRegex(ValueError, "EXP threshold differs"):
                    self.capture(invalid)
                self.assert_atomic()
        for wrong in (1, -1, "0", False):
            with self.subTest(initial_exp=wrong):
                invalid = replace(self.pet, state={**self.pet.state, "exp": wrong})
                with self.assertRaisesRegex(ValueError, "initial EXP must be zero"):
                    self.capture(invalid)
                self.assert_atomic()
        fields = dict(self.pet.state)
        del fields["max_exp"]
        del fields["exp"]
        candidate = replace(self.pet, state=fields)
        captured, _ = self.capture(candidate)
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.coordinator.save_game("configured-capture", settled)
        restored = self.coordinator.continue_game("configured-capture")
        self.assertEqual(restored.player_state.pets[PetSlot(0)].state["max_exp"], 500)
        self.assertEqual(restored.player_state.pets[PetSlot(0)].state["exp"], 0)
        self.assertNotIn("max_exp", candidate.state)
        self.assertNotIn("exp", candidate.state)
        self.assert_atomic()

    def test_ordinary_spawn_builder_and_capture_reuse_same_individual(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        spawn = self.context.spawned_enemies[0]
        target = replace(spawn.participant, hp=1, capturable=True, capture_default=99,
                         name=spawn.participant.name or "Invented Wild Pet")
        options = dict(unchanged_birth_state=True, mp=17, max_mp=31,
                       rename_flag=0, free_name="",
                       skills=tuple(PetSkill(i, MappingProxyType({"name": "Invented"}))
                                    for i in spawn.birth.skill_ids),
                       status_counters=dict.fromkeys(
                           ("poison", "paralysis", "sleep", "stone", "drunk", "confusion"), 0))
        pet = build_ordinary_spawn_capture(spawn, target, 0, **options)
        self.assertEqual(pet.state["hp"], 1)
        self.assertEqual(pet.growth, self.pet.growth)
        self.assertEqual(pet.state["graphic_id"], spawn.birth.graphic_id)
        self.assertEqual(tuple(s.template_id for s in pet.skills), spawn.birth.skill_ids)
        self.assertNotIn("exp", pet.state)
        for changed, message in (
            ({"unchanged_birth_state": False}, "unchanged birth state"),
            ({"mp": 32}, "valid MP"),
            ({"status_counters": {}}, "six live status"),
            ({"skills": (PetSkill(-1, {}),)}, "skill identity"),
        ):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, message):
                build_ordinary_spawn_capture(spawn, target, 0, **{**options, **changed})
        with self.assertRaisesRegex(ValueError, "birth projection drift"):
            build_ordinary_spawn_capture(spawn, replace(target, attack=target.attack + 1),
                                         0, **options)

        self.enemy = target
        self.context = self.coordinator.begin_persistent_group_battle(
            replace(self.context, persistent_battle_state=None,
                    battle=replace(self.context.battle, enemies=(target,))),
            slots={"player": 0, target.participant_id: 10})
        self.stack.exp_runtime = Recovered25ExpRuntime(
            (0,) + (500,) * (target.level + 1), "synthetic-test")
        captured, _ = self.capture(factory=lambda current, slot:
            build_ordinary_spawn_capture(spawn, current, slot, **options))
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.coordinator.save_game("ordinary-spawn", settled)
        restored = self.coordinator.continue_game("ordinary-spawn").player_state.pets[PetSlot(0)]
        self.assertEqual(dict(restored.state), {**pet.state, "exp": 0, "max_exp": 500})
        self.assertEqual(restored.growth, pet.growth)
        self.assertEqual(restored.skills, pet.skills)
        self.assert_atomic()

    def test_capture_materialization_occurs_only_after_success(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        self.stack.exp_runtime = Recovered25ExpRuntime(
            (0,) + (500,) * (self.pet.state["level"] + 1), "synthetic-test")
        calls = []

        def factory(target, slot):
            calls.append((target.participant_id, target.hp, slot))
            fields = {**self.pet.state, "hp": target.hp}
            del fields["exp"]
            del fields["max_exp"]
            return replace(self.pet, slot=PetSlot(slot), state=fields)

        failed, _ = self.capture(factory=factory, roll=100)
        self.assertEqual(calls, [])
        self.assert_atomic()
        with self.assertRaisesRegex(ValueError, "mutually exclusive"):
            self.capture(self.pet, factory=factory)
        self.assertEqual(calls, [])
        captured, _ = self.capture(factory=factory)
        self.assertEqual(calls, [(self.enemy.participant_id, self.enemy.hp, 0)])
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        pet = settled.player_state.pets[PetSlot(0)]
        self.assertEqual(pet.state["exp"], 0)
        self.assertEqual(pet.state["max_exp"], 500)
        self.assertEqual(pet.growth, self.pet.growth)
        with self.assertRaisesRegex(ValueError, "individual growth identity drift"):
            self.capture(factory=lambda target, slot: replace(
                factory(target, slot), growth=replace(
                    self.pet.growth, alloc_point=self.pet.growth.alloc_point ^ 1)))
        self.assert_atomic()

    def test_bound_capture_rejects_different_individual_growth_identity(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        self.stack.exp_runtime = Recovered25ExpRuntime(
            (0,) + (500,) * (self.pet.state["level"] + 1), "synthetic-test")
        for growth in (
            replace(self.pet.growth, pet_rank=(self.pet.growth.pet_rank + 1) % 6),
            replace(self.pet.growth, alloc_point=self.pet.growth.alloc_point ^ 1),
        ):
            with self.subTest(growth=growth):
                with self.assertRaisesRegex(ValueError, "individual growth identity drift"):
                    self.capture(replace(self.pet, growth=growth))
                self.assert_atomic()
        original = self.context
        for spawns in ((), original.spawned_enemies * 2):
            with self.subTest(count=len(spawns)):
                self.context = replace(original, spawned_enemies=spawns)
                with self.assertRaisesRegex(ValueError, "unique spawned identity"):
                    self.capture(self.pet)
                self.assert_atomic()
        self.context = original
        captured, _ = self.capture(self.pet)
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.assertEqual(settled.player_state.pets[PetSlot(0)].growth, self.pet.growth)
        # Missing live growth remains unknown, not synthesized from birth.
        captured, _ = self.capture(replace(self.pet, growth=None))
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.assertIsNone(settled.player_state.pets[PetSlot(0)].growth)

    def test_loaded_exp_capture_does_not_invent_remaining_fields(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime
        self.stack.exp_runtime = Recovered25ExpRuntime(
            (0,) + (500,) * (self.pet.state["level"] + 1), "synthetic-test")
        for field in ("mp", "max_mp", "rename_flag", "free_name"):
            with self.subTest(field=field):
                fields = dict(self.pet.state)
                del fields[field]
                with self.assertRaisesRegex(ValueError, field):
                    self.capture(replace(self.pet, state=fields))
                self.assert_atomic()

    def test_capture_after_prior_damage_retains_live_hp_on_disk(self):
        # Execute an actual attack round through the shared coordinator, not
        # a manually edited HP map. All fixture inputs remain synthetic.
        enemy = replace(self.enemy, hp=200, max_hp=1000, defense=0, quick=10)
        enemy_id = enemy.participant_id
        self.enemy = enemy
        initial = self.coordinator.begin_persistent_group_battle(
            replace(self.context, persistent_battle_state=None,
                    battle=replace(self.context.battle, enemies=(enemy,))),
            slots={'player': 0, enemy_id: 10})
        profiles = {
            'player': BattleCombatProfile(100, 0, 0, 0, 0, 0),
            enemy_id: BattleCombatProfile(10, 0, 0, 0, 0, 0),
        }
        self.context, attack = self.coordinator.resolve_persistent_attack_wait_round(
            initial,
            commands={'player': BattleCommand(BATTLE_COM_ATTACK, command2=10),
                      enemy_id: BattleCommand(BATTLE_COM_WAIT)},
            initiative_random_subtracts={'player': 0, enemy_id: 0},
            profiles=profiles,
            attack_rolls={'player': OrdinaryAttackRolls(
                critical_roll_1_10000=10000, damage_roll=0,
                dodge_roll_1_10000=10000, minimum_damage_roll_0_1=1)},
            defense_profile='newpower_70pct')
        hp = attack.after.hp_by_participant_id[enemy_id]
        self.assertGreater(hp, 0)
        self.assertLess(hp, 200)
        self.assertEqual(attack.after.turn, 1)
        self.assertEqual(initial.persistent_battle_state.hp_by_participant_id[enemy_id], 200)
        self.assertEqual(self.context.persistent_battle_state.session.enemies[0].hp, 200)
        pet = replace(self.pet, state={**self.pet.state, 'hp': hp,
                                      'max_hp': 1000, 'defense': 0, 'quick': 10})
        captured, result = self.capture(pet)
        event, = [e for e in result.round.events if e.capture_resolution is not None]
        self.assertTrue(event.capture_resolution.success)
        self.assertEqual((event.target_hp_before, event.target_hp_after), (hp, hp))
        self.assertEqual(result.round.exited_participant_ids, (enemy_id,))
        self.assertEqual(result.after.pending_exp_by_participant_id['player'], 0)
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.coordinator.save_game('capture-after-damage', settled)
        restored = self.coordinator.continue_game('capture-after-damage')
        owned = restored.player_state.pets[PetSlot(0)]
        self.assertEqual(owned.state['hp'], hp)
        self.assertEqual(owned.state['max_hp'], 1000)
        self.assertEqual(owned.growth, pet.growth)
        self.assertEqual(owned.skills, pet.skills)
        self.assertEqual(self.session.player_state.pets, {})

    def test_capture_rejects_stale_battle_entry_hp_atomically(self):
        state = self.context.persistent_battle_state
        self.context = replace(self.context, persistent_battle_state=replace(
            state, hp_by_participant_id=MappingProxyType({
                **state.hp_by_participant_id, self.enemy.participant_id: 7})))
        with self.assertRaisesRegex(ValueError, 'copied hp drift'):
            self.capture(self.pet)
        self.assert_atomic()

    def test_six_caller_owned_capture_fields_are_mandatory_and_atomic(self):
        # Source gaps are genuinely unknown. Do not create fabricated MP,
        # EXP, rename or free-name values at the persistent owner boundary.
        for field in ('mp', 'max_mp', 'exp', 'max_exp', 'rename_flag', 'free_name'):
            with self.subTest(missing=field):
                incomplete = dict(self.pet.state)
                incomplete.pop(field)
                with self.assertRaisesRegex(ValueError, 'missing explicit caller state: ' + field):
                    self.capture(replace(self.pet, state=incomplete))
                self.assert_atomic()

        with self.assertRaisesRegex(ValueError, 'missing explicit caller state: mp'):
            self.capture(replace(self.pet, state={**self.pet.state, 'mp': None}))
        self.assert_atomic()

    def test_explicit_caller_owned_fields_survive_capture_and_disk(self):
        captured, _ = self.capture(self.pet)
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(captured)
        self.coordinator.save_game('owner-fields', settled)
        restored = self.coordinator.continue_game('owner-fields').player_state.pets[PetSlot(0)]
        for field in ('mp', 'max_mp', 'exp', 'max_exp', 'rename_flag', 'free_name'):
            self.assertEqual(restored.state[field], self.pet.state[field])
        self.assert_atomic()

    def test_wrong_name_round_rejects_atomically(self):
        with self.assertRaisesRegex(ValueError, 'copied name drift'):
            self.capture(replace(self.pet, state={**self.pet.state, 'name': 'Wrong'}))
        self.assert_atomic()

    def test_nonzero_capture_variable_ai_round_rejects_atomically(self):
        with self.assertRaisesRegex(ValueError, 'variable_ai must be zero'):
            self.capture(replace(self.pet, growth=replace(self.pet.growth, variable_ai=500)))
        self.assert_atomic()

    def test_direct_capture_uses_same_name_and_variable_ai_guards(self):
        domain = SinglePlayerHistoricalDomain(static=self.stack.encounter_runtime.static_data,
                                              persistent=self.session.player_state)
        runtime = SinglePlayerHistoricalRuntime(domain, self.coordinator.topology)
        for pet, message in [
            (replace(self.pet, state={**self.pet.state, 'name': 'Wrong'}), 'copied name drift'),
            (replace(self.pet, growth=replace(self.pet.growth, variable_ai=1)), 'variable_ai must be zero')]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                runtime.resolve_persistent_capture(
                    self.context.persistent_battle_state, attacker_id='player',
                    target_id=self.enemy.participant_id,
                    inputs=BattleCaptureInputs(
                        attacker_level=self.context.battle.player.level, attacker_charm=100,
                        attacker_fixed_dex=100, attacker_fixed_luck=7,
                        target_level=self.enemy.level, target_hp=10, target_max_hp=100,
                        target_fixed_dex=20, target_capture_default=99,
                        target_capturable=True, occupied_pet_slots=()),
                    roll_1_100=1, captured_pet=pet)
            self.assert_atomic()

    def test_unknown_growth_remains_explicit_unknown(self):
        context, _ = self.capture(replace(self.pet, growth=None))
        settled = self.coordinator.settle_persistent_group_battle_without_level_crossing(context)
        self.assertIsNone(settled.player_state.pets[PetSlot(0)].growth)

    def test_unknown_source_name_does_not_invent_name(self):
        enemy = replace(self.enemy, name=None)
        self.context = replace(self.context, persistent_battle_state=replace(
            self.context.persistent_battle_state, session=replace(
                self.context.persistent_battle_state.session, enemies=(enemy,))))
        self.capture(self.pet)  # supplied name remains an explicit source responsibility


if __name__ == '__main__':
    unittest.main()
