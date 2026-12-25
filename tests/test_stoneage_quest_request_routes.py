"""Cross-check both bounded paths against their pinned observations."""
import unittest
from copy import deepcopy

from tools import stoneage_quest_request_routes as routes


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = routes.load_report()
        cls.steps = routes.verify(cls.data)

    def test_intermediate_accept_is_not_completion(self):
        r = self.steps["transfer"]
        self.assertEqual([s["event"] for s in r], [7, 7, 7, 8, 8])
        self.assertEqual([s["key"][1] for s in r], [0, 1, 2, 2, 0])
        self.assertEqual([s["site"] for s in r[:3]], [(20401, 14, 10), (20404, 44, 13), (20406, 36, 34)])
        self.assertEqual(r[1]["after"], (2414, 2425, 2424))
        self.assertEqual(r[1]["post_now"], (7,))
        self.assertEqual(r[1]["post_end"], ())
        self.assertEqual(r[2]["after"], (2414,))
        self.assertEqual(r[2]["post_end"], (7,))
        self.assertEqual(r[-1]["after"], (2414, 1206))
        self.assertEqual(r[-1]["post_end"], (7, 8))

    def test_parallel_flags_and_field(self):
        r = self.steps["interlock"]
        self.assertEqual([s["event"] for s in r], [41, 42, 41, 42])
        self.assertEqual([s["post_now"] for s in r], [(41,), (41, 42), (42,), ()])
        self.assertEqual([s["post_field17"] for s in r], [20, 20, 21, 22])
        self.assertEqual([s["after"] for s in r], [(), (), (2736,), (2735,)])
        self.assertEqual(r[0]["key"], r[-1]["key"])
        self.assertNotEqual(r[0]["ordinal"], r[-1]["ordinal"])
        self.assertEqual(r[-1]["post_end"], (4, 41, 42))

    def test_every_predecessor_and_observed_reply(self):
        for steps in self.steps.values():
            for s in steps:
                self.assertEqual(s["replies"], (4, 1))
                self.assertEqual(s["headers"], (((12, 234), (1, 231)), ((12, 235), (1, 430)))[s["commit_index"]])
            for a, b in zip(steps, steps[1:]):
                for left, right in (("after", "before"), ("post_now", "now"), ("post_end", "end"),
                                    ("post_field17", "field17")):
                    self.assertEqual(a[left], b[right])

    def test_paths_do_not_share_mutable_results(self):
        r = routes.replay_steps("transfer")
        r[0]["after"] = ()
        self.assertEqual(routes.replay_steps("transfer"), self.steps["transfer"])
        with self.assertRaises(ValueError):
            routes.replay_steps("fallback")

    def test_wrong_sections_ambient_state_and_claims_rejected(self):
        for key in ("selected", "field", "scope", "claim", "summary", "extra"):
            v = deepcopy(self.data)
            obs = v["observation"]
            if key == "selected":
                obs["transfer"]["main"][1]["selected"][0][0] = 1
            elif key == "field":
                obs["interlock"]["main"][2]["post"][4] = 20
            elif key == "scope":
                v["scope_sha256"]["transfer"] = "f" * 64
            elif key == "claim":
                v["limits"]["player_write"] = True
            elif key == "extra":
                obs["third"] = {}
            else:
                v["summary"]["transfer"]["message_followups"] = True
            with self.subTest(key=key), self.assertRaises(ValueError):
                routes.verify(v)
