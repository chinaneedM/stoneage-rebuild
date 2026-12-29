"""Synthetic paid-entry and non-purchase controls for the joint desktop."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_regional_shop_walk as regional
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import MapPosition


class Controls(unittest.TestCase):
    def setUp(self):
        self.facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        self.start = self.facade.new_game(1)
        self.stop = replace(self.start, player_position=MapPosition(40,13,2))
        self.shop = replace(self.start, player_position=MapPosition(30504,11,11))
        self.listing = dict(key=regional.SHOP, floor=30504,x=10,y=11, ordinary_offers={}, has_list=True,
                            items=[dict(item_id=2708,source=dict(name="fixture",cost=300))])
        row = dict(key=regional.PAY, floor=40, x=13, y=1, paid_return_site=(13,1),
                   paid_return_fee=300, paid_return_target=(31301,10,104))
        self.pack = SimpleNamespace(shops={regional.SHOP:self.listing}, warps={regional.PAY:row},
                                    draw=lambda *_:{regional.PAY,regional.SHOP}, source_present=lambda k:True)
        app = self.app = object.__new__(MapWorldDesktop)
        app.facade, app.npc_visuals, app.canvas, app.root = self.facade, self.pack, Mock(), object()
        app.paid_return = regional.PaidReturnReference(((13,1),))
        app.pose_index, app.size = 0, (960,640)
        self.enterContext(patch.object(regional,"payment_approach",return_value=[self.stop.player_position]))
        self.enterContext(patch.object(regional,"walk",return_value=self.stop))

    def test_paid_entry_cancels_then_only_debits_once(self):
        before = regional.encode(self.stop)
        result, steps = regional._pay(self.app,self.pack,self.stop,set())
        self.assertEqual(steps,1)
        self.assertEqual(result.player_position,MapPosition(31301,10,104))
        self.assertEqual(result.player_state.character.fields["gold"],9_999_700)
        self.assertEqual(regional.encode(self.stop),before)
        self.assertIsNone(self.app._pending_move)

    def test_no_missing_source_wrong_fee_or_held_cell(self):
        with self.assertRaises(ValueError):
            regional._pay(self.app,self.pack,self.stop,{self.stop.player_position})
        with patch.object(self.pack,"source_present",return_value=False):
            with self.assertRaises(ValueError):
                regional._pay(self.app,self.pack,self.stop,set())
        self.pack.warps[regional.PAY]["paid_return_fee"]=0
        with self.assertRaises(ValueError):
            regional._pay(self.app,self.pack,self.stop,set())
        self.assertFalse(self.app.dirty)

    def test_listing_text_alone_is_not_a_purchase(self):
        from tools.stoneage_character_npc_shop_reference import stock_text
        window, text = Mock(), Mock()
        text.cget.return_value = "disabled"
        text.get.return_value = stock_text(self.listing)
        window.winfo_children.return_value = []
        with patch("tools.stoneage_character_npc_shop_reference.show_stock",return_value=(window,text)):
            regional._stock(self.app,self.pack,self.shop)
            window.destroy.assert_called_once()
            self.assertFalse(self.app.dirty)
            self.assertFalse(self.app.session.player_state.inventory)
            button = Mock()
            button.winfo_class.return_value = "TButton"
            button.cget.return_value = "购买一件"
            window.winfo_children.return_value = [button]
            with self.assertRaises(ValueError):
                regional._stock(self.app,self.pack,self.shop)
            self.assertEqual(window.destroy.call_count,2)

    def test_incorrect_or_unavailable_stock_cannot_pass(self):
        with patch.object(self.pack,"draw",return_value=set()):
            with self.assertRaises(ValueError):
                regional._stock(self.app,self.pack,self.shop)
        self.listing["ordinary_offers"][2708] = object()
        with self.assertRaises(ValueError):
            regional._stock(self.app,self.pack,self.shop)
