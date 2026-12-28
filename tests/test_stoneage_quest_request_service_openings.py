"""Regress physical ownership, divergent controls and interrupted service evidence."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_service_openings as audit


class ServiceOpenings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = audit.report()
        cls.entries = {e["index"]: e for e in cls.report["entries"]}
        cls.raw = {e["index"]: e for e in audit.outcomes.report(status="service_stop")["entries"]}
        cls.doc, cls.rows = audit.service.collect()
        cls.openings = audit.outcomes.openings.collect()["openings"]

    def test_unique_inputs_and_boundary_counts(self):
        service = audit.service
        self.assertEqual(self.report["summary"], dict(inputs=12,
                         stops={service.PET: 10, service.RANDOM: 1, audit.materials.SERVICE: 1},
                         decision_trials=11, decision_scans=47, distinct_trial_payloads=7,
                         carried_inputs=5, carried_same=2, service_returns=0, verified_post_states=0))
        positions = {i: e["position"][-1] for i, e in self.entries.items()}
        self.assertEqual(positions, {0: "without_flag", 1: 2, 2: 13, 3: 14, 4: 15, 5: 16, 6: 17,
                                     19: 26, 20: 27, 43: 41, 44: 42, 46: 47})
        self.assertEqual(self.entries[1]["stop"], service.RANDOM)
        for e in self.entries.values():
            self.assertNotIn("post", e)
            self.assertFalse(e["post_observed"] or e["service_return_observed"])
            self.assertTrue(e["prefix"]["side_decline"])
            self.assertEqual(e["replies"], [4, 32, 32, 32, 1] if e["index"] == 43 else [4, 1])
            if e["index"]:
                self.assertEqual(e["prefix"]["calls"], [])
                self.assertNotIn("EventDelItem", e["prefix"]["last_checks"])

    def test_same_payload_five_different_owners(self):
        entries = [self.entries[i] for i in range(2, 7)]
        self.assertEqual(len({e["prefix"]["trial_sha256"] for e in entries}), 1)
        self.assertEqual(len({e["script"] for e in entries}), 5)
        self.assertEqual(len({e["trace"] for e in entries}), 5)
        with self.assertRaises(ValueError):
            audit._decision(self.raw[2], self.raw[3]["witnesses"][0], self.openings[2], self.doc, self.rows)

    def test_wrong_input_control_and_missing_pages(self):
        for patch in ({"field30": 0}, {"group": True}, {"ordinal": True}, {"before": self.raw[44]["before"]}):
            e = dict(self.raw[43], **patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._decision(e, e["witnesses"][0], self.openings[43], self.doc, self.rows)
        e = self.raw[43]
        for patch in ({"replies": [4, 1]}, {"side_decline": 1}, {"post": e["before"]},
                      {"position": ["trials", True]}, {"position": ["trials", -1]}):
            w = dict(e["witnesses"][0], **patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._decision(e, w, self.openings[43], self.doc, self.rows)

    def test_opening_scan_and_read_trace_are_both_required(self):
        e = self.raw[1]
        doc = deepcopy(self.doc)
        doc["trials"][2][1] = "0"*64
        opening = deepcopy(self.openings[1])
        opening[3][-1] = True
        for win, source in ((opening, self.doc), (self.openings[1], doc)):
            with self.assertRaises(ValueError):
                audit._decision(e, e["witnesses"][0], win, source, self.rows)

    def test_alternate_carries_are_not_further_returns(self):
        controls = {c["name"]: c for c in self.report["carried"]}
        self.assertEqual({k: (v["index"], v["differs"]) for k, v in controls.items()},
                         {"44-0": (46, []), "44-14": (46, ["slots"]), "63": (43, []),
                          "64": (44, ["end"]), "45": (0, ["slots", "now"])})
        self.assertEqual(controls["45"]["cleared"], [9, 5, 6, 7, 8])
        self.assertEqual(controls["44-14"]["before"][0][-1], [19, 2753])

    def test_warp_precedes_no_observed_post(self):
        e = self.raw[0]
        pre = self.entries[0]["prefix"]
        self.assertEqual(pre["cleared"], [5, 6, 7, 8, 9])
        self.assertEqual((pre["requested"], pre["inserted"]), ([2765], [5]))
        self.assertEqual(pre["calls"][-2:], [["clear", 45], ["finish", 45]])
        raw = audit.materials.load_report()["observations"]["45"]["controls"]["without_flag"]
        for patch in ({"post": e["before"]}, {"cleared": [9, 5, 6, 7, 8]},
                      {"calls": raw["calls"][:-1]}, {"decline": 1}):
            row = dict(raw, **patch)
            w = dict(e["witnesses"][0], trace=audit.digest(row))
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._warp(e, w, row)
