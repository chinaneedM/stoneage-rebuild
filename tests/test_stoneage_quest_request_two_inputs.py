from copy import deepcopy
import unittest

from tools import stoneage_quest_request_two_inputs as inp


class DraftWindows(unittest.TestCase):
    def test_item_settings_are_not_grants(self):
        r = inp.report()
        self.assertEqual(r["absent"], tuple(range(2993, 3000)))
        self.assertEqual(r["configured"][-2:], (None, None))
        self.assertEqual([n for n, line, pin in r["present"]], [3666, 3678, 3696, 3708, 3726, 3738])
        self.assertFalse(any(r["limits"].values()))

    def test_both_bags_preserve_direction_and_grant_slot(self):
        cases = inp.report()["cases"]
        self.assertEqual(len(cases), 8)
        for r in cases:
            birth = r["birth"]
            first = 22 if birth in (1, 4) else 21
            self.assertEqual((r["origin"], r["target"]), (first, 43-first))
            ids = inp.BAGS[r["bag"]]
            s = 5 + len(ids)
            a, b = r["pair"]
            self.assertEqual(a["fields"], [[8, 30], [8, 30], []])
            self.assertEqual(a["selected"][0], [2, 1 if birth <= 2 else 2])
            self.assertEqual(b["fields"], [[], [], []])
            self.assertEqual(b["selected"][0], [1, 1])
            self.assertEqual((a["inserted"], b["cleared"], b["inserted"]), ([s], [s], [s]))
            self.assertEqual(b["post"][1:], [[], [2], 1, 60])
            self.assertEqual(b["post"][0][:-1], [[k, n] for k, n in enumerate(ids, 5)])
            self.assertEqual(b["post"][0][-1], [s, 2414 if first == 22 else 2415])

    def test_reject_non_matching_window_inventory_and_birth(self):
        cases = inp.report()["cases"]
        for fault in ("earlier", "wrong_slot", "unset", "bool", "no_delivery", "different_item"):
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                drafts = inp.birth.report()["drafts"]
                data = deepcopy(cases)
                source = deepcopy(inp.DEFINED)
                if fault == "earlier":
                    data[0]["pair"][0]["post"][-1] = 20
                elif fault == "wrong_slot":
                    data[1]["pair"][1]["inserted"] = [5]
                elif fault == "unset":
                    drafts[0].pop("field30")
                elif fault == "bool":
                    drafts[0]["field30"] = True
                elif fault == "no_delivery":
                    data[4]["pair"].pop()
                else:
                    source[0][0] = 2999
                inp._check(source, drafts, data)
