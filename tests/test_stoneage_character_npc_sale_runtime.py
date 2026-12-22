import unittest
from tools.stoneage_character_npc_sale_runtime import qualify_sale,sale_candidates,sale_quote,sell
from tools.stoneage_character_npc_purchase_runtime import quote
from tools.stoneage_rules01_shop_gate_reference import BoundedOrdinaryShopOffer,apply_normal_single_item_purchase
from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from dataclasses import replace

def fixture(gold=100):
    return LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(1000,2,3),
        PersistentPlayerState(character=PlayerState(dict(level=1,gold=gold,transmigrations=0))),frozenset({"existing"}))

def offer(i,typ):
    return BoundedOrdinaryShopOffer("recovered25","LATER_RECOVERED","fixture",i,i,
        dict(name="fixture",raw_type=typ,ordinary_reference_only=True),100,1.0,15)

class SaleRuntimeTests(unittest.TestCase):
    def test_independent_whitelist(self):
        raw=b"sell_msg:sell\nsell_rate:0.5\nLimitItemType:AXE\nLimitItemNo:40-42\nsellonly_msg:hint"
        cfg,reason=qualify_sale(raw)
        self.assertEqual(reason,"ordinary")
        self.assertEqual(set(sale_candidates(cfg,{10:offer(10,1),20:offer(20,16),42:offer(42,16)})),{10,42})
        for suffix in (b"\nspecial_item:10",b"\n#EVENT",b"\nUnknown:1",b"\nCostFame:0"):
            self.assertIsNone(qualify_sale(raw+suffix)[0])
    def test_actual_sale_and_refusals(self):
        cfg,_=qualify_sale(b"sell_msg:sell\nsell_rate:0.5\nLimitItemType:AXE")
        o=offer(10,1)
        row=dict(ordinary_sale_config=cfg,ordinary_sale_candidates=sale_candidates(cfg,{10:o}))
        bought=apply_normal_single_item_purchase(fixture(),o).session
        q=sale_quote(bought,row,0)
        self.assertEqual(q,(10,"fixture",50))
        self.assertIs(sell(bought,row,0,confirmed=False,expected_quote=q)[0],bought)
        self.assertIs(sell(bought,row,0,confirmed=True,expected_quote=(10,"fixture",49))[0],bought)
        changed,reason=sell(bought,row,0,confirmed=True,expected_quote=q)
        self.assertEqual(reason,"sold")
        self.assertEqual(changed.player_state.character.fields["gold"],50)
        self.assertFalse(changed.player_state.inventory)
        self.assertTrue(bought.player_state.inventory)
        self.assertEqual(changed.world_flags,bought.world_flags)
        self.assertIsNone(sale_quote(changed,row,0))
        cap=replace(bought,player_state=replace(bought.player_state,character=PlayerState(
            {**bought.player_state.character.fields,"gold":999950})))
        self.assertEqual(sell(cap,row,0,confirmed=True,expected_quote=q),(cap,"gold_cap"))
if __name__=="__main__":unittest.main()
