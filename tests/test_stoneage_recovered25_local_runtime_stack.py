import unittest
from dataclasses import replace

from tools.stoneage_enemy_spawn_model import EnemyBirthRolls
from pathlib import Path
from types import MappingProxyType

from tools.stoneage_local_runtime_core import (
    FreshStartSeed,
    LocalRuntimeSessionState,
    MaterializedWorldRegion,
    ResolvedTransitionBinding,
    TransitionGateDecision,
    WorldRegionRequest,
    load_runtime_bootstrap_file,
)
from tools.stoneage_recovered25_enemybase_runtime import (
    Recovered25EnemybaseRuntime,
)
from tools.stoneage_recovered25_local_runtime_stack import (
    Recovered25LocalRuntimeStack,
)
from tools.stoneage_singleplayer_domain import (
    HistoricalStaticData,
    MapPosition,
    PersistentPlayerState,
    PlayerState,
)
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

ROOT = Path(__file__).resolve().parents[1]


def _state() -> PersistentPlayerState:
    return PersistentPlayerState(
        character=PlayerState(MappingProxyType({"name": "stack-test", "level": 1}))
    )


class _RegionProvider:
    def __init__(self, profile):
        self.profile = profile

    def materialize_region(self, request):
        return MaterializedWorldRegion(
            request=request,
            payload={"kind": "fake"},
            provenance={"world_profile": request.world_profile},
        )


class _Factory:
    def __init__(self, profile):
        self.profile = profile

    def create_fresh_start(self, profile, ordinal):
        return FreshStartSeed(
            contract_id=profile.contract_id,
            world_profile=profile.runtime_world_profile,
            hometown_ordinal=ordinal,
            position=MapPosition(1006, 1, 1),
            player_state=_state(),
        )


class _Resolver:
    def __init__(self, profile):
        self.bindings = {
            key: ResolvedTransitionBinding(
                transition_id=key,
                source=MapPosition(1006, 1, 1),
                destination=MapPosition(1006, 2, 2),
                predicate_payload={"gate_kind": "FAKE"},
                provenance={"source_profile": "recovered25"},
            )
            for key in profile.transitions
        }

    def resolve_transition(self, contract):
        return self.bindings[contract.transition_id]


class _Evaluator:
    def evaluate_transition(self, contract, binding, session):
        return TransitionGateDecision(
            allowed=contract.transition_id == binding.transition_id,
            reason="fake evaluator",
            consumed_state={},
        )


class _WorldAdapter:
    def __init__(self, profile):
        self.profile = profile
        self.topology = HistoricalWorldTopology(
            maps={
                1006: HistoricalMapDefinition(1006, 10, 10),
            }
        )


