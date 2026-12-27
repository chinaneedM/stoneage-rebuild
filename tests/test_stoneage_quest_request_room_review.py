from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_room_review as review


class RoomReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = tuple(m.report() for m in (review.approach, review.client, review.heading, review.contact))
        cls.report = review._join(*cls.inputs)

    def test_no_read_distinguishes_target_other_and_empty(self):
        by = self.report["by_distance"]
        self.assertEqual(by[1], dict(issuer=944, receiver=354, transfer=354))
        self.assertEqual(by[2], dict(issuer=192, receiver=48, transfer=48, no_callback=66))
        self.assertEqual(by[3], dict(no_callback=90, other_only=6, target_without_read=376))
        self.assertEqual(by[4], dict(no_callback=46, other_only=146, target_without_read=44))
        self.assertEqual(by[5], dict(no_callback=24, other_only=82, target_without_read=12))
        self.assertEqual(self.report["by_setup"]["distant"],
                         dict(no_callback=160, other_only=234, target_without_read=432))
        self.assertFalse(any(self.report["limits"].values()))
        self.assertIsNone(self.report["selected"])

    def test_distinct_scopes_even_when_the_totals_match(self):
        groups = self.report["by_setup"]
        self.assertEqual(groups["aligned"], dict(issuer=664, receiver=225, transfer=225, no_callback=66))
        self.assertEqual(groups["supplied_heading"], dict(issuer=472, receiver=177, transfer=177))
        self.assertEqual(Counter(p["setup"] for p in self.report["poses"]),
                         dict(aligned=10, supplied_heading=7, distant=7))
        self.assertEqual(self.report["trials"], 2832)
        for pose in self.report["poses"]:
            self.assertEqual(sum(pose["outcomes"].values()), 118)
            self.assertEqual(sum(pose["order_pairs"].values()), 59)

    def test_order_changes_reader_separately_from_callback_order(self):
        self.assertEqual(self.report["pairs"], 1416)
        self.assertEqual(self.report["order_pairs"], {
            "aligned": dict(reader_changed=225, same_reader=332, same_no_read=33),
            "supplied_heading": dict(reader_changed=177, same_reader=236),
            "distant": dict(callbacks_only=162, same_no_read=251),
        })
        poses = self.report["poses"]
        changed = Counter()
        for p in poses:
            if p["order_pairs"].get("reader_changed"):
                self.assertEqual(p["role"], "shared")
                changed[p["floor"]] += p["order_pairs"]["reader_changed"]
        self.assertEqual(changed, {3014: 225, 4014: 177})
        self.assertFalse(any(p["floor"] == 4014 and p["role"] == "shared" and p["distance"] == 2
                             for p in poses))

    def test_same_coordinate_does_not_identify_target(self):
        poses = [p for p in self.report["poses"] if p["floor"] == 3014 and p["xy"] == [15, 17]]
        self.assertEqual([(p["role"], p["look"], p["outcomes"]) for p in poses],
                         [("issuer", 7, {"issuer": 118}), ("shared", 1, {"receiver": 59, "transfer": 59})])
        walk, mouse, steps, speech = deepcopy(self.inputs)
        mouse["poses"][3][3:] = mouse["poses"][5][3:]
        with self.assertRaisesRegex(ValueError, "mouse target"):
            review._join(walk, mouse, steps, speech)

    def test_path_and_ray_must_refer_to_same_pose(self):
        for key in ("paths", "rays"):
            walk, mouse, steps, speech = deepcopy(self.inputs)
            steps["rooms"][0][key][0][-1][-1][1] += 1
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "arrival or line of sight"):
                review._join(walk, mouse, steps, speech)

    def test_reject_shifted_weights_duplicate_order_and_scope_changes(self):
        for key in ("weight", "order", "stop", "selected", "limits", "counts"):
            walk, mouse, steps, speech = deepcopy(self.inputs)
            if key == "weight":
                speech["trials_per_pose"][1:3] = [2, 0]
            elif key == "order":
                speech["rows"][0] = speech["rows"][2]
            elif key == "stop":
                speech["rows"][0]["scans"][0][0][-1] = "return"
            elif key == "selected":
                speech["selected"] = 2
            elif key == "limits":
                mouse["limits"]["applied_turn"] = True
            else:
                speech["result_counts"][0][2:4] = [353, 355]
            with self.subTest(key=key), self.assertRaises(ValueError):
                review._join(walk, mouse, steps, speech)

    def test_reject_a_second_reader_or_partial_callback_chain(self):
        for calls, reads, stop in (([1, 2], [2], "before_connection"), ([1], [], "return"),
                                   ([1], [1], "before_connection"), ([2, 1], [], "return")):
            with self.subTest(calls=calls, reads=reads), self.assertRaises(ValueError):
                review._classify([2, calls, reads, [], [], [], stop], True, 1)


if __name__ == "__main__":
    unittest.main()
