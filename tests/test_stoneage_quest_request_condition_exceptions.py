from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_condition_exceptions as audit


class IrregularConditions(unittest.TestCase):
    def test_five_complete_boundaries_and_eight_irregular_tokens(self):
        doc = audit.report()
        self.assertEqual(doc["summary"],dict(sections=5,terminators=5,duplicate_expressions=0,
            defects=dict(joined=2,unknown_field=2,missing_comparator=1,number_only=2,empty=1),
            added_groups=0))
        self.assertFalse(any(doc["limits"].values()))
        self.assertEqual([(e["kind"],len(e["defects"])) for e in doc["entries"]],
                         [("MESSAGE",1),("MESSAGE",1),("MESSAGE",1),("MESSAGE",3),("ACCEPT",2)])

    def test_irregular_terms_are_not_rewritten(self):
        for example,expected in (("ITEM=2",None),("ITEM2","missing_comparator"),("","empty"),
                                 ("1","number_only"),("NOW=2","unknown_field"),
                                 ("ENDEV=4ENDEV=1","joined"),("ITEM=3LV>2","joined")):
            self.assertEqual(audit._defect(example),expected)
        with self.assertRaises(ValueError):
            audit._defect("UNRECOGNIZED=2")

    def test_reject_other_section_or_missing_identity(self):
        refs,_ = audit._scope()
        entries = audit.report()["entries"]
        changed = deepcopy(entries)
        changed[0]["section"] = entries[1]["section"]
        for rows in (changed,entries[1:],entries[::-1],entries+entries[:1]):
            with self.assertRaises(ValueError):
                audit._package(refs,rows)

    def test_missing_sources_are_not_replaced_by_receipts(self):
        with TemporaryDirectory() as path:
            with self.assertRaises((FileNotFoundError,ValueError)):
                audit.report(Path(path))


if __name__ == "__main__":
    unittest.main()