class Recovered25LocalRuntimeStackTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.profile = load_runtime_bootstrap_file(
            ROOT / "game" / "RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"
        )
        cls.stack = Recovered25LocalRuntimeStack(
            profile=cls.profile,
            world_adapter=_WorldAdapter(cls.profile),
            region_provider=_RegionProvider(cls.profile),
            transition_resolver=_Resolver(cls.profile),
            transition_evaluator=_Evaluator(),
            fresh_start_factory=_Factory(cls.profile),
        )

    def test_stack_delegates_fresh_start_and_concrete_region_port(self):
        seed = self.stack.create_fresh_start(1)
        self.assertEqual(seed.hometown_ordinal, 1)
        request = WorldRegionRequest(
            floor_id=1006,
            x1=1,
            y1=1,
            x2=1,
            y2=1,
            world_profile="recovered25",
        )
        region = self.stack.materialize_region(request)
        self.assertEqual(region.payload["kind"], "fake")

    def test_fresh_start_binds_configured_exp_without_mutating_factory_seed(self):
        from tools.stoneage_recovered25_exp_runtime import Recovered25ExpRuntime

        class Factory:
            def create_fresh_start(self, profile, ordinal):
                return seed

        state = PersistentPlayerState(character=PlayerState(
            MappingProxyType({"name": "invented", "level": 1, "exp": 0})))
        seed = replace(self.stack.create_fresh_start(1), player_state=state)
        stack = replace(self.stack, fresh_start_factory=Factory(),
                        exp_runtime=Recovered25ExpRuntime((0, 50, 100), "synthetic-test"))
        bound = stack.create_fresh_start(1)
        self.assertEqual(bound.player_state.character.fields["max_exp"], 50)
        self.assertEqual(bound.player_state.character.fields["exp"], 0)
        self.assertNotIn("max_exp", state.character.fields)
        self.assertIsNot(bound.player_state, state)
        for change, message in (
            ({"max_exp": 49}, "threshold differs"),
            ({"max_exp": "50"}, "threshold differs"),
            ({"exp": 50}, "outside configured threshold"),
            ({"exp": None}, "outside configured threshold"),
            ({"level": 3}, "outside available source rows"),
        ):
            with self.subTest(change=change):
                state.character = PlayerState(MappingProxyType(
                    {"name": "invented", "level": 1, "exp": 0, **change}))
                before = dict(state.character.fields)
                with self.assertRaisesRegex(ValueError, message):
                    stack.create_fresh_start(1)
                self.assertEqual(dict(state.character.fields), before)
        state.character = PlayerState(MappingProxyType(
            {"name": "invented", "level": 1, "exp": 0, "max_exp": 50}))
        self.assertEqual(stack.create_fresh_start(1).player_state.character.fields["max_exp"], 50)

    def test_player_position_materializes_through_region_provider(self):
        session = LocalRuntimeSessionState(
            contract_id=self.profile.contract_id,
            world_profile=self.profile.runtime_world_profile,
            hometown_ordinal=1,
            player_position=MapPosition(1006, 3, 4),
            player_state=_state(),
        )
        region = self.stack.materialize_player_position(session)
        self.assertEqual(
            (
                region.request.floor_id,
                region.request.x1,
                region.request.y1,
                region.request.x2,
                region.request.y2,
            ),
            (1006, 3, 4, 3, 4),
        )

    def test_versioned_encounter_runtime_can_resolve_group_and_enemy(self):
        area = EncounterAreaBridge.from_encount({
            "INDEX": 21,
            "FLOOR": 1006,
            "X1": 0,
            "Y1": 0,
            "X2": 9,
            "Y2": 9,
            "PROB_MIN": 10,
            "PROB_MAX": 20,
            "ENEMY_MAX": 2,
            "ZORDER": 1,
            "GROUP_ID1": 7,
            "GROUP_PROB1": 100,
        })
        group = GroupBridge.from_group({
            "GROUP_ID": 7,
            "ENEMY_ID1": 700,
            "CREATE_PROB1": 100,
        })
        enemy = EnemyVariantBridge.from_enemy({
            "ID": 700,
            "TEMPNO": 88,
            "LV_MIN": 3,
            "LV_MAX": 5,
            "CREATEMAXNUM": 2,
            "CREATEMINNUM": 1,
            "TACTICS": 1,
            "EXP": 100,
            "DUELPOINT": 0,
            "STYLE": 0,
            "PETFLG": 1,
        })
        encounter_runtime = type("EncounterRuntime", (), {
            "source_version": "recovered25",
            "encounter_areas": (area,),
            "groups": MappingProxyType({7: group}),
            "enemies": MappingProxyType({700: enemy}),
            "unresolved_positive_group_refs": (),
            "specimen_defect_area_indices": (),
            "static_data": HistoricalStaticData(
                encounter_areas=(area,),
                encounter_groups={7: group},
                enemy_variants={700: enemy},
            ),
        })()
        template = PetTemplateBridge.from_enemybase({
            "NAME": None,
            "TEMPNO": 88,
            "INITNUM": 10,
            "LVUPPOINT": 5,
            "BASEVITAL": 20,
            "BASESTR": 20,
            "BASETGH": 20,
            "BASEDEX": 20,
            "IMGNUMBER": 10123,
            "MODAI": 4,
            "GET": 0,
            "EARTHAT": 50,
            "WATERAT": 50,
            "FIREAT": 0,
            "WINDAT": 0,
            "SLOT": 4,
            "SIZE": 0,
        })
        enemybase_runtime = Recovered25EnemybaseRuntime(
            templates={88: template},
        )
        stack = Recovered25LocalRuntimeStack(
            profile=self.profile,
            world_adapter=_WorldAdapter(self.profile),
            region_provider=_RegionProvider(self.profile),
            transition_resolver=_Resolver(self.profile),
            transition_evaluator=_Evaluator(),
            fresh_start_factory=_Factory(self.profile),
            encounter_runtime=encounter_runtime,
            enemybase_runtime=enemybase_runtime,
        )
        session = LocalRuntimeSessionState(
            contract_id=self.profile.contract_id,
            world_profile=self.profile.runtime_world_profile,
            hometown_ordinal=1,
            player_position=MapPosition(1006, 1, 1),
            player_state=_state(),
        )
        group_request = stack.request_encounter_group(
            session,
            group_roll=0,
        )
        self.assertIsNotNone(group_request)
        self.assertEqual(group_request.group_id, 7)

        request = stack.request_encounter(
            session,
            group_roll=0,
            enemy_roll=0,
            level_roll=1,
        )
        self.assertIsNotNone(request)
        self.assertEqual(request.group_id, 7)
        self.assertEqual(request.enemy_variant_id.value, 700)
        self.assertEqual(request.pet_template_id.value, 88)
        self.assertEqual(request.level, 4)

        spawned = stack.spawn_group_enemies(
            group_request,
            entry_count_roll=1,
            selection_rolls=(0,),
            birth_rolls=(
                EnemyBirthRolls(
                    level_roll=1,
                    birth_offsets=(0, 0, 0, 0),
                    spawn_allocation_rolls=(0, 1, 2, 3, 0, 1, 2, 3, 0, 1),
                ),
            ),
        )
        self.assertEqual(len(spawned), 1)
        self.assertEqual(spawned[0].variant.enemy_id, 700)
        self.assertEqual(spawned[0].template.tempno, 88)
        self.assertIsNone(spawned[0].participant.name)
        self.assertEqual(spawned[0].participant.level, 4)
        self.assertGreater(spawned[0].participant.hp, 0)

    def test_transition_lookup_and_evaluation_remain_contract_bound(self):
        transition_id = next(iter(self.profile.transitions))
        binding = self.stack.resolve_transition(transition_id)
        self.assertEqual(binding.transition_id, transition_id)
        session = LocalRuntimeSessionState(
            contract_id=self.profile.contract_id,
            world_profile=self.profile.runtime_world_profile,
            hometown_ordinal=1,
            player_position=MapPosition(1006, 1, 1),
            player_state=_state(),
        )
        self.assertTrue(self.stack.evaluate_transition(transition_id, session).allowed)
        with self.assertRaises(KeyError):
            self.stack.resolve_transition("not-declared")


    def test_self_capture_up_item_interrupted_before_execution(self):
        self._assert_capture_up_turn_boundaries()

    def test_conditional_source_pepper_purchase_to_battle(self):
        # Join exact same-archive shop and item identities; the default price
        # rule is descendant evidence, not a native recovered25 execution.
        import json
        from tools.stoneage_rules01_shop_gate_reference import (
            BoundedOrdinaryShopOffer, apply_normal_single_item_purchase,
        )
        from tools.stoneage_item_shop_model import buy_unit_price

        def report(name):
            return json.loads((ROOT / "research/recovered" / name).read_bytes())

        world35 = report("STONEAGE-STAGE-A-WORLD35-CAPTURE-ITEM-SOURCE-R1.json")
        shop = report("STONEAGE-ITEM-EQUIPMENT-SHOP-MODULE-01-224-SOURCE-ITEMLISTS-191-CREATE-REFERENCES-R1.json")
        cave = report("STONEAGE-INTEGRATION89-DINO-CAVE-GATES-SHOPS-ORIGINAL-2D-R1.json")
        self.assertEqual(world35["archive_sha256"],
                         shop["source_original_mixed25_community_RAR_SHA256"])
        ids = {row["id"] for row in world35["item_rows"] if row["target"] == 0}
        self.assertEqual(len(ids), 25)
        self.assertEqual(len(shop["shop_argument_rows"]), 224)
        hits = [(row, ids.intersection(row["expanded_candidate_IDs_not_proven_runtime"]))
                for row in shop["shop_argument_rows"]]
        (arg, matched), = [(row, matches) for row, matches in hits if matches]
        self.assertEqual(matched, {12856})
        self.assertEqual(arg["expanded_candidate_IDs_not_proven_runtime"], [12856])
        self.assertEqual(arg["range_expressions_literal"], [])
        self.assertEqual(arg["explicit_numeric_item_ID_count"], 1)
        self.assertEqual(arg["later_table_only_IDs"], [])
        self.assertIsNone(arg["source_buy_rate_text"])
        create, = [row for row in shop["npcgen_shop_creation_rows"]
                   if row["argument_path"] == arg["path"]]
        entry, = [row for row in cave["original_35_source_CREATE_rows"]
                  if row["original_CREATE_block_sha256"] ==
                     "05c13dfd1195c49ffe45fd36586bb65ad9ec579023cd09ccc740df007a21839a"]
        literal, = [row for row in cave["four_original_shop_and_meat_purchase_arg_literals"]
                    if row["original_arg"] == arg["path"]]
        self.assertEqual(entry["source_npc_function"], "npcgen_shop")
        self.assertEqual(create["argument_sha256"], arg["source_sha256"])
        self.assertEqual(literal["original_arg_SHA256"], arg["source_sha256"])
        self.assertEqual(create["source_floorid_raw"], 20901)
        self.assertEqual(literal["source_xy"], [8, 19])
        self.assertEqual(literal["literal_ItemList"], "12856")
        self.assertEqual(literal["literal_LimitItemNo"], "12856")
        self.assertEqual(literal["literal_sell_rate"], "0.6")
        self.assertEqual(literal["literal_special_rate"], "0.6")
        item, = [row for row in world35["item_rows"] if row["id"] == 12856]
        source_item, = [row for row in
            cave["three_existing_original_itemset_full_row_SHA_and_different_carrier_icon_candidates"]
            if row["original_ID"] == 12856]
        self.assertEqual(source_item["source_a_original_94_field_row_sha256"],
                         item["row_without_line_ending_sha256"])
        self.assertEqual(source_item["source_b_original_94_field_row_sha256"],
                         item["row_without_line_ending_sha256"])
        self.assertEqual(item["base_option"], 5)
        cost = int(source_item["original_B_cost_literal"])
        self.assertEqual(cost, 10)
        self.assertEqual(buy_unit_price(cost), 10)

        offer = BoundedOrdinaryShopOffer(
            source_profile="recovered25", evidence_role="LATER_RECOVERED",
            source_receipt="INTEGRATION89/ITEM01/WORLD35; descendant default rate; controlled placement",
            offered_item_id=item["id"], selected_item_id=item["id"],
            item_view={}, base_cost=cost, buy_rate=1.0, usable_slot_count=2)
        self._assert_capture_up_turn_boundaries(
            item_id=item["id"], base_power=item["base_option"], offer=offer)

    def _assert_capture_up_turn_boundaries(self, *, item_id=999001, base_power=10, offer=None):
        # Controlled combat fixture. In the source-item variant, buy first
        # through the existing ordinary-shop adapter; relocation to the test
        # arena is explicit and is not an assertion of a walkable cave route.
        from tests import test_stoneage_local_runtime_session_coordinator as fixture
        from tools.stoneage_recovered25_capture_up import Recovered25SelfCaptureUpItems
        from tools.stoneage_singleplayer_persistence import decode_persistent_state

        stack = fixture._FakeStack(self.profile)
        coordinator = fixture.LocalRuntimeSessionCoordinator(
            stack=stack, persistence=fixture.InMemoryLocalPersistenceStore())
        stack.self_capture_up_items = Recovered25SelfCaptureUpItems({item_id: base_power})
        player_state = fixture._battle_player_state()
        slot = fixture.InventorySlot(0)
        unrelated = fixture.InventorySlot(1)
        player_state.inventory[unrelated] = fixture.InventoryItem(
            unrelated, fixture.ItemTemplateId(999002), {})
        if offer is None:
            player_state.inventory[slot] = fixture.InventoryItem(
                slot, fixture.ItemTemplateId(item_id), {})
        else:
            from tools.stoneage_rules01_shop_gate_reference import apply_normal_single_item_purchase
            shop_session = LocalRuntimeSessionState(
                contract_id=self.profile.contract_id,
                world_profile=self.profile.runtime_world_profile,
                hometown_ordinal=1, player_position=MapPosition(20901, 8, 19),
                player_state=player_state)
            before_gold = player_state.character.fields["gold"]
            purchase = apply_normal_single_item_purchase(shop_session, offer)
            self.assertTrue(purchase.purchased)
            self.assertEqual(purchase.inventory_slot, 0)
            self.assertEqual(purchase.session.player_state.character.fields["gold"],
                             before_gold - offer.base_cost)
            self.assertNotIn(slot, player_state.inventory)
            self.assertEqual(purchase.session.player_state.inventory[slot].template_id.value,
                             item_id)
            self.assertEqual(purchase.session.player_state.inventory[unrelated],
                             player_state.inventory[unrelated])
            player_state = purchase.session.player_state
            full = apply_normal_single_item_purchase(purchase.session, offer)
            self.assertFalse(full.purchased)
            self.assertEqual(full.session.player_state.inventory, player_state.inventory)
            poor_state = fixture._battle_player_state()
            poor_fields = dict(poor_state.character.fields)
            poor_fields["gold"] = offer.base_cost - 1
            poor_state.character = fixture.PlayerState(MappingProxyType(poor_fields))
            poor = apply_normal_single_item_purchase(
                replace(shop_session, player_state=poor_state), offer)
            self.assertFalse(poor.purchased)
            self.assertFalse(poor.session.player_state.inventory)
            self.assertEqual(poor.session.player_state.character.fields["gold"],
                             offer.base_cost - 1)
        session = LocalRuntimeSessionState(
            contract_id=self.profile.contract_id,
            world_profile=self.profile.runtime_world_profile,
            hometown_ordinal=1,
            player_position=MapPosition(1, 0, 0),
            player_state=player_state,
            world_flags=frozenset({"capture-up-interrupted"}),
        )
        group = stack.request_encounter_group(session, group_roll=0)
        context = coordinator.start_group_battle(
            session, group, entry_count_roll=1, selection_rolls=(0,),
            birth_rolls=(EnemyBirthRolls(
                level_roll=1, birth_offsets=(0, 0, 0, 0),
                spawn_allocation_rolls=(0, 1, 2, 3, 0, 1, 2, 3, 0, 1),
            ),),
        )
        player = replace(context.battle.player, hp=100, max_hp=100,
                         defense=0, quick=10)
        enemy = replace(context.battle.enemies[0], attack=60, quick=200)
        pid = enemy.participant_id
        context = replace(context, battle=replace(
            context.battle, player=player, enemies=(enemy,)),
            self_capture_modifier=7)
        context = coordinator.begin_persistent_group_battle(
            context, slots={"player": 0, pid: 10})
        profiles = {
            actor: fixture.BattleCombatProfile(
                fixed_dex=dex, fixed_luck=0, earth=0, water=0, fire=0, wind=0)
            for actor, dex in (("player", 10), (pid, 200))
        }
        options = dict(item_slot=slot,
                       initiative_random_subtracts={"player": 0, pid: 0},
                       profiles=profiles, defense_profile="newpower_70pct")
        # Earlier lethal attack: no executed ITEM, no roll needed, no mutation.
        interrupted, result = coordinator.resolve_persistent_self_capture_up_round(
            context, rolled_power=None,
            commands={pid: fixture.BattleCommand(fixture.BATTLE_COM_ATTACK, command2=0)},
            attack_rolls={pid: fixture.OrdinaryAttackRolls(
                dodge_roll_1_10000=10000, critical_roll_1_10000=10000,
                damage_roll=0, minimum_damage_roll_0_1=1)},
            **options)
        self.assertEqual(result.after.result, "defeat")
        self.assertEqual(result.after.hp_by_participant_id["player"], 0)
        self.assertFalse(any(e.result == "self_capture_up_item" for e in result.round.events))
        self.assertEqual(interrupted.self_capture_modifier, 7)
        self.assertEqual(coordinator._battle_working_persistent_payload(interrupted),
                         coordinator._battle_working_persistent_payload(context))
        settled = coordinator.settle_persistent_defeat(interrupted)
        self.assertEqual(settled.player_state.inventory, player_state.inventory)
        # Same untouched starting snapshot, but the enemy waits: exactly one
        # item is consumed and one modifier added; the other slot is preserved.
        executed, positive = coordinator.resolve_persistent_self_capture_up_round(
            context, rolled_power=base_power,
            commands={pid: fixture.BattleCommand(fixture.BATTLE_COM_WAIT)},
            attack_rolls={}, **options)
        self.assertEqual(sum(e.result == "self_capture_up_item" for e in positive.round.events), 1)
        self.assertEqual(executed.self_capture_modifier, 7 + base_power)
        inventory = decode_persistent_state(
            coordinator._battle_working_persistent_payload(executed)).inventory
        self.assertNotIn(slot, inventory)
        self.assertEqual(inventory[unrelated], player_state.inventory[unrelated])
        self.assertIn(slot, player_state.inventory)



if __name__ == "__main__":
    unittest.main()
