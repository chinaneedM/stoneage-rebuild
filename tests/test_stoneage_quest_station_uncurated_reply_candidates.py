import unittest
from tools import stoneage_quest_station_uncurated_reply_candidates as audit


class OutsideTests(unittest.TestCase):
    def test_only_other_scripts_and_reviewed_exceptions(self):
        doc = audit.report()
        s = doc["summary"]
        self.assertEqual(s["surviving_candidates"], 0)
        self.assertEqual(s["reasons"], dict(limit_flag=4, empty_message=1, quantity_view=2,
                                            other_service_stop=1, other_script_scope=249))
        self.assertEqual(doc["sha256"], audit.digest(doc["entries"]))
        self.assertEqual(doc["sha256"], "bb6b3f5aef25185da81cc016d0f0a36d543b6ac4f7a24a354f4520679ac0dd88")
        self.assertFalse(doc["establishes_return"])
        self.assertFalse(doc["player_write"])
        offers = [r for r in doc["entries"] if r["source"] == audit.src.station.stations.NAME]
        self.assertEqual([r["position"] for r in offers], [["observations", "offers", i] for i in range(5)])
        self.assertEqual(len({r["possible_scripts"][0] for r in offers}), 5)
        self.assertTrue(all(not r.get("curated") for r in doc["entries"]))

    def test_unknown_owners_or_one_possible_match_require_review(self):
        for owners in (set(), {"other", "target"}):
            with self.assertRaises(ValueError):
                audit._exclude(owners, {"target"})
        with self.assertRaises(ValueError):
            audit._owners("unknown", [], {}, {})
