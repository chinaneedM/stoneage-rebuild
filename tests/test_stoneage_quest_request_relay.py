"""Check both delivery references and the original multi-page commit boundaries."""
import unittest
from copy import deepcopy

from tools import stoneage_quest_request_relay as relay


class RelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = relay.load_report()
        cls.steps = relay.verify(cls.data)
        cls.main = cls.data["observation"]["main"]
        cls.controls = cls.data["observation"]["controls"]

    def test_three_successive_exchanges(self):
        self.assertEqual([r["path"] for r in self.steps], [relay.FROM, relay.TO] * 3)
        self.assertEqual([r["ordinal"] for r in self.steps], [2, 3, 1, 2, 0, 1])
        self.assertEqual([r["event"] for r in self.steps], [32, 32, 33, 33, 34, 34])
        for a, b in zip(self.steps, self.steps[1:]):
            self.assertEqual((a["after"], a["post_now"], a["post_end"]), (b["before"], b["now"], b["end"]))
        self.assertEqual(self.steps[0]["end"], (4,))
        self.assertEqual(self.steps[-1]["after"], (2606, 2605, 2604))
        self.assertEqual(self.steps[-1]["post_end"], (4, 32, 33, 34))
        self.assertEqual(self.data["summary"]["delivery_references"], 2)
        self.assertFalse(any(self.data["limits"].values()))

    def test_receipts_follow_the_commit(self):
        for j, r in enumerate(self.main):
            self.assertTrue(r["decline"])
            self.assertEqual(r["replies"], [32, 4, 1] if j % 2 else [32, 4, 32, 1])
            self.assertEqual([x[0] for x in r["changes"]], [3 if j % 2 else 2])
            self.assertEqual(r["headers"][-1], [1, 430 if j % 2 else 238])
            self.assertEqual(r["inserted"], [5 + j // 2])

    def test_carrier_permits_untracked_delivery_and_clears_duplicates(self):
        for j in (1, 3, 5):
            self.assertEqual(self.controls[f"{j}-missing-now"]["post"], self.main[j]["post"])
            self.assertEqual(len(self.controls[f"{j}-duplicated"]["cleared"]), 2)
            self.assertEqual(self.controls[f"{j}-removed"]["changes"], [])
            self.assertEqual(self.controls[f"{j}-refuse-stop"]["changes"], [])

    def test_failures_are_asymmetric(self):
        for j, s in enumerate(self.steps):
            for fault in ("factory", "insert"):
                r = self.controls[f"{j}-{fault}"]
                self.assertFalse(r["inserted"])
                self.assertFalse(r["post"][1])
                self.assertEqual(tuple(r["post"][2]), s["post_end"])
                self.assertEqual([v for _, v in r["post"][0]], list(relay.REWARDS[:j // 2]))
                self.assertEqual(bool(r["cleared"]), bool(j % 2))

    def test_prerequisite_capacity_and_later_branch(self):
        for name in ("no-prerequisite", "unearned", "full", "fills", "later-branch", "finished"):
            self.assertFalse(self.controls[name]["changes"])
        self.assertEqual(self.controls["last-slot"]["inserted"], [19])
        self.assertEqual(self.controls["later-branch"]["replies"], [32, 8])

    def test_no_unmeasured_extension_or_loose_numeric_equality(self):
        for key in ("post", "trace", "access", "late", "site"):
            value = deepcopy(self.data)
            obs = value["observation"]
            if key == "post":
                obs["main"][0]["post"][3] = True
            elif key == "trace":
                obs["trace_sha256"] = "0" * 64
            elif key == "access":
                value["limits"]["player_write"] = True
            elif key == "site":
                value["sites_sha256"] = "f" * 64
            else:
                obs["controls"]["later-branch"]["replies"][-1] = 4
            with self.subTest(key=key), self.assertRaises(ValueError):
                relay.verify(value)
