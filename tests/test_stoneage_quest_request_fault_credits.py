import unittest
from types import SimpleNamespace

from tools import stoneage_quest_request_fault_credits as audit


class FaultCredits(unittest.TestCase):
    def test_preserve_physical_holes_and_json_types(self):
        actor = SimpleNamespace(now=(64,), end=(63, 65), level=1, field17=20)
        step = SimpleNamespace(after=actor, post_slots=((8, 18553),))
        self.assertEqual(audit._diff(audit._vector(step), [[[5, 18553]], [64], [63, 65], True, 20]),
                         ["slots", "level"])

    def test_payload_does_not_establish_actor_or_history(self):
        failed = [[], [64], [63, 65], 1, 20]
        normal = [[[5, 18553]], *failed[1:]]
        cases = [(("supplied-65", 1, mode, 1), failed, normal) for mode in ("factory", "insert")]
        evidence = dict(source="test", script="example", selected=[1, 1], status="selected", roster=False)
        comparisons = [
            dict(evidence, index=1, before=failed, post=normal),
            dict(evidence, index=2, before=[[], [], [65], 1, 20], post=[normal[0], [], [65], 1, 20]),
            dict(evidence, index=3, before=failed, post=failed),
            dict(evidence, index=4, before=normal, post=normal),
        ]
        doc = audit._compare(cases, comparisons)
        self.assertEqual(doc["summary"], dict(faults=2, controls=4, pairs=8, same_input=4,
                         same_output=4, same_bags=4, same_bags_only=2, same_both=2))
        self.assertEqual([r["index"] for r in doc["equal_vectors"]], [1, 1])
        with self.assertRaisesRegex(ValueError, "duplicate fault"):
            audit._compare(cases * 2, comparisons)
        with self.assertRaisesRegex(ValueError, "identical failed"):
            audit._compare([("bad", normal, normal)], comparisons)

    def test_pinned_comparisons(self):
        doc = audit.report()
        self.assertEqual(doc["summary"]["pairs"], 104 * 33)
        self.assertFalse(any(doc["limits"].values()))
        poru = [r for r in doc["entries"] if r["fault"][0] == "supplied-65"]
        self.assertEqual(len(poru), 2)
        for row in poru:
            original, refill = row["comparisons"]
            self.assertEqual((original["source"], original["index"]), ("message_credits", 27))
            self.assertEqual(original["input_difference"], ["active", "finished"])
            self.assertEqual(original["output_difference"], ["active", "finished"])
            self.assertEqual((refill["source"], refill["index"]), ("poru_refill", 65))
            self.assertEqual(refill["input_difference"] + refill["output_difference"], [])


if __name__ == "__main__":
    unittest.main()
