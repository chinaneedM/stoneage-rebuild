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

    def test_interruption_never_proves_a_reward_or_a_persisted_debit(self):
        result = evidence.voucher_prefix_summary()
        self.assertEqual(result["repeated_stops"], 6)
        self.assertEqual(result["issued_rewards"], 0)
        self.assertEqual(result["committed_debits"], 0)
        for key in ("voucher_committed","reward_granted","reward_service_executed","player_save_modified"):
            with self.subTest(key=key):
                probe = evidence.voucher_prefix_receipt()
                probe[key] = True
                with self.assertRaisesRegex(ValueError, "voucher service scope"):
                    evidence.interrupted_vouchers(probe, evidence.voucher_visits(), {})

    def test_sparse_bag_and_stop_must_match_the_contact(self):
        decisions = evidence.pinned("STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json",
                                    "dd110114ec810447b541d713a0fba389a13abc53")
        for delta in (dict(bag=[[5,2754],[6,2479]]),dict(cleared_before_stop=[17]),
                      dict(attempts=1),dict(declined_without_effect=False),dict(save_unchanged=False),
                      dict(successor_available=True),dict(reference_index=49),dict(level=70)):
            with self.subTest(delta=delta):
                probe = evidence.voucher_prefix_receipt()
                evidence.one(probe["rows"], branch=800).update(delta)
                with self.assertRaisesRegex(ValueError, "voucher"):
                    evidence.interrupted_vouchers(probe, evidence.voucher_visits(), decisions)

    def test_wrong_original_service_stop_rejected(self):
        decisions = evidence.pinned("STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json",
                                    "dd110114ec810447b541d713a0fba389a13abc53")
        decisions["trials"][49][0][-1][4] = "return"
        with self.assertRaisesRegex(ValueError, "voucher interruption"):
            evidence.interrupted_vouchers(evidence.voucher_prefix_receipt(), evidence.voucher_visits(), decisions)

    def test_second_corridor_does_not_return_to_829(self):
        receipt = evidence.terminal_receipt()
        special = evidence.special_receipt()
        result = evidence.terminal_summary(receipt, special)
        self.assertEqual(result["return_floors"]["829"], 809)
        for delta in (dict(returned=[829,18,13]), dict(landing=[830,28,27]),
                      dict(selected=3197), dict(reverse={"steps":1})):
            with self.subTest(delta=delta):
                data = deepcopy(receipt)
                evidence.one(data["lanes"]["rows"], approach=[829,18,13]).update(delta)
                with self.assertRaisesRegex(ValueError, "terminal lane"):
                    evidence.terminal_summary(data, special)

    def test_contact_is_not_voucher_exchange(self):
        special = evidence.special_receipt()
        for delta in (dict(bag=[[5,2754]]),dict(stand=[830,27,17]),dict(exact_bag_trials=1),
                      dict(source_save="quiz-owners-800-1"),dict(comparison_section=0)):
            with self.subTest(delta=delta):
                data = evidence.terminal_receipt()
                evidence.one(data["voucher"]["rows"], branch=820).update(delta)
                with self.assertRaisesRegex(ValueError, "voucher contact"):
                    evidence.terminal_summary(data, special)
        data = evidence.terminal_receipt()
        data["voucher"]["random_service_called"] = True
        with self.assertRaisesRegex(ValueError, "voucher contact"):
            evidence.terminal_summary(data, special)

    def test_recorded_states_are_not_admissions(self):
        result = evidence.inspect(self.d)["special_declarations"]
        self.assertFalse(result["native_selector_executed"])
        self.assertFalse(result["admission_inferred"])
        self.assertEqual([len(result["groups"][k]) for k in ("neither","ticket","proof","both")],
                         [9,5,1,1])
        self.assertTrue({"44_slot_5","44_slot_19"} <= set(result["groups"]["neither"]))

    def test_holder_also_needs_both_flags_and_positive_level(self):
        gates = [g for g in self.d["gates"]["configurations"] if g["kind"] == "event_held"]
        for index, bad in ((1,[]), (2,[]), (3,0), (0,[[4,2759]])):
            with self.subTest(index=index):
                retry = evidence.reissue_receipt()
                evidence.one(retry["rows"], case="proof_present")["observation"]["post"][index] = bad
                with self.assertRaisesRegex(ValueError, "state-to-clause"):
                    evidence.opening_comparison(self.d["request"], retry, gates)

    def test_observed_states_stay_separate(self):
        report = evidence.inspect(self.d)
        self.assertEqual(report["event44_after_decline"]["active"], [44])
        self.assertEqual(report["event47_synthetic_opening"]["active"], [47])
        self.assertEqual(report["held_gate_floors"], [810,830,850])
        self.assertFalse(report["exit_declaration"]["executed"])
        self.assertFalse(report["natural_route_verified"])

    def test_original_and_modern_exit_observations_are_distinct(self):
        report = evidence.exit_results(evidence.exit_receipt(), evidence.receipt_812())
        self.assertTrue(report["original_cleanup_before_invalid_target"])
        self.assertFalse(report["original_warp_executed"])
        self.assertEqual(report["modern_readbacks"], 2)

    def test_cannot_drop_success_reward_or_weaken_failed_transfer(self):
        for changes in (dict(after=[]), dict(occupied_held=False), dict(viewport_held=False),
                        dict(source_readback=15), dict(replay_refused=False)):
            with self.subTest(changes=changes):
                data = evidence.exit_receipt()
                evidence.one(data["observation"]["outcomes"], mode="threshold_met").update(changes)
                with self.assertRaisesRegex(ValueError, "exit lost"):
                    evidence.exit_results(data, evidence.receipt_812())

    def test_changed_original_is_not_a_new_positive_control(self):
        data = evidence.exit_receipt()
        data["original"]["callback"]["invalid_coordinates"] = []
        with self.assertRaisesRegex(ValueError, "different exit source"):
            evidence.exit_results(data, evidence.receipt_812())

    def test_post_quiz_visits_preserve_the_two_distinct_results(self):
        record = evidence.receipt_812()
        rows = record["rows"]
        passed = evidence.one(rows, mode="threshold_met")
        missed = evidence.one(rows, mode="threshold_missed")
        self.assertEqual(passed["inventory"], [[5,2759],[12,2752]])
        self.assertEqual(missed["inventory"], [[12,2752]])
        self.assertEqual(passed["legs"], missed["legs"])
        self.assertEqual([r["commands"] for r in passed["legs"]], [10, 3])
        self.assertEqual([r["stand"] for r in passed["legs"]], [[812,31,24], [812,29,27]])
        self.assertEqual(record["approach_readbacks"], 4)
        self.assertFalse(record["event_triggered"])
        self.assertFalse(record["gate_executed"])

    def test_reissue_is_not_first_issue(self):
        data = evidence.reissue_receipt()
        prior = evidence.one(self.d["credit"]["entries"], script="quiz/equiz_02", ordinal=2)
        self.assertEqual(evidence.retry_summary(data, prior)["reissued"], ["active","last_free","fifth"])
        evidence.one(data["rows"], case="active")["before"][1].clear()
        with self.assertRaisesRegex(ValueError, "reissue input"):
            evidence.retry_summary(data, prior)

    def test_reissue_control_mutations(self):
        prior = evidence.one(self.d["credit"]["entries"], script="quiz/equiz_02", ordinal=2)
        for case, change in (("level78", {"requested":[2753]}), ("full", {"inserted":[20]}),
                             ("fifth", {"inserted":[]}), ("last_free", {"inserted":[5]})):
            with self.subTest(case=case):
                data = evidence.reissue_receipt()
                evidence.one(data["rows"], case=case)["observation"].update(change)
                with self.assertRaises(ValueError):
                    evidence.retry_summary(data, prior)

    def test_return_accounting(self):
        summary = evidence.return_summary(evidence.return_receipt())
        self.assertEqual(summary["repeat_balances"], [8800,6000,4400])
        self.assertEqual(summary["first_missing_item"], 2752)

    def test_no_substitution_of_success_and_miss(self):
        record = evidence.return_receipt()
        evidence.one(record["rows"], mode="threshold_missed")["source_save"] = "quiz-812-exit-14"
        with self.assertRaisesRegex(ValueError, "low-level return"):
            evidence.return_summary(record)

    def test_repeat_requires_exact_fee_and_no_resupply(self):
        for edit in (dict(gold=9400), dict(missing=2751), dict(bag=[[5,2752],[17,2479]])):
            with self.subTest(edit=edit):
                record = evidence.return_receipt()
                next(r for r in record["rows"] if r.get("branch")==800).update(edit)
                with self.assertRaisesRegex(ValueError, "repeat entry"):
                    evidence.return_summary(record)

    def test_both_lookup_paths_and_backup(self):
        report = evidence.inspect(self.d)["reward_sources"]
        rows = report["rows"]
        self.assertEqual([(r["event"], r["instance"], r["template"], r["graphic"]) for r in rows],
                         [(44,14,12,100255), (47,351,302,100372), (45,352,303,100373)])
        self.assertEqual([r["direct_template_graphic"] for r in rows], [100257,100040,100040])
        self.assertFalse(report["field53_identity_proved"])
        self.assertFalse(report["actual_pet_created"])

    def test_same_number_in_template_table_is_a_different_record(self):
        tables = self.edit("tables")["source_rows"]
        row, = [r for r in tables["enemy2.txt"] if r[1] == 14]
        row[2] = 14
        with self.assertRaisesRegex(ValueError, "instance/template"):
            evidence.inspect(self.d)

    def test_backup_is_a_different_event(self):
        scripts = self.edit("scripts")["source_GetPet_scripts_and_event_blocks"]
        fields = evidence.one(scripts, path="quiz/equiz_04.BAK")["commands"][0]["raw_action_and_gate_fields"]
        evidence.one(fields, field="EndSetFlg")["value"] = "47"
        with self.assertRaisesRegex(ValueError, "same block"):
            evidence.inspect(self.d)

    def test_no_backup_owner_in_active_pair(self):
        links = self.edit("links")["CREATE_QUEST_GETPET_rows"]
        record = evidence.one(links, QUEST_script_path="quiz/equiz_04")
        links.append(dict(record, QUEST_script_path="quiz/equiz_04.BAK"))
        with self.assertRaisesRegex(ValueError, "source placement"):
            evidence.inspect(self.d)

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
