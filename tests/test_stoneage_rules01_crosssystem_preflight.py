"""RULES-01 eight-source-join preflight: boundaries and immutable reference checks."""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "research/recovered/STONEAGE-RULES01-CROSSSYSTEM-PREFLIGHT-R1.json"


# The original report stores the commit ID twice, including in baseline_tree.
# Preserve that receipt byte-for-byte and check the real Git tree separately.
BASE = "381132466dbb43d26f866321ad77519187864b70"
BASE_TREE = "b47cceeea06e05a6166da41ef49f4f00236b1cd7"
REPORT_BLOB = "d5990b2b617f586403e8c881ed900b5c58fbf5be"
# Exact current successors reviewed at 95899232. The first and last append
# evidence; the growth document also corrects the old arithmetic description.
REVIEWED = {
    "capture_source": (14968, "a6b808137a823b61c3a05e0fa8a3b3922685306b"),
    "pet": (10577, "568f461f31370a1b537d42791a1d333597672e77"),
    "coordinator": (24253, "9d28fcfbe88e529185a550d65576b87b1a37668e"),
}


def blob_id(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def pinned_report():
    raw = DATA.read_bytes()
    if blob_id(raw) != REPORT_BLOB:
        raise ValueError("historical preflight receipt changed")
    return json.loads(raw)


def verify_archived_tree():
    """CI fetches only the fixed historical tree. No network in offline tests."""
    report = pinned_report()
    paths = list(report["source_pins"].values())
    refs = [BASE + "^{tree}", *(BASE + ":" + row["path"] for row in paths)]
    actual = subprocess.check_output(
        ["git", "--no-replace-objects", "rev-parse", *refs], cwd=ROOT, text=True
    ).splitlines()
    if actual != [BASE_TREE, *(row["blob"] for row in paths)]:
        raise ValueError("RULES01 historical tree or source binding mismatch")
    print(f"Verified RULES01 baseline tree and {len(paths)} original blobs")


class Rules01Preflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = pinned_report()

    def test_eight_unique_source_boundaries(self):
        d = self.report
        self.assertEqual("RULES01_SOURCE_QUALIFIED_PREFLIGHT_NOT_CLOSED", d["package_status"])
        self.assertEqual("PARTIAL_OPEN", d["stage_a"])
        self.assertEqual("GATED", d["stage_b"])
        self.assertEqual(8, len(d["seams"]))
        self.assertEqual(8, len({v["id"] for v in d["seams"]}))
        for s in d["seams"]:
            self.assertTrue(s["refs"] and s["inputs"] and s["open"] and s["impact"])
            self.assertFalse(s["class"].startswith("V1_PROVEN_COMPLETE"))

    def test_exact_committed_evidence_blobs(self):
        self.assertEqual(self.report["baseline_main"], BASE)
        pins = self.report["source_pins"]
        self.assertEqual(len(pins), 11)
        self.assertTrue(REVIEWED.keys() <= pins.keys())
        for key, row in pins.items():
            with self.subTest(key=key):
                payload = (ROOT / row["path"]).read_bytes()
                expected = REVIEWED.get(key, (row["bytes"], row["blob"]))
                self.assertEqual((len(payload), blob_id(payload)), expected)
                if key in ("capture_source", "coordinator"):
                    self.assertEqual(blob_id(payload[:row["bytes"]]), row["blob"])
                if key == "pet":
                    self.assertIn(b"PET-DETAIL29 correction", payload)

    def test_two_exp_regimes_not_collapsed(self):
        text = (ROOT / self.report["source_pins"]["exp"]["path"]).read_text(encoding="utf-8")
        self.assertIn("Legacy compiled cumulative path", text)
        self.assertIn("Later external per-level path", text)
        self.assertIn("JSS-1999 threshold representation and exact table", text)
        self.assertIn("STONEAGE-BATTLE-EXP-SETTLEMENT", self.report["source_pins"]["exp"]["path"])

    def test_quest_gate_and_saving_are_not_early_promotions(self):
        d = {s["seam"]: s for s in self.report["seams"]}
        self.assertIn("normal item purchase", d["ITEM_OWNERSHIP_TO_WARPMAN_AND_AWARD"]["known"])
        self.assertIn("unlock precedes known durable write", d["PERSISTENT_FIELDS_TO_SAVE_AND_LOGIN"]["known"])
        self.assertIn("R79_PAUSED_NON_BLOCKING", self.report["blocked_savedata_track"])


if __name__ == "__main__":
    unittest.main()
