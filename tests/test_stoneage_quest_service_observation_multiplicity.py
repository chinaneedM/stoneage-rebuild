import unittest

from tools import stoneage_quest_service_observation_multiplicity as audit
from tools.stoneage_quest_request_probe import digest


class ServiceObservationMultiplicity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.summary = cls.doc["summary"]

    def test_all_241_stops_reconcile_to_246_preserved_observation_references(self):
        self.assertEqual(self.summary["service_stops"], 241)
        self.assertEqual(self.summary["observation_references"], 246)
        self.assertEqual(self.summary["extra_references"], 5)
        self.assertEqual(self.summary["service_counts"], {
            "add_pet": 17, "random_item": 76, "roster_check": 78, "transfer": 70})
        self.assertEqual(self.summary["source_counts"], {
            "alternative": 2, "minus": 77, "nonpairs": 6, "others": 5,
            "outcomes": 12, "response": 34, "rosters": 38,
            "supplements": 3, "transfer": 69})

    def test_multiplicity_is_explicit_and_not_flattened(self):
        multiplicity = self.summary["observation_multiplicity"]
        self.assertEqual(sum(int(n) * count for n, count in multiplicity.items()), 246)
        self.assertEqual(sum(multiplicity.values()), 241)
        self.assertGreater(self.summary["multi_observation_groups"], 0)
        self.assertEqual(self.summary["multi_observation_groups"],
                         len(self.doc["multi_observation_groups"]))
        self.assertEqual(self.summary["groups_with_repeated_source"],
                         len(self.doc["repeated_source_groups"]))
        self.assertEqual(self.summary["groups_with_repeated_trace"],
                         len(self.doc["repeated_trace_groups"]))

    def test_service_boundaries_remain_unresolved(self):
        self.assertEqual(self.summary["service_returns"], 0)
        self.assertEqual(self.summary["destinations"], 0)
        self.assertEqual(self.summary["player_writes"], 0)
        self.assertEqual(self.summary["completed_tasks"], 0)
        self.assertFalse(self.doc["limits"]["repeated_reference_is_independent_experiment"])
        self.assertFalse(self.doc["limits"]["source_metadata_is_service_return"])
        self.assertFalse(self.doc["limits"]["pre_service_inventory_callback_is_service_result"])
        self.assertFalse(self.doc["limits"]["later_public_source_is_current_handler"])
        self.assertFalse(self.doc["limits"]["player_write_proven"])
        self.assertFalse(self.doc["limits"]["task_completion_proven"])
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))

    def test_each_group_keeps_source_offsets_and_trace_hashes(self):
        self.assertEqual(len(self.doc["rows"]), 241)
        for row in self.doc["rows"]:
            self.assertGreaterEqual(row["observation_count"], 1)
            self.assertEqual(row["observation_count"], len(row["observations"]))
            for observation in row["observations"]:
                self.assertEqual(len(observation["trace_sha256"]), 64)
                self.assertIsInstance(observation["reference_index"], int)
                self.assertIn(observation["reference_field"], ("offset", "index"))
                self.assertIn(observation["reference_kind"], ("prior_offset", "current_index"))


if __name__ == "__main__":
    unittest.main()
