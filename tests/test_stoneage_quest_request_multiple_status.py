import json
import unittest

from tools import stoneage_quest_request_multiple_status as multi


class MultipleStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = multi.report()
        cls.by_number = {r["number"]: r for r in cls.report["entries"]}

    def setUp(self):
        self.data = json.loads(multi._inputs())

    def rejects(self):
        with self.assertRaises(ValueError):
            multi._join(self.data)

    def test_observed_pairs_are_not_a_product_of_section_counts(self):
        self.assertEqual(self.report["counts"], dict(request_sections=19, accept_sections=106,
                         declared_terminals=24, witnessed_terminals=12,
                         request_sections_with_end=14, windows=18))
        self.assertEqual(self.report["classes"]["returned"], [2, 7, 10, 11, 17, 20])
        self.assertFalse(any(self.report["limits"].values()))
        for r in self.by_number[2]["windows"]:
            self.assertNotEqual(r["request"][0], r["accept"][0])
        self.assertEqual(len(self.by_number[17]["windows"]), 3)
        self.assertEqual(self.report["other_writers"], [["my/zhuansheng/zhuans4.arg", 0, 46]])

    def test_dual_end_is_an_actual_terminal_and_cancellation_is_not(self):
        ten, eleven = (self.by_number[n] for n in (10, 11))
        self.assertEqual([w["completed_flags"] for w in ten["windows"]], [[10, 12]]*2)
        self.assertEqual([w["completed_flags"] for w in eleven["windows"]], [[11]]*2)
        self.assertEqual([r["flags"] for r in eleven["accepts"]], [[11, 12], [11]])
        q = self.data["quartet"]
        q["routes"]["10"][5] = q["cancelled_10"]["10"][-1]
        self.rejects()

    def test_missing_reward_cannot_be_added_on_completion(self):
        self.assertEqual(self.by_number[4]["status"], "missing_reward")
        self.data["entrance"]["full_relay"][2]["inserted"] = [5]
        self.rejects()

    def test_28_has_one_terminal_among_seventy_and_keeps_five_items(self):
        row = self.by_number[28]
        self.assertEqual(len(row["accepts"]), 70)
        self.assertEqual(sum(28 in r["flags"] for r in row["accepts"]), 1)
        self.assertEqual(row["status"], "retained_inputs")
        self.assertEqual(row["windows"][0]["inserted_ids"], [2517])
        self.data["stations"]["chain"][6]["cleared"] = list(range(5, 10))
        self.rejects()

    def test_one_selected_intermediate_cannot_be_a_terminal(self):
        self.data["stations"]["chain"][6]["selected"][0] = [2, 1]
        self.rejects()

    def test_five_offers_belong_to_the_six_item_input(self):
        self.assertEqual(self.by_number[31]["boundary"]["declined"], 5)
        self.data["stations"]["offers"][1]["post"] = self.data["stations"]["controls"]["replace"]["post"]
        self.rejects()

    def test_split_21_is_not_a_return_from_the_random_call(self):
        self.assertEqual(self.by_number[21]["windows"], [])
        self.data["split"]["initial"][-1] = self.data["split"]["later"][0]
        self.rejects()

    def test_intermediate_exchange_is_quarantined_on_all_three_46_inputs(self):
        row = self.by_number[46]
        self.assertEqual(row["status"], "unverified_exchange")
        self.assertEqual([r["request"][1] for r in row["windows"]], [0, 1, 2])
        self.data["split"]["from40"][1]["selected"][0][1] = 1
        self.rejects()

    def test_no_continuous_2533_and_no_pet_confirmation(self):
        self.assertEqual(self.by_number[27]["boundary"]["separate_material"], 2533)
        self.assertEqual(self.by_number[6]["status"], "declined")
        self.data["branches"]["6"]["offers"]["2"]["post"][1] = []
        self.rejects()

    def test_service_22_is_not_the_handoff_for_21(self):
        boundary = self.by_number[21]["boundary"]
        control, = boundary["independent"]
        self.assertEqual(control["caller"], 22)
        self.assertEqual(control["key"], [boundary["script"], 1])
        self.assertEqual(control["before"], [[], [21], [20], 1, 20])
        self.assertEqual(control["stop"], boundary["stop"])
        row = next(r for r in self.data["independent"] if r["script"] == boundary["script"])
        row["ordinal"] = 0
        self.rejects()

    def test_each_independent_stop_must_match_before_reducing_the_record(self):
        self.assertEqual(len(self.data["independent"]), 8)
        for i, row in enumerate(self.data["independent"]):
            for field in ("award", "service_return", "reads_sha256", "cancel", "confirm"):
                changed = json.loads(multi._inputs())
                altered = changed["independent"][i]
                if field == "cancel":
                    altered["scans"][1][2] = {"EventDelItem": [1]}
                elif field == "confirm":
                    altered["scans"][-2][1] = []
                else:
                    altered[field] = "0" * 64 if field == "reads_sha256" else True
                with self.subTest(script=row["script"], field=field), self.assertRaises(ValueError):
                    multi._confirmations(changed)

    def test_pet_stops_have_independent_actors(self):
        six = self.by_number[6]["boundary"]
        self.assertEqual([len(r["before"][0]) for r in six["independent"]], [2, 1])
        self.assertEqual(six["independent"][0]["before"], six["active"])
        trials = self.by_number[31]["boundary"]["independent"]
        self.assertEqual(len(trials), 5)
        self.assertTrue(all(r["before"] == [[[5, 2517]], [31], [28], 1, 20]
                            and r["stop"] == "_NPC_EventAddPet" for r in trials))
        self.data["independent"][0]["post"] = []
        self.rejects()
