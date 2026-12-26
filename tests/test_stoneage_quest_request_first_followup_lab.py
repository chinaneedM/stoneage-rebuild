from copy import deepcopy
import unittest

from tools import stoneage_quest_request_first_followup_lab as lab


class FollowupLab(unittest.TestCase):
    def test_nine_restarts_in_each_of_six_temporary_profiles(self):
        data = lab.report()
        self.assertFalse(any(data["limits"].values()))
        rows = data["routes"]
        self.assertEqual(set(rows), set(lab.NAMES))
        for name, steps in zip(lab.NAMES, (585, 583, 1001, 387, 385, 676), strict=True):
            row = rows[name]
            birth, ref = lab.NAMES[name]
            n = 17 if ref == 1179 else 6
            self.assertEqual((row["birth"], row["saved"], row["steps_after_home"]), (birth, 9, steps))
            self.assertEqual((row["completed"], row["active"]), ([1], [n]))
            self.assertEqual(row["slots"], [(5, 2427)] + ([(6, 2505)] if n == 17 else []))
            self.assertEqual(row["stand"], list(lab.STANDS[n][0]))
            self.assertEqual(row["placements"][-1], ref)
            if n == 17:
                self.assertEqual(row["placements"][-3:], [1784, 1789, 1179])

    def test_no_borrowed_approach_or_confirmation(self):
        rows = lab.approaches.report()["routes"]
        confirmations = lab.alternatives.report()["confirmations"]
        first, = [r for r in rows if r["birth"] == 3 and r["placements"][-1] == 1822]
        for wrong in ("birth4-1822", "birth3-1824", "birth3-1179"):
            with self.assertRaises(ValueError):
                lab._route(wrong, first, confirmations)
        for field, bad in (("complete", False), ("facing", False), ("stand", [20401, 12, 13])):
            with self.assertRaises(ValueError):
                lab._route("birth3-1822", dict(first, **{field: bad}), confirmations)
        changed = deepcopy(confirmations)
        changed["6"]["post"][0].clear()
        with self.assertRaises(ValueError):
            lab._route("birth3-1822", first, changed)

    def test_foreign_disk_and_premature_travel_rejected(self):
        with lab._Trial("birth3-1822") as left, lab._Trial("birth3-1824") as right:
            self.assertFalse(left.travel(*left.steps[-2].ticket))
            self.assertEqual(left.open(lab.PATHS[6]), "held")
            before = left.store.load(lab.travel.SLOT)
            left.store.save(lab.travel.SLOT, right.store.load(lab.travel.SLOT))
            self.assertEqual(left.open(lab.PATHS[6]), "stale")
            with self.assertRaises(ValueError):
                left.reopen()
            left.store.save(lab.travel.SLOT, before)
            left.reopen()
            self.assertEqual(left.index, 0)

    def test_restart_on_every_saved_boundary(self):
        with lab._Trial("birth4-1179") as trial:
            self.assertEqual(len(trial.images), 10)
            self.assertEqual(trial.steps[-1].before.end, (1,))
            self.assertEqual(trial.steps[-1].after.now, (17,))
            self.assertEqual(trial.steps[-1].incoming, ((6, 2505),))
            self.assertEqual(trial.steps[-1].slots, trial.steps[-4].post_slots)
            self.assertEqual(trial.steps[-2].target.position, (20801, 12, 63))


if __name__ == "__main__":
    unittest.main()
