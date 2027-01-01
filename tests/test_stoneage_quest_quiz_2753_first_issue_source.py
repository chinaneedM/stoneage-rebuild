import json
import unittest

from tools import stoneage_quest_exchange_audit as audit


class Quiz2753FirstIssueSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = audit.ROOT / audit.REC / "STONEAGE-QUEST-QUIZ-2753-FIRST-ISSUE-SOURCE-R1.json"
        raw = path.read_bytes()
        audit.require(audit.git_blob(raw) == "0b491bf2c4e475ea12526b34e6d2ed0b23e3b07f",
                      "2753 first-issue source receipt changed")
        cls.receipt = json.loads(raw)

    def test_original_request_issues_the_member_certificate_candidate(self):
        r = self.receipt
        first = r["first_issue"]
        self.assertEqual((first["script"], first["event_number"], first["type"], first["condition"]),
                         ("quiz/equiz_01", 44, "REQUEST", "LV>0"))
        self.assertEqual(first["GetItem"]["raw_operand"], "2753")
        self.assertEqual(first["source_lines"]["GetItem"], 38)
        self.assertEqual(first["create_placements"], [
            {"create_path":"quiz/quiz.create","create_sha256":"364951c326a4d4dac81e2d1162ddc06af91ced0b01992a3234d052fabb355eb6",
             "brace_ordinal":1,"block_sha256":"9014d2e0e7d851b8b7b72355bb92f8971b368fdfc5a4be1652ec144c66906b1d",
             "floor":810,"borncorner":[29,16,29,16],"graphic_alias":100000,"npc_name":"魁司","script":"quiz/equiz_01"},
            {"create_path":"quiz/quiz.create","create_sha256":"364951c326a4d4dac81e2d1162ddc06af91ced0b01992a3234d052fabb355eb6",
             "brace_ordinal":4,"block_sha256":"e1320711879be46c6c0365a36ce8950217866ca26f35e181dd6000f45271961e",
             "floor":850,"borncorner":[29,16,29,16],"graphic_alias":100000,"npc_name":"魁司","script":"quiz/equiz_01"}
        ])

    def test_event44_consumes_the_certificate_and_sets_the_flag_after_pet_request(self):
        x = self.receipt["follow_up_accept"]
        self.assertEqual((x["script"],x["event_number"],x["type"],x["condition"]),
                         ("quiz/equiz_02",44,"ACCEPT","NOWEV=44&ITEM=2753"))
        self.assertEqual([x["commands"][k]["raw_operand"] for k in ("GetPet","DelItem","EndSetFlg")],
                         ["14","2753","44"])
        self.assertEqual([x["source_lines"][k] for k in ("GetPet","DelItem","EndSetFlg")],
                         [44,45,46])

    def test_event47_contains_a_separate_conditional_reissue_operand(self):
        x = self.receipt["reissue"]
        self.assertEqual((x["script"],x["event_number"],x["type"]),
                         ("quiz/equiz_02",47,"MESSAGE"))
        self.assertEqual(x["condition"],
                         "LV>0&ENDEV=44&PET=77-12&ITEM!=2759&ITEM!=2753")
        self.assertEqual(x["GetItem"]["raw_operand"], "2753")

    def test_source_path_does_not_claim_runtime_grant_or_official_deployment(self):
        limits = self.receipt["limits"]
        self.assertFalse(limits["original_request_executed"])
        self.assertFalse(limits["actual_player_inventory_write_observed"])
        self.assertFalse(limits["follow_up_accept_executed"])
        self.assertFalse(limits["reissue_runtime_grant_observed"])
        self.assertFalse(limits["official_early_deployment_authenticated"])
        self.assertEqual(limits["natural_route_status"],
                         "SOURCE_PATH_IDENTIFIED_RUNTIME_PLAYTHROUGH_NOT_VERIFIED")


if __name__ == "__main__":
    unittest.main()
