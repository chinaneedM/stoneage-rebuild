"""Preserve evidence addresses when observations or input projections coincide."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_flag_effects as audit


class MessageFlagEffects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]+cls.doc["credits"]}
        cls.raw = audit.flags.collect()

    def test_partition_and_summary(self):
        d = self.doc
        self.assertEqual(d["sha256"], audit.digest([d["entries"], d["credits"]]))
        self.assertEqual(d["sha256"], "f87f1d884a0b27d330e83d202e6b38f14d828932f06c291fec490f70b6a2babc")
        self.assertEqual(d["summary"], dict(
            observations=107, reviewed=101, credit_redirects=6,
            effects=dict(activated=1, reasserted=34, random_stop=41, redirect=25),
            reads=1855, read_fields=dict(end=1273, now=582), negative_reads=445, request_middle_reads=4,
            silent_takes=7, two_scans=60, distinct_stop_inputs=38, distinct_stop_traces=35, stop_reads=683,
            target_checked_at_stop=32, prior_stop_addresses=13, redirects=dict(MESSAGE=20, REQUEST=4, ACCEPT=1),
            same_redirect_inputs=13))
        self.assertEqual([r["index"] for r in d["credits"]], [82, 88, 94, 100, 103, 106])
        self.assertEqual(sorted(self.rows), list(range(107)))
        self.assertFalse(any(d["limits"].values()))
        with self.assertRaises(ValueError):
            audit.report(index=True)

    def test_raw_addresses_and_pass_order(self):
        for i, row in self.rows.items():
            raw = self.raw["observations"][i]
            self.assertEqual(row["position"], ["observations", i])
            self.assertEqual(row["trace"], audit.digest(raw))
            for k in ("checks", "groups"):
                self.assertEqual([v for scan in row["passes"] for v in scan[k]], raw[k])
            self.assertEqual(row["reads"], raw["reads"])
            self.assertEqual(row["selected"], raw["selected"])
            if row["stop"] == "_rand":
                self.assertNotIn("post", row)
                self.assertNotIn("active_added", row)
                self.assertEqual(row["snapshot"], row["before"])
            else:
                self.assertEqual(row["post"], raw["post"])
                self.assertEqual(row["active_added"], [7] if i == 43 else [])

    def test_missing_number_appears_only_in_second_scan(self):
        missing = self.rows[24]
        self.assertIsNone(missing["number"])
        self.assertEqual(missing["target"], [3, 1])
        self.assertEqual(missing["before"][0], [[5, 2883]])
        for i in (24, 26):
            scan, = self.rows[i]["passes"]
            self.assertEqual(scan["checks"], [0, 1, 2, *range(4, 15)])
            self.assertEqual(scan["groups"], [-1]*14)
        for i, dest in ((25, 7), (27, 9)):
            first, second = self.rows[i]["passes"]
            self.assertNotIn(3, first["checks"])
            self.assertEqual(second["checks"][3], 3)
            self.assertEqual(second["groups"][3], -1)
            self.assertEqual(self.rows[i]["selected"], [dest, 1])
        self.assertIsNone(self.rows[46]["selected"])
        self.assertEqual(self.rows[46]["passes"], [])
        self.assertEqual(self.rows[45]["selected"], [-1, -1])

    def test_same_trace_different_flags_or_roster(self):
        add, repeat = self.rows[43], self.rows[44]
        self.assertEqual(add["trace"], repeat["trace"])
        self.assertEqual(add["post"], repeat["before"])
        self.assertEqual((add["effect"], repeat["effect"]), ("activated", "reasserted"))
        self.assertEqual((add["active_added"], repeat["active_added"]), ([7], []))
        for i in (81, 87, 93):
            a, b = self.rows[i], self.rows[i+3]
            self.assertEqual(a["trace"], b["trace"])
            self.assertEqual(a["before"], b["before"])
            self.assertNotEqual(a["roster"], b["roster"])
            self.assertEqual(a["prior_controls"][0]["relation"], "different_roster")
            self.assertEqual(b["prior_controls"][0]["relation"], "matches")

    def test_controls_that_reach_the_target(self):
        for previous, later, field in ((59, 62, 2), (72, 75, 0), (76, 79, 0)):
            a, b = self.rows[previous], self.rows[later]
            self.assertEqual([i for i, (x, y) in enumerate(zip(a["before"], b["before"])) if x != y], [field])
            self.assertEqual(a["section"], b["section"])
            self.assertNotEqual(a["selected_section"], a["section"])
            self.assertEqual(a["ops"], [])
            self.assertEqual(b["selected_section"], b["section"])
            self.assertEqual(b["ops"], [["take", b["number"]]])
            self.assertEqual(b["post"], b["before"])

    def test_actual_redirect_and_repeated_reads(self):
        self.assertEqual([(i, r["middle_read"]) for i, r in self.rows.items() if r["middle_read"]],
                         [(2, ["now", 25, 0]), (5, ["now", 25, 0]), (17, ["now", 26, 0]), (30, ["now", -1, 0])])
        self.assertEqual(self.rows[59]["selected_number"], 22)
        self.assertEqual(self.rows[59]["comparisons"][0]["differences"], ["slots"])
        refs = self.rows[74]["comparisons"]
        self.assertEqual([c["position"][1] for c in refs], [659, 662])
        self.assertEqual([c["target"] for c in refs], [[4, 1], [5, 1]])
        self.assertEqual([c["differences"] for c in refs], [[], []])
        self.assertEqual(Counter(r["selected_number"] for r in self.doc["credits"]), {-1: 6})

    def test_reject_inferred_or_dropped_check(self):
        script = {b["script_block_ordinal"]: b for b in audit.frozen_catalogue()["source_event_blocks"]
                  if b["script_path"] == self.rows[24]["script"]}
        for i in (24, 25):
            raw = deepcopy(self.raw["observations"][i])
            if i == 24:
                raw["checks"].insert(3, 3)
                raw["groups"].insert(3, -1)
            else:
                j = raw["checks"].index(3)
                raw["checks"].pop(j)
                raw["groups"].pop(j)
            with self.assertRaises(ValueError):
                audit._passes(raw, script, [])

    def test_reject_wrong_read_or_removed_middle_operand(self):
        raw = deepcopy(self.raw["observations"][30])
        chosen = dict(raw_type="REQUEST", event_number=-1)
        raw["reads"].pop(2)
        with self.assertRaises(ValueError):
            audit._reads(raw, self.rows[30]["before"], chosen)
        raw = deepcopy(self.raw["observations"][46])
        raw["reads"][0][2] = 0
        with self.assertRaises(ValueError):
            audit._reads(raw, self.rows[46]["before"], None)
