from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_other_debits as audit


class OtherDebits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.collect()
        cls.rows = cls.doc["observations"]
        cls.cases = {case.tag:case for case in audit._cases()}

    def test_source_and_denominator(self):
        self.assertEqual(set(self.cases),set(self.rows))
        self.assertEqual(self.doc["previous_blob"],audit.openings.BLOB)
        self.assertEqual(self.doc["summary"],dict(cases=52,decline_forks=46,confirmed=38,cleared_slots=0,
            outcomes={"0":6,"1":5,"2":4,"3":23,"redirect_after_open":8,"other_opening":6}))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(set(audit.REQUIRED)&set(audit.DECLARED),{2701})
        self.assertEqual(self.rows["declared"]["selected"][0],[7,1])
        self.assertEqual(self.rows["ended"]["selected"][0],[7,1])
        for label in ("required","union","active","reverse","held"):
            self.assertEqual(self.rows[label]["selected"],[[0,1]]*3)
            self.assertEqual(len(self.rows[label]["inserted"]),3)

    def test_each_single_omission_and_duplicate(self):
        for item in audit.UNION:
            row = self.rows[f"omit-{item}"]
            self.assertEqual(bool(row["changes"]),item not in audit.REQUIRED)
            duplicate = self.rows[f"duplicate-{item}"]
            self.assertEqual(sum(n==item for slot,n in duplicate["post"][0]),2)
            self.assertEqual(len(duplicate["inserted"]),3)
        self.assertEqual(self.rows["twice"]["inserted"],[19])

    def test_cancellation_precedes_external_changes(self):
        for tag,case in self.cases.items():
            row = self.rows[tag]
            if row["decline"]:
                self.assertEqual(row["cancel_post"],audit._post(case.initial))
            else:
                self.assertNotIn("cancel_post",row)
                self.assertFalse(row["changes"])
        for phase in (1,2):
            for item in audit.UNION:
                row = self.rows[f"drop-{phase}-{item}"]
                if item in audit.REQUIRED:
                    self.assertEqual(row["selected"],[[0,1]]*phase+[[7,1]]*(3-phase))
                    self.assertFalse(row["changes"])
                    self.assertEqual(row["post"][1:],[[],[],1,20])
                else:
                    self.assertEqual(len(row["inserted"]),3)
            self.assertEqual(self.rows[f"fill-{phase}"]["inserted"],[])

    def test_physical_slots_independent_of_success_code(self):
        for tag,case in self.cases.items():
            row = self.rows[tag]
            if not row["changes"]:
                continue
            ids = case.drift[1] if case.drift else case.initial.ids
            self.assertEqual(row["effects"]["returns"]["EventDelItem"],[1])
            self.assertEqual(row["effects"]["before_add"],0)
            self.assertEqual(row["cleared"],[])
            self.assertEqual(row["post"][0][:len(ids)],[[5+i,n] for i,n in enumerate(ids)])
            self.assertEqual(row["post"][1:],[[],[53],1,21])
            self.assertEqual(row["reopen"],[[7,1],[0,4,231]])

    def test_capacity_and_ordered_failure(self):
        for free in range(4):
            for base in ("required","union"):
                row = self.rows[f"{base}-space-{free}"]
                self.assertEqual(len(row["inserted"]),free)
                self.assertEqual(row["requested"],list(audit.OUTPUTS[:free+1]))
                self.assertEqual(row["effects"]["returns"]["EventAddItem"],[int(free==3)])
        for fault in ("factory","insert"):
            for n in range(1,4):
                row = self.rows[f"{fault}-{n}"]
                self.assertEqual(len(row["inserted"]),n-1)
                self.assertEqual(row["requested"],list(audit.OUTPUTS[:n]))
                self.assertEqual(row["effects"]["retired"],int(fault=="insert"))
                self.assertEqual(row["effects"]["returns"]["EventAddItem"],[0])
                self.assertEqual(row["effects"]["returns"]["AcceptDel"],[1])

    def test_false_debit_or_missing_case_rejected(self):
        for key,value in (("cleared",[5]),("decline",1),("cancel_post",[]),("reopen",None)):
            rows = deepcopy(self.rows)
            rows["union"][key] = value
            with self.assertRaises(ValueError):
                audit._package(rows)
        rows = dict(self.rows)
        rows.pop("active")
        with self.assertRaises(ValueError):
            audit._package(rows)

    def test_cannot_promote_isolated_effects(self):
        doc = deepcopy(self.doc)
        doc["limits"]["native_inventory"] = True
        with patch.object(audit,"_load",return_value=doc), self.assertRaises(ValueError):
            audit.collect()


if __name__=="__main__":
    unittest.main()
