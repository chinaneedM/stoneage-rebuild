from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_quartet_lab as q

t = q.travel


def _step(trial):
    step = trial.next
    if isinstance(step, t._Move):
        return trial.travel(*step.ticket)
    q._respond(trial, step)
    return trial.clean()


class QuartetLab(unittest.TestCase):
    def test_six_independent_profiles(self):
        d = q.report()
        self.assertFalse(any(d["limits"].values()))
        rows = d["profiles"]
        self.assertEqual([s["steps"] for s in rows.values()], [527,862,1008,5,934,527])
        self.assertEqual([s["writes"] for s in rows.values()], [2,5,5,1,7,2])
        self.assertEqual(rows["landing"]["stop"], [11107,23,42])
        self.assertEqual(rows["north10"]["post"], rows["north11"]["post"])
        self.assertEqual(rows["inside"]["stop"], [100,472,296])
        self.assertEqual(rows["inside"]["post"], [[[5,2421],[6,1052]],[9],[4,10,11,12],30,21])
        self.assertEqual(rows["final"]["post"], [[[5,2421],[6,1052],[7,1357]],[],[4,9,10,11,12],30,21])
        self.assertEqual(sum(s["rejected"] for s in rows.values()), 9)

    def test_no_merge_across_stop(self):
        for left, right in (("ask","north10"),("north11","landing"),("landing","inside"),("inside","final")):
            with q._Trial(left) as a, q._Trial(right) as b:
                while a.next:
                    self.assertTrue(_step(a))
                self.assertEqual(a.snapshot.session.world_flags, b.snapshot.session.world_flags)
                self.assertFalse(a._publish(b.snapshot))
                self.assertFalse(a.travel(*b.next.ticket))
                a.store.save(t.SLOT, b.store.load(t.SLOT))
                with self.assertRaises(ValueError):
                    a.reload()

    def test_dual_issue_and_wrong_order(self):
        with q._Trial("inside") as a:
            self.assertTrue(_step(a))
            before = a.store.load(t.SLOT)
            self.assertFalse(a._publish(q._partial(a, a.next)))
            self.assertEqual(a.store.load(t.SLOT), before)
            self.assertTrue(_step(a))
            self.assertTrue(_step(a))
            self.assertEqual(a.open(q.events.PATHS[10]), "held")
            self.assertTrue(a.clean())
            self.assertTrue(_step(a))

    def test_broken_replace_leaves_every_acknowledgement_retryable(self):
        for profile in q.PROFILES:
            with q._Trial(profile) as a:
                for step in a.steps:
                    saved = a.store.load(t.SLOT)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        if isinstance(step, t._Move):
                            self.assertFalse(a.travel(*step.ticket))
                        else:
                            p, reply = q.seq._ready(a, step)
                            self.assertEqual(a.respond(step.path, p, reply), "rejected")
                    a.reload()
                    self.assertIs(a.next, step)
                    self.assertEqual(a.store.load(t.SLOT), saved)
                    self.assertTrue(_step(a))
                    a.reload()

    def test_reject_fabricated_entrance(self):
        graph = deepcopy(q.walks.source_scope())
        edge = next(r for r in graph["routes"] if (r["from_site"], r["to_site"]) == (11, 12))
        edge["complete"] = True
        with self.assertRaises(ValueError):
            q._plan("north10", q.events.load_report()["observations"], graph)

    def test_reopen_each_unlocated_window_and_cancellation(self):
        obs = q.events.load_report()["observations"]
        cohorts = [(f"{k}-{i}", rows) for k in ("routes","declined_10","cancelled_10","loaded")
                   for i, rows in obs[k].items()]
        for name, rows in cohorts:
            with self.subTest(name=name), TemporaryDirectory() as root:
                store = t.LocalFilesystemPersistenceStore(Path(root))
                pad = int(name.split("-")[1]) if name.startswith("loaded-") else 0
                state = q.events.Start((2479,)*pad, (), (4,), 30)
                slots = tuple(enumerate(state.ids, 5))
                current = q.seq._fixture(name, state, slots)
                store.save("q31", t.encode(current))
                for r in rows:
                    raw, now, end, level, field = r["post"]
                    new = tuple(map(tuple, raw))
                    after = q.events.Start(tuple(i for _, i in raw), tuple(now), tuple(end), level, field)
                    if r["changes"]:
                        # State-only check. No inferred movement or dialogue.
                        delta = q.seq._Leg("", -1, -1, state, after, slots, new, (), (), -1)
                        current = q.seq._stage(current, delta, None)
                        store.save("q31", t.encode(current))
                    current = q.seq._decode(name, store.load("q31"))
                    self.assertEqual(current, q.seq._fixture(name, after, new))
                    state, slots = after, new


if __name__ == "__main__":
    unittest.main()
