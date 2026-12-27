from copy import deepcopy
import unittest

from tools import stoneage_quest_request_pet_stops as audit


class PetStopEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = audit.decisions.report()["entries"]
        cls.blocks = audit.scope._scope(audit.frozen_catalogue())

    def test_sections_and_groups_are_different_counts(self):
        self.assertEqual(self.doc["summary"], dict(
            declared_sections=25, accept_calls=17, message_calls=4, guarded_sections=4, guarded_groups=5,
            scans=7, raw_trials=13, with_input=13, owners=17,
            declared_operations={"DelItem": 11, "EndSetFlg": 17, "GetItem": 6}, service_returns=0))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([m["index"] for m in self.doc["messages"]], [33, 34, 71, 72])
        self.assertTrue(all(m["stop"] == audit.decisions.PET for m in self.doc["messages"]))
        self.assertTrue(all(r["stop"] == audit.decisions.TEAM and r["roster"] for r in self.doc["guards"]))
        self.assertTrue(all(not r["roster"] and r["stop"] == audit.decisions.PET for r in self.doc["calls"]))

    def test_five_sites_share_input_reads_and_scans_but_not_ownership(self):
        collisions = self.doc["collisions"]
        self.assertEqual(collisions["scans"]["shared"], [[13, 14, 15, 16, 17, 26, 42], [27, 51], [43, 44, 45, 47]])
        for label in ("raw_trials", "with_input"):
            self.assertEqual(collisions[label]["shared"], [list(range(13, 18))])
        self.assertEqual(collisions["owners"]["shared"], [])
        same = [r for r in self.doc["calls"] if r["number"] == 31]
        self.assertEqual(len({r["section"] for r in same}), 5)
        self.assertEqual(len({r["script"] for r in same}), 5)

    def test_six_number_of_items_is_not_the_complete_input(self):
        six = self.doc["six"]
        self.assertEqual([r["index"] for r in six["offers"]], [27, 26, 26])
        self.assertEqual([r["different"] for r in six["offers"]], [[], [], ["slots"]])
        self.assertEqual(six["accepted"], [[[5, 2427]], [6], [1], 1, 20])
        self.assertEqual(six["carried"], [[[5, 2427], [6, 2414], [7, 2414]], [6], [1], 1, 20])
        self.assertEqual(six["different"], ["slots", "completed"])
        self.assertEqual(six["matching_scan_columns"], [13, 14, 15, 16, 17, 26, 42])
        for trial in six["retries"]:
            second = trial["fault"].startswith("next_")
            self.assertEqual(trial["partial"][0], six["carried"][0][:2 if second else 1])
            self.assertEqual(trial["first"], [6] if second else [])
            self.assertEqual(trial["retry"], [7] if second else [6, 7])

    def test_other_carried_contacts_have_distinct_predecessors(self):
        self.assertEqual([(r["case"], r["index"], r["different"]) for r in self.doc["comparisons"]],
                         [("44-0", 47, []), ("44-14", 47, ["slots"]), ("63", 41, []), ("64", 42, ["completed"])])
        self.assertEqual(self.doc["comparisons"][1]["before"][0][-1], [19, 2753])
        self.assertEqual(self.doc["comparisons"][-1]["before"][2], [63])

    def test_no_renumbered_group_and_no_service_effect(self):
        wrong = deepcopy(self.rows)
        wrong[13], wrong[14] = wrong[14], wrong[13]
        with self.assertRaises(ValueError):
            list(audit._accepts(wrong, self.blocks))
        for pos in (13, 26, 27, 46, 60):
            altered = list(self.rows)
            altered[pos] = dict(self.rows[pos], award=True)
            with self.subTest(index=pos), self.assertRaises(ValueError):
                list(audit._accepts(altered, self.blocks))

    def test_same_prompt_cannot_substitute_a_different_site_or_group(self):
        calls = self.doc["calls"]
        for records, key in ((calls[1:], [0, 1]), (calls + calls[:1], [0, 1]),
                             (calls, [False, 1]), (calls, [0, True])):
            with self.assertRaises(ValueError):
                audit._owner(records, calls[0]["script"], key)


if __name__ == "__main__":
    unittest.main()
