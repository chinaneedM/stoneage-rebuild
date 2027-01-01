from types import SimpleNamespace
import unittest

from tools import stoneage_quest_station_credit_inputs as audit


class CreditInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.targets, _, _ = audit.targets()
        cls.rows = {i:t[0] for i,t in cls.targets.items()}

    def test_archive_coverage(self):
        rows = list(self.rows.values())
        self.assertEqual(len(rows), 87)
        self.assertEqual(len({r["script"] for r in rows}), 11)
        self.assertEqual(len({r["catalogue_index"] for r in rows}), 78)
        self.assertTrue(all(r["fixture_gold"] == 99 and r["display"] == [] for r in rows))
        self.assertEqual(sum(len(r["adjacent"])+len(r["witnesses"]) for r in rows), 53)

    def test_physical_and_catalogue_indices(self):
        moved = [i for i,r in self.rows.items() if r["selected"] != r["physical_selected"]]
        self.assertEqual(moved, list(range(22,28)))
        for i in moved:
            r = self.rows[i]
            self.assertEqual(r["physical_selected"], [r["ordinal"]+1, 1])

    def test_one_section_ten_distinct_inputs(self):
        for i in range(75,85):
            r = self.rows[i]
            self.assertEqual(r["group"], i-74)
            self.assertEqual(r["getstone"], 1149)
            self.assertEqual(r["before"][0], [[5,2708], [6,2709+i-75]])
            self.assertEqual(r["debit"]["terms"], [[2708, None]])

    def test_only_declared_item_case_retains_full_input(self):
        self.assertEqual([i for i,r in self.rows.items() if r["declared_items"]], [163])
        r = self.rows[163]
        self.assertEqual(r["declared_items"], [2481])
        self.assertEqual([v for _,v in r["before"][0]], [2478]+[2468]*14)
        self.assertEqual(r["getstone"], 20000)

    def test_material_contrasts_preserve_earlier_slots(self):
        changes = list(audit.contrasts(self.targets))
        self.assertEqual([i for i,_,_ in changes], [14,*range(164,177)])
        for i, item, (row, actor, scan) in changes:
            original, state, opening = self.targets[i]
            self.assertEqual(actor.ids, (*state.ids, item))
            self.assertEqual(row["before"][0][:-1], original["before"][0])
            self.assertEqual(scan, opening)
            self.assertEqual(item, 20025 if i == 14 else 2467)
            self.assertLessEqual(len(actor.ids), 15)

    def test_same_item_different_credits(self):
        rows = [self.rows[i] for i in (318,319,320)]
        self.assertEqual([r["getstone"] for r in rows], [100,80,100])
        self.assertEqual([r["before"][0] for r in rows], [[[5,18560]]]*3)
        self.assertEqual(len({r["script"] for r in rows}), 3)

    def test_stage_rejects_premature_and_wrong_writes(self):
        def check(reply, header, gold):
            row = dict(stop="return", writes=[gold], cleared=[], inserted=[], requested=[], prices=[80])
            def step(*args):
                probe.gold = gold
                return row, {}, {}
            probe = SimpleNamespace(gold=99, display=80, fixture_gold=99, ops=[], step=step, state=lambda bag:[])
            return audit.CreditCheck.stage(probe, None, {}, {}, header, reply)
        with self.assertRaisesRegex(ValueError, "early change"):
            check(4, [0,12,235], 179)
        with self.assertRaisesRegex(ValueError, "unmatched balance"):
            check(1, [0,1,430], 199)
        self.assertEqual(check(1, [0,1,430], 179)[0]["balance"], 179)
