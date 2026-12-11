import unittest
from dataclasses import replace

from tools.stoneage_battle_damage_react_model import BaseDamageReactState
from tools.stoneage_battle_guardian_model import GuardianRegistration
from tools.stoneage_battle_ride_damage_model import RidePetRuntime

from tools.stoneage_battle_core_model import (
    BattleCaptureInputs,
    BattleDropItem,
    DropAllocationRoll,
)

from tools.stoneage_battle_round_model import (
    BATTLE_COM_ATTACK,
    BATTLE_COM_CAPTURE,
    BATTLE_COM_ESCAPE,
    BATTLE_COM_GUARD,
    BATTLE_COM_S_CHARGE,
    BATTLE_COM_S_CHARGE_OK,
    BATTLE_COM_S_EARTHROUND0,
    BATTLE_COM_S_EARTHROUND1,
    BATTLE_COM_S_GUARDIAN_ATTACK,
    BATTLE_COM_S_STATUSCHANGE,
    BATTLE_COM_S_ABDUCT,
    BATTLE_COM_WAIT,
    BattleCombatProfile,
    BattleCommand,
    BattleCommandSetupEffects,
    ComboExecutionRolls,
    CounterAttemptRolls,
    OrdinaryAttackRolls,
    OrdinaryCaptureContext,
    OrdinaryCaptureRolls,
    OrdinaryAbductContext,
    OrdinaryAbductRolls,
    OrdinaryEscapeContext,
    OrdinaryEscapeRolls,
    battle_command3_low,
    pack_battle_command3,
)
from tools.stoneage_battle_state_model import (
    ACTIVE,
    ENEMY_WIN,
    FINISHED,
    PLAYER_ESCAPE,
    PLAYER_WIN,
    apply_persistent_base_status_application,
    begin_persistent_battle,
    living_non_pet_count,
    resolve_persistent_capture_transition,
    resolve_persistent_ordinary_round,
    termination_result,
)
from tools.stoneage_battle_status_model import (
    BaseBattleStatusRuntime,
    BaseBattleStatusState,
    BaseStatusAttackInputs,
    BaseStatusCombatProfile,
    STATUS_POISON,
    resolve_base_status_application,
)
from tools.stoneage_singleplayer_battle import (
    BattleParticipant,
    BattleSession,
)
from tools.stoneage_singleplayer_domain import (
    EncounterRequest,
    EnemyVariantId,
    MapPosition,
    PetTemplateId,
)


def participant(
    pid,
    side,
    kind,
    *,
    hp=100,
    attack=100,
    defense=70,
    quick=50,
    level=10,
    reward_exp=None,
    source_pet_slot=None,
    reward_items=(),
    max_hp=None,
    capturable=None,
    capture_default=None,
    source_variant_id=None,
    source_template_id=None,
    fixed_ai=None,
):
    return BattleParticipant(
        participant_id=pid,
        side=side,
        kind=kind,
        level=level,
        hp=hp,
        max_hp=hp if max_hp is None else max_hp,
        attack=attack,
        defense=defense,
        quick=quick,
        name=pid,
        fixed_vital=40,
        fixed_ai=fixed_ai,
        reward_exp=reward_exp,
        source_pet_slot=source_pet_slot,
        reward_items=tuple(reward_items),
        capturable=capturable,
        capture_default=capture_default,
        source_variant_id=source_variant_id,
        source_template_id=source_template_id,
    )


def session(player, enemies, pets=(), ride_pet=None):
    encounter = EncounterRequest(
        position=MapPosition(2000, 10, 10),
        area_index=1,
        group_id=1,
        enemy_variant_id=EnemyVariantId(10),
        pet_template_id=PetTemplateId(20),
        level=5,
        max_enemy_count=max(1, len(enemies)),
    )
    return BattleSession(
        origin_position=encounter.position,
        encounter=encounter,
        player=player,
        allied_pets=tuple(pets),
        enemies=tuple(enemies),
        ride_pet=ride_pet,
    )


def profile(*, luck=0):
    return BattleCombatProfile(
        fixed_dex=100,
        fixed_luck=int(luck),
        earth=0,
        water=0,
        fire=0,
        wind=0,
    )


