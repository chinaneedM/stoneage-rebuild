"""Evidence boundaries for actual multi-item requests and their returned physical slots."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_batch_deliveries as audit


class BatchDeliveries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.targets = {e["index"]: e for e in audit.openings.report()["entries"]}

    def test_separate_counts_for_end_flag_and_inventory(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["summary"], dict(records=84, sections=6, same_start=20, unmodified_start=11,
                         requests=179, insertions=151, completion_writes=47, completed_short=20, faults=18, drift=17,
                         status=dict(complete_batch=42, no_request=6, no_insertion=14, partial_batch=14, redirected=8)))
        self.assertEqual(Counter((r["number"], r["fault"] is not None) for r in self.rows
                                 if r["completed"] and r["status"] != "complete_batch"),
                         {(18, True): 4, (18, False): 1, (53, True): 6, (53, False): 9})

    def test_recover_all_sources_and_real_predecessors(self):
        tables = {m.NAME: m.load_report() for m in (audit.sequence, audit.branches, audit.routes,
                                                    audit.quartet, audit.jaruga, audit.poru)}
        tables[audit.other.NAME] = audit.other.collect()
        for r in self.rows:
            e = self.targets[r["grant_index"]]
            w, = e["openings"]
            self.assertEqual((e["script"], e["ordinal"], e["section"]), (r["script"], r["ordinal"], r["section"]))
            self.assertEqual((r["opening_source"], r["opening_position"], r["opening_trace"]),
                             (w["source"], w["position"], w["trace"]))
            self.assertEqual(not r["differs"], r["before"] == w["before"])
            raw = tables[r["source"]]
            for k in r["position"][:-1]:
                raw = raw[k]
            last = r["position"][-1]
            if "prior_trace" in r:
                self.assertGreater(last, 0)
                prior = raw[last-1]
                self.assertEqual((prior["stop"], prior["post"], audit.digest(prior)),
                                 ("return", r["before"], r["prior_trace"]))
            self.assertEqual(audit.digest(raw[last]), r["trace"])

    def test_18_no_level_one_confirmation(self):
        rows = audit.report(number=18)["entries"]
        self.assertEqual(Counter(tuple(r["differs"]) for r in rows),
                         {("ended", "level"): 5, ("slots", "ended", "level"): 5})
        for r in rows:
            self.assertEqual(r["opening_position"], ["openings", 15])
            self.assertEqual(r["before"][1:], [[18], [19], 15, 20])
        controls = {r["position"][-1]: r for r in rows if "controls" in r["position"]}
        one = controls["4_space_1"]
        self.assertEqual((one["requested"], one["issued"], one["completed"]), ([2467, 2484], [[19, 2467]], True))
        self.assertFalse(controls["4_space_0"]["completed"])
        for stage in ("factory", "insert"):
            self.assertEqual(controls[f"4_{stage}_2"]["issued"], [[6, 2467]])
            self.assertEqual(controls[f"4_{stage}_1"]["issued"], [])

    def test_same_start_can_still_have_a_different_reply(self):
        initial = [r for r in self.rows if not r["differs"]]
        self.assertEqual(Counter(r["number"] for r in initial if not r["fault"] and not r["drift_phase"]),
                         {4: 2, 6: 1, 12: 6, 53: 1, -1: 1})
        altered = [r for r in initial if r["drift_phase"]]
        self.assertEqual(len(altered), 1)
        self.assertEqual(altered[0]["position"][-1], "no-room")
        self.assertEqual(altered[0]["effective"][0], [[5, 2479]])
        self.assertEqual(altered[0]["status"], "no_request")
        self.assertEqual(sum(r["fault"] is not None for r in initial), 8)

    def test_53_reselection_and_capacity_never_fill_missing_slots(self):
        rows = {r["position"][-1]: r for r in audit.report(number=53)["entries"]}
        self.assertEqual(len(rows), 46)
        for i in range(4):
            r = rows[f"union-space-{i}"]
            self.assertEqual(len(r["requested"]), min(i+1, 3))
            self.assertEqual(r["issued"], [[20-i+k, 20570+k] for k in range(i)])
            self.assertTrue(r["completed"])
        for phase in (1, 2):
            dropped = rows[f"drop-{phase}-2701"]
            self.assertEqual(dropped["selected"][phase], [7, 1])
            self.assertEqual(dropped["status"], "redirected")
            self.assertFalse(dropped["completed"])
            self.assertEqual(dropped["effective"], dropped["post"])
            self.assertNotEqual(dropped["before"], dropped["effective"])

    def test_4_6_12_and_message_have_distinct_capacity_observations(self):
        for event, count, pair in ((4, 2, [2417]*15), (6, 2, [2414]*2), (12, 10, [2419, 2420]), (-1, 1, [18544]*2)):
            rows = audit.report(number=event)["entries"]
            full = [r for r in rows if r["status"] == "complete_batch"]
            self.assertEqual(len(full), count)
            self.assertTrue(all([i for _, i in r["issued"]] == pair for r in full))
            self.assertTrue(all(not r["completed"] for r in rows))
        message, = audit.report(number=-1)["entries"]
        self.assertEqual((message["script"], message["replies"]), ("poru/boy04", [4]))

    def test_reject_changed_order_result_or_completion_before_digest(self):
        meta, raw = next((m, r) for m, r in audit._samples() if m["position"][-1] == "4_space_1")
        target = next(t for t in self.targets.values() if t["script"] == meta["script"] and t["ordinal"] == 2)
        self.assertTrue(audit._verify_sample(meta, raw, target)["completed"])
        for key, value in (("requested", [2484, 2467]), ("requested", [2467]), ("inserted", [19.0]),
                           ("selected", [[2, 1], [2, 1], [3, 1]]), ("replies", [4, True]), ("stop", "_rand")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._verify_sample(meta, {**raw, key: value}, target)
        bad = deepcopy(raw)
        bad["post"][1:] = meta["before"][1:]
        bad["changes"][0][1] = bad["changes"][0][1][:-2]
        with self.assertRaisesRegex(ValueError, "completion"):
            audit._verify_sample(meta, bad, target)

    def test_coverage_counts_sections_not_openings_or_copies(self):
        scope = audit.coverage()
        self.assertEqual(scope["summary"], dict(sections=31, comparable_sections=5,
                         kinds=dict(actor=6, inventory=13, opening_only=12),
                         opening_indices=[188, 201, 202, 203, 210, 211, 212, 219, 220, 221, 301, 322]))
        self.assertEqual(sum(e["inventory"] for e in scope["entries"]), 99)
        self.assertEqual(sum(e["conversations"] for e in scope["entries"]), 84)
        self.assertEqual(sum(e["comparable"] for e in scope["entries"]), 11)
        receipt, alternate = (audit.coverage(index=i) for i in (187, 188))
        self.assertEqual(receipt["script"], alternate["script"])
        self.assertEqual((receipt["number"], receipt["conversations"], receipt["comparable"]), (18, 10, 0))
        self.assertEqual((alternate["number"], alternate["conversations"]), (-1, 0))
        for k in (187.0, True, -1, 15):
            with self.assertRaises(ValueError):
                audit.coverage(index=k)

    def test_scoped_reads_are_isolated(self):
        sample = audit.report(number=18)
        sample["entries"].clear()
        self.assertEqual(len(audit.report(number=18)["entries"]), 10)
        for value in (18.0, True, 0):
            with self.assertRaises(ValueError):
                audit.report(number=value)


if __name__ == "__main__":
    unittest.main()
