from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_minus_openings as audit


class MinusOpenings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        cls.data = audit.report()
        cls.rows = {(x["script"], x["ordinal"], x["group"], x["case"]): x for x in cls.data["entries"]}

    def test_scope(self):
        self.assertEqual(self.doc["summary"], dict(scripts=113, sections=287, groups=411,
                         selected=395, selected_sections=286, redirected=16, contrasts=6,
                         remapped=6, keywords=4, offers=372, alternatives=20, notices=3))
        self.assertEqual(len(self.rows), 417)
        self.assertEqual(Counter(k[-1] for k in self.rows), dict(standard=411, without160=1, no_word=4, with2769=1))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_same_window_different_target(self):
        first = self.rows["giiru/event/event30_1", 0, 1, "standard"]
        later = self.rows["giiru/event/event30_1", 4, 1, "standard"]
        self.assertEqual(first["header"], later["header"])
        self.assertEqual(later["selected"], [0, 1])
        self.assertEqual((first["status"], later["status"]), ("selected", "redirected"))
        self.assertNotEqual(first["section"], later["section"])

    def test_physical_shift_is_not_a_redirect(self):
        for i in range(5, 11):
            row = self.rows[audit.roster.GAP[0], i, 1, "standard"]
            self.assertEqual((row["physical_selected"], row["selected"]), ([i+1, 1], [i, 1]))
            self.assertEqual(row["status"], "selected")
        with self.assertRaises(ValueError):
            audit.roster._logical(audit.roster.GAP[0], [3, 1])

    def test_extra_inputs_never_promote_a_group(self):
        self.assertEqual(self.rows[(*audit.PRECEDING, "without160")]["selected"], [2, 1])
        self.assertIsNone(self.rows[(*audit.PRECEDING, "without160")]["header"])
        self.assertEqual(self.rows[(*audit.PRECEDING, "standard")]["selected"], [4, 1])
        self.assertEqual(self.rows[(*audit.WITH_ITEM, "with2769")]["selected"], [0, 1])
        self.assertEqual(self.rows[(*audit.WITH_ITEM, "standard")]["selected"], [2, 1])
        for p, i in audit.WORDS:
            self.assertTrue(self.rows[p, i, 1, "standard"]["keyword"])
            self.assertEqual(self.rows[p, i, 1, "no_word"]["header"], [0, 4, 231])

    def test_group_priority(self):
        for n in (1, 2, 3):
            p = "sainasu/event/nevent03_"+str(n)
            for i, j in ((1, 2), (1, 3), (2, 3)):
                row = self.rows[p, i, j, "standard"]
                self.assertEqual(row["selected"], [i, 1])
                self.assertEqual(row["status"], "redirected")

    def test_vector_checks_quantities_and_bounds(self):
        def vector(expression):
            return audit._vector(audit._terms(expression)[0])
        self.assertEqual(vector("ITEM=7*3&LV>3&LV<7&NOWEV=2&ENDEV!=3"), [[7, 7, 7], [2], [], 4])
        for expr in ("LV>3&LV<4", "ITEM=7&ITEM!=7", "PET=3", "ITEM=8*16", "ITEM!=7*1", "LV=2"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                vector(expr)

    def test_tamper_and_scope_rejected(self):
        for k in ("scans", "inputs", "limits", "flag_reads_sha256"):
            d = deepcopy(self.doc)
            if k == "limits":
                d[k]["reward"] = True
            elif k == "flag_reads_sha256":
                d[k] = "0"*64
            else:
                d[k].pop()
            with self.subTest(key=k), patch.object(audit, "_load", return_value=d), self.assertRaises(ValueError):
                audit.collect()
