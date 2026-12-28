from pathlib import Path
import unittest

from tools import stoneage_quest_request_message_debit_groups as audit


class MessageDebitGroups(unittest.TestCase):
    def test_complete_source_partition(self):
        data = audit.report()
        self.assertEqual(data["sha256"],"3476f2bcf072c8d10d74c347e732dcb4d7bc8bff2d932ee332fbfde844e63f74")
        self.assertEqual(data["sha256"],audit.digest(data["entries"]))
        self.assertEqual(data["summary"]["results"],dict(removed=3,reasserted=5,service=4,
                                                         retained=2,removed_and_inserted=48))
        self.assertEqual(data["summary"]["recorded_slots"],dict(removed=125,requested=4,inserted=2))
        positions = [w for r in data["entries"] for w in [r["baseline"],*r["controls"]]]
        self.assertEqual(sorted(w["index"] for w in positions),list(range(95)))
        self.assertEqual(len({tuple(w["repeated_at"]["position"]) for w in positions if w["repeated_at"]}),60)
        self.assertFalse(any(data["limits"].values()))

    def test_original_selection_preserved(self):
        for position in (36,37):
            group = audit.report(position=position)
            self.assertEqual(group["baseline"]["index"],36)
            self.assertEqual(group["controls"][0]["index"],37)
            self.assertEqual(group["baseline"]["result"],"skipped")
            self.assertNotEqual(group["keyword_primary"]["selected"],group["baseline"]["selected"])
            self.assertEqual(group["result"],"removed_and_inserted")

    def test_service_cannot_be_presented_as_no_removal(self):
        for position in (33,34,71,72):
            r = audit.report(position=position)
            self.assertEqual(r["result"],"service")
            self.assertIsNone(r["baseline"]["removed"])
            self.assertIsNone(r["baseline"]["requested"])
            self.assertIsNone(r["baseline"]["inserted"])
        self.assertEqual(audit.report(position=0)["baseline"]["removed"],0)
        self.assertEqual(audit.report(position=7)["controls"][1]["requested"],1)
        self.assertEqual(audit.report(position=7)["controls"][1]["inserted"],0)

    def test_reject_moved_control(self):
        direct = audit.details.report()["entries"]
        old = audit.station.report()["entries"]
        effects = audit.inventory.report()["entries"]
        neighbors = audit.links.report()["entries"]
        d = audit.archive.load_report()
        for records in (direct[1:], direct+direct[:1], direct[:-1]):
            with self.assertRaises(ValueError):
                audit._join(d,old,records,effects,neighbors)
        change = dict(direct[0],index=6)
        with self.assertRaises(ValueError):
            audit._position(change,"ordinary",d["openings"])

    def test_nonidentical_blank_comparison(self):
        for field,value in (("target",[0,True]),("before",[]),("case","held")):
            near = audit.links.report()["entries"]
            blank, = [w for w in near[0]["empty_links"] if w["kind"]=="debit"]
            blank[field] = value
            with self.assertRaises(ValueError):
                list(audit._keyword_pairs(audit.inventory.report()["entries"],near))

    def test_separate_indices(self):
        for position in (False,True,5.0,"93",-1,95):
            with self.assertRaises(ValueError):
                audit.report(position=position)
        self.assertNotEqual(audit.report(position=37)["keyword_index"],37)

    def test_table(self):
        p = Path(__file__).resolve().parents[1]/"docs/continuity/STONEAGE-QUEST-MESSAGE-DEBITS-20261228.md"
        self.assertIn("\n".join(audit.table(audit.report()["entries"])),p.read_text(encoding="utf-8"))
