from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_fullbag_lab as full
from tools import stoneage_quest_request_ruri_lab as r

t = r.travel


class Event39Lab(unittest.TestCase):
    def test_separate_endpoints(self):
        d = r.report()
        self.assertFalse(any(d["limits"].values()))
        self.assertEqual(d["prefix"]["stand"], [200, 157, 1005])
        self.assertEqual(d["prefix"]["post"], [[[5,2699]], [39], [4], 1, 20])
        self.assertIsNone(d["independent"]["stand"])
        self.assertEqual(d["independent"]["post"], [[[5,2701]], [], [4,39], 1, 21])
        self.assertEqual((d["aborted"], d["prefix"]["writes"], d["independent"]["writes"]), (4, 2, 1))

    def test_substituting_other_profile_or_retained_four(self):
        retained = t.encode(full._image(full._windows()[-1].leg))
        with r._Trial("accepted") as a, r._Trial("independent") as b:
            r._finish_window(a)
            self.assertTrue(a.travel(*a.next.ticket))
            before = a.store.load(t.SLOT)
            for replacement in (retained, b.store.load(t.SLOT), t.encode(r._partial(a.snapshot))):
                a.store.save(t.SLOT, replacement)
                with self.assertRaises(ValueError):
                    a.reload()
                self.assertEqual(a.open(r.event.PATHS[1]), "stale")
                a.store.save(t.SLOT, before)
                a.reload()
                self.assertTrue(a.clean())

    def test_shortcut_and_wrong_walk(self):
        with r._Trial("accepted") as a:
            self.assertEqual(a.open(r.event.PATHS[3]), "held")
            r._finish_window(a)
            _, refs, steps, proof = a.next.ticket
            for args in [(1, refs, steps, proof), (3, (3347,), steps, proof), (3, refs, steps+1, proof),
                         (3, refs, steps, "1"*64)]:
                self.assertFalse(a.travel(*args))
                self.assertTrue(a.clean())
            self.assertTrue(a.travel(*a.next.ticket))
            self.assertFalse(a._publish(r._partial(a.snapshot)))
            self.assertTrue(a.clean())

    def test_replace_failure_and_retry(self):
        for name in r.NAMES:
            with r._Trial(name) as a:
                leg = a.next
                p, b = r.seq._ready(a, leg)
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertEqual(a.respond(leg.path, p, b), "rejected")
                a.reload()
                self.assertTrue(a.clean())
                self.assertIs(a.next, leg)
                r._finish_window(a)

    def test_no_synthetic_result_or_foreign_plan(self):
        obs = deepcopy(r.event.load_report()["observations"])
        row, = r.walk.source_scope()["routes"]
        obs["boundary"]["post"] = r.event._post(r.event.STATES[2])
        with self.assertRaises(ValueError):
            r._plan("accepted", obs, row)
        with self.assertRaises(ValueError):
            r._Trial("continuous")


if __name__ == "__main__":
    unittest.main()
