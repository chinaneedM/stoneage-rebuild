from collections import Counter
import json
import unittest

from tools import stoneage_quest_exchange_ticket_sources as src


class TicketSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = src.source_report()
        cls.sections = {src._key(r): r for r in cls.report["sections"]}

    def test_scope_keeps_control_out_of_candidates(self):
        r = self.report
        self.assertEqual(json.loads(json.dumps(r)), r)
        self.assertFalse(any(r["limits"].values()))
        self.assertEqual(r["prior_blob"], src.remaining.BLOB)
        self.assertEqual(r["sources_sha256"], src.remaining.load_report()["sources_sha256"])
        self.assertEqual(len(self.sections), 13)
        self.assertNotIn((src.CONTROL, 2), self.sections)
        self.assertEqual(src._key(r["neighbor"]), (src.CONTROL, 2))
        self.assertEqual(r["neighbor"]["decision"], "adjacent_control")
        self.assertEqual(r["neighbor"]["requested"], [2601])
        self.assertEqual(r["neighbor"]["DelItem"], [])
        self.assertEqual(r["neighbor"]["replay_inputs"], 0)
        self.assertEqual(r["neighbor"]["sites"], self.sections[src.CONTROL, 0]["sites"])
        self.assertEqual(r["summary"]["decisions"],
                         {"currency": 4, "observed_bag_only": 4, "unresolved_dr": 5})
        self.assertEqual(r["dr_source"], [["<", 11], ["=", 77], ["=", 777]])
        self.assertEqual(self.sections[src.CONTROL, 0]["DelItem"], [[i, None] for i in range(2521, 2525)])
        for (path, _), row in self.sections.items():
            if path != src.CONTROL:
                self.assertEqual(row["DelItem"], [[i, None] for i in src.TICKETS if i != src.REWARDS[path]])
            self.assertEqual(row["GetItem"], [[src.REWARDS[path], None]])

    def test_fixed_sites_and_rewards(self):
        expected = {1000: (9, 50, 62, 2597), 2000: (10, 87, 78, 2598),
                    3000: (11, 95, 86, 2599), 4000: (12, 82, 67, 2600),
                    110: (13, 35, 40, 2601), 1012: (0, 18, 16, 2521),
                    2012: (2, 18, 16, 2522), 3012: (4, 18, 16, 2523), 4012: (6, 18, 16, 2524)}
        found = {}
        for script in self.report["scripts"]:
            site = script["site"]
            self.assertEqual(site["key"][0], "chatroom/chatroom.create")
            self.assertEqual((site["time"], site["population_cap"]), (0, 1))
            found[site["floor"]] = site["key"][1], site["x"], site["y"], script["reward"]
            for k in ("script_sha256", "trace_sha256", "message_section_sha256"):
                self.assertRegex(script[k], "^[0-9a-f]{64}$")
        self.assertEqual(found, expected)

    def test_quote_is_not_a_write(self):
        prices = {p["tag"]: p for p in self.report["prices"]}
        self.assertEqual(len(prices), 8)
        for tag, level, before, quote, writes, final, grant, outer in (
                ("balance-32", 11, 32, 33, [], 32, None, 0),
                ("balance-33", 11, 33, 33, [0], 0, 1, 1),
                ("balance-34", 11, 34, 33, [1], 1, 1, 1),
                ("twelve", 12, 36, 36, [0], 0, 1, 1),
                ("paid-empty", 11, 33, 33, [0], 0, 1, 1),
                ("paid-factory", 11, 33, 33, [0], 0, 0, 1),
                ("paid-insert", 11, 33, 33, [0], 0, 0, 1),
                ("arrives", 11, 33, 33, [], 33, None, None)):
            self.assertEqual(prices[tag], dict(tag=tag, level=level, initial=before, quote=quote,
                                              writes=writes, final=final, grant=grant, outer=outer))
        s = self.report["summary"]
        self.assertEqual((s["inputs"], s["target_initial"], s["adjacent_initial"],
                          s["message_initial"], s["unmatched"]), (134, 117, 8, 5, 4))
        self.assertEqual((s["quoted"], s["charged"], s["failed_after_charge"],
                          s["target_failed_after_charge"]), (40, 30, 10, 8))

    def test_replays_are_only_the_verified_x012_inputs(self):
        pairs = src.remaining.replay_candidates()
        replay = self.report["replays"]
        self.assertEqual(len(replay), 16)
        self.assertEqual(Counter(r["tag"] for r in replay),
                         {"other": 4, "all-other": 4, "duplicates": 4, "other-ticket": 4})
        for r in replay:
            sample, keyword = pairs[r["index"]]
            self.assertEqual((sample.path, list(sample.ids), list(sample.site.key), keyword),
                             (r["path"], r["ids"], r["key"], 0))
            self.assertTrue(r["path"].endswith("012"))
            self.assertEqual(self.sections[r["path"], 0]["replay_inputs"], 4)
            self.assertNotIn(src.REWARDS[r["path"]], r["ids"])

    def test_wrong_payment_and_110_deletion_are_rejected(self):
        report = src.remaining.load_report()
        win = next(w for w in report["windows"] if w["path"] == src.CONTROL)
        rows = {v.tag: (v, src.remaining._fields(raw))
                for v, raw in zip(src.vectors(src.CONTROL), win["rows"], strict=True)}
        rows["paid-factory"][1]["cleared"] = [5]
        with self.assertRaisesRegex(ValueError, "charged item effect"):
            src._prices(src.CONTROL, rows)
        rows["paid-factory"][1]["cleared"] = []
        rows["arrives"][1]["writes"] = [0]
        with self.assertRaisesRegex(ValueError, "quote or balance"):
            src._prices(src.CONTROL, rows)

    def test_neighbor_cannot_replace_a_city_charge_section(self):
        sources = src.prior_sources()
        first = next(r for r in sources["sections"] if r["path"] == src.CONTROL)
        control = next(r for r in sources["other_sections"] if src._key(r) == (src.CONTROL, 2))
        city = self.sections["chatroom/ticket1000", 2]
        with self.assertRaisesRegex(ValueError, "neighbouring section"):
            src._neighbour(dict(control, path=city["path"]), first)
        bad = dict(first, DelItem=city["DelItem"])
        with self.assertRaisesRegex(ValueError, "ticket operands"):
            src._target(bad, self.sections[src.CONTROL, 0])


if __name__ == "__main__":
    unittest.main()
