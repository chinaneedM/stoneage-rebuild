from unittest.mock import patch
import unittest

from tools import stoneage_quest_request_sink_lab as s

t = s.travel


class Event40Lab(unittest.TestCase):
    def test_distinct_boundaries(self):
        d = s.report()
        self.assertFalse(any(d["limits"].values()))
        p, g, f = (d["profiles"][k] for k in ("pickup", "guard", "turnin"))
        self.assertEqual((p["steps"], p["stand"], p["post"]), (717, [40,12,17], [[],[40],[4],1,20]))
        self.assertEqual((g["steps"], g["stand"], g["post"]), (3, [20309,43,47], p["post"]))
        self.assertEqual((f["steps"], f["stand"], f["post"]), (0, [30016,26,31], [[[5,2707]],[],[4,40],1,21]))
        self.assertEqual([p["writes"],g["writes"],f["writes"]], [2,1,1])

    def test_no_service_or_jump(self):
        with s._Trial("guard") as m, s._Trial("turnin") as f:
            self.assertEqual(m.open(s.event.PATHS[1]), "held")
            self.assertFalse(m._publish(f.snapshot))
            self.assertFalse(m._publish(s._attempt(m.snapshot)))
            self.assertFalse(m.travel(2, *m.next.ticket[1:]))
            self.assertTrue(m.clean())
            self.assertTrue(m.travel(*m.next.ticket))
            self.assertFalse(m._publish(f.snapshot))
            m.store.save(t.SLOT, f.store.load(t.SLOT))
            with self.assertRaises(ValueError):
                m.reload()

    def test_fault_then_retry(self):
        for name in s.SITES:
            with s._Trial(name) as trial:
                for step in trial.steps:
                    def act():
                        if isinstance(step, t._Move):
                            return trial.travel(*step.ticket)
                        page, reply = s.seq._ready(trial, step)
                        return trial.respond(step.path, page, reply) != "rejected"
                    before = trial.store.load(t.SLOT)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        self.assertFalse(act())
                    trial.reload()
                    self.assertEqual(trial.store.load(t.SLOT), before)
                    self.assertIs(trial.next, step)
                    self.assertTrue(act())
                    trial.reload()
                    self.assertTrue(trial.clean())

    def test_cannot_turn_prefix_into_arrival(self):
        routes = s.walk.source_scope()["routes"]
        for site, row in zip((7, 1), routes, strict=True):
            for change in (dict(complete=True), dict(steps=0), dict(stand=[30016,26,31])):
                with self.assertRaises(ValueError):
                    s._prefix(site, dict(row, **change))
        with self.assertRaises(ValueError):
            s._Trial("through")


if __name__ == "__main__":
    unittest.main()
