from copy import deepcopy
import json
from pathlib import Path
import unittest

from tools import stoneage_quest_station_material_revisits as review


class MaterialComparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = review.prior.load_report()
        cls.entries = {r["index"]:r for r in review.accepted.report()["entries"]}
        cls.pairs = review._compare(cls.source, cls.entries)
        cls.controls = review._controls(cls.source)
        cls.old = cls.source["observations"]

    def test_different_inputs_are_retained(self):
        self.assertEqual([(p["index"], p["differs"]) for p in self.pairs],
                         [(12, ["level"]), (39, ["end"]), (40, ["end"])])
        self.assertEqual(review.digest([self.pairs, self.controls]),
                         "fcd7b9c9253228fe4def4aa0e1e700b869130318a6c85dbf27f9b5ba024c7588")

    def test_reject_substituted_group_or_actor(self):
        for key, field, value in ((12, "before", self.pairs[0]["prior_before"]),
                                  (40, "confirm", self.entries[39]["confirm"]),
                                  (40, "section", self.entries[12]["section"])):
            altered = {**self.entries, key:dict(self.entries[key], **{field:value})}
            with self.subTest(field=field), self.assertRaises(ValueError):
                review._compare(self.source, altered)

    def test_twenty_seven_retains_first_item(self):
        one, both = self.controls[:2]
        self.assertEqual((one["cleared"], both["cleared"]), ([], [6]))
        self.assertEqual(one["post"], both["post"])
        self.assertEqual(both["post"][0], [[5, 2534], [6, 2535]])
        self.assertEqual(one["before"][1:], [[27], [], 30, 20])

    def test_ordinary_inputs_only_differ_by_materials(self):
        group = self.controls[2:]
        self.assertEqual([r["cleared"] for r in group], [[], [5], [5], [5, 6], [5]])
        self.assertEqual([r["selected"][1] for r in group], [2, 2, 2, 1, 2])
        self.assertEqual(len({review.digest(r["before"]) for r in group}), 4)
        self.assertTrue(all(r["post"] == [[[5, 2769]], [46], [4, 39], 65, 20] for r in group))

    def test_recorded_sequences_match_each_expected_contact(self):
        controls = []
        for tag in review.SCENARIOS:
            expected = list(self.old[tag][:2] if tag == "from39" else self.old[tag])
            first = self.old["from39"][1] if tag.startswith("swap_") else self.old["items1-2769"][0]
            expected.extend((first, self.old["items1-2769"][0], self.old["from39"][2]))
            row = review._verify_sequence(tag, expected, self.old)
            self.assertEqual(row["inserted"], [[], [5], [], [5]] if tag.startswith("swap_")
                             else [[5], [], [], [5]])
            controls.append(row)
        self.assertEqual(review.digest(controls),
                         "24c05a3095c1eabf4fc25dd8c5fa9bf39ea136774213850eacc49fb0f9b44d5e")

        path = Path(__file__).resolve().parents[1] / "research/recovered/STONEAGE-QUEST-MATERIAL-REVISITS-20270101.json"
        receipt = json.loads(path.read_bytes())
        self.assertEqual(receipt["schema"], "stoneage.quest.material-revisits.r1")
        self.assertEqual((receipt["job"], receipt["repeat"], receipt["prior"]),
                         (164437526427, 2, review.prior.BLOB))
        self.assertEqual(receipt["entries"], controls)
        self.assertEqual(receipt["sha256"], review.digest(controls))
        self.assertTrue(all(receipt[k] is False for k in ("natural_route", "original_save", "player_write", "gameplay")))

    def test_fault_calls_and_repeat_not_interchangeable(self):
        trace = [self.old["swap_factory"][0], self.old["from39"][1],
                 self.old["items1-2769"][0], self.old["from39"][2]]
        with self.assertRaisesRegex(ValueError, "different actual"):
            review._verify_sequence("swap_insert", trace, self.old)
        altered = deepcopy(trace)
        altered[2] = altered[1]
        with self.assertRaisesRegex(ValueError, "different actual"):
            review._verify_sequence("swap_factory", altered, self.old)
