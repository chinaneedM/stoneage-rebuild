from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_redirects as audit


class MessageRedirects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.blocks = {audit._key(r): r for r in audit.frozen_catalogue()["source_event_blocks"]}

    def test_exact_outstanding_groups(self):
        self.assertEqual(self.doc["summary"], dict(
            groups=321, sections=31, controls=16, scopes=dict(same_section=9, cross_section=311,
                                                            uncatalogued=1),
            reasons=dict(long_identical=274, long_additional_end=33, bait_sibling=8, contained=4,
                         uncatalogued_physical=1, identical_roster_accept=1)))
        self.assertEqual(len({audit._identity(r) for r in self.rows}), 321)
        self.assertEqual(audit.digest(self.rows), self.doc["entries_sha256"])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_destination_is_a_separate_source_identity(self):
        for row in self.rows:
            p, i, j = audit._identity(row)
            self.assertEqual(row["section"], self.blocks[p, i][audit.SECTION])
            if row["selected"] is not None:
                n, g = row["selected"]
                self.assertLess((n, g), (i, j))
                prior = self.blocks[p, n]
                self.assertEqual(row["selected_section"], prior[audit.SECTION])
                self.assertEqual(row["selected_type"], prior["raw_type"])
        offer, = [r for r in self.rows if r["selected_type"] == "ACCEPT"]
        self.assertEqual(audit._identity(offer), ("sainasu/event/event15_1", 5, 1))
        self.assertEqual(offer["selected"], [1, 1])
        self.assertEqual(offer["header"], [0, 12, 235])

    def test_sibling_selections_are_not_replaced_by_controls(self):
        siblings = [r for r in self.rows if r["reason"] == "bait_sibling"]
        self.assertEqual([r["group"] for r in siblings], list(range(5, 13)))
        self.assertEqual([r["selected"] for r in siblings], [[22, i] for i in range(1, 5)]*2)
        self.assertEqual(Counter(r["status"] for r in self.doc["controls"]),
                         {"selected": 4, "redirected": 12})
        for trial in self.doc["controls"]:
            if trial["mask"]:
                self.assertLess(trial["selected"][0], 22)
                self.assertEqual(trial["header"], [0, 12, 235])

    def test_extra_physical_section_never_claims_a_catalogue_hit(self):
        extra, = [r for r in self.rows if r["selected"] is None]
        self.assertEqual(audit._identity(extra), ("poru/boy01", 2, 1))
        self.assertEqual(extra["physical_selected"], [2, 1])
        self.assertIsNone(extra["selected_section"])
        self.assertIsNone(extra["selected_type"])
        self.assertEqual(extra["status"], "redirected")

    def test_duplicated_group_and_changed_destination_fail_closed(self):
        data = [(r, r["reason"]) for r in self.rows]
        with self.assertRaises(ValueError):
            audit._join(data[:-1] + data[:1], self.blocks)
        for reason, change in (("uncatalogued_physical", dict(selected=[1, 1])),
                               ("bait_sibling", dict(selected=[22, 4])),
                               ("long_identical", dict(section="0"*64)),
                               ("long_additional_end", dict(group=False))):
            bad = deepcopy(data)
            next(r for r, label in bad if label == reason).update(change)
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                audit._join(bad, self.blocks)


if __name__ == "__main__":
    unittest.main()
