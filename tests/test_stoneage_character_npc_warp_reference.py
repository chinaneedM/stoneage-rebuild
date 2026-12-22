import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_warp_reference import target_status,warp_text,warp_tag

class WarpReferenceTests(unittest.TestCase):
    def test_bounds_are_not_permission(self):
        t=SimpleNamespace(maps={1000:object()},is_valid_position=lambda p:0<=p.x<10 and 0<=p.y<10)
        self.assertEqual(target_status(t,[0,0,0]),"ZERO_SENTINEL_HELD")
        self.assertEqual(target_status(t,[147,1,1]),"AMBIGUOUS_FLOOR_147_HELD")
        self.assertEqual(target_status(t,[555,1,1]),"OUTSIDE_CANONICAL_MAPS")
        self.assertEqual(target_status(t,[1000,10,1]),"OUTSIDE_MAP_BOUNDS")
        self.assertEqual(target_status(t,[1000,-1,1]),"OUTSIDE_MAP_BOUNDS")
        self.assertEqual(target_status(t,[1000,2,3]),"COORDINATE_IN_BOUNDS_ONLY")
        with self.assertRaises(ValueError):target_status(t,[1000,True,3])
    def test_window_does_not_claim_free_passage(self):
        row=dict(indexed=True,sections=[dict(number=1,marker="PLAIN",conditions=(),fields=("FREE","WARP"),targets=[((1000,2,3),"COORDINATE_IN_BOUNDS_ONLY")],source_has_money=False)])
        s=warp_text(row)
        self.assertIn("不代表无条件",s)
        self.assertIn("通行未证",s)
        self.assertIn("不执行此窗口的传送",s)
        self.assertNotEqual(warp_tag(("a",0)),warp_tag(("a",1)))
        row["paid_return_site"]=(1,8)
        self.assertIn("300石币",warp_text(row))
        self.assertNotIn("不执行此窗口的传送",warp_text(row))
    def test_level_gate_requires_original_predicate(self):
        from tools.stoneage_character_npc_warp_reference import level_quote,dispatch_level
        from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState
        from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
        row=dict(floor=100,x=2,y=3,level_route=dict(target=(11101,33,29),operator=">",operand=10,maxlevel=140))
        def session(n):
            return LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(100,2,4),
                PersistentPlayerState(character=PlayerState(dict(level=n,gold=7))),frozenset({"existing"}))
        self.assertEqual(level_quote(session(10),row),"LEVEL_DENIED")
        self.assertEqual(level_quote(session(True),row),"UNKNOWN_LEVEL")
        self.assertEqual(level_quote(session(0),row),"UNKNOWN_LEVEL")
        self.assertEqual(level_quote(session(141),row),"UNKNOWN_LEVEL")
        full=dict(row,level_route=dict(row["level_route"],operand=0))
        self.assertTrue(all(level_quote(session(n),full)=="AVAILABLE" for n in range(1,141)))
        self.assertEqual(level_quote(session(0),full),"UNKNOWN_LEVEL")
        s=session(11)
        reads=[]
        facade=SimpleNamespace(read_viewport=lambda state,**kwargs:reads.append(state.player_position))
        self.assertEqual(dispatch_level(facade,s,row,confirmed=False),(s,"CANCELLED"))
        updated,why=dispatch_level(facade,s,row,confirmed=True)
        self.assertEqual(why,"REFERENCE_COMPLETE")
        self.assertEqual(reads,[s.player_position,MapPosition(11101,33,29)])
        self.assertEqual(updated.player_state,s.player_state)
        self.assertEqual(updated.world_flags,s.world_flags)
    def test_negative_level_gate_boundary_has_no_fee(self):
        from tools.stoneage_character_npc_warp_reference import level_quote,dispatch_level
        from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState
        from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
        row=dict(floor=10202,x=31,y=13,level_route=dict(target=(10204,2,6),operator=">",operand=29,
                 maxlevel=160,source_kind="EXACT_10202_NEGATIVE_FREE_REFERENCE"))
        def session(n):
            return LocalRuntimeSessionState("fixture","recovered25",1,MapPosition(10202,31,14),
                PersistentPlayerState(character=PlayerState(dict(level=n,gold=0))),frozenset({"existing"}))
        s=session(29);reads=[]
        facade=SimpleNamespace(read_viewport=lambda state,**kwargs:reads.append(state.player_position))
        self.assertEqual(dispatch_level(facade,s,row,confirmed=True),(s,"LEVEL_DENIED"))
        self.assertEqual(reads,[])
        s=session(30)
        updated,why=dispatch_level(facade,s,row,confirmed=True)
        self.assertEqual(why,"REFERENCE_COMPLETE")
        self.assertEqual(updated.player_position,MapPosition(10204,2,6))
        self.assertEqual(updated.player_state,s.player_state)
        self.assertEqual(updated.world_flags,s.world_flags)
        self.assertEqual(level_quote(session(160),row),"AVAILABLE")
    def test_exact_1020_ordinal_correction(self):
        from tools.stoneage_character_npc_warp_reference import corrected_create_key
        row=dict(source_create_path="genout/shop_m.create",source_create_brace_ordinal=16,
                 source_create_sha256="d540e9a1354a0f82839cd30ab315a6dee4a3b0299744a0f63ae5ee461c5b587b",
                 original_source_script_path="genout/wpm_1020_18_12",
                 original_source_script_sha256="3dcfe2a47b183b1a57187864950fff5580ed214607bc737fe957315782f37dc2",
                 floor_id=1020,graphic_alias_numeric=16065)
        self.assertEqual(corrected_create_key(row),("genout/shop_m.create",15))
        self.assertEqual(row["source_create_brace_ordinal"],16)
        for field in ("source_create_sha256","original_source_script_path","original_source_script_sha256","floor_id","graphic_alias_numeric"):
            with self.assertRaises(ValueError):
                corrected_create_key(dict(row,**{field:"invalid"}))
        self.assertEqual(corrected_create_key(dict(row,source_create_brace_ordinal=17)),
                         ("genout/shop_m.create",17))
    def test_held_simple_literals_do_not_imply_execution(self):
        from tools.stoneage_character_npc_warp_reference import simple_literal_reference
        a=simple_literal_reference({b"free":[b"LV>29"],b"money":[b"-1"]},10202,160)
        self.assertEqual((a["allowed_level_count"],a["denied_level_count"]),(131,29))
        self.assertEqual(a["money_literal"],-1)
        self.assertEqual(a["money_shape"],"NEGATIVE_SENTINEL_HELD")
        for bad in (b"LV>29x",b"LV>29|ITEM=1",b"LV>=29"):
            b=simple_literal_reference({b"free":[bad],b"money":[b"LV*10"]},1020,160)
            self.assertEqual(b["free_shape"],"UNRESOLVED")
            self.assertEqual(b["money_level_multiplier"],10)
        dup=simple_literal_reference({b"free":[b"LV>0",b"LV>1"],b"money":[b"1",b"2"]},100,160)
        self.assertEqual(dup["free_shape"],"UNRESOLVED")
        self.assertNotIn("money_literal",dup)
        empty=simple_literal_reference({b"free":[b""],b"money":[b"1"]},117,160)
        self.assertEqual(empty["free_shape"],"EMPTY_LITERAL_NOT_UNCONDITIONAL")
        self.assertEqual(empty["money_shape"],"FLOOR117_SPECIAL_WALLET_HELD")
        row=dict(indexed=True,sections=[],held_simple_literal=a)
        text=warp_text(row)
        self.assertIn("LV > 29",text)
        self.assertIn("非实际扣费",text)
        self.assertIn("不执行此窗口的传送",text)
        self.assertNotIn("另有已验",text)
    def test_money_shapes_are_not_admission(self):
        from tools.stoneage_character_npc_warp_reference import classify_money_literal
        for fields,floor,expected in (
            ({},100,"ABSENT"),({b"money":[b"-1"]},100,"NEGATIVE_SENTINEL_HELD"),
            ({b"money":[b"1"]},117,"FLOOR117_SPECIAL_WALLET_HELD"),
            ({b"money":[b"LV*10"]},1020,"LEVEL_MULTIPLIER_HELD"),
            ({b"money":[b"300"]},40,"UNSIGNED_LITERAL_REFERENCE"),
            ({b"money":[b"300",b"300"]},40,"DUPLICATE_HELD"),
            ({b"money":[b"unknown"]},40,"OTHER_MONEY_GRAMMAR_HELD"),
        ):
            self.assertEqual(classify_money_literal(fields,floor),expected)
if __name__=="__main__":unittest.main()
