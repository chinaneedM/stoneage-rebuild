import json
import unittest
from unittest.mock import patch
from tools import stoneage_quest_request_message_flags as audit


class MessageFlags(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        cls.data = audit.report()
        cls.rows = {(r["script"], r["ordinal"], r["case"]): r for r in cls.data["entries"]}

    def test_coverage(self):
        self.assertEqual(len(self.rows), 107)
        self.assertEqual(self.data["summary"], dict(sections=35, cases=107, primary=31, selected=34,
                         silent_sections=6, effects=dict(activated=1, reasserted=34, redirect_credit=6,
                                                        random_stop=41, redirect=25)))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_no_header_can_change_a_flag(self):
        first = self.rows[(*audit.SEVEN, "base")]
        self.assertEqual(first["selected"], [0, 1])
        self.assertIsNone(first["header"])
        self.assertEqual(first["effect"], "activated")
        self.assertEqual(self.rows[(*audit.SEVEN, "active")]["effect"], "reasserted")
        for tag in ("absent", "ended"):
            self.assertEqual(self.rows[(*audit.SEVEN, tag)]["effect"], "random_stop")

    def test_three_redirects_separately_observed(self):
        for key in (audit.EARLIER, *audit.EXTRA_ITEMS):
            base = self.rows[(*key, "base")]
            extra = self.rows[(*key, "ended22" if key == audit.EARLIER else "item")]
            self.assertEqual(base["effect"], "redirect")
            self.assertEqual(extra["effect"], "reasserted")
            self.assertEqual(extra["selected"], [key[1], 1])

    def test_absent_event_number_preserved(self):
        row = self.rows[(*audit.index.MISSING, "base")]
        self.assertEqual((row["selected"], row["header"], row["stop"]), ([-1,-1], None, "_rand"))
        identity = audit._targets()[audit.index.MISSING]
        self.assertIsNone(identity["number"])

    def test_tampered_snapshot_or_relabelled_scope_rejected(self):
        for key in ("observations", "limits"):
            d = json.loads(audit.serialize(self.doc))
            if key == "observations":
                d[key][0]["post"][1].append(7)
            else:
                d[key]["enabled"] = True
            with patch.object(audit, "_load", return_value=d), self.assertRaises(ValueError):
                audit.collect()
