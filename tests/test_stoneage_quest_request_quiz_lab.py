import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_quiz_lab as q


class QuizLab(unittest.TestCase):
    def test_slots_and_floors(self):
        d = q.report()
        self.assertFalse(any(d["limits"].values()))
        rows = d["profiles"]
        self.assertEqual(set(rows), {"810-0","810-14","850-0","850-14"})
        for key,r in rows.items():
            self.assertEqual(r["pair"], [1,2] if key.startswith("810") else [4,5])
            self.assertEqual(r["slot"], 19 if key.endswith("14") else 5)
            self.assertEqual((r["declined"],r["steps"],r["writes"]), (2,2,3))

    def test_foreign_reply_or_walk(self):
        with q._Trial("810-0") as a, q._Trial("850-0") as b:
            for t in (a,b):
                q.guard._finish_window(t)
            self.assertFalse(a.travel(*b.next.ticket))
            self.assertFalse(a.decline(2,8))
            self.assertTrue(a.travel(*a.next.ticket))
            self.assertFalse(a.decline(5,8))
            self.assertFalse(a.decline(2,8.0))
            self.assertFalse(a.decline(2,4))
            self.assertTrue(a.decline(2,8))
            self.assertTrue(a.clean())
            self.assertTrue(a.travel(*a.next.ticket))
            self.assertFalse(a.decline(2,8))
            self.assertFalse(a._publish(b.snapshot))

    def test_no_cross_floor_restore(self):
        with q._Trial("810-14") as a, q._Trial("850-14") as b:
            for t in (a,b):
                q.guard._finish_window(t)
                self.assertTrue(t.travel(*t.next.ticket))
            a.store.save(q.travel.SLOT, b.store.load(q.travel.SLOT))
            self.assertFalse(a.decline(2,8))
            with self.assertRaises(ValueError):
                a.reload()

    def test_retry_all_twelve_saves(self):
        for name in q.PROFILES:
            with q._Trial(name) as t:
                for step in t.steps:
                    before = t.store.load(q.travel.SLOT)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        if isinstance(step, q.travel._Move):
                            self.assertFalse(t.travel(*step.ticket))
                        else:
                            page, answer = q.seq._ready(t, step)
                            self.assertEqual(t.respond(step.path, page, answer), "rejected")
                    t.reload()
                    self.assertEqual(t.store.load(q.travel.SLOT), before)
                    self.assertIs(t.next, step)
                    if isinstance(step, q.travel._Move):
                        self.assertTrue(t.travel(*step.ticket))
                    else:
                        q.guard._finish_window(t)
                    self.assertTrue(t.clean())


if __name__ == "__main__":
    unittest.main()
