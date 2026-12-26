from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_flag_materials as s


def _synthetic(width, cells):
    """Sparse numeric test positions, with empty lines preserving offsets."""
    lines = [b""] * max(i for i, _ in cells)
    rows = {}
    for (line, column), value in cells.items():
        rows.setdefault(line, [b""] * width)[column-1] = str(value).encode()
    for line, values in rows.items():
        lines[line-1] = b",".join(values)
    return b"\n".join(lines)


class FlagMaterials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = s.source_scope()

    def test_report_keeps_gate_and_seed_separate(self):
        self.assertEqual([r[0] for r in self.doc["definitions"]], [*range(19633, 19641), 19645])
        self.assertEqual([r[2:] for r in self.doc["definitions"]],
                         [[12441+i, 12923+i] for i in (*range(8), 12)])
        self.assertEqual(self.doc["links"], [
            dict(item=19633+i, variant=1669+i, group=838+i, gate_column=4 if i < 4 else 3,
                 gate_item=19645, group_line=675+i) for i in range(8)])
        self.assertEqual(self.doc["gate_numeric_grants"], [[809, "GetItem", 19645]])
        self.assertEqual(self.doc["unresolved_awards"], [["quiz/equiz_03", 0, "GetRandItem"]])
        self.assertEqual((self.doc["stock_hits"], self.doc["material_numeric_grants"]), (0, 0))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_private_scope(self):
        scope = self.doc["private_scope"]
        self.assertEqual(self.doc["npc_files"], 2205)
        self.assertEqual(len(scope["table_sha256"]), 11)
        self.assertEqual(scope["configured"], ["itemset.txt", "enemy.txt", "group1.txt"])
        self.assertEqual(scope["alternate"], ["itemset0710.txt", "enemy2.txt", "group.txt"])
        self.assertEqual(len(scope["zero_token_tables"]), 5)
        with TemporaryDirectory() as root, self.assertRaisesRegex(ValueError, "missing or external"):
            s.private_check(root)

    def test_definition_drift(self):
        rows = [[item, "a"*64, "a"*64] for item in s.FOCUS]
        for replacement in ([19645, "a"*64, "b"*64], [19645.0, "a"*64, "a"*64], rows[0]):
            with self.assertRaisesRegex(ValueError, "item definitions"):
                s._definitions(dict(rows=[*rows[:-1], replacement]))

    def test_token_boundaries(self):
        self.assertEqual(s._cells(b"196330,119645,19640\n\n19645,0,0", 3),
                         [(1, 3, 19640), (3, 1, 19645)])
        for invalid in (b"19633,0", b"19633.0,0,0", b"item:19645,0,0", b"019633,0,0"):
            with self.assertRaises(ValueError):
                s._cells(invalid, 3)

    def test_enemy_layouts_and_alternate_item_collisions(self):
        for name, first, col, width in (("enemy.txt", 1246, 4, 34), ("enemy2.txt", 1285, 3, 33)):
            cells = {(i, j): v for i, j, v in s.EXCLUDED.get(name, [])}
            self.assertEqual(len(cells), 7 if name == "enemy2.txt" else 0)
            for i in range(8):
                cells[first+i, col] = 1669+i
                cells[first+i, col+11] = 19633+i
            s._check_numeric(name, _synthetic(width, cells), self.doc["links"])
            for edit in ({(1, col): 1669}, {(first, col+11): 19634}, {(1, col+12): 19645}):
                with self.assertRaisesRegex(ValueError, "variant key"):
                    s._check_numeric(name, _synthetic(width, cells | edit), self.doc["links"])

    def test_group_reference_columns_and_exclusions(self):
        cells = {(i, 3): 1674 for i in range(1086, 1090)}
        cells[1090, 3] = 1672
        for i in range(8):
            cells[675+i, 2] = 838+i
            cells[675+i, 3] = -1 if i < 4 else 19645
            cells[675+i, 4] = 19645 if i < 4 else -1
            cells[675+i, 5] = 1669+i
        for name in ("group1.txt", "group.txt"):
            s._check_numeric(name, _synthetic(24, cells), self.doc["links"])
            for edit in ({(675, 3): 19645, (675, 4): -1}, {(679, 4): 123}, {(675, 14): 111},
                         {(679, 5): 1672}, {(1086, 3): -1, (1086, 5): 1674}, {(1, 2): 838}):
                with self.assertRaises(ValueError):
                    s._check_numeric(name, _synthetic(24, cells | edit), self.doc["links"])
        with self.assertRaisesRegex(ValueError, "unknown group table"):
            s._check_numeric("other.txt", b"", self.doc["links"])


if __name__ == "__main__":
    unittest.main()
