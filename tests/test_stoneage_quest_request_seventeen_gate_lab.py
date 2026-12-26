from copy import deepcopy
import unittest

from tools import stoneage_quest_request_seventeen_gate_lab as gate


class SeventeenGateLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = gate.walk.report()["route"]
        cls.evidence = gate.sources.report()

    def test_both_profiles_keep_reward_active_item_and_no_materials(self):
        result = gate.report()
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual(result["missing"], [2457, 2458, 2459])
        for birth in (3, 4):
            self.assertEqual(result["profiles"][f"birth{birth}-1179"], dict(
                birth=birth, saved=10, stand=[20807, 10, 37], slots=[(5, 2427), (6, 2505)], now=[17], end=[1]))

    def test_cannot_skip_gate_or_borrow_an_earlier_landing(self):
        for k, v in (("stand", [20807, 13, 35]), ("facing", 4), ("placements", list(gate.REFS[:-1])),
                     ("landings", self.route["landings"][::-1]), ("steps", 0), ("complete", False)):
            with self.subTest(k=k), self.assertRaises(ValueError):
                gate._join(gate.NAMES[0], dict(self.route, **{k: v}), self.evidence)
        with self.assertRaises(ValueError):
            gate._join("birth3-1822", self.route, self.evidence)

    def test_configured_material_is_not_an_acquisition(self):
        for action in ("replace", "promote", "omit"):
            source = deepcopy(self.evidence)
            if action == "replace":
                source["links"][0]["item"] = 2505
            elif action == "promote":
                source["limits"]["drop_observed"] = True
            else:
                source["gate"]["free_operands"].pop()
            with self.assertRaises(ValueError):
                gate._join(gate.NAMES[1], self.route, source)

    def test_wrong_origin_and_incomplete_checkpoint(self):
        with self.assertRaises(ValueError):
            gate._Trial("birth4-1822")
        with gate._Trial("birth4-1179") as trial:
            self.assertFalse(trial.travel(*trial.steps[-1].ticket))
            self.assertEqual(trial.index, 0)
            self.assertEqual(trial.steps[-2].after.ids, (2427, 2505))


if __name__ == "__main__":
    unittest.main()
