from copy import deepcopy
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_parallel as p
from tools import stoneage_quest_request_garuna_lab as travel

seq = travel.seq


class ParallelRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = p.load_report()

    def test_coverage_and_money_independent_flags(self):
        runs = self.report["runs"]
        self.assertEqual([tuple(r["order"]) for r in runs if r["level"] == 30],
                         list(permutations([9, 39, 40])))
        self.assertEqual([r["level"] for r in runs[-2:]], [64, 65])
        self.assertFalse(any(self.report["limits"].values()))
        for r in runs:
            self.assertEqual(r["rows"][-1]["post"], [[[5,2699]], [9,39,40], [4], r["level"], 20])
            self.assertTrue(all(row["decline"] for row in r["rows"]))

    def test_retained_profile_separate(self):
        self.assertEqual([row["stop"] for row in self.report["retained_four"]], ["_rand","return","_rand"])
        for r in self.report["retained_four"]:
            self.assertEqual(r["post"], [[[n,2417] for n in range(5,20)], [4], [], 1, 20])
            self.assertFalse(r["changes"])

    def test_order_and_state_tampering(self):
        for key, value in (("end", [4, 39]), ("now", [9, 40]), ("bag", [])):
            data = deepcopy(self.report)
            data["runs"][0]["rows"][-1]["post"][{"bag":0,"now":1,"end":2}[key]] = value
            with self.assertRaises(ValueError):
                p.verify(data)
        data = deepcopy(self.report)
        data["runs"][0]["order"].reverse()
        with self.assertRaises(ValueError):
            p.verify(data)

    def test_loaded_data_does_not_leak_between_callers(self):
        first = p.load_report()
        first["limits"]["service"] = True
        self.assertFalse(p.load_report()["limits"]["service"])

    def test_reopen_after_each_window(self):
        for i, r in enumerate(self.report["runs"]):
            with self.subTest(i=i), TemporaryDirectory() as root:
                store = travel.LocalFilesystemPersistenceStore(Path(root))
                profile = f"parallel-{i}"
                state = p.Start(level=r["level"])
                snapshot = seq._fixture(profile, state, ())
                slots = ()
                for event, row in zip((4, *r["order"]), r["rows"], strict=True):
                    items, now, end, level, field = row["post"]
                    raw = tuple(map(tuple, items))
                    after = p.Start(tuple(n for _,n in raw), tuple(now), tuple(end), level, field)
                    leg = seq._Leg(p.PATHS[event], event, row["selected"][0][0], state, after, slots, raw,
                                   tuple(map(tuple, row["headers"])), tuple(row["replies"]), row["changes"][0][0]-1)
                    draft = seq._stage(snapshot, leg, None)
                    expected = seq._fixture(profile, after, raw)
                    self.assertEqual(draft, expected)
                    store.save("parallel", travel.encode(draft))
                    snapshot = seq._decode(profile, store.load("parallel"))
                    self.assertEqual(snapshot, expected)
                    self.assertEqual(snapshot.session.player_state.character.fields["gold"], 99)
                    state, slots = after, raw


if __name__ == "__main__":
    unittest.main()
