"""Regression checks for preloaded materials, references and stopped prefixes."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_preloaded_sources as audit


class PreloadedSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.trials = audit.issues.report()
        cls.ends = audit.finish.report()["entries"]
        cls.material = audit.origins.report()
        cls.collected = audit.collection.report()
        cls.linked = audit.seventeen.report()
        cls.singles, cls.refs = audit._references(cls.material, cls.collected, cls.linked)

    def test_scope_and_returned_insertions(self):
        self.assertEqual(self.doc["summary"], dict(
            endpoints=12, slots=31, materials=10, by_number={"13": 18, "17": 9, "39": 1, "40": 1, "65": 2},
            by_reference=dict(unlinked_variant=18, linked_variant=9, stopped_insertion=4),
            prefix_matches=dict(inserted_slot_matches=3, matches_initial_slots=2, matches_delivery_slots=2,
                                same_delivery_items=3, input_fields_match_initial=0)))
        self.assertEqual(self.doc["returned_scope"], dict(
            interval_contacts=116, indexed=136, overlap=52, addresses=200, insertions=186, material_insertions=0))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "8f0b6caf9841ff8e87139a0675ad1593e0c468a8cda9ae44b24a92ed1ec7c1c0")
        self.assertFalse(any(self.doc["limits"].values()))

    def test_physical_debits_and_excluded_issue_items(self):
        used = set()
        for r in self.rows:
            key = r["finish_position"], r["debit_index"]
            self.assertNotIn(key, used)
            used.add(key)
            end = self.ends[key[0]]
            self.assertEqual(end["removed"][key[1]], [r["slot"], r["item"]])
            self.assertEqual(end["before"], r["before"])
            self.assertIn([r["slot"], r["item"]], r["initial"][0])
            self.assertEqual([end[k] for k in audit.IDENTITY], [r[k] for k in audit.IDENTITY])
        other = [item for i in {k for k, _ in used} for j, (_, item) in enumerate(self.ends[i]["removed"])
                 if (i, j) not in used]
        self.assertEqual(Counter(other), {2431: 6, 2505: 3, 2699: 1})

    def test_unequal_slots_and_repeated_traces(self):
        a, b = audit.report(item=2428), audit.report(item=2457)
        self.assertEqual(a["scope_sha256"], self.doc["sha256"])
        self.assertEqual([r["slot"] for r in a["entries"]], [5, 5, 6, 7, 6, 7])
        self.assertEqual({r["debit_index"] for r in a["entries"]}, {0})
        self.assertEqual(self.refs[2428], dict(kind="unlinked_variant", variant=513, variant_line=352))
        self.assertEqual({r["reference"]["group"] for r in b["entries"]}, {404})
        self.assertEqual(len({r["request_trace"] for r in b["entries"]}), 1)
        self.assertEqual(len({tuple(r["request_position"]) for r in b["entries"]}), 3)
        self.assertTrue(all(r["comparison"] is None for r in a["entries"]+b["entries"]))
        for bad in (True, 2457.0, "2457", 2431, 2505, 2699, 2760):
            with self.subTest(item=bad), self.assertRaises(ValueError):
                audit.report(item=bad)

    def test_reversed_slots_and_single_prefix(self):
        a, = audit.report(item=2698)["entries"]
        b, = audit.report(item=2706)["entries"]
        self.assertEqual(a["comparison"]["slots"], [[5, 2699], [6, 2698]])
        self.assertEqual(a["before"][0], [[5, 2698], [6, 2699]])
        self.assertTrue(a["comparison"]["same_delivery_items"])
        self.assertFalse(a["comparison"]["inserted_slot_matches"])
        self.assertTrue(b["comparison"]["matches_initial_slots"])
        self.assertTrue(b["comparison"]["matches_delivery_slots"])
        self.assertNotIn("post", b["reference"])
        self.assertEqual(b["reference"]["stop"], audit.ruri.SERVICE)

    def test_poru_inputs_are_distinct(self):
        a, b = [r for r in self.rows if r["number"] == 65]
        self.assertEqual(a["reference"]["input_position"], ["service_inputs", "first"])
        self.assertEqual(b["reference"]["input_position"], ["service_inputs", "second"])
        self.assertEqual(a["comparison"]["slots"], b["reference"]["input"][0])
        self.assertFalse(a["comparison"]["matches_delivery_slots"])
        self.assertTrue(b["comparison"]["matches_delivery_slots"])
        self.assertFalse(b["comparison"]["input_fields_match_initial"])
        self.assertNotEqual(a["reference"]["position"], b["reference"]["position"])

    def test_wrong_reference_or_invented_return(self):
        for fault in ("variant", "group", "grant", "post", "swap"):
            material, collected, linked = deepcopy((self.material, self.collected, self.linked))
            if fault == "variant":
                collected["private_scope"]["unlinked_variants"].pop()
            elif fault == "group":
                linked["links"][0]["group"] = 405
            elif fault == "grant":
                entry, = (r for r in material["entries"] if r["number"] == 65)
                entry["materials"][0]["declared_grants"][0][1] = 2
            elif fault == "post":
                material["warp_prefixes"][0]["post"] = []
            else:
                material["warp_prefixes"][2:] = material["warp_prefixes"][2:][::-1]
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                audit._references(material, collected, linked)

    def test_wrong_trial_or_debit(self):
        a, b, _ = [r for r in self.trials["entries"] if r["number"] == 17]
        for fault in ("trace", "slot", "origin", "predecessor"):
            row = deepcopy(a)
            if fault == "trace":
                row["position"] = row["steps"][0]["position"] = b["position"]
            elif fault == "slot":
                row["delivery_removed"][0]["slot"] = 6
            elif fault == "origin":
                row["delivery_removed"][-1].update(origin="initial", step=None)
            else:
                row["post"][0].reverse()
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                list(audit._slots(row, self.ends[row["finish_position"]], self.singles, self.refs))
        row, = audit.report(item=2698)["entries"]
        row["reference"]["same_slot_prefix"] = True
        with self.assertRaises(ValueError):
            audit._compare(row["reference"], row["slot"], row["item"], row["initial"], row["before"])

    def test_bad_overlap_or_additional_insertion(self):
        for fault in ("duplicate", "conflict", "index", "added"):
            contacts = deepcopy(self.trials["contacts"])
            shared = next(c for c in contacts if c["index"] is not None)
            if fault == "duplicate":
                contacts[-1] = contacts[0]
            elif fault == "conflict":
                shared["trace"] = ""
            elif fault == "index":
                shared["index"] = None
            else:
                extra = next(c for c in contacts if c["index"] is None and c["added"])
                extra["added"][0][1] = 2698
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                audit._returned(contacts, self.ends)
