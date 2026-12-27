from copy import deepcopy
import unittest

from tools import stoneage_quest_request_station_followups as audit


class StationFollowups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.station = audit.stations.load_report()
        cls.sections = {(s[0], s[1]): s for s in cls.station["sections"]}
        cls.messages = audit.special.report()["entries"]

    def test_message_and_service_owners_are_distinct(self):
        self.assertFalse(any(self.doc["limits"].values()))
        for i, row in enumerate(self.doc["sites"]):
            self.assertEqual((row["site"], row["offer"], row["opening"], row["trial"]),
                             (25+i, i, 2+i, 13+i))
            self.assertEqual(row["declined_input"][0][-1], [10, 2517])
            self.assertEqual(row["declined_input"][3], 31)
            self.assertEqual(row["confirmation_input"], [[[5, 2517]], [31], [28], 1, 20])
            self.assertEqual(row["service_stop"], audit.outcomes.service.PET)
            self.assertEqual(row["declared_pet"], [54, 57, 55, 56, 481][i])
            for message in row["messages"]:
                self.assertEqual(message["roster"], [[[91, 94, 92, 93, 95][i], 0, 1]])
                self.assertEqual(message["before"][1:], [[], [28, 31], 1, 20])
                self.assertEqual(message["selected"], [1, message["group"]])
                self.assertEqual(message["empty_stop"], "_rand")

    def test_nine_messages_and_empty_controls_not_deduplicated_by_trace(self):
        groups = [s["messages"] for s in self.doc["sites"]]
        self.assertEqual(list(map(len, groups)), [2, 2, 2, 2, 1])
        rows = [r for group in groups for r in group]
        self.assertEqual([r["position"] for r in rows], list(range(9)))
        self.assertEqual([r["before"][0] for r in rows if r["before"][0]],
                         [[[5, 2518]], [[5, 2519]], [[5, 2520]], [[5, 2526]]])
        self.assertFalse(rows[-1]["before"][0])
        for field in ("trace", "empty_trace"):
            self.assertEqual(len({m[field] for m in rows}), 2)
        self.assertEqual(self.doc["summary"]["empty_roster_stops"], 9)

    def test_no_cross_site_roster_or_preset_completion_substitution(self):
        for i in range(9):
            for field, value in (("roster", self.messages[(i+2) % 9]["roster"]),
                                 ("input", [[[5, 2517]], [31], [28], 1, 20]),
                                 ("replies", [4]), ("post", self.messages[i]["input"]),
                                 ("accept_del", [True]), ("trace_sha256", "0"*64)):
                rows = deepcopy(self.messages)
                rows[i][field] = value
                with self.subTest(i=i, field=field), self.assertRaises(ValueError):
                    audit._messages(rows, self.sections)

    def test_cannot_swap_duplicate_looking_groups_or_empty_controls(self):
        rows = deepcopy(self.messages)
        rows[3], rows[5] = rows[5], rows[3]
        with self.assertRaises(ValueError):
            audit._messages(rows, self.sections)
        rows = deepcopy(self.messages)
        rows[0]["empty"]["stop"] = "return"
        with self.assertRaises(ValueError):
            audit._messages(rows, self.sections)

    def test_last_station_save_precedes_the_observed_handoff(self):
        point = self.doc["checkpoint"]
        self.assertEqual(point["results"], ["returned"]*6 + ["retained", "closed"])
        self.assertEqual(point["readback"], self.station["observations"]["chain"][5]["post"])
        self.assertEqual(point["readback"][1:3], [[28], []])
        self.assertEqual(len(point["readback"][0]), 5)
        self.assertEqual(point["observed_after_28"][0][-1], [10, 2517])
        self.assertEqual(point["observed_after_31_request"][1:3], [[31], [28]])

    def test_closed_slot_cannot_bypass_raw_followup_identity(self):
        chain = deepcopy(self.station["observations"]["chain"])
        chain[-1] = self.station["observations"]["controls"]["replace"]
        with self.assertRaises(ValueError):
            audit._checkpoint(chain)

    def test_all_four_cold_revisits_reject_only_the_unearned_followup(self):
        rows = self.doc["revisits"]
        self.assertEqual([r["index"] for r in rows], [3, 4, 5, 6])
        self.assertEqual([r["first"] for r in rows], ["retained"] + ["incomplete"]*3)
        self.assertEqual([r["insertion_step"] for r in rows], [0, 1, 1, None])
        for row in rows:
            self.assertEqual(row["again"], "orphan")
            self.assertEqual(row["readback"][1:3], [[28], []])
            self.assertNotEqual(row["readback"], row["observed_after"])


if __name__ == "__main__":
    unittest.main()
