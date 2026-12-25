from copy import deepcopy
import unittest

from tools import stoneage_quest_request_fullbag_lab as fullbag
from tools import stoneage_quest_request_sink as sink


class SinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sink.load_report()
        cls.obs = cls.data["observations"]
        cls.rows = cls.obs["controls"]

    def test_three_distinct_sources_and_the_offset_owner(self):
        self.assertEqual([r[:7] for r in self.data["sources"]["sections"]],
                         [[7, 2, 5106, 26, 15, 12, 14], [1, 1, 20309, 46, 45, 1, 1],
                          [2, 0, 30016, 26, 30, 2, 2]])
        self.assertEqual((len(self.rows), len(self.obs["service_controls"])), (26, 6))
        self.assertFalse(any(self.data["limits"].values()))

    def test_retained_four_and_39_are_not_completion_four(self):
        expected = fullbag._windows()[-1].leg.before
        self.assertEqual(self.rows["retained_4"]["post"], sink._post(expected))
        for name in ("retained_4", "active_4", "without_4", "only_39", "without_4_active40"):
            row = self.rows[name]
            self.assertEqual((row["selected"], row["stop"], row["changes"]), ([[-1, -1]], "_rand", []))

    def test_request_needs_no_free_slot_and_does_not_grant_2706(self):
        first, = self.obs["route"]
        self.assertEqual(first["post"], [[], [40], [4], 1, 20])
        self.assertEqual(first["replies"], [4, 32, 32, 1])
        for key in ("request_zero", "request_full", "request_with_item"):
            self.assertEqual(self.rows[key]["changes"], [[1, [["take", 40]]]])
            self.assertFalse(self.rows[key]["requested"])
        self.assertEqual(self.rows["request_zero"]["post"][3], 0)
        self.assertEqual(len(self.rows["request_full"]["post"][0]), 15)
        self.assertEqual(self.rows["final_zero"]["stop"], "_rand")

    def test_only_pre_service_observations_and_no_relocation_result(self):
        controls = self.obs["service_controls"]
        for key, slots in (("normal", [5]), ("without_4", [5]), ("level_zero", [5]),
                           ("last", [19]), ("factory", []), ("insert", [])):
            row = self.obs["boundary"] if key == "normal" else controls[key]
            self.assertEqual((row["stop"], row["requested"], row["inserted"]), ("_NPC_EventWarpNpc", [2706], slots))
            self.assertNotIn("post", row)
        self.assertEqual(controls["full"]["next_header"], [0, 1, 231])
        self.assertFalse(controls["full"]["requested"])

    def test_preloaded_2706_cannot_replace_either_flag(self):
        for key in ("missing_4", "missing_40", "uncompleted_4", "only_now40"):
            self.assertEqual(self.rows[key]["selected"], [[11, 1], None])
            self.assertFalse(self.rows[key]["changes"])
        self.assertEqual(self.rows["missing_2706"]["selected"][0], [9, 1])
        self.assertEqual(self.rows["final_loss"]["selected"][-1], [9, 1])
        self.assertEqual(self.rows["final_loss"]["post"], self.obs["route"][0]["post"])
        for n, section in ((7, 0), (1, 0), (2, 8)):
            row = self.rows[f"completed_{n}"]
            self.assertEqual(row["selected"][0], [section, 1])
            self.assertFalse(row["changes"])

    def test_independent_final_and_non_atomic_faults(self):
        self.assertEqual(self.data["independent_input"]["ids"], [2706])
        row = self.obs["independent"]
        self.assertEqual((row["cleared"], row["inserted"], row["post"]),
                         ([5], [5], [[[5, 2707]], [], [4, 40], 1, 21]))
        self.assertEqual(self.rows["final_full"]["inserted"], [19])
        self.assertEqual(self.rows["final_double"]["cleared"], [5, 6])
        for key in ("final_factory", "final_insert"):
            failed = self.rows[key]
            self.assertEqual((failed["cleared"], failed["requested"], failed["inserted"]), ([5], [2707], []))
            self.assertEqual(failed["post"], [[], [], [4, 40], 1, 21])

    def test_no_invented_transition_or_earned_end4(self):
        for key in ("post", "stop", "joined", "end4"):
            report = deepcopy(self.data)
            obs = report["observations"]
            if key == "post":
                obs["boundary"]["post"] = sink._post(sink.STATES[2])
            elif key == "stop":
                obs["service_controls"]["insert"]["stop"] = "return"
            elif key == "joined":
                obs["route"].append(obs["independent"])
            else:
                report["limits"]["earned_end4"] = True
            with self.assertRaises(ValueError):
                sink.verify(report)


if __name__ == "__main__":
    unittest.main()
