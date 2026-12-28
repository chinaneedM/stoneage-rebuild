import unittest
from pathlib import Path

from tools import stoneage_quest_request_minus_other_evidence as audit


class OtherEvidenceTests(unittest.TestCase):
    def test_population(self):
        data = audit.report()
        self.assertEqual(data["sha256"], "a491c2e533801abde34134beba5fe7d69bbb6eeb29e09d58ee0b785ab815dd25")
        self.assertEqual(data["sha256"], audit.digest(data["entries"]))
        s = data["summary"]
        self.assertEqual(s["results"], dict(comparison_only=33, opening_only=179, returned=11, stopped=5))
        self.assertEqual(s["verdicts"], dict(comparison=118, control=12, returned=11, stopped=5))
        self.assertEqual(s["returned"], [34, 214, 215, 216, 217, 219, 274, 277, 278, 279, 290])
        self.assertEqual(s["stopped"], [73, 94, 104, 115, 126])
        self.assertFalse(any(data["limits"].values()))

    def test_prior_addresses_count_once(self):
        rows = audit.report()["entries"]
        self.assertEqual(len({audit._address(w) for r in rows for w in r["witnesses"]}), 146)
        self.assertEqual(len(audit.report(index=2)["witnesses"]), 33)
        self.assertFalse(any(w["same_input"] for w in audit.report(index=2)["witnesses"]))
        self.assertEqual(audit.report(index=14)["result"], "opening_only")
        self.assertEqual(audit.report(index=266)["result"], "comparison_only")

    def test_controls_are_separate(self):
        for index, count in [(214, 3), (277, 1), (94, 2)]:
            witnesses = audit.report(index=index)["witnesses"]
            self.assertEqual(sum(w["verdict"] == "control" for w in witnesses), count)
            self.assertEqual(sum(w["verdict"] in ("returned", "stopped") for w in witnesses), 1)
        self.assertFalse(any(w["verdict"] == "returned" for w in audit.report(index=73)["witnesses"]))

    def test_lookup(self):
        for i in (False, True, 0, 34.0, -1, 417, "214", 225, 3340):
            with self.assertRaises(ValueError):
                audit.report(index=i)
        item = audit.report(index=214)
        item["witnesses"].clear()
        self.assertEqual(len(audit.report(index=214)["witnesses"]), 7)

    def test_unknown_and_missing_post_are_not_returns(self):
        op = audit.adjacent.report()["entries"][0]
        w = op["witnesses"][0]
        w.update(differences=[], same_input=True, before=op["before"])
        with self.assertRaises(ValueError):
            audit._ref("adjacent", op, w)
        op = audit.compact.report()["entries"][0]
        w = op["witnesses"][0]
        w.pop("post")
        with self.assertRaises(ValueError):
            audit._ref("compact", op, w)

    def test_missing_duplicate_or_wrong_scan(self):
        parent = audit.positions.report()
        blocks = audit.frozen_catalogue()["source_event_blocks"]
        for change in ("missing", "duplicate", "foreign", "pointer"):
            src = audit.ticket_checks.report()
            r = next(r for r in src["entries"] if r["index"] == 2)
            if change == "missing":
                r["witnesses"].pop()
            elif change == "duplicate":
                r["witnesses"][0] = r["witnesses"][1]
            elif change == "foreign":
                r["input_index"] = 3
            else:
                r["repeated"][0]["prior"]["trace"] = "0"*64
            src["sha256"] = audit.digest(src["entries"])
            keys = ("compact", "adjacent", "sink_stops", "flag_controls", "credits", "warp_checks")
            inputs = {name:getattr(audit,name).report() for name in keys}
            with self.assertRaises(ValueError):
                audit._join(parent, blocks, dict(ticket_checks=src, **inputs))

    def test_documented_table(self):
        p = Path(__file__).resolve().parents[1]/"docs/continuity/STONEAGE-QUEST-MINUS-OTHER-20261228.md"
        self.assertIn("\n".join(audit.table(audit.report()["entries"])), p.read_text(encoding="utf-8"))
