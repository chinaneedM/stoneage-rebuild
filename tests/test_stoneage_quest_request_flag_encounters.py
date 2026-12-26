from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from tools import stoneage_quest_request_flag_encounters as audit


class FlagEncounterTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = audit.report()

    def test_four_pairs_of_references(self):
        links = self.data["links"]
        self.assertEqual(len(links), 8)
        for n, (early, late) in enumerate(zip(links[:4], links[4:], strict=True)):
            self.assertEqual((early["floor"], late["floor"]), (30611+n,)*2)
            self.assertEqual((early["group"], late["group"]), (838+n, 842+n))
            self.assertEqual((early["gate_column"], late["gate_column"]), (4, 3))
            self.assertEqual((early["template"], late["template"]), (833+n, 837+n))
            self.assertEqual((early["item"], late["item"]), (19633+n, 19637+n))
            self.assertEqual(early["gate_item"], late["gate_item"])
            self.assertIsNone(early["additional_item"])
        self.assertEqual(len(self.data["unrelated"]), 8)
        self.assertEqual(self.data["random_empty"], [["quiz/equiz_03", 0, 2]])
        self.assertFalse(self.data["random_numeric_hits"])
        self.assertFalse(any(self.data["limits"].values()))

    def test_wrong_group_relation_or_order(self):
        for field, new in (("gate_column", 3), ("gate_item", 0), ("group", 842), ("item", 19640)):
            links = audit.materials._links()
            links[0][field] = new
            with self.assertRaises(ValueError):
                audit._links(links)
        with self.assertRaises(ValueError):
            audit._links(audit.materials._links()[:-1])

    def test_wrong_field_role_even_with_same_numeric_hits(self):
        lines = [[0]*33 for _ in range(660)]
        for i, j, n in audit.UNRELATED:
            lines[i-1][j-1] = n
        for i in range(4):
            row = lines[639+i]
            row[:2] = [678+i, 30611+i]
            row[10:] = [834+i, 838+i, 842+i]+[None]*7+[1, 2, 3]+[None]*10
        def verify(rows):
            raw = "\n".join(",".join("" if n is None else str(n) for n in r) for r in rows)
            audit._encounters(raw.encode(), self.data["links"])
        verify(lines)
        for j in (0, 1, 10, 11, 12, 21, 22, 30):
            changed = deepcopy(lines)
            changed[639][j] = 0
            with self.assertRaises(ValueError):
                verify(changed)
        lines[115][3], lines[115][11] = 0, 844
        with self.assertRaises(ValueError):
            verify(lines)

    def test_alternate_does_not_supply_active_item_fields(self):
        name = "enemy2.txt"
        first, key, item, width = audit.materials.ENEMY[name]
        rows = []
        for link in self.data["links"]:
            row = [b""] * width
            row[key-1:key+1] = [str(v).encode() for v in (link["variant"], link["template"])]
            row[item-1] = str(link["item"]).encode()
            row[item+9] = b"10"
            rows.append(b",".join(row))
        raw = b"\n"*(first-1) + b"\n".join(rows)
        audit._variants(raw, name, self.data["links"])
        with self.assertRaises(ValueError):
            audit._variants(raw.replace(b",10,", b",100,"), name, self.data["links"])

    def test_numeric_random_candidate_conflict_is_not_ignored(self):
        args = audit.random_args.by_section()
        args["quiz/equiz_03", 0]["slots"][0] = 19633
        with patch.object(audit.random_args, "by_section", return_value=args):
            with self.assertRaises(ValueError):
                audit.report()
