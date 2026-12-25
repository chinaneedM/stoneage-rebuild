"""Check the derived receipt without the original PC files or a CPU emulator."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.stoneage_character_npc_world_census import CARRIER
from tools.stoneage_quest_exchange_audit import REC, ROOT, audit, frozen_catalogue, git_blob
from tools.stoneage_quest_exchange_comparison import PATHS, _base, compare
from tools.stoneage_quest_exchange_inputs import EXPECTED, focus_hashes
from tools.stoneage_quest_exchange_probe import (
    EXE_EXPECTED_SHA, control_cases, digest, observe, sources,
)


RECEIPT = ROOT / REC / "STONEAGE-QUEST-EXCHANGE-BOUNDARIES-20261225.json"


def expected_rows(q, i, sections):
    """Independent regression expectations for these numeric samples only."""
    for state, alternatives in _base(q, i):
        n = len(state.items)
        k = next((j for j, v in enumerate(alternatives) if v > 0), -1)
        if k == -1:
            yield [k, alternatives, "_rand", None, None]
            continue
        prefix = alternatives[:k+1]
        if k not in sections:
            yield [k, prefix, "_getfdFromCharaIndex", None, None]
            continue
        section = sections[k]
        explicit = all(count is not None for _, count in section["DelItem"])
        removed = [] if explicit else list(range(5, n + 5))
        reward, count = section["GetItem"][0]
        target = count or 1
        start = 5 + n - len(removed)
        added = list(range(start, min(20, start + target)))
        failed = len(added) < target
        requests = [reward] * (len(added) + int(failed))
        retired = [1000 + i for i in removed] + ([2000 + len(requests)] if failed else [])
        yield [k, prefix, "_NPC_MsgDisp", 6, [removed, requests, added, retired, int(not failed), 1]]


class ExchangeProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads(RECEIPT.read_bytes())
        cls.inputs = cls.receipt["inputs"]
        cls.files = {s["sha256"]: {v["ordinal"]: v for v in s["sections"]}
                     for s in cls.inputs["files"]}
        cls.controls = cls.receipt["controls"]
        cls.catalogue = frozen_catalogue()
        cls.hashes = {s["path"]: s["original_sha256"] for s in cls.catalogue["source_scripts"]}

    def test_receipt_scope_and_selected_inputs(self):
        self.assertEqual(git_blob(RECEIPT.read_bytes()), "a6ff4eac7a46b3353953d50b690956581073e43a")
        self.assertEqual(self.receipt["exe_sha256"], EXE_EXPECTED_SHA)
        self.assertEqual(self.inputs["carrier_sha256"], CARRIER)
        self.assertEqual(self.inputs["setup_sha256"], EXPECTED["setup.cf"][1])
        self.assertEqual(self.inputs["itemset_sha256"], EXPECTED["data/itemset.txt"][1])
        self.assertFalse(any(self.receipt["limits"].values()))
        self.assertEqual(self.receipt["protocol"]["field8_values_with_identical_traces"], [0, 1])
        self.assertEqual(self.receipt["model"], compare())
        _, candidates = audit()
        blocks = {(s["script_path"], s["script_block_ordinal"]): s
                  for s in self.catalogue["source_event_blocks"]}
        self.assertEqual((len(self.files), sum(map(len, self.files.values()))), (27, 51))
        used = set()
        for (path, ordinal) in candidates:
            section = self.files[self.hashes[path]][ordinal]
            block = blocks[path, ordinal]
            self.assertEqual(section["section_sha256"],
                             block["source_section_decoded_cp950_normalized_UTF8_sha256"])
            for key, ids in block["item_numeric_refs"].items():
                idx = int(key == "predicate_ITEM")
                self.assertEqual(sorted({v[idx] for v in section[key]}), ids)
                used.update(ids)
        table = self.inputs["table"]
        rows = {r["id"]: r for r in table["items"]}
        self.assertEqual((table["physical"], table["unmarked"], table["marked_ids"]),
                         (13254, 13252, [13031, 19549]))
        self.assertEqual(set(rows), used)
        self.assertEqual(len(rows), 63)
        self.assertFalse(any(r["initfunc_present"] for r in rows.values()))
        self.assertEqual(sum(r["campile"] == 1 for r in rows.values()), 5)
        for q, ids in self.inputs["focus_item_ids"].items():
            expected = focus_hashes(q)
            for i in ids:
                self.assertEqual(rows[i]["sha256"], expected[i])
                self.assertIsNone(rows[i]["campile"])
        summary = self.inputs["summary"]
        self.assertEqual(summary["additional_fields"], {"DelStone": 4, "KeyWord": 3})
        self.assertEqual(summary["additional_condition_sections"], {"DR": 5})
        self.assertEqual((summary["unparsed_lines"], summary["implicit_deletion_sections"]), (13, 26))

    def test_trace_projections_for_all_seven_files(self):
        total = Counter()
        seen = set()
        for row in self.receipt["observations"]:
            q, i = row["group"], row["script_index"]
            path = PATHS[q][i]
            self.assertNotIn(path, seen)
            seen.add(path)
            self.assertEqual(row["script_sha256"], self.hashes[path])
            expected = list(expected_rows(q, i, self.files[self.hashes[path]]))
            self.assertEqual(digest(expected), row["effects_sha256"], path)
            choices = Counter((k, prefix[-1]) for k, prefix, *_ in expected)
            self.assertEqual(row["selected_branch_states"], [[*k, v] for k, v in sorted(choices.items())])
            total.update(row["counts"])
        self.assertEqual(seen, {path for paths in PATHS.values() for path in paths})
        self.assertEqual(dict(total), self.receipt["base_counts"])
        self.assertEqual(dict(total), dict(states=472, selector_checks=3210, fallback=21, display=22,
            direct=429, direct_checks=2934, implicit=18, implicit_with_clear=18, cleared_slots=165,
            factory_requests=459, inserted_by_stub=402, outer_one=429, explicit=411,
            explicit_with_clear=0, grant_zero=57, partial=6))

    def test_control_domain_and_capacity(self):
        self.assertEqual(set(self.controls), {c[0] for c in control_cases()})
        self.assertEqual(len(self.controls), 24)
        self.assertIsNone(self.controls["Q28_field9"]["direct"])
        for name, slots in (("spread", range(5, 16)), ("mixed", range(11)),
                            ("full_carried", range(5, 16)), ("full_mixed", range(11)),
                            ("field10", [5]), ("field11", [5]), ("slot0", [0])):
            a = self.controls["Q28_" + name]["direct"]
            self.assertEqual(a["removed"], list(slots))
            self.assertEqual((a["requested"], a["returns"]["EventAddItem"]), ([2449], [1]))
        full = self.controls["Q28_full_slot0"]["direct"]
        self.assertEqual(full["returns"]["ItemFullCheck"], [0])
        self.assertEqual((full["message"], full["result"], full["requested"], full["removed"]),
                         (4, None, [], []))
        self.assertEqual(self.controls["Q08_field14"]["direct"]["added"], [6, 7, 8, 9])

    def test_flag_pairs_and_failure_boundaries(self):
        for name, without, with_flag in (("Q08_14", 0, 14), ("Q08_10", 0, 8),
                                        ("Q17_overlap", 0, 2), ("Q28_11", 11, 11)):
            original = self.controls[name + "_original"]
            changed = self.controls[name + "_synthetic_0"]
            self.assertEqual(changed, self.controls[name + "_synthetic_1"])
            self.assertEqual(original["selector"], changed["selector"])
            for row, flag, count in ((original, 0, without), (changed, 1, with_flag)):
                self.assertEqual(row["direct"]["breaks"], [flag])
                self.assertEqual(len(row["direct"]["removed"]), count)
        for failure in ("insert", "factory"):
            a = self.controls["Q28_" + failure]["direct"]
            self.assertEqual((a["returns"]["EventAddItem"], a["result"]), ([0], 1))
            self.assertEqual((a["removed_before_grant"], a["requested"], a["added"]), (11, [2449], []))
            self.assertEqual(2001 in a["retired"], failure == "insert")

    def test_reject_other_executable_and_non_prefix_traces(self):
        with TemporaryDirectory() as d:
            (Path(d) / "gmsv.exe").write_bytes(b"unrecognized")
            with self.assertRaisesRegex(ValueError, "executable"):
                sources(Path(d))

        class Skipped:
            def run(self, *args):
                return dict(checked=[1], returns={"ExChangeManEventCheck": [1]})

        with self.assertRaisesRegex(ValueError, "prefix"):
            observe(Skipped(), b"", {})


if __name__ == "__main__":
    unittest.main()
