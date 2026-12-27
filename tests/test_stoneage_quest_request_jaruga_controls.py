"""Regressions for the independent numerical 18/19 controls before the blob check."""
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_jaruga as j


class JarugaControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = j.load_report()
        cls.controls = cls.doc["observations"]["controls"]

    def reject(self, key, **changes):
        row = dict(self.controls[key], **changes)
        with self.assertRaisesRegex(ValueError, "changed Q16 control"):
            j._check_controls(dict(self.controls, **{key: row}))

    def test_all_fields_checked_before_the_file_digest(self):
        count = 0
        for key, row in self.controls.items():
            for field, value in row.items():
                if type(value) is list:
                    altered = [] if value else [999]
                elif type(value) is bool:
                    altered = not value
                else:
                    altered = "bad"
                with self.subTest(key=key, field=field):
                    self.reject(key, **{field: altered})
                count += 1
        self.assertEqual(count, 370)

    def test_final_order_and_failure_prefix(self):
        for key in ("4_space_1", "4_space_2"):
            post = deepcopy(self.controls[key]["post"])
            for pair in post[0]:
                if pair[1] in (2467, 2484):
                    pair[1] = 2484 if pair[1] == 2467 else 2467
            self.reject(key, requested=[2484, 2467], post=post)
        for failure in ("factory", "insert"):
            self.reject(f"4_{failure}_1", requested=[2484])
            self.reject(f"4_{failure}_2", requested=[2467, 2467])
            self.reject(f"4_{failure}_2", requested=[2467])
        self.reject("4_factory_2", changes=self.controls["4_insert_2"]["changes"])
        self.reject("4_insert_1", changes=self.controls["4_factory_1"]["changes"])

    def test_same_slots_do_not_imply_a_complete_grant(self):
        blocked, partial, full = [self.controls[f"4_space_{free}"] for free in range(3)]
        self.assertEqual((blocked["requested"], blocked["replies"]), ([], [4, 1, 1]))
        self.assertEqual((partial["requested"], partial["inserted"]), ([2467, 2484], [19]))
        self.assertEqual((full["requested"], full["inserted"]), ([2467, 2484], [18, 19]))
        self.assertEqual(partial["post"][1:], full["post"][1:])
        self.reject("4_space_0", replies=[4, 1])
        self.reject("4_space_1", requested=[2467])
        self.reject("4_space_1", inserted=[19, 20])
        self.reject("4_space_1", post=full["post"])
        self.reject("4_space_2", inserted=[19, 18])

    def test_sparse_survivors_and_absent_inputs(self):
        sparse = self.controls["3_space_0"]
        self.assertEqual(sparse["post"][0][1:], [[slot, 2479] for slot in range(8, 20)])
        packed = deepcopy(sparse["post"])
        packed[0] = [[slot, item] for slot, (_, item) in enumerate(packed[0], 5)]
        self.reject("3_space_0", post=packed)
        self.reject("missing_2463", cleared=[5, 6])
        self.reject("2_space_0", requested=[])
        self.reject("low", stop="return")
        self.reject("repeat_18", selected=self.controls["repeat_19"]["selected"])

    def test_controls_reject_numeric_lookalikes_and_unknown_fields(self):
        self.reject("4_factory_2", inserted=[6.0])
        self.reject("0_space_1", replies=[4, True])
        self.reject("4_space_1", selected=[[2, True]] * 3)
        self.reject("1_factory_1", decline=0)
        self.reject("repeat_18", extra=[])
        self.reject("4_space_2", requested=(2467, 2484))
        shifted = dict(self.controls)
        shifted["unknown"] = shifted.pop("4_space_1")
        with self.assertRaises(ValueError):
            j._check_controls(shifted)

    def test_owner_actor_and_failure_parameters_are_bound(self):
        specs = list(j.controls())
        i = next(k for k, row in enumerate(specs) if row[0] == "4_insert_2")
        state = specs[i][2]
        for column, replacement in ((1, 1), (1, 3.0), (2, replace(state, end=(), level=1)),
                                    (2, replace(state, ids=list(state.ids))), (3, "factory"),
                                    (4, 1), (4, 2.0)):
            mutated = specs.copy()
            row = list(specs[i])
            row[column] = replacement
            mutated[i] = tuple(row)
            with self.subTest(column=column), patch.object(j, "controls", return_value=mutated):
                with self.assertRaisesRegex(ValueError, "changed Q16 input"):
                    j._check_controls(self.controls)


if __name__ == "__main__":
    unittest.main()
