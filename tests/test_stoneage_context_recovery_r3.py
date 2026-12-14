"""Synthetic negative and positive controls; no commercial assets or network."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "recovery", Path(__file__).resolve().parents[1] / "tools/stoneage_context_recovery_r3.py")
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   stderr=subprocess.PIPE).decode().strip()


def write(root, name, content):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def commit(root):
    git(root, "add", ".")
    git(root, "commit", "-m", "fixture")
    return git(root, "rev-parse", "HEAD")


class Recovery(unittest.TestCase):
    def test_controls(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            git(root, "init", "-q")
            git(root, "config", "user.name", "Test")
            git(root, "config", "user.email", "test@example.invalid")
            write(root, r.ARCHIVE, "archive\n")
            write(root, r.R1, "r1\n")
            write(root, r.R2, "r2\n")
            archive = git(root, "hash-object", r.ARCHIVE)
            lock = {"schema": "stoneage.repository_dependency_lock.r1",
                    "governance": {"repository": r.MAIN, "current_archive_blob": archive},
                    "pet": {"repository": r.PET, "commit": "1"*40, "tree": "2"*40,
                            "authority_transition": {"state": "ACTIVE", "current_writer": r.PET}},
                    "assets": {"repository": r.ASSETS, "commit": "3"*40, "tree": "4"*40},
                    "pet_active": True, "npc_locked": True}
            write(root, r.LOCK, json.dumps(lock))
            h = commit(root)
            with patch.object(r, "ARCHIVE_BLOB", archive), patch.object(r, "ARCHIVE_SIZE", 8):
                receipt = json.loads(r.receipt(root, h))
                self.assertEqual(receipt["archive_identity"], "PASS")
                self.assertEqual(receipt["pet_live"]["status"], "NOT_VERIFIED")
                self.assertEqual(receipt["ci"], "NOT_VERIFIED_BY_LOCAL_RECEIPT")
                with self.assertRaises(ValueError):
                    r.receipt(root, "HEAD")
                with self.assertRaises(ValueError):
                    r.receipt(root, h, pet_root=root)
                lock["npc_locked"] = False
                write(root, r.LOCK, json.dumps(lock))
                h2 = commit(root)
                with self.assertRaisesRegex(ValueError, "module gate"):
                    r.receipt(root, h2)
                lock["npc_locked"] = True
                write(root, r.LOCK, json.dumps(lock))
                write(root, r.ARCHIVE, "changed\n")
                h3 = commit(root)
                with self.assertRaisesRegex(ValueError, "archive mismatch"):
                    r.receipt(root, h3)


if __name__ == "__main__":
    unittest.main()
