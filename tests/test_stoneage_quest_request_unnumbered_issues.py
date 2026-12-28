"""Keep negative-number request groups, joint openings and physical issues separate."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_unnumbered_issues as audit


class UnnumberedIssues(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.index = audit.conditions.request_index()
        cls.first = audit.anon.load_report()
        cls.second = audit.conditions.load_report()
        cls.places = audit.owners.report()
        cls.sections = audit._sections(cls.index, cls.first, cls.places)
        cls.groups = audit.conditions._resolve(cls.index["requests"], cls.second["supplements"])

    def at(self, index):
        entry, = (r for r in self.rows if r["opening"]["position"][-1] == index)
        return entry

    def scans(self):
        return audit._openings(self.sections, audit.conditions._cases(self.groups), self.second["observations"])

    def test_section_and_group_totals(self):
        self.assertEqual(self.doc["summary"], dict(
            sections=23, scripts=17, owners=17, groups=30, joint_openings=7,
            section_results=dict(issued=18, no_issue=5), group_results=dict(issued=21, no_issue=9),
            group_debits=dict(cleared=2, retained=6, none=22), issued_phases={"1": 18, "2": 3},
            retained_slots=8, reused_slots=2, first_traces=17, receipt_traces=26, distinct_posts=24))
        self.assertEqual(self.doc["sha256"], audit.digest([self.rows, self.doc["joint"]]))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([r["opening"]["position"][1] for r in self.rows],
                         [10, 13, 37, 47, 52, 58, 61, 68, 78, 84, 91, 94, 101, 103, 106, 108,
                          111, 117, 122, 128, 130, 134, 136, 172, 174, 177, 263, 266, 277, 279])

    def test_both_addresses_and_unchanged_flags(self):
        self.assertEqual(len({(r["source"], tuple(r["position"])) for r in self.rows}), 30)
        for r in self.rows:
            first = r["group"] == 1
            doc, source = (self.first, audit.anon) if first else (self.second, audit.conditions)
            field = "observations" if first else "second_unnumbered"
            self.assertEqual((r["source"], r["blob"], r["position"]), (source.NAME, source.BLOB, [field, r["key"]]))
            raw = doc[field][r["key"]]
            self.assertEqual(r["trace"], audit.digest(raw))
            opening = r["opening"]
            self.assertEqual((opening["source"], opening["blob"]), (audit.conditions.NAME, audit.conditions.BLOB))
            observed = self.second["observations"][opening["position"][1]]
            self.assertEqual(observed, [[r["ordinal"], r["group"]], "return", [0, *raw["headers"][0]], False, None])
            self.assertEqual(opening["trace"], audit.digest(observed))
            self.assertEqual(r["before"][1:], raw["post"][1:])
            self.assertNotIn(-1, raw["post"][1] + raw["post"][2])
            if r["added"]:
                self.assertEqual(r["changes"][0][1][-1], ["take", -1])
                self.assertEqual(r["replies"][r["take_phase"]-1], 4)

    def test_joint_priority_has_no_attached_delivery_or_reply(self):
        joint = self.doc["joint"]
        self.assertEqual([r["opening"]["position"][1] for r in joint], [57, 64, 90, 97, 105, 110, 284])
        for r in joint:
            self.assertEqual(r["opening"]["selected"], [r["ordinal"], 1])
            self.assertFalse({"replies", "post", "added", "requested"} & r.keys())
            independent = [s for s in self.rows if s["key"] == r["key"]]
            self.assertEqual([s["group"] for s in independent], [1, 2])
            self.assertNotIn(r["opening"]["before"], [s["before"] for s in independent])
        a, b = self.at(277), self.at(279)
        self.assertEqual(a["before"], [[], [], [], 35, 20])
        self.assertEqual(b["before"], [[], [], [4, 32, 33, 34], 1, 20])
        self.assertEqual((a["replies"], b["replies"]), ([32, 4, 32, 1], [32, 4, 32, 1]))
        self.assertEqual((a["added"], b["added"]), ([[5, 2603]], [[5, 2603]]))

    def test_declared_items_and_physical_slots(self):
        for index, old, new in ((37, 2500, 2501), (68, 2499, 2502)):
            r = self.at(index)
            self.assertEqual((r["removed"], r["added"]), ([[5, old]], [[5, new]]))
            self.assertEqual(r["retained"], [])
        for index in (47, 52):
            r = self.at(index)
            self.assertEqual((r["retained"], r["added"]), ([[5, 2391], [6, 2395]], [[7, 2393]]))
            self.assertFalse(r["cleared"])
        unissued = [r for r in self.rows if not r["added"]]
        self.assertEqual([r["opening"]["position"][1] for r in unissued], [58, 61, 91, 94, 101, 103, 106, 108, 111])
        for r in unissued:
            self.assertTrue(r["declared_issue"])
            self.assertEqual(r["requested"], [])
            self.assertEqual(r["before"], r["post"])

    def test_identical_numeric_records_cannot_swap_scripts_or_groups(self):
        a, b = self.at(58), self.at(91)
        self.assertEqual((a["trace"], a["before"], a["opening"]["trace"]),
                         (b["trace"], b["before"], b["opening"]["trace"]))
        self.assertNotEqual(a["script"], b["script"])
        for other in (b, self.at(61)):
            with self.assertRaises(ValueError):
                audit._receipt(self.sections[a["key"]], 1, other["opening"], a["before"], self.first, self.second)
        altered = deepcopy(self.first)
        by_key = {s["key"]: s for s in altered["sections"]}
        by_key[a["key"]]["owner"] = by_key[b["key"]]["owner"]
        with self.assertRaises(ValueError):
            audit._sections(self.index, altered, self.places)

    def test_joint_or_negative_trial_cannot_stand_in_for_an_individual_opening(self):
        key = self.at(47)["key"]
        for mode in ("missing", "joint", "selected", "header"):
            scans = self.scans()
            if mode == "missing":
                del scans[key, 2]
            elif mode == "joint":
                scans[key, 1] = scans[key, 0]
            elif mode == "selected":
                scans[key, 1] = dict(scans[key, 1], selected=[11, True])
            else:
                scans[key, 1] = dict(scans[key, 1], header=[0, 32, 234])
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._join(self.sections, self.groups, scans, self.first, self.second)
        trials = deepcopy(self.second["observations"])
        trials[37] = trials[39]
        with self.assertRaises(ValueError):
            audit._openings(self.sections, audit.conditions._cases(self.groups), trials)

    def test_wrong_calls_flags_and_slots_are_rejected(self):
        r = self.at(37)
        raw = self.first["observations"][r["key"]]
        for patch in (dict(changes=[[2, raw["changes"][0][1]]]), dict(cleared=[]),
                      dict(inserted=[5.0]), dict(requested=[2500]), dict(stop="_rand"),
                      dict(post=[r["post"][0], [-1], [], 1, 20])):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                audit._effect(self.sections[r["key"]], r["before"], dict(raw, **patch), 1)

    def test_read_results_are_isolated(self):
        changed = audit.report()
        changed["entries"][0]["opening"]["position"].clear()
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
