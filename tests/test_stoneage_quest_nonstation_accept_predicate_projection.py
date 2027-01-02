import unittest

from tools import stoneage_quest_nonstation_accept_predicate_projection as audit
from tools.stoneage_quest_request_probe import digest


class NonstationAcceptPredicateProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.by_index = {}
        for row in cls.rows:
            self_rows = cls.by_index.setdefault(row["opening_index"], [])
            self_rows.append(row)

    def test_projection_candidates_are_pinned_and_unresolved(self):
        self.assertEqual(self.doc["summary"]["opening_indices"], [8, 10, 12, 47, 58])
        self.assertEqual(self.doc["summary"]["distinct_openings"], 5)
        self.assertEqual(self.doc["summary"]["direct_reply_witnesses"], 0)
        self.assertEqual(self.doc["summary"]["service_returns"], 0)
        self.assertEqual(self.doc["summary"]["task_completions"], 0)
        for row in self.rows:
            self.assertEqual(row["classification"], "predicate_projection_equivalent_candidate")
            self.assertFalse(row["direct_reply_witness"])
            self.assertTrue(row["same_selected_branch_and_header"])
            self.assertTrue(set(row["changed_predicate_variables"]).isdisjoint(
                row["accept_predicate_variables"]))

    def test_each_candidate_uses_source_bound_predicate_groups(self):
        expected = {
            8: ("giiru/event/garunaev3", "NOWEV"),
            10: ("giiru/event/garunaev6", "NOWEV"),
            12: ("giiru/event/giruev2_2", "NOWEV"),
            47: ("sainasu/event/event02_1", "NOWEV"),
            58: ("sainasu/event/genou_1", "LV"),
        }
        for index, (path, required_predicate) in expected.items():
            rows = self.by_index[index]
            self.assertTrue(rows)
            for row in rows:
                self.assertEqual(row["script"], path)
                self.assertIn(required_predicate, row["accept_predicate_variables"])
                self.assertTrue(row["accept_condition_groups"])
                self.assertTrue(row["source_file_sha256"])
                self.assertTrue(row["accept_section_sha256"])
                self.assertTrue(row["accept_condition_sha256"])

    def test_known_non_equivalent_nearest_examples_are_excluded(self):
        indices = {row["opening_index"] for row in self.rows}
        self.assertNotIn(24, indices)  # ITEM differences are in the ACCEPT predicate.
        self.assertNotIn(57, indices)  # LV is in the ACCEPT predicate.
        self.assertFalse(self.doc["limits"]["predicate_projection_is_direct_reply"])
        self.assertFalse(self.doc["limits"]["service_return_proven"])
        self.assertFalse(self.doc["limits"]["player_save_read_or_write"])

    def test_document_digest(self):
        body = {key: value for key, value in self.doc.items() if key != "sha256"}
        self.assertEqual(self.doc["sha256"], digest(body))


if __name__ == "__main__":
    unittest.main()
