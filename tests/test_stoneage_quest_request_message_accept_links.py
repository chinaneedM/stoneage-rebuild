from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_accept_links as audit


class MessageAcceptLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.tickets = {r["index"]: r for r in audit.tickets.report()["entries"]}

    def test_redirect_census(self):
        self.assertEqual(self.doc["summary"], dict(openings=31, selected_sections=12, scans=7,
                         differences={"slots": 25, "end": 1}, exceptions=5, partial_tickets=9, other_replies=1))
        self.assertEqual(self.doc["sha256"], "14215af1ee14510327f8708cbd501a5e0805d406e638514344df72db7689699a")
        self.assertFalse(any(self.doc["limits"].values()))
        for i, r in self.rows.items():
            self.assertEqual(r["position"], ["indices", i])
            self.assertNotEqual(r["target_section"], r["section"])
            self.assertEqual(r["selected"], [0 if i < 10 else 2, 1])
            self.assertIsNone(r["early_change"])
            if i in (0, 2, 4, 6, 8):
                self.assertIsNone(r["control"])
                self.assertEqual(r["exception"]["position"], ["entries", i//2])
            else:
                self.assertIsNone(r["exception"])
                op = r["control"]["scan"]
                self.assertEqual(op["position"], ["scans", i if i < 10 else 219 if i == 191 else 293])
                self.assertEqual(op["header"], r["header"])
                self.assertNotEqual(op["before"], r["before"])

    def test_one_shared_scan_twenty_distinct_starts(self):
        rows = [self.rows[i] for i in range(574, 594)]
        self.assertEqual(len({audit.serialize(r["before"]) for r in rows}), 20)
        self.assertEqual(len({audit.serialize(r["target"]) for r in rows}), 20)
        self.assertEqual(len({audit.serialize(r["control"]) for r in rows}), 1)
        self.assertTrue(all(r["ticket"] is None and r["other_reply"] is None for r in rows))

    def test_ticket_candidates_carry_missing_fields(self):
        for i in range(10):
            r = self.rows[i]
            w = r["ticket"]
            self.assertEqual(w, audit._ticket(r, self.tickets[i]))
            if i == 3:
                self.assertIsNone(w)
                self.assertEqual(r["before"][0], [[5, 2054]])
                self.assertEqual(self.tickets[i]["item_refs"], [2602])
                continue
            self.assertEqual(w["unknown"], ["now", "end", "field17"])
            self.assertEqual(w["initial"]["slots"], r["before"][0])
            self.assertEqual(w["initial"]["level"], r["before"][3])
            self.assertEqual(w["post"][1], [6, r["before"][0][0][1]])
            self.assertEqual(w["prior"]["trace"], w["compact_trace"])

    def test_reject_mixed_ticket_input_and_missing_unknown(self):
        for k, v in (("unknown", []), ("selection", [[0, True]]*3), ("post", []),
                     ("initial", dict(slots=[[5, 2597]], level=True))):
            op = deepcopy(self.tickets[0])
            w, = [x for x in op["other_starts"] if x["tag"] == "own"]
            w[k] = v
            with self.assertRaises(ValueError):
                audit._ticket(self.rows[0], op)

    def test_ending_flags_prevent_transfer(self):
        row = self.rows[191]
        ref, = [w for w in audit.compact.report()["entries"] if w["index"] == 219]
        self.assertEqual(row["before"][2], [20, 21])
        self.assertEqual(row["other_reply"]["before"][2], [])
        self.assertEqual(row["other_reply"]["added"], [[5, 2486]])
        ref["witnesses"][0]["before"][2] = [20, 21]
        with self.assertRaises(ValueError):
            audit._other_reply(row, ref)
        op = row["control"]["scan"]
        for change in (dict(before=row["before"]), dict(keyword=0), dict(selected=[2, True])):
            with self.assertRaises(ValueError):
                audit._compare(row, dict(op, **change))

    def test_index_is_archive_position_not_rank(self):
        self.assertEqual(audit.report(593), self.rows[593])
        for i in (10, 30, True, -1, 594):
            with self.assertRaises(ValueError):
                audit.report(i)
        audit.report(191)["control"].clear()
        self.assertEqual(audit.report(191), self.rows[191])
