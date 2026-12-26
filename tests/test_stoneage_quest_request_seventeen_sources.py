from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_seventeen_sources as source


class SeventeenSources(unittest.TestCase):
    def test_reverse_variant_order_and_gate(self):
        result = source.report()
        self.assertEqual([(r["item"], r["floor"], r["group"], r["variant"], r["template"])
                          for r in result["links"]], [(2457, 20804, 404, 562, 527),
                                                     (2458, 20805, 405, 560, 526),
                                                     (2459, 20806, 406, 559, 525)])
        self.assertEqual(result["gate"]["source"], [20807, 11, 37])
        self.assertEqual(result["gate"]["free_operands"], [2457, 2458, 2459])
        self.assertEqual((result["stock_lists"], result["stock_occurrences"]), (224, 2385))
        self.assertEqual((result["configured_value"], result["alternate_value"]), (800, 80))
        self.assertEqual({r["appearing_item"] for r in result["links"]}, {2505})
        self.assertFalse(any(result["limits"].values()))

    def test_wrong_column_and_duplicate_id_rejected(self):
        rows = [[b"1", b"404"], [b"2", b"405"]]
        source._unique(rows, 1, (404, 405))
        for case in (rows + [rows[0]], rows[:1], [r[::-1] for r in rows]):
            with self.assertRaises(ValueError):
                source._unique(case, 1, (404, 405))

    def test_duplicate_or_moved_gate_rejected(self):
        doc = source.read(source.NPC)
        key = ["genout/20800npc.create", 0]
        record, = [r for r in doc["create_rows"] if r[:2] == key]
        moved = deepcopy(record)
        moved[7] = [11, 36, 11, 36]
        with self.assertRaises(ValueError):
            source._gate(dict(create_rows=[moved]))
        other = deepcopy(record)
        other[1] = 123
        with self.assertRaises(ValueError):
            source._gate(dict(create_rows=[record, other]))

    def test_cannot_promote_gate_or_swap_items_in_projection(self):
        rows = source._links()
        rows[0]["item"], rows[2]["item"] = rows[2]["item"], rows[0]["item"]
        with patch.object(source, "_links", return_value=rows), self.assertRaises(ValueError):
            source.report()


if __name__ == "__main__":
    unittest.main()
