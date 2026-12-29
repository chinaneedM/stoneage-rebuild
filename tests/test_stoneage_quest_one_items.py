"""Only pinned public evidence and synthetic item rows are used here."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
import unittest
from unittest.mock import patch

from tools import stoneage_quest_one_items as one
from tools.stoneage_quest_portable_metadata import metadata_pins


def pin(data):
    return len(data), sha256(data).hexdigest()


class OneItemEvidence(unittest.TestCase):
    def test_exact_both_table_sources_already_fit_the_portable_index(self):
        files = metadata_pins()
        self.assertEqual(files["research/recovered/" + one.REPORT], one.REPORTS["28"])
        self.assertIn("research/recovered/" + one.SHARD, files)
        self.assertEqual(one._sources(), {
            2401: (1984, "1ef42e337e5cfe26b566ede23ceb96ca7de70c7387bc8ea658d573516da6be49", 23030),
            2427: (2010, "a7540afb17e213907d619270ccbc36dfd4e50f8f7ca9d6310149793aef7eb5a6", 22002),
        })

    def test_mismatched_alternate_or_primary_source_does_not_bind(self):
        raw = one.read(one.SHARD)
        report = one._load(one.REPORT, one.REPORTS["28"])
        item, = [r for r in report["source_items"] if r["item_ID"] == 2427]
        for records in ([], [item], [item, item], [dict(item, item_ID=2427.0)]):
            with patch.object(one, "_load", return_value={"source_items": records}), self.assertRaises(ValueError):
                one._sources()
        for ref, change in ((item, dict(source_rows=item["source_rows"][::-1])),
                            (item["source_rows"][1], dict(row=2405.0)),
                            (item["source_rows"][0], dict(sha256="1"*64))):
            with patch.dict(ref, change), patch.object(one, "_load", return_value=report), self.assertRaises(ValueError):
                one._sources()
        for index, value in ((0, 2401.0), (2, "0"*64), (3, 23030.0), (4, 23031),
                             (6, "15"), (7, "10"), (10, [1])):
            shard = json.loads(raw)
            pair, = [r for r in shard["rows"] if r[0] == 2401]
            pair[index] = value
            with self.subTest(column=index), patch.object(one, "read", return_value=json.dumps(shard)), \
                    self.assertRaises(ValueError):
                one._sources()


class OneItemViews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = b"".join(f"itemset{i}file=data/itemset.txt\n".encode() for i in range(3, 7))
        cls.sources = {}
        cls.expected = {}
        cls.rows = []
        for line in range(1, 13253):
            fields = [b""] * 94
            n = {1984: 2401, 2010: 2427}.get(line, 30000+line)
            fields[one.exchange.INDEX["id"]] = str(n).encode()
            if n in (2401, 2427):
                alias, kind, level = (23030, 16, 0) if n == 2401 else (22002, 15, 10)
                for field, value in (("name", f"  測試{n}  "), ("imagenumber", alias),
                                     ("type", kind), ("level", level), ("usefunc", "ignored-test-text")):
                    fields[one.exchange.INDEX[field]] = str(value).encode("cp950")
                digest = pin(b",".join(fields))[1]
                cls.sources[n] = line, digest, alias
                cls.expected[n] = dict(name=f"測試{n}", image_alias=alias, raw_type=kind,
                                       raw_level=level, source_row_sha256=digest)
            cls.rows.append(b",".join(fields))
        cls.raw = b"\r\n".join(cls.rows)

    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.setup, self.table = root / "setup.cf", root / "itemset.txt"
        self.setup.write_bytes(self.config)
        self.table.write_bytes(self.raw)
        self.enterContext(patch.dict(one.exchange.EXPECTED, {
            "setup.cf": pin(self.config), "data/itemset.txt": pin(self.raw)}))
        self.enterContext(patch.object(one, "_sources", return_value=self.sources))

    def test_views_have_no_effects_and_marking_is_a_detached_copy(self):
        actual = one.views(self.setup, self.table)
        self.assertEqual(actual, self.expected)
        frozen = MappingProxyType({i: MappingProxyType(v) for i, v in actual.items()})
        for home in (3, 4):
            for station, n in ((1, 2427), (2, 2401)):
                view = one.marked(frozen, home, station)
                self.assertEqual(view, dict(self.expected[n], quest_one_birth=home, quest_one_station=station))
                self.assertIs(type(view["raw_level"]), int)
                view["name"] = "changed"
                self.assertEqual(self.expected, actual)

    def test_label_cannot_be_applied_to_an_unrelated_or_already_marked_item(self):
        for home, station in ((3, True), (3.0, 2), (3, 1.0), (1, 1), (2, 2), (4, 0), (4, 3)):
            with self.subTest(home=home, station=station), self.assertRaises(ValueError):
                one.marked(self.expected, home, station)
        for change in (dict(raw_level=False), dict(raw_type=15), dict(quest_one_birth=4),
                       dict(source_row_sha256="x"*64), dict(usefunc="no"), dict(image_alias=23030.0)):
            bad = {**self.expected, 2401: dict(self.expected[2401], **change)}
            with self.subTest(change=change), self.assertRaises(ValueError):
                one.marked(bad, 3, 2)
        with self.assertRaises(ValueError):
            one.marked({2401: self.expected[2427], 2427: self.expected[2401]}, 4, 1)

    def test_invalid_config_missing_file_and_link_fail_without_path_or_item_name(self):
        self.table.unlink()
        with self.assertRaisesRegex(ValueError, "^1 号任务的物品资料未通过核对。$"):
            one.views(self.setup, self.table)
        self.table.write_bytes(self.raw)
        other = self.config.replace(b"itemset.txt", b"itemset0710.txt", 1)
        self.setup.write_bytes(other)
        with patch.dict(one.exchange.EXPECTED, {"setup.cf": pin(other)}), self.assertRaises(ValueError):
            one.views(self.setup, self.table)
        self.setup.write_bytes(self.config)
        link = self.table.with_name("link.txt")
        try:
            link.symlink_to(self.table)
        except (NotImplementedError, OSError):
            self.skipTest("file links unavailable")
        with self.assertRaises(ValueError):
            one.views(self.setup, link)

    def test_row_count_line_digest_or_duplicate_cannot_give_partial_binding(self):
        for data in (self.raw.replace(b"23030", b"23031", 1), b"#\n"+self.raw,
                     b"\n".join(self.rows[:-1]), self.raw+b"\n"+self.rows[2009]):
            self.table.write_bytes(data)
            with patch.dict(one.exchange.EXPECTED, {"data/itemset.txt": pin(data)}), self.assertRaises(ValueError):
                one.views(self.setup, self.table)

    def test_correct_synthetic_hash_cannot_waive_unit_or_metadata_checks(self):
        for n, (line, _, alias) in self.sources.items():
            for field, bad in (("id", b"1234"), ("imagenumber", b"23000"), ("type", b"15" if n == 2401 else b"16"),
                               ("level", b"10" if n == 2401 else b"0"), ("initfunc", b"call"),
                               ("upinums", b"1"), ("campile", b"0"), ("name", b""), ("name", b"\x81")):
                cells = self.rows[line-1].split(b",")
                cells[one.exchange.INDEX[field]] = bad
                body = b",".join(cells)
                with self.subTest(item=n, field=field), self.assertRaises(ValueError):
                    one._view(n, (line, pin(body)[1], alias), (line, 0, body, cells))

class ThreeFiveItemEvidence(unittest.TestCase):
    def test_three_exact_rows_and_shared_graphic_not_shared_identity(self):
        from tools import stoneage_quest_three_five_items as tri
        rows = tri._sources()
        self.assertEqual(rows, {
            2416: (1999, "609d51b269969eb64ac13e8ab4842a6999dd27cb680adcfe7e356de52ca263dd", 20041),
            2423: (2006, "2300a89715cd8ac55f16793b060b64a2f449c00fb78b907954ab80c36635d968", 24222),
            2448: (2031, "9d75a8f479146f5deee32c53b47c386ab298c8a76d6efda8df06748c12c0ba13", 20041),
        })
        self.assertEqual(len({v[1] for v in rows.values()}), 3)

    def test_conflicting_row_and_duplicate_source_rejected(self):
        from tools import stoneage_quest_three_five_items as tri
        raw = tri.read(tri.SHARD)
        for index, value in ((2, "0"*64), (4, 24222), (6, "16"), (7, "25"), (10, [1])):
            shard = json.loads(raw)
            pair, = [r for r in shard["rows"] if r[0] == 2416]
            pair[index] = value
            with self.subTest(index=index), patch.object(tri, "read", return_value=json.dumps(shard)):
                with self.assertRaises(ValueError):
                    tri._sources()
        report = tri._load(tri.REPORT, tri.REPORTS["27"])
        item, = [row for row in report["source_items"] if row["item_ID"] == 2416]
        report["source_items"].append(item)
        with patch.object(tri, "_load", return_value=report):
            with self.assertRaises(ValueError):
                tri._sources()

    def test_view_uses_original_id_and_rejects_control_fields(self):
        from hashlib import sha256
        from tools import stoneage_quest_three_five_items as tri
        ix = tri.exchange.INDEX
        rows = {}
        for n, (line, _, graphic, kind, level) in tri.ROWS.items():
            cells = [b""] * 94
            for key, value in dict(id=n, imagenumber=graphic, type=kind, level=level).items():
                cells[ix[key]] = str(value).encode()
            cells[ix["name"]] = ("fixture-" + str(n)).encode()
            body = b",".join(cells)
            source = (line, sha256(body).hexdigest(), graphic)
            rows[n] = source, (line, None, body, cells)
            view = tri._view(n, source, rows[n][1])
            self.assertEqual((view["image_alias"], view["raw_type"], view["raw_level"]),
                             (graphic, kind, level))
            for field in ("initfunc", "upinums", "campile"):
                changed = list(cells)
                changed[ix[field]] = b"1"
                changed_body = b",".join(changed)
                with self.subTest(n=n, field=field), self.assertRaises(ValueError):
                    tri._view(n, (line, sha256(changed_body).hexdigest(), graphic),
                              (line, None, changed_body, changed))
        with self.assertRaises(ValueError):
            tri._view(2416, rows[2416][0], rows[2448][1])

