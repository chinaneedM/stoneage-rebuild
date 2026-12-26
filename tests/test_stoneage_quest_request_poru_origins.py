from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_poru_origins as audit


class PoruOrigins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = audit._inputs()
        with patch.object(audit, "_inputs", return_value=cls.data):
            cls.result = audit.report()

    def reject(self, *path, value):
        with self.subTest(path=path):
            data = deepcopy(self.data)
            cursor = data
            for part in path[:-1]:
                cursor = cursor[part]
            cursor[path[-1]] = value
            with self.assertRaises(ValueError):
                audit._bind(data)

    def test_eight_distinct_sections_and_three_supplied_states(self):
        r = self.result
        keys = {(row["script"], row["ordinal"]) for kind in
                ("completion_candidates", "reissues", "inventory_only") for row in r[kind]}
        self.assertEqual(set(self.data["grants"]), keys)
        self.assertEqual(r["numeric_grant_sections"], len(keys))
        self.assertEqual(len(keys), 8)
        slots = [[5, 18556], [6, 18557], [7, 18558], [8, 18559]]
        self.assertEqual(r["supplied"], dict(start=[slots, [], [63], 1, 20],
                                             carried=[slots, [64], [63], 1, 20],
                                             independent=[slots, [64], [], 1, 20]))
        self.assertEqual(r["full_state_matches"], 0)
        self.assertFalse(any(r["limits"].values()))

    def test_completed_flags_only_in_reissue_inputs(self):
        for candidate, message, item, flag in zip(self.result["completion_candidates"],
                self.result["reissues"], [18556, 18557, 18559], [55, 56, 57], strict=True):
            self.assertIn(item, candidate["declared"])
            self.assertEqual(candidate["before"][1:3], [[flag, 64], []])
            self.assertEqual(candidate["evidence"], "transfer_stop" if flag == 57 else "offer_declined")
            self.assertNotIn("post", candidate)
            self.assertEqual(message["before"], [[], [64], [flag], 1, 20])
            self.assertEqual(message["post"], [[[5, item]], [64], [flag], 1, 20])

    def test_exchanges_record_slots_without_imputing_flags(self):
        rows = self.result["inventory_only"]
        self.assertEqual([r["before_slots"] for r in rows], [[[5, 18562]], [[5, 18561]]])
        self.assertEqual([r["cleared"] for r in rows], [[5], [5]])
        self.assertEqual([r["post_slots"] for r in rows], [[[5, 18558], [6, 18558]], [[5, 18558]]])
        self.assertTrue(all("post" not in r for r in rows))

    def test_reject_crossed_sections_and_false_reissues(self):
        grants = self.data["grants"]
        key = ("poru/team02", 2)
        self.reject("grants", value={k: v for k, v in grants.items() if k != key})
        self.reject("grants", key, value=grants["poru/team03", 2])
        self.reject("grants", ("poru/team01", 5), 1, "commands", "GetItem", value=["18556"])
        self.reject("messages", (*key, 1), "input", 2, value=[63])
        self.reject("messages", (*key, 1), "inserted", value=[6])
        self.reject("messages", (*key, 1), "post", value=self.result["supplied"]["carried"])

    def test_reject_crossed_payments_duplicate_counts_and_false_accept(self):
        self.reject("exchanges", 0, 0, 0, value=18561)
        self.reject("exchanges", 0, 1, 11, value=[[5, 18558]])
        self.reject("exchanges", 1, 1, 8, value=[6])
        self.reject("exchanges", 1, 1, 7, value=True)
        self.reject("exchanges", 1, 1, 2, 2, value=[0, 1])

    def test_reject_invented_results_or_preloaded_joins(self):
        carried = self.result["supplied"]["carried"]
        self.reject("offers", 0, 1, "post", value=carried)
        self.reject("transfer", "stop", value="return")
        self.reject("transfer", "post", value=carried)
        self.reject("trial", "start", value=carried)
        self.reject("trial", "boundary", "post", value=carried)
        self.reject("trial", "boundary", "cleared", value=[5, 6, 7, 8])
        self.reject("separate", "before", value=carried)


if __name__ == "__main__":
    unittest.main()
