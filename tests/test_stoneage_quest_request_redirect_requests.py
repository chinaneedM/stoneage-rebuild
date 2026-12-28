"""A matching selection alone does not establish a same-input issuance."""
import unittest

from tools import stoneage_quest_request_redirect_requests as audit


class RedirectRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.positive = audit.positive.report()["entries"]
        cls.negative = audit.negative.report()["entries"]

    def test_count_results_and_selected_owners(self):
        self.assertEqual(self.doc["summary"], dict(
            redirects=15, distinct_targets=11, same_input_openings=9,
            differing_fields={"end":3, "level":2, "slots":1},
            with_independent_reply=[176,235,244,265,274], independent_results={"issued":2, "taken":3}))
        self.assertFalse(any(self.doc["limits"].values()))
        for i, r in self.rows.items():
            t = r["target"]
            self.assertEqual(t["group"], t["satisfied"][0])
            self.assertEqual([t["ordinal"], t["group"]], r["selected"])
            c = r["comparison"]
            self.assertEqual(c["trace"], r["trace"])
            self.assertNotEqual(c["position"], r["position"])
            self.assertEqual(c["same_input"], c["before"] == r["before"])
            self.assertTrue(all(reply["source"] != r["source"] for reply in r["same_input_replies"]))
            self.assertNotIn("post", r)

    def test_two_opposing_31_controls_keep_their_own_openings(self):
        for i, pos in [(22,23), (25,20)]:
            r = self.rows[i]
            self.assertEqual(r["target"]["number"], 31)
            self.assertEqual(r["comparison"]["position"], ["observations", pos])
            self.assertTrue(r["comparison"]["same_input"])
            self.assertFalse(r["same_input_replies"])

    def test_different_fields_at_one_target(self):
        a, b = self.rows[116], self.rows[119]
        self.assertEqual(a["comparison"]["position"], b["comparison"]["position"])
        self.assertEqual(a["comparison"]["differences"], ["level"])
        self.assertEqual(b["comparison"]["differences"], ["slots"])
        self.assertEqual(a["target"]["number"], -1)
        self.assertEqual([r["index"] for r in self.rows.values() if r["comparison"]["differences"] == ["end"]],
                         [271,281,282])

    def test_reject_self_match_incorrect_source_and_non_integer_bits(self):
        r = self.rows[235]
        origin = next(v for v in self.positive if v["position"] == r["comparison"]["position"])
        for d in (dict(position=r["position"]), dict(section=""), dict(field30=False), dict(group=True),
                  dict(ordinal=r["ordinal"]), dict(blob="")):
            with self.assertRaises(ValueError):
                audit._group(r, dict(origin, **d))
        with self.assertRaises(ValueError):
            audit._join(list(self.rows.values()), self.positive[:-1], self.negative)

    def test_independent_reply_addresses_remain_verifiable(self):
        records = {}
        for t in self.positive:
            for v in [*t["issues"], *t["additional"]]:
                records[audit.serialize([v["source"], v["position"]])] = v
        for t in self.negative:
            records[audit.serialize([t["source"], t["position"]])] = t
        for r in self.rows.values():
            for v in r["same_input_replies"]:
                raw = records[audit.serialize([v["source"], v["position"]])]
                self.assertEqual((v["trace"], v["blob"], r["before"]), (raw["trace"], raw["blob"], raw["before"]))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))


if __name__ == "__main__":
    unittest.main()
