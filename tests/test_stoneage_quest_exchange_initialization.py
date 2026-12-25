"""Public evidence only. Do not require a source archive or an emulator."""
import json
import unittest

from tools.stoneage_quest_exchange_initialization import (
    BOUNDARIES, SCHEMA, SHARD, audit, check_columns, read, reconcile,
)


class ExchangeInitialization(unittest.TestCase):
    def setUp(self):
        self.receipt = json.loads(read(BOUNDARIES))
        self.shard = json.loads(read(SHARD))

    def test_requests_by_template_exclude_controls_and_second_field_pass(self):
        result = audit()
        items = result["items"]
        self.assertEqual({i for i, r in items.items() if r["role"] == "input"},
                         {2446, 2469, 2470, 2471, 2590, 2591})
        self.assertEqual({i: (r["requests"], r["stub_insertions"])
                          for i, r in items.items() if r["role"] == "output"},
                         {2449: (6, 6), 2472: (21, 18), 2473: (21, 18),
                          2474: (21, 18), 2592: (390, 342)})
        self.assertEqual((result["raw_type"], result["raw_level"]), (16, 0))
        self.assertEqual(result["blank_columns_one_based"], [7, 25, 26])
        self.assertIn("native_factory_defaults", result["unresolved"])
        self.assertIn("field_8_table_mapping", result["unresolved"])
        self.assertIn("stack_limit", result["unresolved"])

    def test_configured_rows_never_borrow_alternate_fields(self):
        row = next(r for r in self.shard["rows"] if r[0] == 2592)
        row[2], row[4], row[5:8] = None, None, ["", "", ""]
        self.assertEqual(reconcile(self.receipt, self.shard), audit())
        row[2], row[1] = row[1], None
        with self.assertRaisesRegex(ValueError, "item identity"):
            reconcile(self.receipt, self.shard)

    def test_same_alias_cannot_replace_exact_row(self):
        rows = {r[0]: r for r in self.shard["rows"]}
        self.assertEqual(rows[2472][3], rows[2592][3])
        rows[2472][1] = rows[2592][1]
        with self.assertRaisesRegex(ValueError, "item identity"):
            reconcile(self.receipt, self.shard)

    def test_column_counts_and_blank_zero_distinction(self):
        inputs = self.receipt["inputs"]
        row = next(r for r in inputs["table"]["items"] if r["id"] == 2446)
        row["campile"] = 0
        with self.assertRaisesRegex(ValueError, "template"):
            reconcile(self.receipt, self.shard)
        inputs["table"]["physical_counts"]["campile"]["blank"] -= 2
        with self.assertRaisesRegex(ValueError, "column counts"):
            check_columns(inputs, read(SCHEMA))

    def test_mixed_reward_or_claimed_execution_is_rejected(self):
        script = next(s for s in self.receipt["inputs"]["files"] if s["focus"] == "17")
        script["sections"][0]["GetItem"][0][0] = 2449
        with self.assertRaisesRegex(ValueError, "roles"):
            reconcile(self.receipt, self.shard)
        self.receipt["limits"]["item_factory"] = True
        with self.assertRaisesRegex(ValueError, "runtime inference"):
            reconcile(self.receipt, self.shard)


if __name__ == "__main__":
    unittest.main()
