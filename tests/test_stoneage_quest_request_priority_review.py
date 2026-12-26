from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_priority_review as qa


class PriorityReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = qa._sources()
        cls.doc = qa._report(*cls.inputs)
        cls.rows = cls.doc["entries"]
        cls.stations = {r["station"]: r for r in cls.rows if r["status"] == "masked"}

    def test_original_outcomes_are_disjoint(self):
        self.assertEqual(len({qa._key(r)[:3] for r in self.rows}), 361)
        self.assertEqual(self.doc["summary"]["outcomes"], dict(redirected=338, masked=23))
        self.assertEqual(self.doc["summary"]["sections"], 68)
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(Counter(r["basis"] for r in self.rows if r["status"] == "redirected"),
                         dict(literal_comparison=318, inventory_controls=9, quantity_inputs=9, position=2))

    def test_contained_groups_use_individual_terms(self):
        contained = {qa._key(r)[:3]: r["relation"] for r in self.rows if r["reason"] == "contained"}
        self.assertEqual(contained, {("giiru/event/garunaev3", 11, 1): "identical",
                                     ("quiz/equiz_02", 5, 1): "identical",
                                     ("giiru/event/event30_1", 5, 3): "additional_active_29",
                                     ("giiru/event/sink/sink02", 10, 1): "additional_level_above_0"})
        counts = Counter(r["relation"] for r in self.rows if r["basis"] == "literal_comparison")
        self.assertEqual(counts, dict(identical=281, reordered=1, additional_end_2=33,
                                      additional_active_29=2, additional_level_above_0=1))
        atom = ["NOWEV", "=", 29, None, None]
        with self.assertRaises(ValueError):
            qa._contained([atom], [atom, atom])
        with self.assertRaises(ValueError):
            qa._contained([atom, ["LV", ">", 1, None, None]], [atom])

    def test_quantity_interface_preserves_exact_targets(self):
        keys = qa.outputs()
        counts = [r for r in self.rows if r["basis"] == "quantity_inputs"]
        self.assertEqual(keys, [qa._key(r) for r in counts])
        self.assertEqual([k[:3] for k in keys], [(f"sainasu/event/nevent03_{n}", i, j)
                         for n in (1, 2, 3) for i, j in ((1, 2), (1, 3), (2, 3))])
        self.assertEqual([(r["baseline_units"], r["target_units"]) for r in counts],
                         [(11, 12), (11, 13), (9, 10)]*3)
        with self.assertRaises(ValueError):
            qa._count_keys(counts[:-1] + [dict(counts[-1], section=counts[0]["section"])])

    def test_physical_position_cannot_gain_group_credit(self):
        positions = {r["relation"]: r for r in self.rows if r["basis"] == "position"}
        duplicate = positions["duplicate_section"]
        self.assertEqual((duplicate["ordinal"], duplicate["selected"]), (3, [2, 1]))
        self.assertEqual(duplicate["section"], duplicate["selected_section"])
        other = positions["outside_catalogue"]
        self.assertIsNone(other["selected"])
        self.assertEqual(other["physical_selected"], [2, 1])

    def test_every_station_and_bag_order(self):
        self.assertEqual(set(self.stations), set(range(1, 24)))
        self.assertEqual(self.doc["station_input"], dict(now=[28], end=[], level=31))
        seen = set()
        for site, row in self.stations.items():
            a, b = row["materials"]
            cells = row["cells"]
            self.assertEqual([c["present"] for c in cells], [[], [a], [b], [a, b]])
            self.assertEqual([c["selected"] for c in cells], [[2, 1], [0, 1], [1, 1], [0, 1]])
            self.assertEqual([c["present"] for c in cells if [2, 2] in c["true_groups"]],
                             [[], [b if site == 5 else a]])
            self.assertEqual([t["ids"] for c in cells for t in c["trials"]],
                             [[], [a], [b], [a, b], [b, a]])
            for c in cells:
                for trial in c["trials"]:
                    n = trial["opening_index"]
                    seen.add(n)
                    self.assertEqual(self.inputs[2]["openings"][n][:2], [c["selected"], [0, 12, 235]])
        self.assertEqual(len(seen), 115)
        self.assertEqual(self.doc["summary"]["station_cells"], 92)
        self.assertEqual(self.doc["summary"]["station_cells_matching_second"], 46)

    def test_projection_rejects_substitution_and_duplicates(self):
        rows = self.inputs[0]
        for change in (dict(group=True), dict(selected=None), dict(reason="contained"),
                       dict(section=""), dict(status="selected")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                qa._bound([dict(rows[0], **change), *rows[1:]])
        with self.assertRaises(ValueError):
            qa._bound(rows[:-1] + rows[:1])

    def test_reverse_order_witness_and_recheck_required(self):
        _, targets, doc, *_ = self.inputs
        row = self.stations[5]
        ids = tuple(reversed(row["materials"]))
        key = row["script"], ids
        witnesses = qa._witnesses(targets, doc)
        n, scan = witnesses[key]
        for field, bad in enumerate(([1, 1], [0, 32, 235], [0], [1, True])):
            changed = deepcopy(scan)
            changed[field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                qa._station(row, targets, {**witnesses, key: (n, changed)})
        del witnesses[key]
        with self.assertRaises(ValueError):
            qa._station(row, targets, witnesses)

    def test_fifth_station_requires_its_own_order_and_owner(self):
        _, targets, doc, *_ = self.inputs
        row = self.stations[5]
        key = row["script"], 2
        for change in (dict(condition=targets[self.stations[1]["script"], 2]["condition"]),
                       dict(owners=[[qa.stations.CREATE, 1]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                qa._station(row, {**targets, key: dict(targets[key], **change)}, qa._witnesses(targets, doc))


if __name__ == "__main__":
    unittest.main()
