from copy import deepcopy
import unittest

from tools import stoneage_quest_current_coverage as coverage


class CurrentCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.view = coverage.report()
        cls.rows = cls.view["entries"]
        cls.summary = cls.view["summary"]

    def test_initial_counts_and_reply_groups(self):
        req = self.summary["REQUEST"]
        self.assertEqual((req["sections"], req["groups"], req["changed"]), (81, 92, 10))
        self.assertEqual(req["earlier"]["same_input_take"], 52)
        self.assertEqual(req["current"], dict(same_input_take=62, returned_issue=21, returned_no_issue=9))
        self.assertEqual(req["joint"], dict(positive_take=4, anonymous_grant=3, no_grant=4))
        self.assertFalse(any(self.view["limits"].values()))

    def test_counts_include_all_unpaired_groups_and_exceptions(self):
        acc = self.summary["ACCEPT"]
        self.assertEqual((acc["sections"], acc["groups"], acc["holds"], acc["changed"]), (494, 654, 15, 141))
        self.assertEqual((acc["earlier"]["returned"], acc["earlier"]["opening_only"]), (135, 240))
        self.assertEqual(acc["current"], dict(returned=271, service_stop=141, declined=3,
                         comparison_only=32, opening_only=161, masked=23, redirected=16, before_open=2,
                         observer_stop=1, notice=3, charge_preview=1))

    def test_178_openings_accounted_for_once(self):
        selected = [g for r in self.rows if r["role"] == "ACCEPT" for g in r["groups"] if g["inputs"]]
        links = [p for g in selected for p in g["inputs"]]
        self.assertEqual(len(selected), 132)
        self.assertEqual(sorted(p["index"] for p in links), list(range(178)))
        self.assertEqual(sum(p["source"] == "accept_replies" for p in links), 72)
        self.assertEqual(sum(g["earlier"] == g["status"] == "returned" and len(g["inputs"]) == 3
                             for g in selected), 23)
        stop, = (p for p in links if p["index"] == 162)
        self.assertEqual((stop["earlier"], stop["status"]), ("declined", "observer_stop"))

    def test_unclosed_request_and_archived_counts_preserved(self):
        row, = (r for r in self.rows if r["role"] == "REQUEST"
                and any(p["index"] == 206 for g in r["groups"] for p in g["inputs"]))
        self.assertFalse(row["closed"])
        self.assertEqual(row["earlier_frontier"], "source_exception")
        before = deepcopy(self.rows)
        only28 = coverage.summary([r for r in self.rows if r["number"] == 28])
        self.assertEqual(only28["ACCEPT"]["current"]["masked"], 23)
        self.assertEqual(only28["ACCEPT"]["current"]["observer_stop"], 1)
        self.assertEqual(self.rows, before)
        self.assertEqual(coverage.archive.report()["sha256"], self.view["sources"]["frontier"])

    def test_changed_input_does_not_inherit_return(self):
        groups = coverage.archive.accepts.report()["entries"]
        old = coverage.delivery.outcomes.report()["entries"]
        extra = coverage.delivery.report()
        extra["entries"][0]["before"][3] += 1
        with self.assertRaisesRegex(ValueError, "changed input"):
            coverage._accept_index(groups, old, extra)
        with self.assertRaisesRegex(ValueError, "duplicate opening"):
            coverage._accept_index(groups, old[:-1]+[old[0]], extra)

    def test_ordinary_scan_addresses_are_not_positive_opening_indices(self):
        linked = [g for r in self.rows if r["role"] == "ACCEPT" for g in r["groups"] if "ordinary_scan" in g]
        self.assertEqual(len(linked), 124)
        self.assertTrue(all(not g["inputs"] for g in linked))
        scans = {g["ordinary_scan"]:g["status"] for g in linked}
        self.assertEqual(len(scans), 124)
        self.assertEqual(scans[321], "charge_preview")
        self.assertEqual(scans[162], "returned")
        self.assertEqual([i for i in sorted(scans) if scans[i] == "notice"], [210, 211, 212])
