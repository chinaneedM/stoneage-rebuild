from collections import Counter
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_other_lab as lab


class OtherProfiles(unittest.TestCase):
    def test_and_count_boundaries(self):
        profiles = lab.report()["profiles"]
        counts = Counter(tag for p in profiles.values() for tag in p["outcomes"])
        self.assertEqual(len(profiles), 11)
        self.assertEqual(counts["returned"], 9)
        self.assertEqual((counts["overlap"],counts["service"],counts["incomplete"]), (1,3,2))
        self.assertEqual(profiles["shared"]["post"], [[[5,2687]],[37],[],50,20])
        self.assertEqual(profiles["empty"]["post"], [[],[64,65],[63],1,20])
        self.assertEqual(profiles["both"]["post"], [[[5,18553]],[64],[63,65],1,20])
        for key in ("insert","factory"):
            self.assertEqual(profiles[key]["post"], [[[5,18551],[6,18552]],[64,65],[63],1,20])

    def test_refuse_to_construct_conflict(self):
        with self.assertRaises(ValueError):
            lab._image("test", lab.Start((2697,), (37,), (37,), 50))
        with lab._Trial("shared") as t:
            (issue,_), (handoff,_) = t.plan
            self.assertEqual(t.apply(json.loads(issue)), "returned")
            t.reload()
            before = t.store.load(lab.SLOT)
            row = json.loads(handoff)
            row["post"][1] = [38]
            self.assertEqual(t.apply(row), "unexpected")
            self.assertEqual(t.apply(json.loads(handoff)), "overlap")
            self.assertEqual(t.apply(json.loads(handoff)), "closed")
            t.reload()
            self.assertEqual(t.store.load(lab.SLOT), before)

    def test_failure_keeps_every_step(self):
        for name in lab._verified():
            with self.subTest(name=name), lab._Trial(name) as t:
                for raw, goal in t.plan:
                    before, index = t.store.load(lab.SLOT), t.index
                    if isinstance(goal, lab.Start):
                        with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                            self.assertEqual(t.apply(json.loads(raw)), "failed")
                        self.assertEqual(index, t.index)
                        self.assertEqual(before, t.store.load(lab.SLOT))
                    result = t.apply(json.loads(raw))
                    self.assertEqual(result, goal if type(goal) is str else "returned")
                    self.assertEqual(t.index, index+1)
                    t.reload()

    def test_stale_profile_swaps(self):
        with lab._Trial("empty") as a, lab._Trial("both") as b:
            a.store.save(lab.SLOT, b.last)
            with self.assertRaises(ValueError):
                a.apply(json.loads(a.plan[0][0]))

    def test_no_fabricated_service_reply(self):
        with lab._Trial("single") as t:
            row = json.loads(t.plan[0][0])
            row["post"] = lab.p._post(lab.p.LOADED[65])
            self.assertEqual(t.apply(row), "unexpected")
            self.assertEqual(t.index, 0)
            self.assertEqual(t.apply(json.loads(t.plan[0][0])), "service")


if __name__ == "__main__":
    unittest.main()
