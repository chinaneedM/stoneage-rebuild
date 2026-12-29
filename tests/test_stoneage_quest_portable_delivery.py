"""Synthetic PyInstaller layout, real public quest metadata, no owner resources."""
import ast
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from tools import stoneage_map_world_portable_quest_delivery as package
from tools import stoneage_map_world_portable_npc as legacy
from tools import stoneage_map_world_npc_full_visual_provision as full
from tools import stoneage_map_world_npc_reference_materials as reference
from tools.stoneage_quest_portable_metadata import metadata_manifest


class QuestDelivery(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.out = root/"Test package"
        self.out.mkdir()
        self.baseline = root/"build.json"
        internal = self.out/"_internal"
        internal.mkdir()
        (internal/"base_library.zip").write_bytes(b"synthetic library")
        (self.out/package.EXE).write_bytes(b"not executable")
        # Read the actual generated batch commands, without invoking PyInstaller.
        src = (package.ROOT/"tools/stoneage_map_world_portable_build.py").read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(src)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "write_bytes" and isinstance(node.func.value, ast.BinOp)):
                name = ast.literal_eval(node.func.value.right)
                if name.endswith(".cmd"):
                    (self.out/name).write_bytes(ast.literal_eval(node.args[0]))
        metadata = {}
        for name in metadata_manifest():
            data = (package.ROOT/name).read_bytes()
            target = internal/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            metadata[name] = dict(bytes=len(data), sha256=sha256(data).hexdigest())
        (self.out/package.PUBLIC).write_text(json.dumps(metadata), encoding="utf-8")

    def stage(self):
        package.snapshot(self.out, self.baseline)
        for name, expected in package._receipts().items():
            (self.out/name).write_text(json.dumps(expected), encoding="utf-8")
        # Use the three real archive readers with explicitly synthetic pins.
        raw = b'{"test":true}'
        pin = len(raw), sha256(raw).hexdigest()
        for name, table in zip(package.ARCHIVES, (legacy.INPUTS, full.INPUTS, reference.REPORTS), strict=True):
            self.enterContext(patch.dict(table, {key: pin for key in table}))
            with zipfile.ZipFile(self.out/name, "x") as z:
                for key in table:
                    z.writestr(key, raw)

    def rejected(self):
        with self.assertRaises(ValueError):
            package.deliver(self.out, self.baseline)
        self.assertFalse((self.out/package.MANIFEST).exists())
        self.assertFalse((self.out/package.README).exists())

    def test_complete_digests_and_instructions(self):
        self.stage()
        info = package.deliver(self.out, self.baseline)
        self.assertEqual(info["exchange_reloaded"], 55)
        self.assertFalse(info["user_pc_verified"])
        guide = (self.out/package.README).read_text(encoding="utf-8-sig")
        self.assertIn("查看入口", guide)
        for hint in ("2 号任务", "1000（56,124）", "2000（55,93）", "100（78,614）", "100（706,487）",
                     "开局余额", "不要购物", "查交换点"):
            self.assertIn(hint,guide)
        self.assertIn("未开放时段入室", guide)
        self.assertLess(guide.index("ImportResources.cmd"), guide.index("InstallNPCComplete.cmd"))
        self.assertLess(guide.index("InstallNPCComplete.cmd"), guide.index("StartQuestCombined.cmd"))
        report = json.loads((self.out/package.MANIFEST).read_bytes())
        files = {p.relative_to(self.out).as_posix(): [p.stat().st_size, sha256(p.read_bytes()).hexdigest()]
                 for p in self.out.rglob("*") if p.is_file() and p.name != package.MANIFEST}
        self.assertEqual(report["files"], files)
        self.assertEqual(info["exe_sha256"], files[package.EXE][1])
        with self.assertRaises(ValueError):
            package.deliver(self.out, self.baseline)

    def test_initial_private_material_and_launcher_drift(self):
        for name in ("_internal/Real_15.BIN", "_internal/ITEMSET.txt", "_internal/a.save.json", "rogue.zip"):
            with self.subTest(name=name):
                path = self.out/name
                path.write_bytes(b"fixture")
                with self.assertRaises(ValueError):
                    package.snapshot(self.out, self.baseline)
                path.unlink()
        (self.out/"StartQuestCombined.cmd").write_bytes((self.out/"StartNPCFull.cmd").read_bytes())
        with self.assertRaises(ValueError):
            package.snapshot(self.out, self.baseline)
        self.assertFalse(self.baseline.exists())

    def test_renamed_inputs_or_binary_changes_after_build(self):
        self.stage()
        nested = self.out/"_internal"/"dependency.dll"
        nested.write_bytes(b"added data")
        self.rejected()
        nested.unlink()
        (self.out/package.EXE).write_bytes(b"changed executable")
        self.rejected()

    def test_receipt_identity_types_and_boundaries(self):
        self.stage()
        expected = package._receipts()
        for name, field, value in (
            ("quest-private-joint-frozen-receipt.json", "receipt_sha256", "0"*64),
            ("quest-private-joint-frozen-receipt.json", "settled_keyword_cases", 5),
            ("quest-private-joint-frozen-receipt.json", "user_save_modified", 0),
            ("quest-private-joint-frozen-receipt.json", "extra", "unapproved"),
            ("quest-metadata-frozen-receipt.json", "combined_save_isolated", False),
        ):
            with self.subTest(field=field):
                path = self.out/name
                path.write_text(json.dumps({**expected[name], field: value}), encoding="utf-8")
                self.rejected()
                path.write_text(json.dumps(expected[name]), encoding="utf-8")

    def test_tickets_reject_natural_or_substituted_route_claims(self):
        from tools.stoneage_map_world_portable_quest_joint_ci import checked_ticket_walk
        proof = package._receipts()["quest-private-joint-frozen-receipt.json"]["ticket_walk"]
        line = json.dumps({"ticket_walk":proof}, sort_keys=True).encode()
        self.assertEqual(checked_ticket_walk(line+b"\r\n"), proof)
        for field in proof:
            bad = dict(proof, **{field:proof[field]+1})
            with self.assertRaises(ValueError):
                checked_ticket_walk(json.dumps({"ticket_walk":bad}, sort_keys=True).encode())
        for bad in (b"", line+b"\n"+line, line.replace(b": 0", b": false"), line[:-1]+b', "extra": 1}'):
            with self.assertRaises(ValueError):
                checked_ticket_walk(bad)

    def test_counter_must_preserve_ordinary_purchase_scope(self):
        from tools.stoneage_map_world_portable_quest_joint_ci import checked_counter
        proof = package._receipts()["quest-private-joint-frozen-receipt.json"]["first_counter"]
        line = json.dumps({"first_counter":proof}, sort_keys=True).encode()
        self.assertEqual(checked_counter(b"other output\r\n" + line + b"\r\n"), proof)
        for bad in (b"", line+b"\n"+line, line.replace(b"17", b"16"), line.replace(b"false", b"true"),
                    line.replace(b'"save_reloads": 2', b'"save_reloads": 1'), line[:-1]+b', "extra": 1}'):
            with self.assertRaises(ValueError):
                checked_counter(bad)

    def test_release_requires_frozen_read_only_journal(self):
        from tools.stoneage_map_world_portable_quest_joint_ci import checked_journal
        proof = package._receipts()["quest-private-joint-frozen-receipt.json"]["courier_journal"]
        line = json.dumps({"courier_journal":proof}, sort_keys=True).encode()
        self.assertEqual(checked_journal(b"other output\r\n" + line + b"\r\n"), proof)
        for bad in (b"", line+b"\n"+line, line.replace(b"12", b"11"), line.replace(b"true", b"1"),
                    line.replace(b'"exterior_doors": 4', b'"exterior_doors": 3'),
                    line.replace(b'"guide_inputs": 55', b'"guide_inputs": 54')):
            with self.assertRaises(ValueError):
                checked_journal(bad)

    def test_only_exact_numeric_handoff_report_can_be_released(self):
        from tools.stoneage_map_world_portable_quest_joint_ci import checked_handoffs
        proof = package._receipts()["quest-private-joint-frozen-receipt.json"]["exchange_handoff_fixtures"]
        line = json.dumps({"exchange_handoff_fixtures":proof}, sort_keys=True).encode()
        self.assertEqual(checked_handoffs(b"ignored\r\n"+line+b"\r\n"), proof)
        for bad in (b"", line+b"\n"+line, line.replace(b"28", b"27"), line.replace(b"0", b"false"),
                    line[:-1]+b', "unexpected": 1}'):
            with self.assertRaises(ValueError):
                checked_handoffs(bad)

    def test_each_archive_rechecked_after_copy(self):
        self.stage()
        for name in package.ARCHIVES:
            with self.subTest(name=name):
                path = self.out/name
                before = path.read_bytes()
                with zipfile.ZipFile(path, "a") as z:
                    z.writestr("unexpected.txt", "unapproved")
                self.rejected()
                path.write_bytes(before)
