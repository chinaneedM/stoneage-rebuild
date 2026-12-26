import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_contact as contacts


class TicketContactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = contacts.report()

    def test_isolated_directions_keep_previous_reward_and_ticket(self):
        self.assertFalse(any(self.report["limits"].values()))
        full = [v for v in self.report["rows"] if v["mode"] == "original"]
        self.assertEqual(len(full), 2)
        for row, (birth, site, gift, reward) in zip(full, ((3, 21, 2414, 2415), (4, 22, 2415, 2414))):
            self.assertEqual((row["birth"], row["openings"], row["gold"], row["trials"]),
                             (birth, [site], 999800, 2))
            a, b = row["pair"]
            self.assertEqual((a["inserted"], b["cleared"], b["inserted"]), ([13], [13], [13]))
            self.assertEqual(a["post"][0][-3:], [[11, 2427], [12, 2422], [13, gift]])
            self.assertEqual(b["post"][0][-3:], [[11, 2427], [12, 2422], [13, reward]])
            self.assertEqual((a["post"][1:3], b["post"][1:3]), ([[2], [1]], [[], [1, 2]]))
            self.assertEqual(a["fields"], [[8, 30], [8, 30], []])
            self.assertEqual(b["fields"], [[], [], []])

    def test_missing_origin_and_missing_ticket_are_not_interchangeable(self):
        for row in self.report["rows"]:
            if row["mode"] == "original":
                continue
            self.assertEqual((row["pair"], row["trials"]), ([], 0))
            if row["mode"] == "no_field30":
                self.assertEqual((row["item_count"], row["field30"], row["openings"]), (8, 0, []))
            else:
                self.assertEqual((row["item_count"], row["openings"]), (7, [row["birth"]+18]))

    def test_refuse_landing_receipt_or_tampered_snapshot(self):
        landed = contacts.ticket._expected()[0]
        valid = dict(landed, gates=[])
        self.assertEqual(contacts._bind(valid).end, (1,))
        for wrong in (landed, dict(valid, gold=1000000), dict(valid, field30=8),
                      dict(valid, ids=valid["ids"][:-1]), dict(valid, case=[3, 0, True, 24])):
            with self.assertRaises(ValueError):
                contacts._bind(wrong)

    def test_refuse_only_one_source_or_missing_older_end(self):
        for args in (("unused", None), (None, "unused")):
            with self.assertRaises(ValueError):
                contacts.report(*args)
        wrong = contacts._expected()
        wrong[0]["pair"][1]["post"][2] = [2]
        with patch.object(contacts, "_measure", return_value=wrong), self.assertRaises(ValueError):
            contacts.report("unused", "unused")


if __name__ == "__main__":
    unittest.main()
