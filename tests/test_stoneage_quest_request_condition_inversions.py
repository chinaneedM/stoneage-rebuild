"""One real changed predicate at each original archive address."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_condition_inversions as audit


class ConditionContrasts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.raw = audit.conditions.load_report()
        cls.refs = audit.conditions.request_index()["requests"]
        cls.groups = audit.conditions._resolve(cls.refs, cls.raw["supplements"])
        cls.blocks = {(b["script_path"], b["script_block_ordinal"]): b
                      for b in audit.frozen_catalogue()["source_event_blocks"]}

    def test_rebuild_each_trial_and_reference(self):
        cases = list(audit.conditions._cases(self.groups))
        self.assertEqual(len(cases), 296)
        self.assertEqual([r["index"] for r in self.doc["entries"]], [i for i, c in enumerate(cases) if c[2]])
        for r in self.doc["entries"]:
            key, g, inv, state, bits = cases[r["index"]]
            self.assertEqual([key, g, inv], [f'{r["script"]}#{r["ordinal"]}', r["group"], r["inverted"]])
            self.assertEqual([audit.conditions.anon._post(state), bits], [r["before"], r["field30"]])
            self.assertEqual(self.groups[key][g-1][inv-1], r["term"])
            ref = r["reference"]
            self.assertEqual(cases[ref["index"]][:3], (key, g, 0))
            for x in [r, ref]:
                self.assertEqual(x["position"], ["observations", x["index"]])
                self.assertEqual(x["trace"], audit.digest(self.raw["observations"][x["index"]]))
                self.assertEqual((x["source"], x["blob"]), (audit.conditions.NAME, audit.conditions.BLOB))
            changes = [k for k, a, b in zip(audit.openings.FIELDS,
                       [*r["before"], bits], [*ref["before"], ref["field30"]], strict=True) if a != b]
            self.assertEqual(changes, [r["changed_field"]])

    def test_shared_inputs_are_not_lost(self):
        self.assertEqual(self.doc["sha256"], "b51d2ec7ebe0e0d262a1b3e2298a85e127d1fcf4242b1e1e24bd1f4ead96572c")
        s = self.doc["summary"]
        self.assertEqual([s[k] for k in ("sections", "groups", "targets", "trials", "inputs")], [81,92,44,193,178])
        self.assertEqual(Counter(map(len, self.doc["equal_inputs"])), {2:20, 3:2})
        self.assertIn([127,129,131], self.doc["equal_inputs"])
        self.assertIn([163,167,171], self.doc["equal_inputs"])
        self.assertEqual(len(self.doc["joint_indices"]), 11)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_early_change_with_and_without_visible_effect(self):
        self.assertEqual(self.doc["summary"]["early"], [39, 70, 138])
        for i, n in [(39, 26), (70, 25)]:
            r = audit.report(index=i)
            self.assertEqual(r["early_change"], [[["take", n]], [], [], [], r["before"]])
            self.assertEqual(r["before"][1], [n])
        r = audit.report(index=138)
        self.assertEqual(r["before"][0], [[5, 2593]])
        self.assertEqual(r["early_change"], [[["remove"]], [5], [], [], [[], [], [], 5, 20]])

    def test_no_selection_requires_a_distinct_stop(self):
        r = audit.report(index=180)
        self.assertEqual((r["script"], r["status"], r["stop"], r["target"]),
                         ("jaruga/event/ruri02", "empty_return", "return", None))
        stops = [x for x in self.doc["entries"] if x["status"] == "random_stop"]
        self.assertEqual(len(stops), 114)
        for x in stops:
            self.assertEqual([x[k] for k in ("selected", "target", "stop", "header", "early_change")],
                             [[-1,-1], None, "_rand", None, None])

    def test_reject_relabelled_group_stop_and_different_trace(self):
        for pos, j, v in [(180,1,"_rand"), (113,2,None), (39,4,None), (46,0,[1,2]), (235,0,[True,1])]:
            raw = deepcopy(self.raw)
            raw["observations"][pos][j] = v
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                audit._audit(self.refs, self.groups, self.blocks, raw)

    def test_query_requires_absolute_contrast(self):
        for i in [False, True, 0, 46, 110, 216, 296, "180", 180.0]:
            with self.assertRaises(ValueError):
                audit.report(index=i)
        r = audit.report(index=138)
        r["before"][0].clear()
        self.assertEqual(audit.report(index=138)["before"][0], [[5, 2593]])


if __name__ == "__main__":
    unittest.main()
