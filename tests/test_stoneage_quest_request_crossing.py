"""Static crossing evidence. No private files or callbacks are needed."""
import json
import unittest

from tools import stoneage_quest_request_crossing as crossing


class CrossingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = crossing.source_scope()

    def test_shared_template_has_one_local_argument_owner(self):
        self.assertEqual(self.report["source"], [100, 472, 297])
        self.assertEqual(self.report["template"]["function"], "NPCEnemy")
        self.assertEqual(self.report["evidence"]["template_owners"], 2)
        self.assertEqual(self.report["evidence"]["argument_owners"], 1)
        self.assertEqual(self.report["create"]["borncenter"], [472, 297, 1, 1])
        self.assertEqual(self.report["create"]["direction"], 4)

    def test_no_proved_battle_lock_clearance_or_transfer(self):
        p = self.report["parameters"]
        self.assertEqual((p["entype"], p["dieact"], p["enemyno_count"]), (2, 0, 2))
        self.assertEqual(p["hash_prefixed_coordinates"], [100, 472, 293])
        self.assertEqual(p["plain_warp_fields"], 0)
        self.assertIsNone(self.report["destination"])
        self.assertFalse(any(self.report["limits"].values()))

    def test_separate_time_sources(self):
        self.assertIsNone(self.report["create"]["time"])
        self.assertEqual(self.report["parameters"]["equals_time"], 60)
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)

    def test_synthetic_filter_rejects_prefix_or_delimiter_changes(self):
        operands = [b"3", b"x", b"y", b"2", b"7", b"8", b"9", b"", b"12,34", b"z"]
        sample = b"\n".join(k + b":" + v for k, v in zip(crossing.ARG_FIELDS, operands, strict=True))
        sample += b"\ntime=5\n\n"
        self.assertEqual(crossing._parameters(sample)["hash_prefixed_coordinates"], [7, 8, 9])
        for changed in (sample.replace(b"#", b"", 1), sample.replace(b"time=", b"time:"),
                        sample.replace(b"12,34", b"12,,34")):
            with self.assertRaises(ValueError):
                crossing._parameters(changed)


if __name__ == "__main__":
    unittest.main()
