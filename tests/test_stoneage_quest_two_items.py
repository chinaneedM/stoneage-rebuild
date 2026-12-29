"""Public metadata and synthetic 94-column rows. No original text or game files."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_two_items as two
from tools.stoneage_quest_portable_metadata import metadata_pins


def pin(raw):
    return len(raw), sha256(raw).hexdigest()


class TwoItemReports(unittest.TestCase):
    def test_both_public_sources_are_portable_and_separate_from_exchanges(self):
        files = metadata_pins()
        self.assertEqual(files["research/recovered/" + two.REPORT], two.REPORTS["26"])
        self.assertIn("research/recovered/" + two.SHARD, files)
        sources = two._sources()
        self.assertEqual(sources, {
            2414: (1997, "4618977dbec344a77f7a307dc996d2f1774bef4967b0c345910d5f0fd498eb96", 24130),
            2415: (1998, "c5107532ef6b6708ce59319b5246eb9d25e8af925cf0de38522b20cf45502e11", 24173),
        })
        self.assertTrue(sources.keys().isdisjoint(two.exchange.item_sources()))
        self.assertEqual(len(two.exchange.catalogue()), 55)

    def test_missing_duplicate_reordered_or_conflicting_rows_are_rejected(self):
        original = two._load(two.REPORT, two.REPORTS["26"])
        index = json.loads(two.read(two.SHARD))
        for change in ("missing", "duplicate", "reordered", "backup", "line", "alias", "fields", "table"):
            report, shard = deepcopy(original), deepcopy(index)
            items = report["source_items"]
            row, = [r for r in shard["rows"] if r[0] == 2415]
            if change == "missing":
                items.pop()
            elif change == "duplicate":
                shard["rows"].append(row)
            elif change == "reordered":
                items[0]["source_rows"].reverse()
            elif change == "backup":
                row[2] = "0" * 64
            elif change == "line":
                items[1]["source_rows"][1]["row"] = 1998
            elif change == "alias":
                row[3] = 24173.0
            elif change == "fields":
                row[10] = [25]
            elif change == "table":
                shard["source_itemset_rows_sha256_provenance"] = shard["source_itemset0710_rows_sha256_provenance"]
            with self.subTest(change=change), patch.object(two, "_load", return_value=report), \
                    patch.object(two, "read", return_value=json.dumps(shard)):
                with self.assertRaises(ValueError):
                    two._sources()


class TwoItemViews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = b"".join(f"itemset{i}file=data/itemset.txt\n".encode() for i in range(3, 7))
        cls.sources = {}
        rows = []
        for line in range(1, 13253):
            cells = [b""] * 94
            n = {1997: 2414, 1998: 2415}.get(line, line + 20000)
            cells[two.exchange.INDEX["id"]] = str(n).encode()
            if n in (2414, 2415):
                image = 24130 if n == 2414 else 24173
                for field, value in (("name", f"  測試{n}  "), ("imagenumber", str(image)),
                                     ("type", "16"), ("level", "0")):
                    cells[two.exchange.INDEX[field]] = value.encode("cp950")
                cls.sources[n] = line, pin(b",".join(cells))[1], image
            rows.append(b",".join(cells))
        cls.raw = b"\r\n".join(rows)

    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.setup = root / "setup.cf"
        self.itemset = root / "itemset.txt"
        self.setup.write_bytes(self.config)
        self.itemset.write_bytes(self.raw)
        # Only digests of the synthetic whole files and individual rows
        # change. Exercise the normal configuration and 94-column parser.
        self.enterContext(patch.dict(two.exchange.EXPECTED, {
            "setup.cf": pin(self.config), "data/itemset.txt": pin(self.raw)}))
        self.enterContext(patch.object(two, "_sources", return_value=self.sources))

    def test_two_exact_five_field_views_are_detached(self):
        expected = {n: dict(name=f"測試{n}", image_alias=image, raw_type=16, raw_level=0,
                            source_row_sha256=digest)
                    for n, (_, digest, image) in self.sources.items()}
        actual = two.views(self.setup, self.itemset)
        self.assertEqual(actual, expected)
        self.assertIs(type(actual[2415]["raw_level"]), int)
        actual[2414]["name"] = "changed"
        self.assertEqual(two.views(self.setup, self.itemset), expected)

    def test_missing_or_changed_file_and_alternate_configuration_fail_without_path_or_text(self):
        self.itemset.unlink()
        with self.assertRaisesRegex(ValueError, "^2 号任务的物品资料未通过核对。$"):
            two.views(self.setup, self.itemset)
        self.itemset.write_bytes(self.raw + b"\r\n")
        with self.assertRaises(ValueError):
            two.views(self.setup, self.itemset)
        self.itemset.write_bytes(self.raw)
        alternate = self.config.replace(b"itemset.txt", b"itemset0710.txt", 1)
        self.setup.write_bytes(alternate)
        with patch.dict(two.exchange.EXPECTED, {"setup.cf": pin(alternate)}), self.assertRaises(ValueError):
            two.views(self.setup, self.itemset)

    def test_link_does_not_supply_an_itemset(self):
        link = self.itemset.with_name("link.txt")
        try:
            link.symlink_to(self.itemset)
        except (NotImplementedError, OSError):
            self.skipTest("file links unavailable")
        with self.assertRaises(ValueError):
            two.views(self.setup, link)

    def test_row_hash_physical_line_or_count_drift_cannot_give_a_partial_result(self):
        lines = self.raw.splitlines()
        for data in (self.raw.replace(b"24173", b"24172", 1), b"#\n" + self.raw,
                     b"\n".join(lines[:-1]), self.raw + b"\n" + lines[1997]):
            self.itemset.write_bytes(data)
            with patch.dict(two.exchange.EXPECTED, {"data/itemset.txt": pin(data)}), self.assertRaises(ValueError):
                two.views(self.setup, self.itemset)

    def test_unit_descriptor_checks_even_with_a_matching_synthetic_row_hash(self):
        for n, (line, _, image) in self.sources.items():
            row = self.raw.splitlines()[line-1]
            for field, bad in (("initfunc", b"call"), ("upinums", b"0"), ("campile", b"1"),
                               ("name", b""), ("name", b"\x81"), ("type", b"15"), ("level", b"1"),
                               ("imagenumber", b"24000"), ("id", b"1234")):
                cells = row.split(b",")
                cells[two.exchange.INDEX[field]] = bad
                body = b",".join(cells)
                with self.subTest(number=n, field=field), self.assertRaises(ValueError):
                    two._view(n, (line, pin(body)[1], image), (line, 0, body, cells))


if __name__ == "__main__":
    unittest.main()
