"""Negative controls against the archived records, without private inputs."""
import unittest
from copy import deepcopy

from tools import stoneage_quest_event47_evidence as evidence


class EventEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = evidence.sources()

    def setUp(self):
        self.d = dict(self.original)

    def edit(self, key):
        self.d[key] = deepcopy(self.original[key])
        return self.d[key]

    def test_observed_states_stay_separate(self):
        report = evidence.inspect(self.d)
        self.assertEqual(report["event44_after_decline"]["active"], [44])
        self.assertEqual(report["event47_synthetic_opening"]["active"], [47])
        self.assertEqual(report["held_gate_floors"], [810,830,850])
        self.assertFalse(report["exit_declaration"]["executed"])
        self.assertFalse(report["natural_route_verified"])

    def test_wrong_reward_from_alternate_script(self):
        controls = self.edit("legacy")["exact_original_ascii_control_fragments"]
        evidence.one(controls, path="quiz/equiz_04", ordinal=1)["GetPet"] = "352"
        with self.assertRaisesRegex(ValueError, "active reward"):
            evidence.inspect(self.d)

    def test_decline_is_not_completion(self):
        self.edit("request")["observations"]["trials"]["0"][1]["post"][2].append(44)
        with self.assertRaisesRegex(ValueError, "refusal"):
            evidence.inspect(self.d)

    def test_selected_full_bag_does_not_take_event(self):
        rows = self.edit("credit")["entries"]
        evidence.one(rows, script="quiz/equiz_02", ordinal=2)["full"]["post"][1].append(47)
        with self.assertRaisesRegex(ValueError, "full inventory"):
            evidence.inspect(self.d)

    def test_duplicate_entry_gate(self):
        rows = self.edit("warp")["source_control_segments"]
        rows.append(evidence.one(rows, script_path="genout/wpm_810_28_13"))
        with self.assertRaisesRegex(ValueError, "population"):
            evidence.inspect(self.d)

    def test_812_exit_does_not_declare_deleting_2759(self):
        rows = self.edit("warp")["source_control_segments"]
        out = evidence.one(rows, script_path="genout/wpm_812_29_28")
        out["source_item_numbers_by_operation"]["DelItem"].append(2759)
        with self.assertRaisesRegex(ValueError, "exit scope"):
            evidence.inspect(self.d)

    def test_gate_alternative_is_not_the_quiz_ticket(self):
        rows = self.edit("score")["configurations"]
        evidence.one(rows, floor=812)["entry_item"] = 2759
        with self.assertRaisesRegex(ValueError, "812 admission"):
            evidence.inspect(self.d)

    def test_declined_offer_does_not_show_pet_transfer(self):
        self.edit("offer")["limits"]["pet_transfer"] = True
        with self.assertRaisesRegex(ValueError, "offer and decline"):
            evidence.inspect(self.d)

    def test_missing_item_random_stop_is_not_delivery(self):
        data = self.edit("offer")
        i = data["cases"].index(["quiz/equiz_04",1,1,"miss-2"])
        data["observations"][i]["selected"] = [1,1]
        with self.assertRaisesRegex(ValueError, "missing term"):
            evidence.inspect(self.d)

    def test_miss_consumes_entry_ticket(self):
        rows = self.edit("local")["rows"]
        evidence.one(rows, floor=812, mode="threshold_missed")["ticket_debited"] = False
        with self.assertRaisesRegex(ValueError, "812 outcome"):
            evidence.inspect(self.d)


if __name__ == "__main__":
    unittest.main()
