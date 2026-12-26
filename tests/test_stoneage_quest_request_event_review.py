from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_event_review as audit


class GapReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = audit.baseline.report()
        cls.old = audit.baseline.gaps(cls.source)
        cls.evidence = list(audit._evidence())
        cls.doc = audit._report(cls.source, cls.evidence)
        cls.remaining = list(audit._remaining(cls.doc["entries"]))

    def test_every_previous_gap_has_one_disposition(self):
        rows = self.doc["entries"]
        self.assertEqual(audit.digest(rows), audit.REVIEW_SHA256)
        self.assertEqual((len(rows), len(self.remaining)), (98,96))
        for old, row in zip(self.old["entries"], rows, strict=True):
            for name in ("script", "ordinal", "section", "kind", "unresolved"):
                self.assertEqual(old[name],row[name])
            self.assertEqual(old["missing"], [[r["group"],r["prior"]] for r in row["findings"]])
        self.assertEqual(self.old, audit.baseline.gaps(self.source))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_only_two_single_group_sections_gain_credit(self):
        old = {(r["script"],r["ordinal"]):r for r in self.source["entries"]}
        additions = [(row["script"],row["ordinal"]) for row in self.doc["entries"]
                     for f in row["findings"] if f["outcome"] == "selected"]
        self.assertEqual(additions, [(audit.ordinal.old.DUPLICATE,i) for i in (2,4)])
        self.assertTrue(all(old[k]["groups"] == ["held"] for k in additions))
        s = self.doc["summary"]
        self.assertEqual((s["selected_groups"],s["selected_sections"],s["fully_selected_sections"]),
                         (2363,1294,1253))
        self.assertEqual(s["groups"],s["selected_groups"]+s["remaining_groups"])
        self.assertEqual(s["sections"],s["fully_selected_sections"]+s["remaining_sections"])
        self.assertEqual(s["outcomes"],dict(redirected=338,masked=23,service_stop=8))

    def test_service_boundary_and_unparsed_conditions(self):
        services = [f for r in self.remaining for f in r["findings"] if f["outcome"]=="service_stop"]
        self.assertEqual(Counter(f["reason"] for f in services),
                         dict(random_fallback=1, name_lookup=2, pet_service=4, earlier_pet_service=1))
        self.assertTrue(all(f["selected"] is None for f in services))
        self.assertEqual(Counter(r["unresolved"] for r in self.remaining if not r["findings"]),
                         dict(time_stop=10, malformed=5, prior_dr=5))

    def test_no_double_entry_or_cross_section_substitution(self):
        with self.assertRaises(ValueError):
            audit._join(self.old, self.evidence[:-1])
        with self.assertRaises(ValueError):
            audit._join(self.old, self.evidence+self.evidence[:1])
        for item in (dict(section=""), dict(group=True), dict(ordinal=False)):
            bad = deepcopy(self.evidence)
            bad[0][0].update(item)
            with self.assertRaises(ValueError):
                audit._join(self.old, bad)

    def test_cannot_change_target_or_claim_success_from_stop(self):
        for prior in ("held","service_stop","masked","redirected"):
            bad = [(r,kind,"position_selected",[r["ordinal"],r["group"]]) if kind == prior
                   else (r,kind,why,hit) for r,kind,why,hit in self.evidence]
            with self.subTest(prior=prior), self.assertRaises(ValueError):
                audit._report(self.source,bad)


if __name__ == "__main__":
    unittest.main()
