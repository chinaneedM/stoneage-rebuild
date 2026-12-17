"""Public index, synthetic counter boundaries, private data never needed here."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tests.test_stoneage_local_application_facade import ROOT, _Stack
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import (
    InMemoryLocalPersistenceStore, LocalRuntimeSessionCoordinator,
)
from tools import stoneage_map_world_shop as shop
from tools.stoneage_singleplayer_domain import MapPosition

RECT = (7, 5, 23, 21)
APPROACH = MapPosition(1001, 15, 13)


def reference(*, names=False, image=None):
    rows = shop._numeric_rows()
    if names:
        rows = tuple(replace(r, name="fixture " + str(r.item_id)) for r in rows)
    return shop.ShopReference("fixture", "synthetic", rows, 1.0,
                              "ITEMSET" if names else "INDEX_ONLY", image)


class ShopTests(unittest.TestCase):
    def setUp(self):
        profile = load_runtime_bootstrap_file(ROOT / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
        self.facade = LocalApplicationFacade(LocalRuntimeSessionCoordinator(
            stack=_Stack(profile), persistence=InMemoryLocalPersistenceStore()))
        self.session = replace(self.facade.new_game(1), player_position=APPROACH)
        self.registry = self.facade.coordinator.occupancy_registry
        self.registry.upsert(shop.COUNTER)
        self.ref = reference()

    def test_source_order_zero_numeric_only_and_no_synthetic_gold(self):
        rows = self.ref.rows_at(self.facade, self.session, RECT, (1, 0))
        self.assertEqual([r[0] for r in rows], shop.IDS)
        self.assertEqual(len(rows), 17)
        self.assertEqual(rows[0], (0, None, 65))
        self.assertTrue(all(r[1] is None and type(r[2]) is int for r in rows))
        self.assertNotIn("gold", self.session.player_state.character.fields)
        self.assertFalse(self.session.player_state.inventory)
        self.assertEqual(self.facade.coordinator.persistence.rows, {})
        self.assertNotIn("synthetic", repr(reference(names=True)))
        self.assertNotIn("fixture", repr(reference(names=True)))

    def test_source_detail_all_rows_and_live_gate(self):
        for item_id in shop.IDS:
            row = self.ref.detail_at(self.facade, self.session, RECT, (1, 0), item_id)
            self.assertIsNotNone(row)
            self.assertIs(type(row.raw_type), int)
            self.assertIs(type(row.raw_level), int)
            self.assertEqual(len(row.raw_six), 6)
            self.assertTrue(all(type(v) is int for v in row.raw_six))
        first = self.ref.detail_at(self.facade, self.session, RECT, (1, 0), 0)
        self.assertEqual((first.raw_type, first.raw_level, first.raw_six), (1, 0, (9,9,-3,-3,-3,-3)))
        view = shop.stock_detail_text(first, self.ref.buy_rate)
        self.assertIn("编号 0", view)
        self.assertIn("防御字段原值 -3 / -3", view)
        self.assertIn("名称未载入", view)
        for item_id in (False, "0", 999999):
            self.assertIsNone(self.ref.detail_at(self.facade, self.session, RECT, (1, 0), item_id))
        self.assertIsNone(self.ref.detail_at(self.facade, self.session, RECT, (-1, 0), 0))
        self.registry.remove(shop.COUNTER.object_id)
        self.assertIsNone(self.ref.detail_at(self.facade, self.session, RECT, (1, 0), 0))
        self.assertFalse(self.session.player_state.inventory)
        self.assertEqual(self.facade.coordinator.persistence.rows, {})

    def test_first_weapon_projection_keeps_unknowns_and_callback_presence(self):
        fields=[b""]*94
        fields[shop.INDEX["level"]]=b"0"
        fields[shop.INDEX["nestr"]]=b"5"
        fields[shop.INDEX["attack_raw_a"]]=b"9"
        fields[shop.INDEX["defence_raw_a"]]=b"-3"
        fields[shop.INDEX["attachfunc"]]=b"synthetic_callback"
        inputs=shop.project_weapon_inputs(fields)
        self.assertEqual(inputs[0],(0,5,None,None,None))
        self.assertEqual(inputs[1][:4],(9,None,-3,None))
        self.assertEqual(inputs[2],(False,True,False,False))
        receipt=shop.first_weapon_input_receipt(replace(self.ref,first_weapon_inputs=inputs))
        self.assertEqual(receipt["first_weapon_requirement_fields_present"],2)
        self.assertEqual(receipt["first_weapon_modifier_fields_present"],2)
        self.assertFalse(receipt["first_weapon_effective_stats_verified"])
        self.assertFalse(shop.first_weapon_input_receipt(self.ref)["first_weapon_input_row_verified"])
        self.assertNotIn("synthetic_callback",repr(receipt))

    def test_staged_first_weapon_move_roundtrip_and_rollback(self):
        from tools.stoneage_singleplayer_domain import PlayerState, InventorySlot, EquipmentSlot
        from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state
        named=replace(reference(names=True),first_weapon_inputs=((0,None,None,None,None),
                      (9,9,-3,-3,-3,-3)+(0,)*10,(False,)*4))
        before=replace(self.session,player_state=replace(self.session.player_state,
                       character=PlayerState({"gold":130,"transmigrations":0})))
        owned=named.purchase_at(self.facade,before,RECT,(1,0),0).session.player_state
        raw=encode_persistent_state(owned)
        def admit(state,requirements):
            self.assertEqual(requirements,(0,None,None,None,None))
            return True
        def fixture_recompute(state,modifiers):
            self.assertEqual(len(modifiers),16)
            # Deliberately artificial test outputs, not historical stats.
            return dict(attack=123 if state.equipment else 100,defence=50,quick=30)
        def move(state,direction,index=0,**kwargs):
            return shop.stage_first_weapon_move(state,shop=named,bag_index=index,direction=direction,
                   eligibility_check=kwargs.get("eligibility_check",admit),
                   recompute=kwargs.get("recompute",fixture_recompute))
        equipped,reason=move(owned,"equip")
        self.assertEqual(reason,"equipped")
        self.assertFalse(equipped.inventory)
        self.assertEqual(equipped.equipment[EquipmentSlot(2)].template_id.value,0)
        self.assertEqual(equipped.character.fields["attack"],123)
        self.assertEqual(equipped.character.fields["gold"],65)
        self.assertEqual(decode_persistent_state(encode_persistent_state(equipped)),equipped)
        restored,reason=move(equipped,"unequip",4)
        self.assertEqual(reason,"unequipped")
        self.assertFalse(restored.equipment)
        self.assertEqual(restored.inventory[InventorySlot(4)].template_id.value,0)
        self.assertEqual(restored.character.fields["attack"],100)
        self.assertEqual(encode_persistent_state(owned),raw)
        denied,reason=move(owned,"equip",eligibility_check=lambda *_:False)
        self.assertIs(denied,owned)
        self.assertEqual(reason,"ineligible")
        def mutating(state,modifiers):
            state.equipment.clear()
            return dict(attack=0,defence=0,quick=0)
        for callback in (mutating,lambda *_:{"gold":0},lambda *_:{"attack":True,"defence":0,"quick":0}):
            with self.assertRaises(ValueError):
                move(owned,"equip",recompute=callback)
        self.assertEqual(encode_persistent_state(owned),raw)
        self.assertEqual(self.facade.coordinator.persistence.rows,{})

    def test_map_weapon_reference_marks_provisional_state_without_fabricating_stats(self):
        from tools.stoneage_singleplayer_domain import PlayerState, InventorySlot, EquipmentSlot
        from tools.stoneage_local_runtime_core import encode_local_runtime_session, decode_local_runtime_session
        named=replace(reference(names=True),first_weapon_inputs=((0,None,None,None,None),
                       (9,9,-3,-3,-3,-3)+(0,)*10,(False,)*4))
        before=replace(self.session,player_state=replace(self.session.player_state,
            character=PlayerState({"gold":130,"transmigrations":0,"level":1})))
        owned=named.purchase_at(self.facade,before,RECT,(1,0),0).session
        raw=encode_local_runtime_session(owned)
        equipped,reason=shop.reference_first_weapon_move(owned,shop=named,bag_index=0,direction="equip")
        self.assertEqual(reason,"equipped")
        self.assertIn(shop.WEAPON_REFERENCE_FLAG,equipped.world_flags)
        self.assertEqual(equipped.player_state.character,owned.player_state.character)
        self.assertEqual(equipped.player_state.equipment[EquipmentSlot(2)].template_id.value,0)
        self.assertFalse(equipped.player_state.inventory)
        self.assertEqual(decode_local_runtime_session(encode_local_runtime_session(equipped)),equipped)
        restored,reason=shop.reference_first_weapon_move(equipped,shop=named,bag_index=0,direction="unequip")
        self.assertEqual(reason,"unequipped")
        self.assertEqual(restored,owned)
        self.assertEqual(encode_local_runtime_session(owned),raw)
        for invalid in (replace(equipped,world_flags=frozenset()),
                        replace(owned,player_state=replace(owned.player_state,
                            character=PlayerState({"gold":65,"level":1,"transmigrations":0,"attack":12})))):
            with self.assertRaises(ValueError):
                shop.reference_first_weapon_move(invalid,shop=named,bag_index=0,direction="equip")
        self.assertEqual(self.facade.coordinator.persistence.rows,{})

    def test_live_purchase_source_and_capacity_gate(self):
        from tools.stoneage_singleplayer_domain import (
            PlayerState, InventorySlot, InventoryItem, ItemTemplateId,
        )
        from tools.stoneage_local_runtime_core import encode_local_runtime_session
        named=reference(names=True)
        before=replace(self.session,player_state=replace(self.session.player_state,
                       character=PlayerState({"gold":130})))
        raw=encode_local_runtime_session(before)
        out=named.purchase_at(self.facade,before,RECT,(1,0),0)
        self.assertTrue(out.purchased)
        self.assertEqual(out.inventory_slot,0)
        self.assertEqual(out.session.player_state.character.fields["gold"],65)
        self.assertEqual(out.session.player_state.inventory[InventorySlot(0)].template_id.value,0)
        again=named.purchase_at(self.facade,out.session,RECT,(1,0),0)
        self.assertEqual(again.inventory_slot,1)
        self.assertEqual(again.session.player_state.character.fields["gold"],0)
        denied=named.purchase_at(self.facade,again.session,RECT,(1,0),0)
        self.assertFalse(denied.purchased)
        self.assertIs(denied.session,again.session)
        full={InventorySlot(i):InventoryItem(InventorySlot(i),ItemTemplateId(0),{}) for i in range(15)}
        filled=replace(before,player_state=replace(before.player_state,inventory=full))
        self.assertFalse(named.purchase_at(self.facade,filled,RECT,(1,0),0).purchased)
        extra=InventorySlot(15)
        invalid=replace(before,player_state=replace(before.player_state,
                        inventory={extra:InventoryItem(extra,ItemTemplateId(0),{})}))
        for ref,state,facing,item in ((self.ref,before,(1,0),0),
                (named,self.session,(1,0),0),(named,before,(-1,0),0),
                (named,before,(1,0),999999),(named,invalid,(1,0),0)):
            with self.assertRaises(ValueError):
                ref.purchase_at(self.facade,state,RECT,facing,item)
        self.assertEqual(encode_local_runtime_session(before),raw)
        self.assertEqual(self.facade.coordinator.persistence.rows,{})

    def test_sale_quote_only_current_owned_verified_item(self):
        from tools.stoneage_singleplayer_domain import PlayerState, InventorySlot, InventoryItem, ItemTemplateId
        from tools.stoneage_local_runtime_core import encode_local_runtime_session
        named=replace(reference(names=True),normal_sell_rate=0.2,sell_type="OFFENCE")
        before=replace(self.session,player_state=replace(self.session.player_state,
                       character=PlayerState({"gold":130})))
        out=named.purchase_at(self.facade,before,RECT,(1,0),0).session
        raw=encode_local_runtime_session(out)
        self.assertEqual(named.sale_quotes_at(self.facade,out,RECT,(1,0)),((0,0,"fixture 0",13),))
        self.assertEqual(named.sale_quotes_at(self.facade,before,RECT,(1,0)),())
        self.assertEqual(named.sale_quotes_at(self.facade,out,RECT,(-1,0)),())
        self.assertEqual(replace(named,normal_sell_rate=None).sale_quotes_at(self.facade,out,RECT,(1,0)),())
        self.assertEqual(replace(named,sell_type="DEFENCE").sale_quotes_at(self.facade,out,RECT,(1,0)),())
        self.assertEqual(replace(named,source="INDEX_ONLY").sale_quotes_at(self.facade,out,RECT,(1,0)),())
        slot=InventorySlot(0)
        bad=replace(out,player_state=replace(out.player_state,
                    inventory={slot:InventoryItem(slot,ItemTemplateId(0),{"name":"forged"})}))
        self.assertEqual(named.sale_quotes_at(self.facade,bad,RECT,(1,0)),())
        self.assertEqual(encode_local_runtime_session(out),raw)
        self.assertEqual(self.facade.coordinator.persistence.rows,{})

    def test_normal_sale_and_strict_cap(self):
        from tools.stoneage_singleplayer_domain import PlayerState, InventorySlot
        from tools.stoneage_map_world_shop import wallet_cap
        from tools.stoneage_local_runtime_core import encode_local_runtime_session
        named=replace(reference(names=True),normal_sell_rate=0.2,sell_type="OFFENCE")
        before=replace(self.session,player_state=replace(self.session.player_state,
                       character=PlayerState({"gold":130,"transmigrations":0})))
        owned=named.purchase_at(self.facade,before,RECT,(1,0),0).session
        raw=encode_local_runtime_session(owned)
        sold,reason=named.sell_at(self.facade,owned,RECT,(1,0),0)
        self.assertEqual(reason,"sold")
        self.assertEqual(sold.player_state.character.fields["gold"],78)
        self.assertFalse(sold.player_state.inventory)
        self.assertEqual(encode_local_runtime_session(owned),raw)
        for n in range(6):
            cap=1_000_000+1_800_000*n
            for delta in (-14,-13,-12,0,1,1_000_000):
                state=replace(owned,player_state=replace(owned.player_state,
                              character=PlayerState({"gold":cap+delta,"transmigrations":n})))
                self.assertEqual(wallet_cap(state),cap)
                out,reason=named.sell_at(self.facade,state,RECT,(1,0),0)
                self.assertEqual(reason,"sold" if delta==-14 else "gold_cap")
                if delta!=-14:
                    self.assertIs(out,state)
        for fields in ({"gold":65},{"gold":65,"transmigrations":True},
                       {"gold":65,"transmigrations":6}):
            state=replace(owned,player_state=replace(owned.player_state,character=PlayerState(fields)))
            with self.assertRaises(ValueError):
                named.sell_at(self.facade,state,RECT,(1,0),0)
        for index in (True,-1,15,1):
            with self.assertRaises(ValueError):
                named.sell_at(self.facade,owned,RECT,(1,0),index)
        with self.assertRaises(ValueError):
            named.sell_at(self.facade,owned,RECT,(-1,0),0)
        self.assertEqual(self.facade.coordinator.persistence.rows,{})

    def test_trade_preserves_independent_equipment_and_nested_views(self):
        from tools.stoneage_singleplayer_domain import (
            PlayerState, EquipmentSlot, EquippedItem, ItemTemplateId, InventorySlot,
        )
        from tools.stoneage_local_runtime_core import (
            encode_local_runtime_session, decode_local_runtime_session,
        )
        named=replace(reference(names=True),normal_sell_rate=0.2,sell_type="OFFENCE")
        slot=EquipmentSlot(0)
        state=replace(self.session.player_state,character=PlayerState({"gold":130,"transmigrations":0}),
                      equipment={slot:EquippedItem(slot,ItemTemplateId(0),{"nested":[1,2]})})
        before=replace(self.session,player_state=state)
        baseline=encode_local_runtime_session(before)
        owned=named.purchase_at(self.facade,before,RECT,(1,0),0).session
        self.assertIn(InventorySlot(0),owned.player_state.inventory)
        self.assertEqual(owned.player_state.equipment,state.equipment)
        self.assertIsNot(owned.player_state.equipment[slot].view["nested"],state.equipment[slot].view["nested"])
        owned_bytes=encode_local_runtime_session(owned)
        sold,reason=named.sell_at(self.facade,owned,RECT,(1,0),0)
        self.assertEqual(reason,"sold")
        self.assertFalse(sold.player_state.inventory)
        self.assertEqual(sold.player_state.equipment,state.equipment)
        self.assertEqual(decode_local_runtime_session(encode_local_runtime_session(sold)),sold)
        sold.player_state.equipment[slot].view["nested"][0]=99
        self.assertEqual(encode_local_runtime_session(owned),owned_bytes)
        self.assertEqual(encode_local_runtime_session(before),baseline)
        self.assertEqual(self.facade.coordinator.persistence.rows,{})

    def test_all_displayed_prices_against_bounded_model_only(self):
        """17 verified rows; synthetic money and one test slot, no UI purchase."""
        from tools.stoneage_local_runtime_core import (
            decode_local_runtime_session, encode_local_runtime_session,
        )
        from tools.stoneage_rules01_shop_gate_reference import (
            BoundedOrdinaryShopOffer, apply_normal_single_item_purchase,
        )
        from tools.stoneage_singleplayer_domain import (
            InventoryItem, InventorySlot, ItemTemplateId, PersistentPlayerState, PlayerState,
        )

        slot = InventorySlot(0)
        occupied = InventoryItem(slot, ItemTemplateId(900001), {"fixture": True})
        displayed = self.ref.rows_at(self.facade, self.session, RECT, (1, 0))
        self.assertEqual(len(displayed), 17)
        for row, (item_id, _, price) in zip(self.ref.stock, displayed, strict=True):
            self.assertGreater(price, 0)
            offer = BoundedOrdinaryShopOffer(
                source_profile="recovered25", evidence_role="LATER_RECOVERED",
                source_receipt="INTEGRATION59:" + row.source_row_sha256 + ":SYNTHETIC_BALANCE_AND_CAPACITY",
                offered_item_id=row.item_id, selected_item_id=item_id,
                item_view={"image_alias":row.image_alias}, base_cost=row.raw_cost,
                buy_rate=self.ref.buy_rate, usable_slot_count=1,
            )
            for balance, full, reason in ((price, False, "normal_purchase_complete"),
                                          (price-1, False, "not_enough_gold"),
                                          (price, True, "no_capacity_or_invalid_quantity")):
                with self.subTest(item_id=item_id, reason=reason):
                    state = PersistentPlayerState(character=PlayerState({"gold": balance}),
                                                  inventory={slot:occupied} if full else {})
                    before = replace(self.session, player_state=state)
                    raw = encode_local_runtime_session(before)
                    out = apply_normal_single_item_purchase(before, offer)
                    self.assertEqual(out.reason, reason)
                    self.assertEqual(encode_local_runtime_session(before), raw)
                    if reason == "normal_purchase_complete":
                        self.assertTrue(out.purchased)
                        reopened = decode_local_runtime_session(encode_local_runtime_session(out.session))
                        self.assertEqual(reopened.player_state.character.fields["gold"], 0)
                        self.assertEqual(reopened.player_state.inventory[slot].template_id.value, item_id)
                        self.assertEqual(reopened.player_position, APPROACH)
                    else:
                        self.assertFalse(out.purchased)
                        self.assertIs(out.session, before)

    def test_only_exact_live_baseline_and_visible_position(self):
        for p in (MapPosition(1000, 15, 13), MapPosition(1001, 14, 13),
                  MapPosition(1001, 15, 14), shop.SHOP):
            self.assertFalse(self.ref.rows_at(self.facade, replace(self.session, player_position=p),
                                              RECT, (1, 0)))
        self.assertFalse(self.ref.rows_at(self.facade, self.session, (12, 10, 16, 15), (1, 0)))
        for facing in shop.DIRECTION:
            rows = self.ref.rows_at(self.facade, self.session, RECT, facing)
            self.assertEqual(bool(rows), facing == (1, 0))
        adjacent = replace(self.session, player_position=MapPosition(1001, 16, 14))
        self.assertEqual(len(self.ref.rows_at(self.facade, adjacent, RECT, (-1, 0))), 17)
        self.registry.remove(shop.COUNTER.object_id)
        self.registry.upsert(replace(shop.COUNTER, object_id="npc-placement:2614"))
        self.assertFalse(self.ref.visible(self.facade, self.session, RECT))
        for changes in (dict(provenance="unrelated"), dict(overable=False),
                        dict(position=MapPosition(1001, 17, 15))):
            self.registry.upsert(replace(shop.COUNTER, **changes))
            self.assertFalse(self.ref.visible(self.facade, self.session, RECT))

    def test_identity_check_before_deserializing_sources(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "fixture"
            path.write_bytes(b"not a zip")
            with self.assertRaisesRegex(ValueError, "identity"):
                shop._private_pack(path)
            with patch.object(shop, "NUMERIC", path), self.assertRaisesRegex(ValueError, "identity"):
                shop._numeric_rows()
            with self.assertRaisesRegex(ValueError, "outside local root"):
                shop._read(path, shop.INDEX_PIN, "test", root=Path(d) / "other")

    def test_read_without_table_never_accepts_bad_table_or_wrong_floor(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            npc, dat = root / "npc", root / "client-map"
            (npc / "genout").mkdir(parents=True)
            dat.mkdir()
            sample = {shop.CREATE: b"NPCCREATE\n{\nfloorid=1001\nborncorner=17,13,17,13\n"
                      b"dir=6\ngraphicname=16017\ncreatenum=1\ntime=0\nname=fixture\n"
                      b"enemy=npcgen_shop|file:genout/ss_1001_17_13\n}",
                      shop.TEMPLATE: b"NPCTEMPLATE\n{\ntemplatename=npcgen_shop\nfunctionset=ItemShop\n}",
                      shop.ARG: b"buy_rate:1.0\nspecial_item:\nmain_msg:test\nitemlist:" +
                                b",".join(str(i).encode() for i in shop.IDS), shop.DAT: b"fixture"}
            pins = {k:(len(v), sha256(v).hexdigest()) for k,v in sample.items()}
            for name, data in sample.items():
                (root / name).write_bytes(data)
            with patch.dict(shop.MEMBERS, pins), patch.object(shop, "_numeric_rows",
                                                            return_value=self.ref.stock):
                self.assertEqual(shop.load_first_shop(npc, dat).source, "INDEX_ONLY")
                (root / shop.TABLE).write_bytes(b"bad")
                with self.assertRaisesRegex(ValueError, "identity"):
                    shop.load_first_shop(npc, dat, private_pack=root / "unused")
                (root / shop.TABLE).unlink()
                (dat / "sub").mkdir()
                (dat / "sub/1001.DAT").write_bytes(b"fixture")
                with self.assertRaisesRegex(ValueError, "not unique"):
                    shop.load_first_shop(npc, dat)

    def test_table_numeric_disagreement_is_fatal(self):
        row = self.ref.stock[0]
        fields = [b""] * 94
        fields[shop.INDEX["name"]] = b"test"
        fields[shop.INDEX["cost"]] = str(row.raw_cost).encode()
        fields[shop.INDEX["imagenumber"]] = str(row.image_alias).encode()
        fields[shop.INDEX["type"]] = str(row.raw_type).encode()
        fields[shop.INDEX["level"]] = str(row.raw_level).encode()
        fields[37:43] = [str(v).encode() for v in row.raw_six]
        row = replace(row, source_row_sha256=sha256(b"body").hexdigest())
        with patch.object(shop, "parse_items", return_value=({0: (1, 0, b"body", fields)}, 13252)):
            self.assertEqual(shop._with_names((row,), b"")[0].name, "test")
            for bad in (replace(row, raw_cost=99), replace(row, image_alias=44),
                        replace(row, source_row_sha256="bad")):
                with self.assertRaisesRegex(ValueError, "row identity"):
                    shop._with_names((bad,), b"")
            for bad in (replace(row, raw_type=99), replace(row, raw_level=99),
                        replace(row, raw_six=(0,)*6)):
                with self.assertRaisesRegex(ValueError, "detail row identity"):
                    shop._with_names((bad,), b"")


if __name__ == "__main__":
    unittest.main()
