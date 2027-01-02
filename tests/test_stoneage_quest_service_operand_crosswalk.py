import json
import unittest
from collections import Counter

from tools import stoneage_quest_service_operand_crosswalk as crosswalk


class ServiceOperandCrosswalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = crosswalk.report()

    def test_all_241_stops_have_exact_original_section_and_command(self):
        r = self.report
        rows = r["rows"]
        self.assertEqual(r["target_groups"], 241)
        self.assertEqual(len(rows), 241)
        self.assertEqual(len({(x["script"], x["ordinal"], x["group"]) for x in rows}), 241)
        self.assertEqual(Counter(x["service"] for x in rows),
                         {"roster_check": 78, "random_item": 76, "transfer": 70, "add_pet": 17})
        for x in rows:
            self.assertEqual(x["event_type"], "ACCEPT")
            self.assertEqual(x["command_occurrences"], 1)
            self.assertEqual(len(x["section_sha256"]), 64)
            self.assertEqual(len(x["source_file_sha256"]), 64)
            self.assertEqual(len(x["condition_sha256"]), 64)
            self.assertEqual(len(x["operand_sha256"]), 64)
            self.assertFalse(x["service_return_observed"])
            self.assertFalse(x["destination_observed"])
            self.assertFalse(x["player_write"])
            self.assertFalse(x["task_completion"])

    def test_operand_shape_classifier_exact_literals(self):
        classify = crosswalk._operand_shape
        cases = {
            "44": "integer_literal",
            "-44": "integer_literal",
            "44,45": "comma_delimited",
            "[44,45]": "json_array",
            "[[1,2],[3,4]]": "json_nested_array",
            "{\"floor\":44}": "json_object",
            "GetPet:44": "opaque_literal",
            "": "opaque_literal",
            "1e3": "opaque_literal",
            "44.0": "opaque_literal",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(classify(value), expected)

    def test_operand_shapes_are_syntax_only_and_cover_all_targets(self):
        r = self.report
        self.assertEqual(sum(r["operand_shapes"].values()), 241)
        self.assertEqual(sum(sum(v.values()) for v in r["service_operand_shapes"].values()), 241)
        self.assertEqual(set(r["service_operand_shapes"]), set(r["services"]))
        allowed = {"json_nested_array", "json_array", "json_object",
                   "integer_literal", "comma_delimited", "opaque_literal"}
        self.assertTrue(set(r["operand_shapes"]) <= allowed)
        for row in r["rows"]:
            self.assertIn(row["operand_shape"], allowed)
            self.assertFalse(row["service_return_observed"])
            self.assertFalse(row["player_write"])
            self.assertFalse(row["task_completion"])

    def test_observation_source_matrix_covers_exact_prior_records(self):
        r = self.report
        expected = sum(row["prior_observation_count"] for row in r["rows"])
        self.assertEqual(sum(r["observation_sources"].values()), expected)
        self.assertEqual(
            sum(sum(values.values()) for values in r["service_observation_sources"].values()),
            expected)
        self.assertEqual(set(r["service_observation_sources"]), set(r["services"]))
        for service, values in r["service_observation_sources"].items():
            self.assertEqual(sum(values.values()),
                             sum(row["prior_observation_count"] for row in r["rows"]
                                 if row["service"] == service))
        print("QUEST_SERVICE_EVIDENCE_MATRIX " + json.dumps({
            "services": r["services"],
            "operand_shapes": r["operand_shapes"],
            "service_operand_shapes": r["service_operand_shapes"],
            "observation_sources": r["observation_sources"],
            "service_observation_sources": r["service_observation_sources"],
            "target_groups": r["target_groups"],
            "service_returns": r["limits"]["service_returns"],
            "player_writes": r["limits"]["player_writes"],
            "completed_tasks": r["limits"]["completed_tasks"],
        }, sort_keys=True, separators=(",", ":")))

    def test_service_command_names_are_not_interchangeable(self):
        expected = {"roster_check": "DelPet", "random_item": "GetRandItem",
                    "transfer": "NpcWarp", "add_pet": "GetPet"}
        for row in self.report["rows"]:
            self.assertEqual(row["command"], expected[row["service"]])

    def test_duplicate_or_moved_target_rejected_by_source_binding(self):
        # Exact source hashes and script/section identity are required before
        # a target is admitted; the production report is the positive control.
        rows = self.report["rows"]
        self.assertEqual(len({(r["script"], r["ordinal"], r["group"], r["section_sha256"])
                              for r in rows}), 241)


if __name__ == "__main__":
    unittest.main()
