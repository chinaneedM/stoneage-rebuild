from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_openings as audit


class MessageOpenings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        rows = audit.report()["entries"]
        cls.entries = {(r["script"], r["ordinal"], r["group"]): r for r in rows}

    def test_scope(self):
        s = self.doc["summary"]
        self.assertEqual((len(self.entries), s["scripts"], s["sections"], s["selected_sections"]),
                         (1046, 238, 568, 538))
        self.assertEqual(s["outcomes"], dict(selected=990, redirected=52, service_stop=1, held=3))
        self.assertEqual(s["selected_without_header"], 42)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_physical_extra_is_not_a_catalogue_hit(self):
        p, i = audit.EXTRA
        r = self.entries[p, i, 1]
        self.assertEqual((r["selected"], r["physical_selected"], r["status"]), (None, [2,1], "redirected"))
        for n in (3,4):
            row = self.entries[p,n,1]
            self.assertEqual((row["selected"], row["physical_selected"]), ([n,1], [n+1,1]))
            self.assertEqual(row["status"], "selected")

    def test_duplicate_and_later_section_held(self):
        for n in (2,3,4):
            row = self.entries[audit.DUPLICATE,n,1]
            self.assertEqual((row["status"],row["header"],row["selected"]), ("held",None,None))
        self.assertEqual(self.entries[audit.DUPLICATE,2,1]["section"], self.entries[audit.DUPLICATE,3,1]["section"])

    def test_service_has_no_result(self):
        r = self.entries["jaruga/event/oev_ed1",1,1]
        self.assertEqual((r["status"],r["stop"],r["header"]), ("service_stop","_NPC_EventAddPet",None))
        self.assertEqual(r["selected"], [0,1])
        self.assertIsNone(r["effect"])

    def test_credit_belongs_to_earlier_section(self):
        row, = [r for r in self.entries.values() if r["effect"] is not None]
        self.assertEqual((row["script"],row["ordinal"],row["selected"]), ("poru/team01",4,[1,1]))
        self.assertEqual(row["effect"][2:4], [[18556],[6]])
        self.assertEqual(row["status"], "redirected")

    def test_reordered_or_invalid_receipt(self):
        for key in ("inputs","indices","patterns","limits"):
            d = deepcopy(self.doc)
            if key == "indices":
                d[key][0] = True
            elif key == "limits":
                d[key]["reply"] = True
            else:
                d[key].reverse()
            with patch.object(audit, "_load", return_value=d), self.assertRaises(ValueError):
                audit.collect()
