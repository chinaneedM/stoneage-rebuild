"""Check receipt addresses, per-call effects and separate failure observations."""
from copy import deepcopy
from functools import cache
import unittest

from tools import stoneage_quest_request_returned_effects as audit
from tools.stoneage_quest_exchange_sites import _load


class ReturnedEffects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.inputs = audit.outcomes.report()["entries"]

    def at(self, index):
        return [r for r in self.rows if r["index"] == index]

    def test_exact_scope_and_totals_by_observation(self):
        expected = [(e["index"], w["source"], w["position"]) for e in self.inputs
                    if e["status"] not in ("service_stop", "opening_only") for w in e["witnesses"]]
        self.assertEqual([(r["index"], r["source"], r["position"]) for r in self.rows], expected)
        self.assertNotIn(0, {r["index"] for r in self.rows})  # Insertion before a service stop has no post.
        self.assertEqual(self.doc["summary"], dict(
            inputs=94, returned_inputs=93, witnesses=97, multiple=[82, 177],
            outcomes=dict(inserted=88, missing_item=3, changed=3, unchanged=2, declined=1),
            controls=dict(normal=94, factory=1, insert=1, decline=1), encodings=dict(direct=28, matrix=69),
            requested=106, added=103, removed=21, reused_slots=10, now_removed=15, end_added=18,
            clear_inactive=3, field17_changes=2))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "116f24cd93769a8e3d5982fa9fc11e52056c1bbd02acea38ba7d7d3f7ede7c3e")
        self.assertFalse(any(self.doc["limits"].values()))

    def test_every_address_has_a_pinned_trace(self):
        load = cache(_load)
        self.assertEqual(len(self.doc["sources"]["receipts"]), 10)
        for r in self.rows:
            self.assertEqual(self.doc["sources"]["receipts"][r["source"]], r["blob"])
            raw = load(r["source"], r["blob"])
            for part in r["position"]:
                raw = raw[part]
            if r["encoding"] == "matrix":
                site, ordinal, ids, item, slot, fingerprint = raw
                self.assertEqual([site, ordinal], [self.inputs[r["index"]]["site"], r["ordinal"]])
                self.assertEqual(ids, [i for _, i in r["before"][0]])
                self.assertEqual(r["added"], [] if item is None else [[slot, item]])
                self.assertEqual(fingerprint, r["trace"])
            else:
                self.assertEqual(audit.digest(raw), r["trace"])
                for field in audit.TRACE:
                    self.assertEqual(raw[field], r[field])

    def test_same_post_keeps_two_positions_and_separate_decline_fork(self):
        matrix, chain = self.at(82)
        self.assertEqual([matrix["position"], chain["position"]],
                         [["observations", "matrix", 14], ["observations", "chain", 1]])
        self.assertEqual(matrix["post"], chain["post"])
        self.assertNotEqual(matrix["trace"], chain["trace"])
        self.assertEqual([matrix["side_decline"], chain["side_decline"]], [False, True])
        for r in (matrix, chain):
            self.assertEqual((r["status"], r["added"]), ("inserted", [[5, 2507]]))
        with self.assertRaises(ValueError):
            audit._summary([matrix, deepcopy(matrix)])

    def test_unchanged_confirmation_and_explicit_decline(self):
        for i in (30, 35, 162):
            r, = self.at(i)
            self.assertEqual(r["post"], r["before"])
            self.assertEqual(r["changes"], [])
            self.assertEqual(r["replies"], [8] if i == 162 else [4, 1])
            self.assertEqual(r["status"], "declined" if i == 162 else "unchanged")
            self.assertEqual(r["control"], "decline" if i == 162 else "normal")

    def test_terminal_controls_and_full_bag_keep_attempts_separate_from_insertions(self):
        normal, factory, insert = self.at(177)
        self.assertEqual([r["control"] for r in self.at(177)], ["normal", "factory", "insert"])
        self.assertEqual(normal["added"], [[10, 2517]])
        for r in (normal, factory, insert):
            self.assertEqual(r["primary_status"], "inserted")
            self.assertEqual((r["requested"], r["now_removed"], r["end_added"]), ([2517], [28], [28]))
        full, = self.at(17)
        self.assertEqual((full["control"], full["requested"], len(full["before"][0])), ("normal", [2418], 15))
        for r in (full, factory, insert):
            self.assertEqual((r["status"], r["added"], r["removed"]), ("missing_item", [], []))
            self.assertEqual(r["before"][0], r["post"][0])
            self.assertEqual(["insert"] in r["changes"][0][1], r is not factory)
        with self.assertRaises(ValueError):
            audit._effects(factory, factory, "insert")

    def test_physical_slot_reuse_and_multi_grants_are_not_set_differences(self):
        r, = self.at(26)
        self.assertEqual(r["removed"], [[5, 2457], [6, 2458], [7, 2459], [8, 2505]])
        self.assertEqual((r["reused_slots"], r["added"]), ([5], [[5, 2462]]))
        self.assertEqual(self.at(18)[0]["added"], [[i, 2417] for i in range(5, 20)])
        self.assertEqual(self.at(21)[0]["added"], [[5, 2414], [6, 2414]])
        self.assertEqual(self.at(49)[0]["removed"], [[5, 2416]])
        self.assertEqual(self.at(49)[0]["added"], [])

    def test_clear_calls_without_an_active_bit_and_independent_scalar_changes(self):
        self.assertEqual([r["index"] for r in self.rows if r["clear_inactive"]], [17, 42, 61])
        self.assertEqual([r["index"] for r in self.rows if r["field17_delta"]], [13, 56])
        for i in (17, 42, 61):
            r, = self.at(i)
            self.assertEqual((r["now_removed"], r["end_added"]), ([], [r["number"]]))
        self.assertEqual(self.at(56)[0]["post"][1:], [[42], [4, 41], 1, 21])
        self.assertEqual(self.at(61)[0]["changes"][0][0], 3)

    def test_alternative_input_or_false_source_address_is_rejected(self):
        table = audit._observations()
        entry = self.inputs[48]
        w, = entry["witnesses"]
        for changes in (dict(blob="0"*40), dict(trace="0"*64), dict(position=w["position"][:-1] + [True]),
                        dict(replies=[4, True]), dict(status="missing_item"), dict(inserted=[])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit._resolve(entry, dict(w, **changes), table)
        with self.assertRaises(ValueError):
            audit._resolve(dict(entry, field30=4), w, table)

    def test_bad_slot_order_phase_or_state_is_rejected(self):
        r, = self.at(13)
        for changes in (dict(inserted=[5.0]), dict(cleared=[5, 5]), dict(stop="service"),
                        dict(changes=[[True, r["changes"][0][1]]]), dict(changes=[]),
                        dict(post=[r["post"][0], [], [4, 41], 1, 21]),
                        dict(post=[r["post"][0], [], [4, 40], True, 21])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit._effects(r, dict(r, **changes), "normal")
        r, = self.at(21)
        with self.assertRaises(ValueError):
            audit._effects(r, dict(r, inserted=[6, 5]), "normal")

    def test_no_shared_mutable_rows(self):
        copy = audit.report()
        copy["entries"][0]["post"].clear()
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
