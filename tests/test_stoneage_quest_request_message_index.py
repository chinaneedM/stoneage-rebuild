from collections import Counter
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_message_index as audit


class MessageIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.table = audit.collect()
        cls.cat = audit.frozen_catalogue()
        cls.rows,cls.prior = audit._sources(cls.cat)
        cls.keyed = {(r["script"],r["ordinal"]):r for r in cls.table}

    def test_partition_and_identity(self):
        self.assertEqual(len(self.table),len(self.keyed))
        self.assertEqual(len(self.keyed),769)
        self.assertEqual(len({p for p,i in self.rows}),248)
        self.assertEqual(set(self.keyed),set(self.rows))
        self.assertEqual(len(self.prior),633)
        self.assertEqual(self.doc["table_sha256"],audit.digest(self.table))
        self.assertEqual(self.doc["table_sha256"],"ef5465d8090d7192eec94fec97ad28b85a718670ca4a3358e862441c5ed8a895")
        self.assertEqual(Counter(r["group"] for r in self.table),
                         dict(no_item_operation=649,missing_number=1,number_only=34,
                              credit=28,debit=3,debit_credit=50,debit_services=4))
        self.assertEqual(self.doc["operations"],dict(GetItem=78,DelItem=57,GetPet=4,GetRandItem=4))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_positive_numbers_and_missing_number(self):
        positive = [r for r in self.table if r["positive_number"]]
        self.assertEqual(Counter(r["group"] for r in positive),dict(number_only=34,credit=8,debit=1))
        self.assertEqual(len({r["number"] for r in positive}),23)
        self.assertEqual({(r["script"],r["ordinal"]) for r in positive if not r["tests_own_active"]},
                         {("jaruga/event/event07_10",0),("quiz/equiz_02",2)})
        self.assertEqual(sum(r["number"]==-1 for r in self.table),725)
        self.assertIsNone(self.keyed[audit.MISSING]["number"])
        self.assertEqual(self.keyed[audit.MISSING]["group"],"missing_number")

    def test_repeated_conditions_and_placement_multiplicity(self):
        self.assertEqual(Counter((len(r["owners"]),len(r["fixed"])) for r in self.table),
                         {(1,1):610,(1,0):130,(2,2):27,(4,0):2})
        self.assertEqual(len({r["condition"] for r in self.table}),422)
        self.assertEqual(sum(r["same_condition"]>1 for r in self.table),441)
        self.assertEqual((self.doc["repeated_conditions"],self.doc["cross_script"]),(94,72))

    def test_unparsed_conditions_not_in_group_denominator(self):
        self.assertEqual(Counter(r["syntax"] for r in self.table),dict(parsed=764,time=1,malformed=4))
        self.assertEqual(sum(len(r["group_sizes"]) for r in self.table),1979)
        self.assertEqual(sum(len(r["group_sizes"])>10 for r in self.table),62)
        self.assertEqual({k for k,r in self.keyed.items() if not r["group_sizes"]},audit.MALFORMED|{audit.TIME})
        self.assertEqual(sum(r["keyword"] for r in self.table),48)

    def test_debit_evidence_does_not_credit_the_wrong_section(self):
        subset = [r for r in self.table if r["debit_evidence"]]
        self.assertEqual(len(subset),57)
        self.assertEqual(sum(r["declared_debit"] for r in self.table),len(subset))
        self.assertEqual(self.doc["debit_blob"],audit.debits.BLOB)
        primary,controls = Counter(),Counter()
        for row in subset:
            for j,tag,kind,i,k in row["debit_evidence"]:
                if tag=="primary":
                    primary[kind] += 1
                    if kind=="skipped":
                        self.assertNotEqual(i,row["ordinal"])
                    else:
                        self.assertEqual((i,k),(row["ordinal"],j))
                else:
                    controls[kind] += 1
        self.assertEqual(primary,dict(skipped=48,removed=3,retained=2,reasserted=5,service=4))
        self.assertEqual(controls,dict(removed=16,incomplete=2,alternate=13,already_held=2))

    def test_no_unreviewed_fields_or_wrong_ordinal(self):
        key = next(iter(self.rows))
        with self.assertRaises(ValueError):
            audit._fields(key,self.rows[key],[b"",b"",b"Unknown:1",b"EventEnd"],0)
        with patch.object(audit,"checked",return_value=b"TYPE:ACCEPT\nEVENT:LV>0\n"):
            with self.assertRaises(ValueError):
                audit._read(None,self.cat,self.rows)
        changed = dict(self.rows)
        changed.pop(next(k for k,b in self.rows.items() if "DelItem" in b["source_operations"]))
        with self.assertRaises(ValueError):
            audit._evidence(changed)

    def test_missing_identity_and_extra_operations_rejected(self):
        for field,value in (("event_number",-1),("end_set_flags",[1]),("source_file_sha",""),
                            ("source_operations",{"TYPE":1,"EVENT":1,"Unknown":1})):
            changed = deepcopy(self.cat)
            row = next(b for b in changed["source_event_blocks"] if audit._key(b)==audit.MISSING)
            row[field] = value
            with self.assertRaises(ValueError):
                audit._sources(changed)

    def test_receipt_cannot_repair_syntax_or_promote_observations(self):
        for field in ("shapes","keywords","fields_sha256","limits"):
            doc = deepcopy(self.doc)
            if field=="shapes":
                doc[field][list(self.rows).index(audit.TIME)] = ["parsed",[2],False]
            elif field=="keywords":
                doc[field][0] = False
            elif field=="limits":
                doc[field]["all_openings"] = True
            else:
                doc[field] = "0"*64
            with patch.object(audit,"_load",return_value=doc),self.assertRaises(ValueError):
                audit.collect()


if __name__=="__main__":
    unittest.main()
