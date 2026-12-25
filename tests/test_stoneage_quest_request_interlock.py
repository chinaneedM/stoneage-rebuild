from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_interlock as interlock


class InterlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The digest was measured on the isolated observations, independently
        # of this public projection. No original inputs are required here.
        cls.data = interlock._projection()
        cls.main, cls.controls = cls.data["main"], cls.data["controls"]
        cls.summary = interlock.verify_private(cls.data)

    def test_public_projection_matches_all_compact_observations(self):
        self.assertEqual(interlock.digest(self.data),
                         "4dfb016ee3b74bdb1fc022a87598b3a529e700adfbbdb79ffcbd5b6b10fb15fd")
        with patch.object(interlock, "sources", side_effect=AssertionError("private dependency")):
            self.assertEqual(interlock.verify_private(json.loads(json.dumps(self.data))), self.summary)
        self.assertEqual(self.summary["controls"], 58)
        self.assertEqual(self.summary["inventory_drift"], 8)
        rows = interlock.source_scope()
        self.assertEqual(interlock.digest(rows),
                         "5deef45926e449bc4aee5df55fdec04d16613b621e2cbaebea7c6bf1b088d360")
        self.assertEqual([r["ordinal"] for r in rows], [3, 1, 3, 0])
        self.assertEqual([r["event_number"] for r in rows], [41, 42, 41, 42])
        self.assertEqual([r["floor"] for r in rows], [11215, 100, 11107, 11215])
        self.assertEqual(rows[0]["key"], rows[3]["key"])

    def test_joint_flags_declines_and_field_writes(self):
        self.assertEqual(self.summary["field17"], [20, 20, 20, 21, 22])
        self.assertEqual([r["post"][1] for r in self.main[:4]], [[41], [41, 42], [42], []])
        self.assertEqual([r["post"][2] for r in self.main[:4]], [[4], [4], [4, 41], [4, 41, 42]])
        self.assertEqual([r["post"][0] for r in self.main[:4]], [[], [], [[5, 2736]], [[5, 2735]]])
        for i, row in enumerate(self.main[:4]):
            self.assertTrue(row["decline"])
            self.assertEqual(row["headers"], [[12, 234], [1, 231]] if i < 2 else [[12, 235], [1, 430]])
            self.assertEqual(row["changes"][0][0], 1 if i < 2 else 2)
        self.assertEqual(self.main[3]["changes"][0][1],
                         [["remove"], ["create"], ["insert"], ["clear", 42], ["finish", 42], ["field17", 22]])
        self.assertEqual(len(self.main[4:]), 3)
        for row in self.main[4:]:
            self.assertEqual(row["changes"], [])
            self.assertEqual(row["post"], self.main[3]["post"])

    def test_guards_and_private_control_boundaries(self):
        c = self.controls
        for i in range(4):
            self.assertFalse(c[f"no-4-{i}"]["changes"])
            self.assertEqual(c[f"zero-{i}"]["stop"], "_rand")
        for tag in ("request-42-no-41", "accept-41-no-41", "accept-41-no-42", "accept-42-no-42",
                    "missing-2736", "reissue-no-4", "reissue-no-42", "missing-2735"):
            self.assertFalse(c[tag]["changes"], tag)
        # Supplying the item before 41 finished still opened REQUEST 41.
        self.assertEqual(c["accept-42-before-41"]["changes"], [[1, [["take", 41]]]])
        self.assertEqual(c["active-41-both-4"]["headers"][0], [12, 232])
        self.assertEqual(c["active-41-both-4"]["post"], [[], [42], [4], 1, 19])
        self.assertEqual(c["active-41-both-8"]["post"], self.main[1]["post"])
        self.assertEqual(c["active-42"]["selected"], [[0, 1], None])
        self.assertEqual(c["active-42"]["changes"], [])

    def test_adjacent_accept_preempts_both_grants(self):
        c = self.controls
        for tag in ("priority-12", "priority-12-reissue"):
            self.assertEqual(c[tag]["selected"], [[0, 1]] * 3)
            self.assertEqual(c[tag]["requested"], [2419, 2420])
            self.assertNotIn(12, c[tag]["post"][2])
        self.assertEqual(c["priority-12"]["post"][1], [9, 10, 11, 41, 42])
        self.assertEqual(c["priority-12-reissue"]["post"][1], [9, 10, 11, 42])
        for suffix in ("no-9", "no-10", "no-11", "held-2419", "held-2420", "done-12"):
            self.assertEqual(c["priority-" + suffix]["selected"], [[3, 1]] * 3)
            self.assertEqual(c["priority-" + suffix]["requested"], [2736])
        self.assertEqual(self.summary["priority_12"], 2)

    def test_failed_replacement_followed_by_retry_without_reset(self):
        c = self.controls
        self.assertTrue(c["reissue"]["decline"])
        self.assertEqual(c["reissue"]["selected"], [[2, 1]] * 3)
        self.assertEqual(c["reissue"]["changes"], [[2, [["create"], ["insert"]]]])
        self.assertEqual(c["held-2736"]["selected"], [[1, 3], None])
        self.assertEqual(self.summary["faults"], 6)
        self.assertEqual(self.summary["failed_grant_but_finished"], 4)
        self.assertEqual(self.summary["recovered_after_failure"], 2)
        for fault in ("factory", "insert"):
            self.assertEqual(c["41-" + fault]["post"], [[], [42], [4, 41], 1, 21])
            self.assertEqual(c["reissue-" + fault]["post"], c["41-" + fault]["post"])
            self.assertEqual(c["retry-" + fault]["post"], self.main[2]["post"])
            self.assertEqual(c["finish-" + fault]["post"], self.main[3]["post"])
            self.assertEqual(c["42-" + fault]["cleared"], [5])
            self.assertEqual(c["42-" + fault]["post"], [[], [], [4, 41, 42], 1, 22])

    def test_capacity_and_inventory_changes(self):
        c = self.controls
        for prefix in ("41", "reissue"):
            self.assertEqual(c[prefix + "-last"]["inserted"], [19])
            self.assertFalse(c[prefix + "-full"]["changes"])
        self.assertEqual(c["42-full"]["inserted"], [5])
        for at in (1, 2):
            self.assertFalse(c[f"41-fills-{at}"]["changes"])
            self.assertEqual(c[f"42-removed-{at}"]["selected"][at], [4, 1])
            self.assertFalse(c[f"42-removed-{at}"]["changes"])
            self.assertEqual(c[f"42-double-{at}"]["cleared"], [5, 6])
            self.assertEqual(c[f"reissue-held-{at}"]["selected"][at], [1, 3])
            self.assertFalse(c[f"reissue-held-{at}"]["changes"])

    def test_reject_control_and_route_drift(self):
        for name in ("trace", "inputs", "flag", "decline", "selection", "extra", "retry", "integer"):
            d = deepcopy(self.data)
            if name in ("trace", "inputs"):
                d[name + "_sha256"] = "0" * 64
            elif name == "flag":
                d["main"][1]["post"][1] = [42]
            elif name == "decline":
                d["controls"]["reissue"]["decline"] = False
            elif name == "selection":
                d["controls"]["priority-12"]["selected"][0] = [3, 1]
            elif name == "extra":
                d["main"][6]["unreviewed"] = []
            elif name == "retry":
                del d["controls"]["retry-factory"]
            else:
                d["main"][0]["post"][3] = True
            with self.subTest(name=name), self.assertRaises(ValueError):
                interlock.verify_private(d)


if __name__ == "__main__":
    unittest.main()
