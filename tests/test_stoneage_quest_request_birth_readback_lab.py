from copy import deepcopy
import unittest

from tools import stoneage_quest_request_birth_readback_lab as lab


class ReadbackProfiles(unittest.TestCase):
    def test_six_isolated_profiles_keep_the_same_six_prefix_slots(self):
        report = lab.report()
        self.assertFalse(any(report["limits"].values()))
        profiles = report["profiles"]
        self.assertEqual(len(profiles), 6)
        self.assertEqual(sum(p["saves"] for p in profiles.values()), 40)
        for name, r in profiles.items():
            self.assertEqual((r["gold"], r["field17"]), (1000000, 60))
            self.assertEqual(r["bag"][:-1], tuple(enumerate(lab.codec.task.PRESENT, 5)))
            if r["birth"] <= 2:
                self.assertEqual((r["saves"], r["end"], r["stop"], r["bag"][-1]),
                                 (4, 2, "delivered", (11, 2413 + r["birth"])))
            else:
                self.assertEqual((r["saves"], r["end"], r["bag"][-1]), (8, 1, (11, 2427)))
                self.assertEqual(r["stop"], "gate_no_ticket" if name.endswith("gate") else "before_tax_no_purchase")

    def test_reject_other_birth_and_all_control_inputs_even_if_window_opens(self):
        for name, b in lab.NAMES.items():
            for r in lab.codec.report()["rows"]:
                if r["mode"] == "original" and r["birth"] == b:
                    self.assertEqual(lab._project(name, r).ids, lab.codec.task.PRESENT)
                else:
                    with self.subTest(name=name, mode=r["mode"], birth=r["birth"]), self.assertRaises(ValueError):
                        lab._project(name, r)

    def test_injected_reward_and_old_balance_rejected(self):
        for op in ("ticket", "balance", "swap", "bad_type"):
            row = deepcopy(lab.codec.report()["rows"][10])
            if op == "ticket":
                row["bag"].append([11, 8, 2422])
            elif op == "balance":
                row["fields"][4] = 99
            elif op == "swap":
                row["bag"].reverse()
            else:
                row["fields"][3] = True
            with self.subTest(op=op), self.assertRaises(ValueError):
                lab._project("birth3-shop", row)

    def test_keep_previous_trial_and_new_projection_separate(self):
        with lab.old._Stop("birth3-shop") as old, lab._Replay("birth3-shop") as new:
            new.store.save(lab.travel.SLOT, old.images[0])
            with self.assertRaises(ValueError):
                new.reopen()
            new.store.save(lab.travel.SLOT, new.images[0])
            new.reopen()
            self.assertTrue(old.clean())
            self.assertEqual(old.snapshot.session.player_state.character.fields["gold"], 99)
            self.assertNotIn("field30", new.snapshot.session.player_state.character.fields)
            self.assertFalse(new.travel(*old.steps[-1].ticket))

    def test_no_unreviewed_service_or_consume(self):
        for name in ("birth4-timed", "birth4-paid", "birth3-six", True):
            with self.subTest(name=name), self.assertRaises(ValueError):
                lab._Replay(name)
