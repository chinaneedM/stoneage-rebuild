from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_service_scope as audit


class ServiceScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.by_key = {(r["script"], r["ordinal"]):r for r in cls.rows}
        cls.catalogue = audit.frozen_catalogue()

    def test_no_double_counting_joint_declarations(self):
        summary = self.doc["summary"]
        self.assertEqual(len(self.by_key), len(self.rows))
        self.assertEqual((summary["sections"], summary["scripts"], summary["accept_openings"]), (76,55,65))
        self.assertEqual(Counter(r["kind"] for r in self.rows), dict(ACCEPT=67, MESSAGE=4, CLEAN=5))
        self.assertEqual(summary["declarations"], dict(GetPet=25, GetRandItem=50, CLEAN=5))
        self.assertEqual(summary["also_del_pet"], 11)
        self.assertEqual(summary["verified_service_returns"], 0)
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["evidence_sha256"], audit.REVIEW)

    def test_joint_message_stops_before_any_random_result(self):
        joint = [r for r in self.rows if len(r["declared"]) > 1]
        self.assertEqual(len(joint), 4)
        for row in joint:
            self.assertEqual(row["stage"], "first_call")
            self.assertEqual(row["stop"], "_NPC_EventAddPet")
            self.assertEqual(len(row["observations"]), 1)
            self.assertNotIn("cleared", row["observations"][0])
        script = "jaruga/event/oev_ed1"
        self.assertEqual(self.by_key[script,0]["also_selected_from"], [1,1])
        self.assertNotIn((script,1), self.by_key)

    def test_random_receipt_reuse_and_carried_inputs(self):
        rows = [r for r in self.rows if r["stage"] == "after_debit"]
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual(row["stop"], "_NPC_RandItemGet")
            self.assertEqual(Counter(r["group"] for r in row["observations"]), {i:2 for i in range(1,8)})
            self.assertEqual(Counter(bool(r["before"][2]) for r in row["observations"]), {True:7,False:7})
            self.assertTrue(all(r["cleared"] == [5] for r in row["observations"]))
        self.assertEqual(self.doc["summary"]["inputs"]["after_debit"], 84)

    def test_prior_selection_is_not_a_final_selection(self):
        mail = self.by_key[audit.mail.MAIL,1]
        self.assertEqual(mail["stage"], "prior_selection_only")
        self.assertEqual([r["before"][0] for r in mail["observations"]], [[], [[5,2697]]])
        self.assertTrue(all(r["selected"] == [[1,1],[1,1]] for r in mail["observations"]))
        lone, = self.doc["unassigned"]
        self.assertEqual((lone["script"], lone["ordinal"], lone["group"]), (audit.divergent.PATHS[4],None,None))
        other = self.by_key[lone["script"],1]
        self.assertEqual((other["stage"], other["stop"], other["observations"]), ("opening",None,[]))

    def test_holds_and_unresolved_operand(self):
        name = self.by_key["jaruga/event/kikukuev",0]
        self.assertEqual((name["stage"],name["stop"]), ("before_selection","_CHAR_getUseName"))
        self.assertEqual(self.by_key["sainasu/event/genou_2",0]["stage"], "malformed")
        self.assertEqual([(r["script"],r["ordinal"]) for r in self.rows if "GetRandItem" in r["noninteger"]],
                         [("quiz/equiz_03",0)])

    def test_wrong_source_and_duplicate_identity_fail_closed(self):
        row = self.rows[0]
        for delta in (dict(section=""), dict(ordinal=True), dict(script="")):
            with self.assertRaises(ValueError):
                audit._owner(self.by_key,dict(row,**delta),row["kind"])
        blocks = self.catalogue["source_event_blocks"]
        with self.assertRaises(ValueError):
            audit._scope(dict(self.catalogue,source_event_blocks=[blocks[1],*blocks[1:]]))

    def test_unbound_trace_cannot_acquire_a_selected_pair(self):
        initial = audit.divergent.load_report()["observations"]["initial"]
        controls = audit.mail.load_report()["observations"]["independent"]
        bad = deepcopy(initial)
        bad[-1]["selected"] = [1,1]
        with self.assertRaises(ValueError):
            audit._prior_decisions(deepcopy(self.by_key_for_mail()),controls,bad)
        changed = deepcopy(controls)
        changed["supplied_38"]["post"] = [[],[],[37,38],50,20]
        with self.assertRaises(ValueError):
            audit._prior_decisions(self.by_key_for_mail(),changed,initial)

    def by_key_for_mail(self):
        key = audit.mail.MAIL, 1
        return {key:dict(self.by_key[key], stage="opening", observations=[], stop=None)}

    def test_wrong_clear_operand_and_duplicate_branch(self):
        rows = [r for r in self.rows if r["stage"] == "clear_requested"]
        self.assertEqual(sum(len(r["observations"]) for r in rows),14)
        actual = audit.clean.report()["entries"]
        targets = audit._scope(self.catalogue)
        wrong = deepcopy(actual)
        wrong[0]["cases"][0]["phases"]["confirm"][5] = 999
        with self.assertRaises(ValueError):
            audit._clears(deepcopy(targets),wrong)
        with self.assertRaises(ValueError):
            audit._clears(targets,actual+actual[:1])


if __name__ == "__main__":
    unittest.main()
