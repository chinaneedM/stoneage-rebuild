import unittest
from tools.stoneage_recovered25_shop_price_binary_screen import (
    locate_literals, parse_disassembly, reference_windows, screen, trace_price_functions, trace_charge_helpers,
)


class ShopPriceBinaryScreen(unittest.TestCase):
    def test_full_string_and_exact_operand_only(self):
        raw = b"\0buy_rate\0xbuy_rate\0ItemList\0"
        rows = [(".rdata", 0x1000, len(raw), 0, 0)]
        literals = locate_literals(raw, 0x400000, rows)
        self.assertEqual([x["va"] for x in literals["buy_rate"]], [0x401001])
        functions = parse_disassembly(
            "00402000 <_NPC_ItemShopInit>:\n"
            "  402000: push 0x401001\n"
            "  402005: push 0x4010010\n"
            "  40200a: call 403000 <_getArg>\n"
            "00403000 <_getArg>:\n"
            "  403000: ret\n")
        refs = reference_windows(functions, literals)
        self.assertEqual(refs["buy_rate"]["count"], 1)
        self.assertEqual(refs["buy_rate"]["shop_count"], 1)
        self.assertEqual(refs["buy_rate"]["windows"][0]["reference_va"], 0x402000)
        self.assertEqual(refs["ItemList"]["count"], 0)

    def test_rejects_unpinned_executable(self):
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            screen(b"not the source", "")

    def test_trace_rejects_wrong_literal_or_missing_function(self):
        with self.assertRaisesRegex(ValueError, "literal identity drift"):
            trace_price_functions([], {"buy_rate": [{"va": 1}]})
        with self.assertRaisesRegex(ValueError, "missing or ambiguous"):
            trace_price_functions([], {"buy_rate": [{"va": 0x59d0d1}]})

    def test_charge_helper_requires_exact_symbols_and_entries(self):
        with self.assertRaisesRegex(ValueError, "identity drift"):
            trace_charge_helpers([])
        with self.assertRaisesRegex(ValueError, "identity drift"):
            trace_charge_helpers([{"symbol":"_NPC_ItemStrStr","va":0x49bed1,"instructions":[]}])
        functions = [
            {"symbol":"_NPC_ItemStrStr","va":0x49bed0,"instructions":[(0x49bed0,"fld1"),(0x49bed2,"ret")]},
            {"symbol":"_NPC_AddItemBuy","va":0x49c600,"instructions":[(0x49c600,"ret")]},
        ]
        traces = trace_charge_helpers(functions)
        self.assertEqual([t["entry_va"] for t in traces],[0x49bed0,0x49c600])
        self.assertEqual(traces[0]["floating_point_instruction_vas"],[0x49bed0])
        self.assertFalse(traces[1]["native_charge_execution_proven"])
