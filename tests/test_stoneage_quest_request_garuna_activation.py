from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_garuna_activation as audit


class ActivationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit.report()
        cls.summary = cls.report["summary"]

    def test_frozen_public_inputs_and_bounded_scope(self):
        self.assertEqual(self.summary["explicit_posts"], 2032)
        self.assertEqual(self.summary["targets"], 8)
        self.assertEqual(self.report["targets_sha256"],
                         "24c99905246fec3bc01bb3a51fac4c90fc6a4de6b12cd31b5b7cf6a890353f8b")
        self.assertEqual(self.report["sha256"],
                         "b787d6ba99ffa5713a1f97b9bcf6f67ddcb1d422a67b3b529d5aec6b051a4811")
        self.assertFalse(any(self.report["limits"].values()))
        self.assertNotIn("giiru/", audit.serialize(self.report))

    def test_activation_is_a_transition_not_a_setter_count(self):
        rows = self.report["active"]
        self.assertEqual(len({tuple(r["address"]) for r in rows}), 26)
        self.assertEqual(sum(r["call"] for r in rows), 14)
        self.assertTrue(all(r["previous_end"] == r["end"] for r in rows))
        for n in (25, 26):
            subset = [r for r in rows if r["number"] == n]
            self.assertEqual(Counter((r["level"], r["effect"]) for r in subset),
                             {(1, "retained"): 2, (1, "reasserted"): 4,
                              (31, "retained"): 4, (31, "activated"): 3})
            self.assertTrue(all(r["end"] == [] if r["level"] == 1 else r["end"] in ([23], [24])
                                for r in subset))
        self.assertEqual(self.summary["active_at_one_with_either"], 0)
        self.assertEqual(self.summary["active_with_both"], 0)

    def test_equal_posts_do_not_prove_direct_replies(self):
        rows = self.report["post_links"]
        self.assertEqual(len({tuple(r["address"]) for r in rows}), 9)
        self.assertEqual(Counter(r["index"] for r in rows), {7: 2, 9: 2, 40: 2, 43: 3, 71: 2, 74: 3})
        self.assertEqual([r["index"] for r in rows if r["same_input_window"]], [40, 43, 74])
        self.assertCountEqual([r["index"] for r in rows if r["has_reply"]], [7, 9])
        self.assertFalse(any(r["same_input_window"] and r["has_reply"] for r in rows))

    def test_actual_selected_group_not_joint_label_and_no_level_relaxation(self):
        rows = self.report["reply_pairs"]
        self.assertEqual(self.summary["transaction_scope"], 48)
        self.assertEqual(len({tuple(r["address"]) for r in rows}), 20)
        self.assertEqual(Counter(r["index"] for r in rows),
                         {40: 5, 43: 1, 46: 5, 71: 1, 74: 5, 77: 1, 7: 4, 9: 4})
        self.assertTrue(all("level" in r["differences"] for r in rows))
        self.assertEqual(self.summary["level_only"], [40, 74])
        self.assertEqual(self.summary["exact_reply_inputs"], 0)
        for primary, joint in ((40, 46), (71, 77)):
            subset = lambda index: {tuple(r["address"]) for r in rows if r["index"] == index}
            self.assertEqual(subset(primary), subset(joint))
            self.assertTrue(all("end" in r["differences"] for r in rows if r["index"] == joint))
        for ix in (7, 9):
            self.assertCountEqual([r["outcome"] for r in rows if r["index"] == ix],
                                  ["factory", "insert", "inserted", "inserted"])

    def test_wrong_owner_field_control_and_slot_order(self):
        entry = dict(script="fixture", section="a", selected=[8, 1], header=[0, 12, 234],
                     before=[[[5, 20], [6, 21]], [], [23], 1, 20], field30=None)
        self.assertEqual(audit._difference(entry, entry), [])
        for key, wrong in (("script", "other"), ("section", "b"), ("selected", [8, True]),
                           ("header", [0, 12, 235])):
            self.assertIsNone(audit._difference(entry, dict(entry, **{key: wrong})))
        self.assertEqual(audit._difference(entry, dict(entry, field30=0)), ["field30"])
        other = deepcopy(entry)
        other["before"][0] = [[5, 21], [6, 20]]
        self.assertEqual(audit._difference(entry, other), ["slots"])
        other["before"][3] = True
        with self.assertRaises(ValueError):
            audit._difference(entry, other)

    def test_unexplained_activation_or_repeated_calls_must_stop(self):
        inactive = [[], [], [23], 1, 20]
        active = [[], [25], [23], 1, 20]
        for ops in ([], [["take", 26]], [["take", 25.0]], [["take", 25]] * 2):
            with self.assertRaises(ValueError):
                audit._change(25, inactive, active, ops)
        self.assertEqual(audit._change(25, active, active, [["take", -1]]), "retained")

    def test_unbound_or_incomplete_relevant_post_must_stop(self):
        for records, bound in (({"a": (["pin", 0], dict(post=[[], [25], [], 1, 20], stop="return"))}, {}),
                               ({"a": (["pin", 0], dict(post=[[], [25], [], 1, 20], stop="held"))}, {"a": {}})):
            with self.assertRaises(ValueError):
                audit._inspect(records, bound, [], (25, 26))
