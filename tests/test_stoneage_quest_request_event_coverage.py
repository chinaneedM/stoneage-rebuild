from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from tools import stoneage_quest_request_event_coverage as audit


class EventCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks = audit._source(audit.frozen_catalogue())
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.by_key = {(r["script"], r["ordinal"]):r for r in cls.rows}

    def test_complete_and_disjoint(self):
        d = self.doc
        self.assertEqual(set(self.blocks), set(self.by_key))
        self.assertEqual((d["scripts"], d["scripts_with_sections"]), (295,294))
        self.assertEqual((d["summary"]["sections"], d["summary"]["parsed"], d["summary"]["groups"]),
                         (1349,1329,2732))
        self.assertEqual(d["summary"]["selected_sections"], 1292)
        self.assertEqual(d["summary"]["selected_groups"], 2361)
        self.assertFalse(any(d["limits"].values()))

    def test_four_denominators(self):
        expected = {"REQUEST":(81,92,81,92), "ACCEPT":(494,654,476,613),
                    "MESSAGE":(769,1979,730,1649), "CLEAN":(5,7,5,7)}
        for kind, item in self.doc["by_type"].items():
            self.assertEqual(tuple(item[k] for k in ("sections","groups","selected_sections","selected_groups")),
                             expected[kind])
        self.assertEqual(self.doc["summary"]["baseline_groups"]["selected"], 2261)
        self.assertEqual(self.doc["summary"]["additional_groups"], 100)

    def test_supplement_does_not_erase_baseline(self):
        for p,i in audit.flags.EXTRA_ITEMS:
            r = self.by_key[p,i]
            self.assertEqual((r["groups"],r["additional_groups"]), (["redirected"],[1]))
        supplements = list(audit._supplements())
        self.assertEqual(len(supplements), 100)
        self.assertEqual(sum(r[3] == "selected" for r in supplements), 95)
        self.assertEqual(sum(r[4] == "word" for r in supplements), 48)
        self.assertEqual(audit.alternates.report()["summary"]["zero_level_selected"], 7)

    def test_gaps_never_count_synthetic_groups(self):
        report = audit.gaps(self.doc)
        self.assertEqual((report["sections"], report["groups"]), (98,371))
        self.assertEqual(report["reasons"], dict(redirected=337, masked=23, service_stop=8, held=3))
        self.assertEqual(report["unresolved"], dict(prior_dr=5,malformed=5,time_stop=10))
        for row in report["entries"]:
            self.assertNotEqual(bool(row["missing"]),bool(row["unresolved"]))
            entry = self.by_key[row["script"],row["ordinal"]]
            self.assertFalse(set(entry["additional_groups"]) & {j for j,_ in row["missing"]})

    def test_ordinal_matters_even_for_equal_section_digests(self):
        p = audit.ordinary.DUPLICATE
        self.assertEqual(self.by_key[p,2]["section"],self.by_key[p,3]["section"])
        self.assertEqual([self.by_key[p,i]["groups"] for i in (2,3,4)], [["held"]]*3)
        moved = [self.by_key[p,3] if r is self.by_key[p,2] else r for r in self.rows]
        with self.assertRaises(ValueError):
            audit._validate(self.blocks, moved)

    def test_reject_changed_identity_and_false_credit(self):
        for changed in (dict(section="0"*64),dict(ordinal=True),dict(groups=["confirmed"]),
                        dict(groups=["selected"],additional_groups=[1])):
            rows = [dict(self.rows[0],**changed), *self.rows[1:]]
            with self.subTest(change=changed), self.assertRaises(ValueError):
                audit._validate(self.blocks,rows)
        d = deepcopy(self.doc)
        d["entries"][0]["groups"] = ["unobserved"]
        with self.assertRaises(ValueError):
            audit.gaps(d)

    def test_missing_private_inputs_cannot_fall_back_to_public(self):
        with tempfile.TemporaryDirectory() as root, self.assertRaises((ValueError,FileNotFoundError)):
            audit._source(audit.frozen_catalogue(), Path(root))
