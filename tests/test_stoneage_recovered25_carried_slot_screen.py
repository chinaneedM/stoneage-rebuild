"""Synthetic controls; no historical executable in Git."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.stoneage_recovered25_carried_slot_screen import screen, summarize
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

FIXTURE = """
0049c7c0 <_NPC_SetNewItem>:
  49c7c0: mov ebx,0x5
  49c7c5: call 475000 <_CHAR_getItemIndex>
  49c7ca: cmp ebx,0x14
  49c7cd: jl 49c7c5 <_NPC_SetNewItem+0x5>
  49c7cf: ret
00475d50 <_CHAR_addItemSpecificItemIndex>:
  475d50: call 475100 <_CHAR_findEmptyItemBox>
  475d55: ret
00475100 <_CHAR_findEmptyItemBox>:
  475100: mov eax,0x5
  475105: ret
"""


class ScreenTest(unittest.TestCase):
    def test_candidates_do_not_assert_capacity(self):
        report = summarize(parse_disassembly(FIXTURE))
        self.assertIsNone(report["carried_capacity"])
        self.assertIsNone(report["physical_first_slot"])
        self.assertFalse(report["allocation_replayed"])
        shop = report["functions"]["_NPC_SetNewItem"]
        self.assertEqual(shop["small_immediate_operands"][0][-1], 5)
        self.assertEqual(shop["small_immediate_operands"][1][-1], 20)
        self.assertTrue(shop["branches"][0][-1])
        self.assertEqual(shop["direct_calls"][0][-1], "_CHAR_getItemIndex")
        self.assertEqual(report["functions"]["_CheckCharMaxItem"]["status"], "SYMBOL_NOT_FOUND")

    def test_reject_duplicate_and_wrong_entry(self):
        functions = parse_disassembly(FIXTURE)
        with self.assertRaises(ValueError):
            summarize(functions + [functions[0]])
        functions[0]["va"] += 1
        with self.assertRaises(ValueError):
            summarize(functions)
        with self.assertRaises(ValueError):
            summarize([])

    def test_sale_cap_candidates_are_not_authorization(self):
        from tools.stoneage_recovered25_carried_slot_screen import sale_cap_candidates
        result=sale_cap_candidates(parse_disassembly("""
00490000 <_NPC_SellNewItem>:
  490000: cmp eax,0x186a0
  490005: jge 490010
  490010: ret
"""))
        self.assertEqual(result["candidate_count"],1)
        self.assertEqual(result["windows"][0]["operand"],100000)
        self.assertIsNone(result["verified_cap"])

    def test_sale_trace_separates_max_gold_from_add_gold(self):
        from tools.stoneage_recovered25_carried_slot_screen import sale_cap_trace
        result=sale_cap_trace(parse_disassembly("""
00490000 <_NPC_SellNewItem>:
  490000: call 490100 <_CHAR_getMaxHaveGold>
  490005: cmp ebx,eax
  490007: jge 490020
  490020: ret
00490100 <_CHAR_getMaxHaveGold>:
  490100: mov eax,0x186a0
  490105: ret
00490200 <__CHAR_AddGold>:
  490200: cmp eax,0x2faf080
  490205: ret
"""))
        self.assertEqual(result["matched_functions"],2)
        self.assertEqual(result["functions"][1]["small_function_trace"][0][0],"0x490100")
        self.assertIsNone(result["verified_cap"])

    def test_equipment_trace_is_bounded_and_not_authorization(self):
        from tools.stoneage_recovered25_carried_slot_screen import equipment_trace
        functions=parse_disassembly("""
00470000 <_ITEM_getEquipPlace>:
  470000: call 470100 <__ITEM_getInt>
  470005: cmp eax,0x4
  470008: ret
00470100 <_CHAR_moveEquipItem>:
  470100: call 470200 <_CHAR_complianceParameter>
  470105: ret
00470200 <_CHAR_complianceParameter>:
  470200: ret
""")
        out=equipment_trace(functions)
        self.assertEqual(out["functions"]["ITEM_getEquipPlace"]["focused_call_count"],1)
        self.assertEqual(out["functions"]["CHAR_moveEquipItem"]["direct_call_count"],1)
        self.assertEqual(out["functions"]["CHAR_ItemUse"]["status"],"SYMBOL_NOT_FOUND")
        for key in ("equip_place_verified","eligibility_verified",
                    "parameter_recompute_verified","native_mutation_replayed"):
            self.assertFalse(out[key])
        with self.assertRaises(ValueError):
            equipment_trace(functions+[functions[0]])

    def test_parameter_trace_keeps_late_item_calls(self):
        from tools.stoneage_recovered25_carried_slot_screen import equipment_parameter_trace
        prefix="00470000 <_CHAR_complianceParameter>:\n"
        body="\n".join(f"  {0x470000+i*5:x}: call 470f00 <__CHAR_setWorkInt>" for i in range(40))
        tail="\n  4700c8: call 471000 <_ITEM_equipEffect>\n  4700cd: ret"
        out=equipment_parameter_trace(parse_disassembly(prefix+body+tail))
        self.assertEqual(out["functions"]["CHAR_complianceParameter"]["item_related_call_count"],1)
        self.assertEqual(out["functions"]["ITEM_equipEffect"]["status"],"SYMBOL_NOT_FOUND")
        self.assertFalse(out["effective_stats_verified"])

    def test_wrong_binary_never_disassembled(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "wrong.exe"
            p.write_bytes(b"MZ")
            with patch("subprocess.check_output") as run:
                with self.assertRaisesRegex(ValueError, "identity"):
                    screen(p)
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
