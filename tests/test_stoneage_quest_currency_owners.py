import unittest

from tools import stoneage_quest_currency_owners as audit


class CurrencyOwners(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.by_path = {r["script"]:r for r in cls.doc["entries"]}

    def test_cover_all_addresses_in_two_catalogues(self):
        self.assertEqual(self.doc["sha256"], "4c899fc5931c194b4f7fd2b5134bf0ba8dccad4a175104d47923c02b40017cf6")
        summary = self.doc["summary"]
        self.assertEqual((summary["paths"], summary["contents"], summary["references"],
                          summary["declarations"], summary["corrected"]), (26,25,26,115,1))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_equal_bytes_are_not_two_active_sites(self):
        expected = ["extra/event/osaisen", "extra/event/osaisen2"]
        self.assertEqual(self.doc["summary"]["no_reference"], expected)
        self.assertEqual(self.doc["summary"]["shared_content"], expected)
        self.assertEqual(len({self.by_path[p]["sha256"] for p in expected}),1)
        self.assertTrue(all(self.by_path[p]["owners"] == [] for p in expected))

    def test_two_owners_do_not_duplicate_quiz_amounts(self):
        for path, n in (("quiz/uketuke", 2), ("quiz/uketuke2", 1)):
            row = self.by_path[path]
            self.assertEqual(len(row["lines"]), n)
            self.assertEqual(len({(o["create"],o["indexed"]) for o in row["owners"]}), 2)

    def test_ordinal_correction_is_local_to_exact_owner(self):
        a, = self.by_path["poru/mary11"]["owners"]
        b, = self.by_path["poru/mary09"]["owners"]
        self.assertEqual((a["indexed"],a["brace"],a["floor"],a["center"]), (14,15,5541,[13,7,1,1]))
        self.assertEqual((b["indexed"],b["brace"],b["corrected"]), (13,13,False))

    def test_missing_second_reference_fails(self):
        doc = audit._load(audit.baseline.NAME, audit.baseline.PIN)
        row, = [r for r in doc["source_scripts"] if r["path"] == "quiz/uketuke"]
        row["exact_create_refs"].pop()
        with self.assertRaisesRegex(ValueError, "unassigned"):
            audit._owners(doc, audit.frozen_catalogue(), audit.read(audit.NPC))