class PersistentBattleStateTests(unittest.TestCase):
    def test_resolved_common_status_application_commits_atomically(self):
        player=participant("player","player","player")
        enemy=participant("enemy","enemy","enemy")
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        inputs=BaseStatusAttackInputs(
            status=STATUS_POISON,
            attacker_level=30,
            defender_level=10,
            pvp=False,
            attacker_fixed_luck=5,
            defender_vital=25,
            defender_str=25,
            defender_tough=25,
            defender_dex=25,
            defender_resistance=3,
            per_offset=15,
            level_range=30,
            level_scale=1.0,
        )
        application=resolve_base_status_application(
            inputs,
            state.base_status_runtime_by_participant_id["enemy"].status,
            turn=3,
            roll_1_100=26,
        )
        applied=apply_persistent_base_status_application(
            state,
            target_id="enemy",
            application=application,
        )
        self.assertEqual(
            applied.after.base_status_runtime_by_participant_id[
                "enemy"
            ].status.poison,
            3,
        )
        self.assertEqual(
            applied.after.hp_by_participant_id,
            state.hp_by_participant_id,
        )

    def test_failed_status_application_is_identity_and_drift_is_rejected(self):
        player=participant("player","player","player")
        enemy=participant("enemy","enemy","enemy")
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        inputs=BaseStatusAttackInputs(
            status=STATUS_POISON,
            attacker_level=10,
            defender_level=10,
            pvp=False,
            attacker_fixed_luck=0,
            defender_vital=25,
            defender_str=25,
            defender_tough=25,
            defender_dex=25,
            defender_resistance=0,
            per_offset=15,
            level_range=30,
            level_scale=1.0,
        )
        miss=resolve_base_status_application(
            inputs,
            BaseBattleStatusState(),
            turn=3,
            roll_1_100=100,
        )
        result=apply_persistent_base_status_application(
            state,target_id="enemy",application=miss
        )
        self.assertIs(result.after,state)

        drifted=resolve_base_status_application(
            inputs,
            BaseBattleStatusState(sleep=1),
            turn=3,
            roll_1_100=None,
        )
        with self.assertRaisesRegex(ValueError,"pre-state drift"):
            apply_persistent_base_status_application(
                state,target_id="enemy",application=drifted
            )

    def test_two_rounds_preserve_hp_and_increment_turn(self):
        player = participant("player", "player", "player", attack=60, quick=100)
        enemy = participant("enemy", "enemy", "enemy", hp=200, defense=70, quick=40)
        state = begin_persistent_battle(
            session(player, (enemy,)),
            slots={"player": 0, "enemy": 10},
        )
        self.assertEqual(state.phase, ACTIVE)
        self.assertEqual(state.turn, 0)

        first = resolve_persistent_ordinary_round(
            state,
            commands={
                "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                "enemy": BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player": 0, "enemy": 0},
            profiles={"player": profile(), "enemy": profile()},
            attack_rolls={
                "player": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=1,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(first.after.turn, 1)
        self.assertEqual(first.after.phase, ACTIVE)
        first_hp = first.after.hp_by_participant_id["enemy"]
        self.assertLess(first_hp, 200)

        second = resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                "enemy": BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player": 0, "enemy": 0},
            profiles={"player": profile(), "enemy": profile()},
            attack_rolls={
                "player": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=1,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(second.after.turn, 2)
        self.assertLess(second.after.hp_by_participant_id["enemy"], first_hp)

    def test_persistent_earthround_overrides_new_command_then_fires_phase_two(self):
        player=participant("player","player","player",attack=100,quick=100)
        enemy=participant(
            "enemy","enemy","enemy",
            hp=500,defense=70,quick=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(
                    BATTLE_COM_S_EARTHROUND1,
                    command2=10,
                    command3=50,
                ),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={},
            defense_profile="newpower_70pct",
        )
        self.assertEqual(first.after.turn,1)
        self.assertEqual(first.round.events[0].result,"earthround_hide")
        carried=first.after.carried_commands_by_participant_id["player"]
        self.assertEqual(carried.command1,BATTLE_COM_S_EARTHROUND0)
        hp_before=first.after.hp_by_participant_id["enemy"]

        second=resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                    minimum_damage_roll_0_1=1,
                )
            },
            defense_profile="newpower_70pct",
        )
        attack=next(
            event for event in second.round.events
            if event.participant_id=="player"
            and event.command1==BATTLE_COM_S_EARTHROUND0
        )
        self.assertGreater(attack.damage,0)
        self.assertLess(second.after.hp_by_participant_id["enemy"],hp_before)
        self.assertEqual(dict(second.after.carried_commands_by_participant_id),{})
        self.assertEqual(
            dict(second.after.carried_setup_effects_by_participant_id),
            {},
        )
        self.assertEqual(
            second.after.last_commands["player"].command1,
            BATTLE_COM_WAIT,
        )

    def test_persistent_charge_overrides_new_command_then_fires_ready_hit(self):
        player=participant("player","player","player",attack=100,quick=100)
        enemy=participant(
            "enemy","enemy","enemy",
            hp=500,defense=70,quick=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(
                    BATTLE_COM_S_CHARGE,
                    command2=10,
                    command3=pack_battle_command3(low=1,high=50),
                ),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={},
            command_setup_effects_by_participant_id={
                "player":BattleCommandSetupEffects(
                    charge_ready_attack_power=150,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(first.after.turn,1)
        self.assertEqual(
            first.round.events[0].result,
            "charge_wait",
        )
        carried=first.after.carried_commands_by_participant_id["player"]
        self.assertEqual(carried.command1,BATTLE_COM_S_CHARGE)
        self.assertEqual(battle_command3_low(carried.command3),0)
        hp_before=first.after.hp_by_participant_id["enemy"]

        second=resolve_persistent_ordinary_round(
            first.after,
            # Source C_WAIT preserves S_CHARGE; this attempted replacement
            # must be ignored while the carried charge is active.
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        attack=next(
            event for event in second.round.events
            if event.participant_id=="player"
            and event.command1==BATTLE_COM_S_CHARGE_OK
        )
        self.assertGreater(attack.damage,0)
        self.assertLess(
            second.after.hp_by_participant_id["enemy"],
            hp_before,
        )
        self.assertEqual(
            dict(second.after.carried_commands_by_participant_id),
            {},
        )
        self.assertEqual(
            dict(second.after.carried_setup_effects_by_participant_id),
            {},
        )
        # Audit semantics remain caller-submitted, not effective carried COM.
        self.assertEqual(
            second.after.last_commands["player"].command1,
            BATTLE_COM_WAIT,
        )

    def test_defensive_guardian_setup_effect_persists_redirected_damage(self):
        player=participant("player","player","player",hp=200,quick=20)
        pet=participant(
            "pet:0","player","pet",
            hp=200,quick=10,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=200,attack=100,quick=100,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":5,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_GUARD,command2=0),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),
                "pet:0":profile(),
                "enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                    guard_roll_1_100=100,
                )
            },
            command_setup_effects_by_participant_id={
                "pet:0":BattleCommandSetupEffects(
                    guardian_flag=True,
                    guardian_for_slot=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.hp_by_participant_id["player"],200)
        self.assertLess(result.after.hp_by_participant_id["pet:0"],200)
        self.assertTrue(result.round.events[0].guardian_redirected)

    def test_reflect_charge_and_reflected_hp_persist_across_round(self):
        player=participant(
            "player","player","player",
            hp=200,attack=100,quick=100,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=200,quick=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
            base_damage_react_state_by_participant_id={
                "player":BaseDamageReactState(),
                "enemy":BaseDamageReactState(reflect=1),
            },
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertLess(result.after.hp_by_participant_id["player"],200)
        self.assertEqual(result.after.hp_by_participant_id["enemy"],200)
        self.assertEqual(
            result.after.base_damage_react_state_by_participant_id[
                "enemy"
            ].reflect,
            0,
        )

    def test_guardian_attack_command_auto_registration_persists_redirected_damage(self):
        player=participant("player","player","player",hp=200,quick=20)
        pet=participant(
            "pet:0","player","pet",
            hp=200,attack=80,quick=10,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=200,attack=100,quick=100,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":5,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(
                    BATTLE_COM_S_GUARDIAN_ATTACK,
                    command2=10,
                ),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),
                "pet:0":profile(),
                "enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
                "pet:0":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.hp_by_participant_id["player"],200)
        self.assertLess(result.after.hp_by_participant_id["pet:0"],200)
        enemy_attack=[
            event for event in result.round.events
            if event.participant_id=="enemy"
        ][0]
        self.assertTrue(enemy_attack.guardian_redirected)
        self.assertEqual(enemy_attack.guardian_slot,5)

    def test_guardian_redirect_persists_damage_on_guardian_only(self):
        player=participant(
            "player","player","player",
            attack=100,quick=100,
        )
        target=participant(
            "target","enemy","enemy",
            hp=200,quick=20,
        )
        guardian=participant(
            "guardian","enemy","enemy",
            hp=200,quick=10,
        )
        state=begin_persistent_battle(
            session(player,(target,guardian)),
            slots={"player":0,"target":10,"guardian":11},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "target":BattleCommand(BATTLE_COM_WAIT),
                "guardian":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={
                "player":0,"target":0,"guardian":0,
            },
            profiles={
                "player":profile(),
                "target":profile(),
                "guardian":profile(),
            },
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            guardian_registrations_by_defender_slot={
                10:GuardianRegistration(guardian_slot=11)
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.hp_by_participant_id["target"],200)
        self.assertLess(result.after.hp_by_participant_id["guardian"],200)
        attack=result.round.events[0]
        self.assertTrue(attack.guardian_redirected)
        self.assertEqual(attack.resolved_target_slot,11)

    def test_statuschange_command_persists_new_status_from_round(self):
        player=participant("player","player","player",quick=20)
        pet=participant(
            "pet:0","player","pet",
            attack=100,quick=100,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=200,quick=10,level=10,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(
                    BATTLE_COM_S_STATUSCHANGE,
                    command2=10,
                    command3=pack_battle_command3(low=1,high=3),
                ),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),
                "pet:0":profile(luck=10),
                "enemy":profile(),
            },
            attack_rolls={
                "pet:0":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            base_status_combat_profiles_by_participant_id={
                "enemy":BaseStatusCombatProfile(
                    vital=25,strength=25,tough=25,dex=25,
                    resistance_by_status={STATUS_POISON:5},
                )
            },
            status_application_rolls_by_attack_id={"pet:0":44},
            defense_profile="newpower_70pct",
        )
        application=[
            event.status_application_resolution
            for event in result.round.events
            if event.status_application_resolution is not None
        ][0]
        self.assertEqual(application.turn_written,4)
        self.assertEqual(
            result.after.base_status_runtime_by_participant_id[
                "enemy"
            ].status.poison,
            3,
        )
        self.assertEqual(result.after.turn,1)

    def test_poison_status_persists_across_rounds_and_stops_at_one_hp(self):
        player=participant(
            "player","player","player",
            hp=10,quick=100,
        )
        enemy=participant("enemy","enemy","enemy",quick=20)
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
            base_status_runtime_by_participant_id={
                "player":BaseBattleStatusRuntime(
                    status=BaseBattleStatusState(poison=2),
                    poison_stat_sum=10000,
                    work_quick=100,
                ),
                "enemy":BaseBattleStatusRuntime(work_quick=20),
            },
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={},
            defense_profile="newpower_70pct",
        )
        self.assertEqual(first.after.hp_by_participant_id["player"],1)
        self.assertEqual(
            first.after.base_status_runtime_by_participant_id[
                "player"
            ].status.poison,
            1,
        )

        second=resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={},
            defense_profile="newpower_70pct",
        )
        self.assertEqual(second.after.hp_by_participant_id["player"],1)
        self.assertEqual(
            second.after.base_status_runtime_by_participant_id[
                "player"
            ].status.poison,
            0,
        )

    def test_ordinary_ultimate_player_death_uses_ultimate_penalties(self):
        player=participant(
            "player","player","player",
            hp=30,max_hp=30,defense=20,quick=40,level=20,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=100,quick=30,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=200,defense=20,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
            default_pet_slot=0,
        )
        self.assertEqual(
            dict(state.ultimate_overkill_by_participant_id),
            {"player":0,"pet:0":0,"enemy":0},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        attack=[
            event for event in result.round.events
            if event.participant_id=="enemy"
        ][0]
        self.assertEqual(attack.ultimate_kind,2)
        self.assertEqual(result.after.pending_player_charm_delta,-4)
        self.assertEqual(
            result.after.pending_pet_variable_ai_by_participant_id[
                "pet:0"
            ],
            -1000,
        )
        self.assertEqual(
            result.round.ultimate_exited_participant_ids,
            ("player","pet:0"),
        )
        self.assertEqual(
            result.after.ultimate_exited_participant_ids,
            ("player","pet:0"),
        )
        self.assertEqual(result.after.hp_by_participant_id["player"],1)
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,ENEMY_WIN)

    def test_ordinary_abio_death_forces_kind_one_without_extra_rng(self):
        player=participant(
            "player","player","player",
            hp=100,attack=80,quick=100,level=20,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=20,max_hp=100,defense=70,quick=20,
            level=20,reward_exp=100,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            battle_abio_by_participant_id={"enemy":True},
            defense_profile="newpower_70pct",
        )
        attack=result.round.events[0]
        self.assertEqual(attack.target_hp_after,0)
        self.assertEqual(attack.ultimate_kind,1)
        self.assertFalse(
            attack.death_ultimate_resolution.critical_roll_consumed
        )

    def test_native_ordinary_pet_preclamp_overkill_and_thresholds(self):
        # PET PR 713 native full Attack controls and PR 714 actual persistent
        # discrepancy audit. The target has 500 max HP except direct boundary.
        cases=(
            ("survive",248,500,0,1,0,0,0),
            ("exact",247,500,0,0,0,0,0),
            ("overkill",100,500,0,0,147,147,0),
            ("accum_below",100,500,472,0,147,619,0),
            ("accum_threshold",100,500,473,0,147,0,1),
            ("direct_below",100,190,0,0,147,147,0),
            ("direct_threshold",100,189,0,0,147,0,2),
        )
        for key,hp,max_hp,accum,hp_after,overkill,accum_after,kind in cases:
            with self.subTest(key=key):
                p=participant("player","player","player",hp=500,quick=20,level=20)
                pet=participant("pet:0","player","pet",hp=500,attack=200,
                                defense=100,quick=100,level=20,source_pet_slot=0)
                enemy=participant("enemy","enemy","enemy",hp=hp,max_hp=max_hp,
                                  defense=100,quick=30,level=20,reward_exp=0)
                other=participant("other","enemy","enemy",hp=500,defense=100,
                                  quick=10,level=20,reward_exp=0)
                state=begin_persistent_battle(session(p,(enemy,other),pets=(pet,)),
                    slots={"player":0,"pet:0":1,"enemy":10,"other":11},
                    default_pet_slot=0)
                prior=dict(state.ultimate_overkill_by_participant_id)
                prior["enemy"]=accum
                state=replace(state,ultimate_overkill_by_participant_id=prior)
                result=resolve_persistent_ordinary_round(state,commands={
                    "player":BattleCommand(BATTLE_COM_WAIT),
                    "pet:0":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                    "enemy":BattleCommand(BATTLE_COM_WAIT),
                    "other":BattleCommand(BATTLE_COM_WAIT)},
                    initiative_random_subtracts={k:0 for k in prior},
                    profiles={k:profile() for k in prior},
                    attack_rolls={"pet:0":OrdinaryAttackRolls(
                        dodge_roll_1_10000=10000,critical_roll_1_10000=10000,
                        damage_roll=0)},defense_profile="newpower_70pct")
                events=[v for v in result.round.events
                        if v.participant_id=="pet:0" and v.command1==BATTLE_COM_ATTACK]
                self.assertEqual(len(events),1)
                v=events[0]
                self.assertEqual((v.damage,v.target_hp_before,v.target_hp_after),
                                 (247,hp,hp_after))
                self.assertIsNotNone(v.ultimate_damage_resolution)
                self.assertEqual(v.ultimate_damage_resolution.overkill_damage,overkill)
                self.assertEqual(v.ultimate_damage_resolution.accumulated_overkill_after,accum_after)
                self.assertEqual(result.after.ultimate_overkill_by_participant_id["enemy"],accum_after)
                self.assertEqual(v.ultimate_kind,kind)
                self.assertEqual("enemy" in result.after.ultimate_exited_participant_ids,
                                 kind!=0)
                self.assertEqual(result.after.phase,ACTIVE)

    def test_enemy_ultimate_exit_preserves_kill_profit_before_entry_exit(self):
        player=participant(
            "player","player","player",
            hp=100,attack=200,quick=100,level=20,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=30,max_hp=30,defense=20,quick=20,
            level=10,reward_exp=100,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(
            result.round.ultimate_exited_participant_ids,
            ("enemy",),
        )
        self.assertEqual(
            result.after.ultimate_exited_participant_ids,
            ("enemy",),
        )
        self.assertEqual(
            result.after.pending_exp_by_participant_id["player"],
            66,
        )
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)

    def test_ultimate_exited_pet_is_not_active_in_later_round(self):
        player=participant(
            "player","player","player",
            hp=100,quick=20,level=20,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=20,max_hp=20,defense=0,quick=10,
            level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=200,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=1),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(
            first.after.ultimate_exited_participant_ids,
            ("pet:0",),
        )
        self.assertEqual(first.after.phase,ACTIVE)
        second=resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={},
            defense_profile="newpower_70pct",
        )
        self.assertEqual(second.after.phase,ACTIVE)
        self.assertEqual(
            second.after.ultimate_exited_participant_ids,
            ("pet:0",),
        )

    def test_abduct_exit_persists_without_deleting_pet_or_enemy_identity(self):
        player=participant("player","player","player",quick=10)
        pet=participant(
            "pet:0","player","pet",
            quick=20,source_pet_slot=0,fixed_ai=79,
        )
        enemy1=participant("enemy:1","enemy","enemy",quick=100)
        enemy2=participant("enemy:2","enemy","enemy",quick=5)
        state=begin_persistent_battle(
            session(player,(enemy1,enemy2),pets=(pet,)),
            slots={
                "player":0,
                "pet:0":1,
                "enemy:1":10,
                "enemy:2":11,
            },
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy:1":BattleCommand(
                    BATTLE_COM_S_ABDUCT,
                    command2=1,
                    command3=pack_battle_command3(low=88,high=0),
                ),
                "enemy:2":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy:1":0,"enemy:2":0,
            },
            profiles={
                "player":profile(),
                "pet:0":profile(),
                "enemy:1":profile(),
                "enemy:2":profile(),
            },
            attack_rolls={},
            abduct_contexts={
                "enemy:1":OrdinaryAbductContext(
                    skill_array=88,
                    ai_threshold=80,
                ),
            },
            abduct_rolls={
                "enemy:1":OrdinaryAbductRolls(abduct_roll_1_100=100),
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(
            set(first.after.battle_exited_participant_ids),
            {"enemy:1","pet:0"},
        )
        self.assertEqual(
            tuple(x.participant_id for x in first.after.session.enemies),
            ("enemy:1","enemy:2"),
        )
        self.assertEqual(
            tuple(x.participant_id for x in first.after.session.allied_pets),
            ("pet:0",),
        )
        self.assertEqual(first.after.hp_by_participant_id["pet:0"],100)
        self.assertEqual(first.after.hp_by_participant_id["enemy:1"],100)
        self.assertEqual(first.after.phase,ACTIVE)
        self.assertEqual(living_non_pet_count(first.after,1),1)
        self.assertEqual(
            dict(first.after.pending_exp_by_participant_id),
            {"player":0,"pet:0":0},
        )

        second=resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy:2":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy:2":0},
            profiles={"player":profile(),"enemy:2":profile()},
            attack_rolls={},
            defense_profile="newpower_70pct",
        )
        self.assertEqual(second.after.phase,ACTIVE)
        self.assertEqual(
            set(second.after.battle_exited_participant_ids),
            {"enemy:1","pet:0"},
        )

    def test_player_death_finishes_even_if_allied_pet_is_alive(self):
        player = participant(
            "player", "player", "player",
            hp=30, max_hp=100, defense=20, quick=40,
        )
        pet = participant("pet:0", "player", "pet", hp=100, quick=30)
        enemy = participant(
            "enemy", "enemy", "enemy",
            hp=100, attack=55, defense=20, quick=100,
        )
        state = begin_persistent_battle(
            session(player, (enemy,), pets=(pet,)),
            slots={"player": 0, "pet:0": 1, "enemy": 10},
        )
        result = resolve_persistent_ordinary_round(
            state,
            commands={
                "player": BattleCommand(BATTLE_COM_WAIT),
                "pet:0": BattleCommand(BATTLE_COM_WAIT),
                "enemy": BattleCommand(BATTLE_COM_ATTACK, command2=0),
            },
            initiative_random_subtracts={"player": 0, "pet:0": 0, "enemy": 0},
            profiles={
                "player": profile(),
                "pet:0": profile(),
                "enemy": profile(),
            },
            attack_rolls={
                "enemy": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.hp_by_participant_id["player"], 0)
        self.assertEqual(result.after.hp_by_participant_id["pet:0"], 100)
        self.assertEqual(living_non_pet_count(result.after, 0), 0)
        self.assertEqual(result.after.phase, FINISHED)
        self.assertEqual(result.after.result, ENEMY_WIN)
        self.assertEqual(result.after.winning_side, 1)

    def test_last_enemy_death_finishes_with_player_victory(self):
        player = participant(
            "player", "player", "player",
            attack=200, quick=100,
        )
        enemy = participant(
            "enemy", "enemy", "enemy",
            hp=30, defense=20, quick=40, reward_exp=1500,
        )
        state = begin_persistent_battle(
            session(player, (enemy,)),
            slots={"player": 0, "enemy": 10},
        )
        result = resolve_persistent_ordinary_round(
            state,
            commands={
                "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                "enemy": BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player": 0, "enemy": 0},
            profiles={"player": profile(), "enemy": profile()},
            attack_rolls={
                "player": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.hp_by_participant_id["enemy"], 0)
        self.assertEqual(living_non_pet_count(result.after, 1), 0)
        self.assertEqual(result.after.phase, FINISHED)
        self.assertEqual(result.after.result, PLAYER_WIN)
        self.assertEqual(result.after.winning_side, 0)
        self.assertEqual(
            dict(result.after.pending_exp_by_participant_id),
            {"player": 1500},
        )

        with self.assertRaisesRegex(ValueError, "after battle termination"):
            resolve_persistent_ordinary_round(
                result.after,
                commands={},
                initiative_random_subtracts={},
                profiles={},
                attack_rolls={},
                defense_profile="newpower_70pct",
            )

    def test_ride_runtime_is_separate_from_active_entry_maps_and_validates_identity(self):
        player=participant("player","player","player")
        ride=participant(
            "pet:0","player","pet",
            hp=55,max_hp=80,defense=33,source_pet_slot=0,
        )
        enemy=participant("enemy","enemy","enemy")
        state=begin_persistent_battle(
            session(player,(enemy,),ride_pet=ride),
            slots={"player":0,"enemy":10},
        )
        self.assertEqual(state.ride_pet_runtime.hp,55)
        self.assertEqual(state.ride_pet_runtime.max_hp,80)
        self.assertEqual(state.ride_pet_runtime.defense_power,33)
        self.assertNotIn("pet:0",state.hp_by_participant_id)
        self.assertNotIn("pet:0",state.slots)
        self.assertNotIn(
            "pet:0",state.base_status_runtime_by_participant_id
        )
        self.assertNotIn(
            "pet:0",state.base_damage_react_state_by_participant_id
        )

        with self.assertRaisesRegex(ValueError,"pet identity drift"):
            begin_persistent_battle(
                session(player,(enemy,),ride_pet=ride),
                slots={"player":0,"enemy":10},
                ride_pet_runtime=RidePetRuntime(
                    rider_id="player",
                    pet_id="pet:9",
                    hp=55,
                    max_hp=80,
                    defense_power=33,
                ),
            )

    def test_ride_pet_cannot_also_be_active_allied_entry(self):
        player=participant("player","player","player")
        ride=participant(
            "pet:0","player","pet",
            hp=55,max_hp=80,defense=33,source_pet_slot=0,
        )
        enemy=participant("enemy","enemy","enemy")
        with self.assertRaisesRegex(
            ValueError,
            "ride pet cannot also be an active allied battle entry",
        ):
            begin_persistent_battle(
                session(
                    player,
                    (enemy,),
                    pets=(ride,),
                    ride_pet=ride,
                ),
                slots={"player":0,"pet:0":5,"enemy":10},
            )

    def test_no_ride_session_rejects_synthetic_ride_runtime(self):
        player=participant("player","player","player")
        enemy=participant("enemy","enemy","enemy")
        with self.assertRaisesRegex(ValueError,"without BattleSession.ride_pet"):
            begin_persistent_battle(
                session(player,(enemy,)),
                slots={"player":0,"enemy":10},
                ride_pet_runtime=RidePetRuntime(
                    rider_id="player",
                    pet_id="pet:0",
                    hp=50,
                    max_hp=100,
                    defense_power=30,
                ),
            )

    def test_enemy_hit_persists_ride_pet_hp_and_petfall_without_adding_battle_entry(self):
        player=participant(
            "player","player","player",
            hp=200,defense=60,quick=20,
        )
        ride=participant(
            "pet:0","player","pet",
            hp=1,max_hp=100,defense=40,
            source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=200,attack=200,quick=100,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),ride_pet=ride),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.ride_pet_runtime.hp,0)
        self.assertFalse(result.after.ride_pet_runtime.mounted)
        self.assertTrue(result.after.ride_pet_runtime.petfall)
        self.assertNotIn("pet:0",result.after.hp_by_participant_id)
        self.assertNotIn("pet:0",result.after.slots)

    def test_player_kill_also_awards_exp_to_nonparticipant_ride_pet(self):
        player = participant(
            "player", "player", "player",
            attack=200, quick=100, level=10,
        )
        ride = participant(
            "pet:0", "player", "pet",
            quick=20, level=16, source_pet_slot=0,
        )
        enemy = participant(
            "enemy", "enemy", "enemy",
            hp=30, defense=20, quick=20, level=10, reward_exp=1500,
        )
        state = begin_persistent_battle(
            session(player, (enemy,), ride_pet=ride),
            slots={"player": 0, "enemy": 10},
        )
        self.assertEqual(
            dict(state.pending_exp_by_participant_id),
            {"player": 0, "pet:0": 0},
        )
        self.assertNotIn("pet:0", state.hp_by_participant_id)
        self.assertIsNotNone(state.ride_pet_runtime)
        self.assertEqual(state.ride_pet_runtime.rider_id,"player")
        self.assertEqual(state.ride_pet_runtime.pet_id,"pet:0")
        self.assertEqual(state.ride_pet_runtime.hp,ride.hp)
        self.assertTrue(state.ride_pet_runtime.mounted)
        self.assertFalse(state.ride_pet_runtime.petfall)

        result = resolve_persistent_ordinary_round(
            state,
            commands={
                "player": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                "enemy": BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player": 0, "enemy": 0},
            profiles={"player": profile(), "enemy": profile()},
            attack_rolls={
                "player": OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(
            dict(result.after.pending_exp_by_participant_id),
            {"player": 1500, "pet:0": 840},
        )
        self.assertEqual(
            dict(result.after.pending_pet_variable_ai_by_participant_id),
            {},
        )

    def test_enemy_death_awards_only_the_player_side_actor_that_caused_it(self):
        player = participant("player", "player", "player", quick=40)
        pet = participant(
            "pet:0", "player", "pet",
            attack=200, quick=100, level=16,
        )
        enemy = participant(
            "enemy", "enemy", "enemy",
            hp=30, defense=20, quick=20, level=10, reward_exp=1500,
        )
        state = begin_persistent_battle(
            session(player, (enemy,), pets=(pet,)),
            slots={"player": 0, "pet:0": 1, "enemy": 10},
        )
        result = resolve_persistent_ordinary_round(
            state,
            commands={
                "player": BattleCommand(BATTLE_COM_WAIT),
                "pet:0": BattleCommand(BATTLE_COM_ATTACK, command2=10),
                "enemy": BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={
                "player": 0,
                "pet:0": 0,
                "enemy": 0,
            },
            profiles={
                "player": profile(),
                "pet:0": profile(),
                "enemy": profile(),
            },
            attack_rolls={
                "pet:0": OrdinaryAttackRolls(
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
            {"player": 0, "pet:0": 1400},
        )
        self.assertEqual(
            dict(result.after.pending_pet_variable_ai_by_participant_id),
            {"pet:0": 1},
        )

    def test_combo_kill_credits_full_attack_list_and_drop_ticket_set(self):
        player=participant(
            "player","player","player",
            attack=200,quick=100,level=10,
        )
        pet=participant(
            "pet:0","player","pet",
            attack=200,quick=90,level=10,source_pet_slot=0,
        )
        item=BattleDropItem("drop:combo",701,{"name":"combo-drop"})
        enemy=participant(
            "enemy","enemy","enemy",
            hp=30,defense=20,quick=10,level=10,
            reward_exp=1500,reward_items=(item,),
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "pet:0":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={},
            combo_start_rolls_1_100={"player":1},
            combo_rolls_by_starter_id={
                "player":ComboExecutionRolls(
                    (
                        OrdinaryAttackRolls(
                            critical_roll_1_10000=10000,
                            damage_roll=0,
                        ),
                        OrdinaryAttackRolls(
                            critical_roll_1_10000=10000,
                            damage_roll=0,
                        ),
                    )
                )
            },
            drop_rolls_by_enemy_id={
                "enemy":(DropAllocationRoll(recipient_index=1),),
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)
        self.assertEqual(
            dict(result.after.pending_exp_by_participant_id),
            {"player":1500,"pet:0":1500},
        )
        self.assertEqual(
            dict(result.after.pending_pet_variable_ai_by_participant_id),
            {"pet:0":1},
        )
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],
            (item,),
        )
        combo_death=[
            event for event in result.round.events
            if event.is_combo and event.target_hp_after==0
        ][0]
        self.assertEqual(
            combo_death.profit_participant_ids,
            ("player","pet:0"),
        )

    def test_enemy_combo_ultimate_player_death_uses_ultimate_penalties(self):
        player=participant(
            "player","player","player",
            hp=30,max_hp=30,defense=20,quick=20,level=20,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=100,quick=10,level=20,source_pet_slot=0,
        )
        enemy1=participant(
            "enemy:1","enemy","enemy",
            hp=100,attack=100,defense=70,quick=100,level=20,
        )
        enemy2=participant(
            "enemy:2","enemy","enemy",
            hp=100,attack=100,defense=70,quick=90,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy1,enemy2),pets=(pet,)),
            slots={
                "player":0,
                "pet:0":1,
                "enemy:1":10,
                "enemy:2":11,
            },
            default_pet_slot=0,
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy:1":BattleCommand(BATTLE_COM_ATTACK,command2=0),
                "enemy:2":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,
                "pet:0":0,
                "enemy:1":0,
                "enemy:2":0,
            },
            profiles={
                "player":profile(),
                "pet:0":profile(),
                "enemy:1":profile(),
                "enemy:2":profile(),
            },
            attack_rolls={},
            combo_start_rolls_1_100={"enemy:1":1},
            combo_rolls_by_starter_id={
                "enemy:1":ComboExecutionRolls((
                    OrdinaryAttackRolls(
                        critical_roll_1_10000=10000,
                        damage_roll=0,
                    ),
                    OrdinaryAttackRolls(
                        critical_roll_1_10000=10000,
                        damage_roll=0,
                    ),
                ))
            },
            defense_profile="newpower_70pct",
        )
        combo_death=[
            event for event in result.round.events
            if event.is_combo and event.target_hp_after==0
        ][0]
        self.assertEqual(combo_death.ultimate_kind,2)
        self.assertEqual(result.after.pending_player_charm_delta,-4)
        self.assertEqual(
            result.after.pending_pet_variable_ai_by_participant_id[
                "pet:0"
            ],
            -1000,
        )
        self.assertEqual(result.after.result,ENEMY_WIN)

    def test_counter_ultimate_player_death_uses_ultimate_penalty(self):
        player=participant(
            "player","player","player",
            hp=10,max_hp=10,attack=60,defense=70,quick=100,level=20,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=80,defense=70,quick=50,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=100,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
                "enemy":BattleCombatProfile(
                    fixed_dex=200,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
            },
            counter_rolls_by_attack_id={
                "player":(
                    CounterAttemptRolls(
                        counter_check_roll_1_10000=1,
                        attack_rolls=OrdinaryAttackRolls(
                            dodge_roll_1_10000=10000,
                            critical_roll_1_10000=10000,
                            damage_roll=0,
                        ),
                    ),
                ),
            },
            defense_profile="newpower_70pct",
        )
        counter=[
            event for event in result.round.events
            if event.is_counter and event.participant_id=="enemy"
        ][0]
        self.assertEqual(counter.target_hp_after,0)
        self.assertEqual(counter.ultimate_kind,2)
        self.assertEqual(result.after.pending_player_charm_delta,-4)
        self.assertEqual(result.after.result,ENEMY_WIN)

    def test_player_counter_kill_uses_counter_actor_for_pending_exp(self):
        player=participant(
            "player","player","player",
            hp=100,attack=200,defense=70,quick=40,level=10,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=30,attack=20,defense=20,quick=100,level=10,reward_exp=1500,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=200,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
                "enemy":BattleCombatProfile(
                    fixed_dex=100,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=1,
                ),
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
            },
            counter_rolls_by_attack_id={
                "enemy":(
                    CounterAttemptRolls(
                        counter_check_roll_1_10000=1,
                        attack_rolls=OrdinaryAttackRolls(
                            dodge_roll_1_10000=10000,
                            critical_roll_1_10000=10000,
                            damage_roll=0,
                        ),
                    ),
                ),
            },
            defense_profile="newpower_70pct",
        )
        counter=[
            event for event in result.round.events
            if event.is_counter and event.participant_id=="player"
        ][0]
        self.assertEqual(counter.result,"counter_normal")
        self.assertEqual(counter.target_hp_after,0)
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)
        self.assertEqual(
            dict(result.after.pending_exp_by_participant_id),
            {"player":1500},
        )

    def test_source_side_check_order_preserves_enemy_win_if_both_are_zero(self):
        player = participant("player", "player", "player", hp=1)
        enemy = participant("enemy", "enemy", "enemy", hp=1)
        state = begin_persistent_battle(
            session(player, (enemy,)),
            slots={"player": 0, "enemy": 10},
        )
        zero = replace(
            state,
            hp_by_participant_id={"player": 0, "enemy": 0},
        )
        self.assertEqual(living_non_pet_count(zero, 0), 0)
        self.assertEqual(living_non_pet_count(zero, 1), 0)
        self.assertEqual(termination_result(zero), (ENEMY_WIN, 1))


    def test_enemy_drop_items_flow_into_player_pending_buffer_on_ordinary_kill(self):
        player=participant("player","player","player",attack=200,quick=100)
        items=(
            BattleDropItem("drop:a",501,{"name":"A"}),
            BattleDropItem("drop:b",502,{"name":"B"}),
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=30,defense=20,quick=20,reward_exp=100,
            reward_items=items,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            drop_rolls_by_enemy_id={
                "enemy":(DropAllocationRoll(0),DropAllocationRoll(0)),
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],
            items,
        )
        self.assertEqual(result.after.destroyed_drop_items,())



    def test_two_ordinary_kills_keep_revivable_history_and_overflow_once(self):
        # First normal death leaves a revivable record, but an ordinary second
        # round has only living actors. The dead record must not invalidate it.
        for attacker in ("player","pet:0"):
            for replace_full in (False,True):
                with self.subTest(attacker=attacker,replace_full=replace_full):
                    old=tuple(BattleDropItem(str(v),v) for v in (201,202,203))
                    new=tuple(BattleDropItem(str(v),v) for v in (101,102))
                    player=participant("player","player","player",hp=500,attack=200,defense=100,quick=100 if attacker=="player" else 20,level=20)
                    pet=participant("pet:0","player","pet",hp=500,attack=200,defense=100,quick=100 if attacker=="pet:0" else 20,level=20,source_pet_slot=0)
                    first=participant("first","enemy","enemy",hp=247,max_hp=500,defense=100,quick=10,level=20,reward_exp=0,reward_items=old)
                    second=participant("second","enemy","enemy",hp=247,max_hp=500,defense=100,quick=1,level=20,reward_exp=100,reward_items=new)
                    state=begin_persistent_battle(session(player,(first,second),pets=(pet,)),
                        slots={"player":0,"pet:0":5,"first":10,"second":11},default_pet_slot=0)
                    def execute(st,target,rolls):
                        live=tuple(k for k,v in st.hp_by_participant_id.items() if v>0)
                        result=resolve_persistent_ordinary_round(st,
                            commands={k:BattleCommand(BATTLE_COM_ATTACK,command2=st.slots[target]) if k==attacker else BattleCommand(BATTLE_COM_WAIT) for k in live},
                            initiative_random_subtracts={k:0 for k in live},profiles={k:profile() for k in live},
                            attack_rolls={attacker:OrdinaryAttackRolls(dodge_roll_1_10000=10000,critical_roll_1_10000=10000,damage_roll=0)},
                            defense_profile="newpower_70pct",no_risk=True,drop_rolls_by_enemy_id={target:rolls})
                        deaths=[e for e in result.round.events if e.target_hp_after==0 and e.target_hp_before and e.target_hp_before>0]
                        self.assertEqual(len(deaths),1)
                        self.assertFalse(deaths[0].ultimate_kind)
                        return result.after
                    one=execute(state,"first",tuple(DropAllocationRoll(0) for _ in old))
                    self.assertEqual(one.phase,ACTIVE)
                    self.assertEqual(one.revivable_dead_participant_ids,("first",))
                    self.assertEqual(one.profit_processed_death_ids,("first",))
                    self.assertEqual(one.pending_drop_items_by_player_entry_id["player"],old)
                    self.assertEqual(one.destroyed_drop_items,())
                    roll=DropAllocationRoll(0,replace_full,2 if replace_full else None)
                    two=execute(one,"second",(roll,roll))
                    self.assertEqual(two.phase,FINISHED)
                    self.assertEqual(set(two.revivable_dead_participant_ids),{"first","second"})
                    self.assertEqual(set(two.profit_processed_death_ids),{"first","second"})
                    self.assertEqual(two.pending_drop_items_by_player_entry_id["player"],
                        (old[0],old[1],new[1]) if replace_full else old)
                    self.assertEqual(two.destroyed_drop_items,(old[2],new[0]) if replace_full else new)
                    self.assertEqual(dict(two.pending_exp_by_participant_id),
                        {"player":100 if attacker=="player" else 0,"pet:0":100 if attacker=="pet:0" else 0})
                    self.assertEqual(two.pending_pet_variable_ai_by_participant_id["pet:0"],0)

    def test_successful_capture_exits_enemy_without_kill_profit(self):
        player=participant("player","player","player",level=10)
        enemy=participant(
            "enemy","enemy","enemy",
            hp=10,max_hp=100,level=10,reward_exp=1500,
            reward_items=(BattleDropItem("held",501),),
            capturable=True,capture_default=11,
            source_variant_id=700,source_template_id=88,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_capture_transition(
            state,
            attacker_id="player",
            target_id="enemy",
            inputs=BattleCaptureInputs(
                10,50,30,3,10,10,100,15,11,
                occupied_pet_slots=(0,2),
            ),
            roll_1_100=1,
        )
        self.assertTrue(result.resolution.success)
        self.assertEqual(result.resolution.assigned_pet_slot,1)
        self.assertEqual(result.captured_target.hp,10)
        self.assertEqual(result.after.session.enemies,())
        self.assertNotIn("enemy",result.after.hp_by_participant_id)
        self.assertNotIn("enemy",result.after.slots)
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)
        self.assertEqual(dict(result.after.pending_exp_by_participant_id),{"player":0})
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],
            (),
        )
        self.assertEqual(result.after.destroyed_drop_items,())

    def test_failed_capture_leaves_battle_state_unchanged(self):
        player=participant("player","player","player",level=10)
        enemy=participant(
            "enemy","enemy","enemy",
            hp=10,max_hp=100,level=10,
            capturable=True,capture_default=11,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_capture_transition(
            state,
            attacker_id="player",
            target_id="enemy",
            inputs=BattleCaptureInputs(
                10,50,30,3,10,10,100,15,11,
            ),
            roll_1_100=24,
        )
        self.assertFalse(result.resolution.success)
        self.assertIs(result.after,state)
        self.assertEqual(result.after.phase,ACTIVE)


    def test_capture_command_round_removes_target_without_exp_or_drop_profit(self):
        player=participant("player","player","player",quick=100,level=10)
        enemy=participant(
            "enemy","enemy","enemy",
            hp=10,max_hp=100,quick=20,level=10,reward_exp=1500,
            reward_items=(BattleDropItem("held:round",501),),
            capturable=True,capture_default=11,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_CAPTURE,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=30,fixed_luck=3,
                    earth=0,water=0,fire=0,wind=0,
                ),
                "enemy":BattleCombatProfile(
                    fixed_dex=15,fixed_luck=0,
                    earth=0,water=0,fire=0,wind=0,
                ),
            },
            attack_rolls={},
            defense_profile="newpower_70pct",
            capture_contexts={
                "player":OrdinaryCaptureContext(
                    attacker_charm=50,
                    occupied_pet_slots=(0,2),
                ),
            },
            capture_rolls={
                "player":OrdinaryCaptureRolls(1),
            },
        )
        self.assertEqual(result.round.exited_participant_ids,("enemy",))
        self.assertEqual(result.after.session.enemies,())
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,PLAYER_WIN)
        self.assertEqual(dict(result.after.pending_exp_by_participant_id),{"player":0})
        self.assertEqual(
            result.after.pending_drop_items_by_player_entry_id["player"],()
        )


    def test_persistent_escape_counter_increments_on_failure_then_drives_next_attempt(self):
        player=participant("player","player","player",quick=100,level=10)
        enemy=participant("enemy","enemy","enemy",quick=20,level=30)
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        self.assertEqual(
            dict(state.escape_count_by_participant_id),
            {"player":0,"enemy":0},
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ESCAPE),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=0,fixed_luck=2,
                    earth=0,water=0,fire=0,wind=0,
                ),
                "enemy":profile(),
            },
            attack_rolls={},
            defense_profile="newpower_70pct",
            escape_contexts={
                "player":OrdinaryEscapeContext(
                    stored_escape_count_before=0,
                ),
            },
            escape_rolls={
                "player":OrdinaryEscapeRolls(40),
            },
        )
        self.assertEqual(first.after.phase,ACTIVE)
        self.assertEqual(first.after.escape_count_by_participant_id["player"],1)
        self.assertEqual(first.round.events[0].result,"escape_failed")

        second=resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player":BattleCommand(BATTLE_COM_ESCAPE),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={
                "player":BattleCombatProfile(
                    fixed_dex=0,fixed_luck=2,
                    earth=0,water=0,fire=0,wind=0,
                ),
                "enemy":profile(),
            },
            attack_rolls={},
            defense_profile="newpower_70pct",
            escape_contexts={
                "player":OrdinaryEscapeContext(
                    stored_escape_count_before=1,
                ),
            },
            escape_rolls={
                "player":OrdinaryEscapeRolls(79),
            },
        )
        self.assertEqual(second.round.events[0].escape_resolution.probability,80)
        self.assertEqual(second.after.phase,FINISHED)
        self.assertEqual(second.after.result,PLAYER_ESCAPE)
        self.assertIsNone(second.after.winning_side)
        self.assertEqual(second.after.escape_count_by_participant_id["player"],2)
        self.assertEqual(
            dict(second.after.pending_exp_by_participant_id),
            {"player":0},
        )

    def test_persistent_escape_rejects_caller_counter_drift(self):
        player=participant("player","player","player",level=10)
        enemy=participant("enemy","enemy","enemy",level=10)
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        with self.assertRaisesRegex(ValueError,"escape counter drift"):
            resolve_persistent_ordinary_round(
                state,
                commands={
                    "player":BattleCommand(BATTLE_COM_ESCAPE),
                    "enemy":BattleCommand(BATTLE_COM_WAIT),
                },
                initiative_random_subtracts={"player":0,"enemy":0},
                profiles={"player":profile(),"enemy":profile()},
                attack_rolls={},
                defense_profile="newpower_70pct",
                escape_contexts={
                    "player":OrdinaryEscapeContext(
                        stored_escape_count_before=1,
                    ),
                },
                escape_rolls={"player":OrdinaryEscapeRolls(1)},
            )



    def test_canonical_sideoffset10_player_death_uses_whole_scan_accounting(self):
        player=participant(
            "player","player","player",
            hp=20,defense=0,quick=20,level=11,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=100,quick=10,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=20,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":5,"enemy":10},
            default_pet_slot=0,
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertIsNotNone(result.profit_scan_settlement)
        self.assertEqual(
            result.profit_scan_settlement.final_processed_death_ids,
            ("player",),
        )
        self.assertEqual(result.after.pending_player_charm_delta,-2)
        self.assertEqual(
            result.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            -100,
        )

    def test_canonical_retained_pet_ko_then_owner_ko_keeps_processed_death_once(self):
        player=participant("player","player","player",
            hp=20,defense=0,quick=20,level=11)
        pet=participant("pet:0","player","pet",
            hp=20,defense=0,quick=10,level=20,source_pet_slot=0)
        enemy=participant("enemy","enemy","enemy",
            hp=100,attack=20,quick=100,level=20)
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":5,"enemy":10},
        )
        def strike(before,target_slot,actors):
            commands={pid:BattleCommand(BATTLE_COM_WAIT) for pid in actors}
            commands["enemy"]=BattleCommand(BATTLE_COM_ATTACK,command2=target_slot)
            return resolve_persistent_ordinary_round(
                before,commands=commands,
                initiative_random_subtracts=dict.fromkeys(actors,0),
                profiles={pid:profile() for pid in actors},
                attack_rolls={"enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,critical_roll_1_10000=10000,
                    damage_roll=0)},
                defense_profile="newpower_70pct",
            )
        first=strike(state,5,("player","pet:0","enemy"))
        self.assertEqual(first.after.hp_by_participant_id["pet:0"],0)
        self.assertEqual(first.after.profit_processed_death_ids,("pet:0",))
        self.assertEqual(first.after.pending_player_dead_pet_count_delta,1)
        self.assertIsNotNone(first.profit_scan_settlement)
        second=strike(first.after,0,("player","enemy"))
        self.assertEqual(second.after.result,ENEMY_WIN)
        self.assertIsNotNone(second.profit_scan_settlement)
        self.assertEqual(second.profit_scan_settlement.final_processed_death_ids,
            ("pet:0","player"))
        self.assertEqual(second.after.profit_processed_death_ids,("pet:0","player"))
        self.assertEqual(second.after.pending_player_dead_pet_count_delta,1)
        self.assertEqual(second.after.pending_player_charm_delta,-2)
        self.assertEqual(second.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            first.after.pending_pet_variable_ai_by_participant_id["pet:0"])

    def test_noncanonical_pet_slot_stays_explicitly_on_legacy_profit_path(self):
        player=participant(
            "player","player","player",
            hp=20,defense=0,quick=20,level=11,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=100,quick=10,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=20,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
            default_pet_slot=0,
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertIsNone(result.profit_scan_settlement)
        self.assertEqual(result.after.pending_player_charm_delta,-2)
        self.assertEqual(
            result.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            -100,
        )

    def test_canonical_player_kill_uses_whole_scan_exp_path(self):
        player=participant(
            "player","player","player",
            attack=200,quick=100,level=10,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=30,defense=20,quick=10,level=10,reward_exp=1500,
        )
        state=begin_persistent_battle(
            session(player,(enemy,)),
            slots={"player":0,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={
                "player":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertIsNotNone(result.profit_scan_settlement)
        self.assertEqual(
            result.after.pending_exp_by_participant_id["player"],
            1500,
        )
        self.assertEqual(
            result.profit_scan_settlement.steps[0].result.processed_death_ids,
            ("enemy",),
        )
        self.assertEqual(
            result.profit_scan_settlement.final_processed_death_ids,
            (),
        )

    def test_pet_profit_recipient_remains_on_legacy_path_even_in_slot5(self):
        player=participant("player","player","player",quick=20,level=20)
        pet=participant(
            "pet:0","player","pet",
            attack=200,quick=100,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=20,defense=0,quick=10,level=10,reward_exp=100,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":5,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"pet:0":0,"enemy":0},
            profiles={"player":profile(),"pet:0":profile(),"enemy":profile()},
            attack_rolls={
                "pet:0":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertIsNone(result.profit_scan_settlement)
        self.assertEqual(
            result.after.pending_exp_by_participant_id["pet:0"],
            66,
        )

    def test_canonical_multiboundary_scan_does_not_use_roundwide_future_ultimate_for_prior_pet_death(self):
        player=participant(
            "player","player","player",
            hp=20,defense=0,quick=20,level=11,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=1,max_hp=1000,defense=0,quick=10,level=20,source_pet_slot=0,
        )
        enemy1=participant(
            "enemy1","enemy","enemy",
            hp=100,attack=20,quick=100,level=20,
        )
        enemy2=participant(
            "enemy2","enemy","enemy",
            hp=100,attack=200,quick=90,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy1,enemy2),pets=(pet,)),
            slots={"player":0,"pet:0":5,"enemy1":10,"enemy2":11},
            default_pet_slot=0,
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy1":BattleCommand(BATTLE_COM_ATTACK,command2=5),
                "enemy2":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy1":0,"enemy2":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),
                "enemy1":profile(),"enemy2":profile(),
            },
            attack_rolls={
                "enemy1":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
                "enemy2":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                ),
            },
            defense_profile="newpower_70pct",
        )
        self.assertIsNotNone(result.profit_scan_settlement)
        self.assertEqual(len(result.profit_scan_settlement.steps),2)
        self.assertEqual(
            result.profit_scan_settlement.steps[0].result.processed_death_ids,
            ("pet:0",),
        )
        # First death is normal and must not be retroactively upgraded merely
        # because the later player ultimate removes the paired pet this round.
        self.assertEqual(
            result.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            -1500,
        )
        self.assertEqual(result.after.pending_player_dead_pet_count_delta,1)

    def test_player_death_accumulates_charm_and_active_pet_loyalty_penalty(self):
        player=participant(
            "player","player","player",
            hp=20,defense=0,quick=20,level=11,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=100,quick=10,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=20,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
            default_pet_slot=0,
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(result.after.phase,FINISHED)
        self.assertEqual(result.after.result,ENEMY_WIN)
        self.assertEqual(result.after.pending_player_charm_delta,-2)
        self.assertEqual(
            dict(result.after.pending_pet_variable_ai_by_participant_id),
            {"pet:0":-100},
        )
        self.assertEqual(result.after.pending_player_dead_pet_count_delta,0)

    def test_pet_death_accumulates_signed_loyalty_and_dead_pet_count_once(self):
        player=participant(
            "player","player","player",
            hp=100,quick=20,level=11,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=20,defense=0,quick=10,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=20,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
        )
        first=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=1),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
        )
        self.assertEqual(first.after.phase,ACTIVE)
        self.assertEqual(
            first.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            -500,
        )
        self.assertEqual(first.after.pending_player_dead_pet_count_delta,1)
        self.assertEqual(
            first.after.profit_processed_death_ids,
            ("pet:0",),
        )

        second=resolve_persistent_ordinary_round(
            first.after,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_WAIT),
            },
            initiative_random_subtracts={"player":0,"enemy":0},
            profiles={"player":profile(),"enemy":profile()},
            attack_rolls={},
            defense_profile="newpower_70pct",
        )
        self.assertEqual(
            second.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            -500,
        )
        self.assertEqual(second.after.pending_player_dead_pet_count_delta,1)
        self.assertEqual(
            second.after.profit_processed_death_ids,
            ("pet:0",),
        )

    def test_processed_death_state_rejects_living_or_exited_identity(self):
        player=participant("player","player","player",hp=100,level=11)
        pet=participant(
            "pet:0","player","pet",
            hp=0,level=20,source_pet_slot=0,
        )
        enemy=participant("enemy","enemy","enemy",hp=100,level=20)
        base=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
        )
        with self.assertRaisesRegex(
            ValueError,
            "processed-death participants must have zero HP",
        ):
            replace(
                base,
                profit_processed_death_ids=("player",),
            )
        with self.assertRaisesRegex(
            ValueError,
            "battle-exited participants cannot retain processed-death",
        ):
            replace(
                base,
                battle_exited_participant_ids=("pet:0",),
                profit_processed_death_ids=("pet:0",),
            )

    def test_no_risk_round_suppresses_normal_death_penalties(self):
        player=participant(
            "player","player","player",
            hp=20,defense=0,quick=20,level=11,
        )
        pet=participant(
            "pet:0","player","pet",
            hp=100,quick=10,level=20,source_pet_slot=0,
        )
        enemy=participant(
            "enemy","enemy","enemy",
            hp=100,attack=20,quick=100,level=20,
        )
        state=begin_persistent_battle(
            session(player,(enemy,),pets=(pet,)),
            slots={"player":0,"pet:0":1,"enemy":10},
        )
        result=resolve_persistent_ordinary_round(
            state,
            commands={
                "player":BattleCommand(BATTLE_COM_WAIT),
                "pet:0":BattleCommand(BATTLE_COM_WAIT),
                "enemy":BattleCommand(BATTLE_COM_ATTACK,command2=0),
            },
            initiative_random_subtracts={
                "player":0,"pet:0":0,"enemy":0,
            },
            profiles={
                "player":profile(),"pet:0":profile(),"enemy":profile(),
            },
            attack_rolls={
                "enemy":OrdinaryAttackRolls(
                    dodge_roll_1_10000=10000,
                    critical_roll_1_10000=10000,
                    damage_roll=0,
                )
            },
            defense_profile="newpower_70pct",
            no_risk=True,
        )
        self.assertEqual(result.after.pending_player_charm_delta,0)
        self.assertEqual(
            result.after.pending_pet_variable_ai_by_participant_id["pet:0"],
            0,
        )



    def test_ordinary_pet_kill_loyalty_obeys_native_risk_gate(self):
        # Recovered25 AddExpItem R3 and R4: no-risk skips variable-AI
        # adjustment, while risk-on direct pet kills grant +20 or +1.
        # The exact same EXP and kill outcome must remain in both modes.
        for pet_slot in (1,5):
            for enemy_level,delta in ((19,1),(20,1),(21,20)):
                for no_risk in (False,True):
                    with self.subTest(pet_slot=pet_slot,enemy_level=enemy_level,no_risk=no_risk):
                        player=participant("player","player","player",quick=20,level=20)
                        pet=participant("pet:0","player","pet",attack=200,quick=100,
                                        level=20,source_pet_slot=0)
                        enemy=participant("enemy","enemy","enemy",hp=20,
                                          defense=0,quick=10,level=enemy_level,reward_exp=100)
                        state=begin_persistent_battle(
                            session(player,(enemy,),pets=(pet,)),
                            slots={"player":0,"pet:0":pet_slot,"enemy":10},
                        )
                        result=resolve_persistent_ordinary_round(
                            state,
                            commands={"player":BattleCommand(BATTLE_COM_WAIT),
                                      "pet:0":BattleCommand(BATTLE_COM_ATTACK,command2=10),
                                      "enemy":BattleCommand(BATTLE_COM_WAIT)},
                            initiative_random_subtracts={"player":0,"pet:0":0,"enemy":0},
                            profiles={"player":profile(),"pet:0":profile(),"enemy":profile()},
                            attack_rolls={"pet:0":OrdinaryAttackRolls(
                                dodge_roll_1_10000=10000,critical_roll_1_10000=10000,damage_roll=0,
                            )},
                            defense_profile="newpower_70pct",
                            no_risk=no_risk,
                        )
                        self.assertEqual(result.after.pending_exp_by_participant_id["pet:0"],100)
                        self.assertEqual(result.after.pending_pet_variable_ai_by_participant_id["pet:0"],
                                         0 if no_risk else delta)
                        self.assertEqual(result.after.pending_player_charm_delta,0)
                        self.assertEqual(result.after.pending_player_dead_pet_count_delta,0)
                        # Admission of pet-recipient whole scan remains closed.
                        self.assertIsNone(result.profit_scan_settlement)


if __name__ == "__main__":
    unittest.main()
