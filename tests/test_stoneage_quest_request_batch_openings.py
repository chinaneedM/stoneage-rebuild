"""Keep source condition groups, observed selections and controls separate."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_batch_openings as batch


class BatchOpeningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = batch.report()
        cls.entries = {r["index"]: r for r in cls.doc["entries"]}

    def test_all_declarations_are_covered_without_award_inference(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["summary"], dict(
            sections=31, roles=dict(ACCEPT=30, MESSAGE=1), inputs=43,
            primary=dict(selected=34, redirected=9), primary_declines=3,
            controls=33, comparison=dict(selected=5, redirected=14, no_match=13, guard=1),
            control_declines=2))
        grants = batch.grants.report()["grants"]
        self.assertEqual(set(self.entries), {n for n, r in enumerate(grants)
                                             if len(r["terms"]) > 1 or any((q or 0) > 1 for _, q in r["terms"])})
        for n, entry in self.entries.items():
            self.assertEqual({k: entry[k] for k in grants[n]}, grants[n])
            for row in entry["openings"] + entry["controls"]:
                self.assertTrue({"post", "requested", "inserted", "completed"}.isdisjoint(row))

    def test_every_file_position_resolves_in_the_original_source(self):
        docs = {m.NAME: m.collect() for m in (batch.ordinary, batch.other, batch.minus)}
        docs.update({m.NAME: m.load_report() for m in (batch.roster, batch.messages)})
        self.assertEqual(set(docs), set(self.doc["sources"]))
        seen = set()
        counts = Counter()
        for entry in self.entries.values():
            for r in entry["openings"] + entry["controls"]:
                key = r["source"], tuple(r["position"])
                self.assertNotIn(key, seen)
                seen.add(key)
                counts[key[0]] += 1
                raw = source = docs[key[0]]
                for k in key[1]:
                    raw = raw[k]
                self.assertEqual(batch.digest(raw), r["trace"])
                for k in r["input_position"]:
                    source = source[k]
                if key[0] in (batch.ordinary.NAME, batch.minus.NAME):
                    self.assertEqual(r["before"], [[list(pair) for pair in enumerate(source[0], 5)], *source[1:], 20])
                elif key[0] == batch.other.NAME:
                    self.assertEqual(source, [entry["script"], *r["target"], r["case"]])
                elif key[0] == batch.roster.NAME or r["case"] == "standard":
                    self.assertEqual(source, r["before"])
        self.assertEqual(counts, {batch.ordinary.NAME: 3, batch.minus.NAME: 27, batch.other.NAME: 24,
                                  batch.roster.NAME: 18, batch.messages.NAME: 4})

    def test_same_inventory_and_same_declaration_but_different_active_flag(self):
        normal, extra = (self.entries[i] for i in (187, 188))
        self.assertEqual((normal["script"], normal["terms"]), (extra["script"], extra["terms"]))
        left, right = normal["openings"][0], extra["openings"][0]
        self.assertEqual(left["position"], ["openings", 15])
        self.assertEqual((right["position"], right["input_position"]), (["scans", 162], ["inputs", 159]))
        self.assertEqual(left["before"], [[[5, 2465]], [18], [], 1, 20])
        self.assertEqual(right["before"], [[[5, 2465]], [], [], 1, 20])
        self.assertEqual((left["selected"], right["selected"]), ([2, 1], [3, 1]))
        self.assertNotEqual(left["selected_section"], right["selected_section"])

    def test_group_changes_are_not_section_changes(self):
        for start in (371, 375, 379):
            for offset, groups, sizes in ((1, [1, 1, 1], [11, 12, 13]), (2, [1, 2, 1], [9, 8, 10])):
                entry = self.entries[start+offset]
                rows = entry["openings"]
                self.assertEqual([r["target"] for r in rows], [[offset, i] for i in (1, 2, 3)])
                self.assertEqual([r["selected"] for r in rows], [[offset, i] for i in groups])
                self.assertEqual([len(r["before"][0]) for r in rows], sizes)
                self.assertEqual({r["selected_section"] for r in rows}, {entry["section"]})

    def test_roster_shortening_redirects_and_guard_has_no_observed_selection(self):
        for start in (201, 210, 219):
            for offset in range(3):
                entry = self.entries[start+offset]
                primary, short = entry["openings"][0], entry["controls"][0]
                self.assertEqual(primary["before"], short["before"])
                self.assertEqual(primary["roster"][:-1], short["roster"])
                self.assertEqual(short["selected"], [3+offset, 1])
                self.assertEqual(short["status"], "redirected")
                self.assertNotEqual(primary["selected_section"], short["selected_section"])
        team = self.entries[322]
        self.assertEqual(team["openings"][0]["roster"], [[720, 0, 30]])
        controls = {r["case"]: r for r in team["controls"]}
        below = controls["below"]
        self.assertEqual(below["stop"], "early_write_guard")
        self.assertIsNone(below["selected"])
        self.assertIsNone(below["header"])
        self.assertIsNone(below["declined"])
        self.assertTrue(controls["fifth"]["declined"])
        self.assertEqual(len(controls["fifth"]["roster"]), 5)

    def test_message_capacity_and_decline_are_separate(self):
        msg = self.entries[299]
        self.assertEqual(msg["terms"], [[18544, 2]])
        records = msg["openings"] + msg["controls"]
        self.assertEqual([len(r["before"][0]) for r in records], [0, 13, 14, 15])
        self.assertEqual([r["header"] for r in records], [[0, 4, 231]]*2 + [[0, 1, 231]]*2)
        self.assertTrue(all(r["declined"] is None for r in records))
        for i in (137, 322, 348):
            self.assertIs(self.entries[i]["openings"][0]["declined"], True)

    def test_relabelled_input_and_duplicate_position_are_rejected(self):
        groups = {(r["script"], r["ordinal"]): len(r["openings"]) for r in self.doc["entries"]}
        for k, value in (("selected", [0, True]), ("before", [[], [], [], 1, 20]),
                         ("input_position", ["cases", 1]), ("trace", "f"*64)):
            entries = deepcopy(self.doc["entries"])
            entries[0]["openings"][0][k] = value
            with self.subTest(key=k), self.assertRaises(ValueError):
                batch._validate(entries, groups)
        entries = deepcopy(self.doc["entries"])
        entries[0]["controls"][0]["position"] = entries[0]["openings"][0]["position"]
        with self.assertRaisesRegex(ValueError, "repeated input reference"):
            batch._validate(entries, groups)
        self.assertEqual(batch.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
