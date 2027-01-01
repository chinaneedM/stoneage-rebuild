"""Negative controls for the unverified handoffs on the 2603 route."""
import unittest
from tools import stoneage_quest_relay_passage as route


class Passage(unittest.TestCase):
    def setUp(self):
        self.lines = route.geometry.lines(route.geometry.GEOMETRY)
        self.clock = route.relay.evidence.pinned(*route.CLOCK)
        self.path = route.relay.evidence.pinned(*route.PASSAGE)
        self.renewal = route.relay.renewal_summary(route.relay.records(), route.relay.renewal_receipt())

    def compare(self):
        return route.compare(self.lines,self.clock,self.path,self.renewal)

    def test_numerical_sequence_is_not_a_trip(self):
        result = self.compare()
        self.assertEqual(result["carried_states"],4)
        self.assertEqual(result["conditional_ingresses"],5)
        self.assertEqual(result["post_service_reference_floor"],41)
        self.assertEqual(result["verified_end_to_end_deliveries"],0)

    def test_cannot_ignore_the_time_condition(self):
        self.lines = [s.replace("conditional_time=1","conditional_time=0")
                      if "|placement=2843|" in s else s for s in self.lines]
        with self.assertRaisesRegex(ValueError, "unconditional"):
            self.compare()

    def test_multiple_entrances_are_not_extra_seconds(self):
        self.clock["summary"]["coverage"]["41"]["matching_seconds"] += 2*1213
        with self.assertRaisesRegex(ValueError, "time code"):
            self.compare()

    def test_cannot_claim_direct_access(self):
        self.path["observation"]["blocked"]["42"][1]["reached"] = True
        with self.assertRaisesRegex(ValueError, "direct reachability"):
            self.compare()

    def test_room_42_does_not_prove_a_room_42_delivery(self):
        self.path["observation"]["deliveries"][2]["stand"][0] = 42
        with self.assertRaisesRegex(ValueError, "independent service"):
            self.compare()

    def test_cannot_promote_a_reference_to_a_live_transfer(self):
        self.path["limits"]["timed_dispatch"] = True
        with self.assertRaisesRegex(ValueError, "unverified transport"):
            self.compare()


if __name__ == "__main__":
    unittest.main()
