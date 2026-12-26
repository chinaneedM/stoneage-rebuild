from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_collection_npc_links as audit


class CollectionNPCLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.source_scope()

    def test_first_variant_and_item_operand_are_distinct(self):
        links = self.doc["links"]
        self.assertEqual([(r["ordinal"], r["floor"], r["variant"], r["item"]) for r in links],
                         [(0, 10701, 513, 2428), (1, 10703, 514, 2429), (2, 10705, 515, 2430)])
        self.assertEqual([(r["item_line"], r["item_operand"], r["enemy_line"], r["second_variant"])
                          for r in links], [(7, 2431, 9, 516), (6, 2431, 8, 518), (7, 2431, 9, 519)])
        self.assertEqual([r["create_line"] for r in links], [11, 22, 33])
        self.assertEqual([r["function_line"] for r in links], [8, 20, 32])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_nonvariant_fields_are_excluded(self):
        fields = self.doc["fields"]
        self.assertEqual(self.doc["without_direct_variant"], [1305, 1306, 1307, 1308])
        self.assertEqual((sum(fields["variants"].values()), fields["variants"]["enemyno"]), (38, 3))
        self.assertEqual((sum(fields["groups"].values()), fields["groups"]["enemypetno"]), (405, 400))
        self.assertNotIn("enemyno", fields["groups"])
        with self.assertRaises(ValueError):
            audit._references({}, self.doc["links"])
        with self.assertRaises(ValueError):
            audit._references({"groups": [["test", 1, "enemyno", [711]]], "variants": []}, self.doc["links"])

    def test_wrong_create_template_or_argument(self):
        npc = audit.read(audit.NPC)
        for field, path, column, value in (
                ("create_rows", audit.CREATE, 5, 10703), ("create_rows", audit.CREATE, 12, "other"),
                ("create_rows", audit.CREATE, 13, [[audit.TEMPLATE, 1]]),
                ("create_rows", audit.CREATE, 15, [["100/sb_nusu1.arg", "other", "0"*64]]),
                ("template_rows", audit.TEMPLATE, 4, "Warp")):
            rows = list(npc[field])
            i = next(i for i, r in enumerate(rows) if r[:2] == [path, 0])
            rows[i] = list(rows[i])
            rows[i][column] = value
            with self.assertRaises(ValueError):
                audit._owners(dict(npc, **{field: rows}))

    def test_positions_order_and_exact_keys(self):
        link = dict(item_line=1, item_operand=100, enemy_line=3, variant=200, second_variant=300)
        raw = b"item:100\n\nenemyno:200,300"
        audit._arguments(raw, link)
        for changed in (b"\n"+raw, raw+b"\nitem:100", raw.replace(b"200,300", b"300,200"),
                        raw.replace(b"enemyno", b"enemypetno"), raw+b",400"):
            with self.assertRaises(ValueError):
                audit._arguments(changed, link)

    def test_no_private_claim_without_originals(self):
        with TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "missing or external"):
            audit.private_check(root)


if __name__ == "__main__":
    unittest.main()
