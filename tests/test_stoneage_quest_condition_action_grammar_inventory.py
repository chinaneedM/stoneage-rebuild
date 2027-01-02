import json
import unittest
from collections import Counter

from tools import stoneage_quest_condition_action_grammar_inventory as inventory


class QuestConditionActionGrammarInventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = inventory.report()

    def test_exact_source_catalogue_and_event_denominators(self):
        source = self.report["source"]
        self.assertEqual(source["scripts"], 295)
        self.assertEqual(source["sections"], 1349)
        self.assertEqual(source["event_types"],
                         {"REQUEST": 81, "ACCEPT": 494, "MESSAGE": 769, "CLEAN": 5})
        self.assertEqual(len(self.report["condition_rows"]), 1349)
        self.assertEqual(source["condition_sections"], len(set(
            (row["script"], row["ordinal"]) for row in self.report["condition_rows"]
            if row["family"] is not None)))
        self.assertEqual(len({(r["script"], r["ordinal"]) for r in self.report["condition_rows"]}), 1349)

    def test_condition_grammar_is_complete_as_an_inventory_and_never_evaluates_truth(self):
        r = self.report
        self.assertEqual(sum(r["condition_summary"]["status"].values()), 1349)
        self.assertEqual(sum(sum(v.values()) for v in r["condition_summary"]["by_event_type"].values()), 1349)
        self.assertGreater(r["condition_summary"]["status"].get("supported_atom", 0), 0)
        self.assertGreater(r["condition_summary"]["status"].get("supported_and", 0), 0)
        self.assertGreater(r["condition_summary"]["status"].get("supported_or", 0), 0)
        self.assertEqual(r["condition_summary"]["unsupported_sections"],
                         len(r["unsupported_condition_examples"]))
        self.assertTrue(r["limits"]["condition_parse_is_syntax_only"])
        self.assertFalse(r["limits"]["predicate_truth_evaluated"])
        allowed_fields = {"ITEM", "LV", "ENDEV", "NOWEV", "SP", "PET"}
        allowed_ops = {"=", "!=", "<", ">", "<=", ">="}
        self.assertTrue(set(r["condition_summary"]["fields"]) <= allowed_fields)
        self.assertTrue(set(r["condition_summary"]["operators"]) <= allowed_ops)

    def test_action_command_inventory_preserves_source_counts_and_unparsed_cases(self):
        r = self.report
        self.assertTrue(r["action_summary"]["command_occurrences"])
        self.assertEqual(
            sum(row["expected_occurrences"] for row in r["action_rows"]),
            sum(r["action_summary"]["command_occurrences"].values()))
        self.assertEqual(len({(x["script"], x["ordinal"], x["command"]) for x in r["action_rows"]}),
                         len(r["action_rows"]))
        self.assertEqual(r["action_summary"]["unparsed_or_cardinality_mismatch"],
                         len(r["action_unparsed_examples"]))
        allowed = {"empty", "integer", "integer_quantity", "integer_list",
                   "integer_quantity_list", "floor_coordinate_list",
                   "comma_delimited_opaque", "conjunctive_opaque",
                   "range_or_hyphenated_opaque", "opaque", "non_text"}
        for row in r["action_rows"]:
            self.assertIn(row["status"], {"operand_found", "operand_missing",
                                          "missing_detail", "unsupported_source_schema"})
            self.assertTrue(set(row["operand_shapes"]) <= allowed)

    def test_condition_and_operand_parsers_are_syntax_only(self):
        parsed = inventory._parse_condition("LV>0&ITEM=2414,NOWEV=23&PET>14-74*2")
        self.assertEqual(parsed["status"], "supported_or")
        self.assertEqual(len(parsed["groups"]), 2)
        self.assertEqual(parsed["fields"], {"LV": 1, "ITEM": 1, "NOWEV": 1, "PET": 1})
        self.assertEqual(inventory._parse_condition("LV>0&UNKNOWN=2")["status"], "unsupported")
        shapes = {
            "44": "integer",
            "44*2": "integer_quantity",
            "44,45": "integer_list",
            "44*2,45*3": "integer_quantity_list",
            "1000.12.34,1001.15.16": "floor_coordinate_list",
            "ITEM=44&LV>0": "conjunctive_opaque",
            "GetPet:44": "opaque",
        }
        for value, expected in shapes.items():
            with self.subTest(value=value):
                self.assertEqual(inventory._operand_shape(value), expected)

    def test_no_runtime_or_player_state_claims(self):
        limits = self.report["limits"]
        self.assertFalse(limits["npc_dispatch_or_interaction_proven"])
        self.assertEqual(limits["service_returns_proven"], 0)
        self.assertEqual(limits["player_state_writes_proven"], 0)
        self.assertEqual(limits["save_reload_proven"], 0)
        self.assertEqual(limits["task_completion_proven"], 0)
        self.assertFalse(limits["player_save_read_or_write"])
        self.assertFalse(limits["gameplay_enabled"])
        serialized = json.dumps(self.report, ensure_ascii=False)
        self.assertNotIn("raw_condition", serialized)
        self.assertNotIn("raw_operand", serialized)


if __name__ == "__main__":
    unittest.main()
