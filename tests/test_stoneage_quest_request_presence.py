"""The occupied route model does not establish a live NPC at the crossing."""
from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_request_presence as presence


class PresenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guard = presence.crossing.source_scope()
        cls.home = presence.hometown.source_scope()
        cls.receipts = {k.lower(): presence.birth._receipt(k) for k in presence.birth.RECEIPTS}
        cls.report = presence.source_scope()

    def test_one_candidate_and_no_passage_decision(self):
        doc = self.report
        self.assertEqual(json.loads(json.dumps(doc)), doc)
        self.assertEqual(doc["source"], [100, 472, 297])
        self.assertEqual(doc["birth_rect"], [472, 297, 472, 297])
        self.assertEqual(doc["move_rect_projection"], [-30, -30, 70, 70])
        self.assertEqual(doc["visual_status"], "QUALIFIED_TEMPORARY_ADDITION")
        self.assertEqual(doc["summary"]["approach_end"], [100, 472, 298])
        for field in ("live_presence", "passage"):
            self.assertEqual(doc["summary"][field], "UNVERIFIED")
        self.assertFalse(any(doc["limits"].values()))

    def test_gate_cases_do_not_supply_a_missing_delay(self):
        doc = self.report
        self.assertEqual((doc["create_time"], doc["argument_equals_time"]), ("MISSING", 60))
        self.assertIsNone(doc["delay_ms"])
        gate = doc["gate"]
        self.assertTrue(gate["synthetic_records"])
        self.assertEqual((gate["cases"], len(gate["allowed"]), gate["rejected"]), (28, 10, 18))

    def test_controls_are_scoped_to_the_pinned_receipts(self):
        doc = self.report
        summary = doc["summary"]
        self.assertEqual((summary["held_enemies"], summary["local_missing_time"],
                          summary["local_temporary_references"]), (28, 4, 2))
        self.assertEqual([(r["point"], r["paired_in_receipts"]) for r in doc["controls"]],
                         [([344, 355], True), ([344, 356], False), ([344, 357], False)])

    def test_reject_changed_geometry_time_trial_or_argument(self):
        for receipt, changes in (
            ("source", dict(time_value=0)), ("source", dict(retained_time_projection=60)),
            ("source", dict(birth_rect=[472, 298] * 2)), ("source", dict(move_rect=None)),
            ("source", dict(population_cap=2)), ("reuse", dict(status="REUSED_EXISTING_SEED")),
            ("interactions", dict(argument_sha256="different")),
            ("interactions", dict(callback_execution_verified=True)),
        ):
            with self.subTest(receipt=receipt, changes=changes), self.assertRaises(ValueError):
                docs = deepcopy(self.receipts)
                rows = docs[receipt]["source_rows" if receipt == "source" else "rows"]
                presence.birth._row(rows, presence.crossing.CREATE).update(changes)
                presence._collect(self.guard, self.home, **docs)

    def test_reject_missing_or_duplicated_control(self):
        for copies in (0, 2):
            docs = deepcopy(self.receipts)
            rows = docs["source"]["source_rows"]
            control = presence.birth._row(rows, ("100/sb_dpd.create", 2))
            rows.remove(control)
            rows.extend([control] * copies)
            with self.subTest(copies=copies), self.assertRaises(ValueError):
                presence._collect(self.guard, self.home, **docs)

    def test_reject_runtime_claim_or_advanced_endpoint(self):
        for receipt, field in (("default", "native_default_proven"), ("reuse", "native_generation_verified"),
                               ("reuse", "production_admissions"), ("interactions", "new_live_interactions")):
            docs = deepcopy(self.receipts)
            docs[receipt][field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                presence._collect(self.guard, self.home, **docs)
        home = deepcopy(self.home)
        home["summary"]["neighbor"] = self.guard["source"]
        with self.assertRaisesRegex(ValueError, "crossing boundary"):
            presence._collect(self.guard, home, **self.receipts)


if __name__ == "__main__":
    unittest.main()
