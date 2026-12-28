"""Check independent competing receipts and carried-state digest provenance."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_keywords as audit


class MinusKeywords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.parent = audit.positions.report()
        cls.archive = audit._load(audit.openings.NAME, audit.openings.BLOB)
        cls.detail = audit._load(audit.competing.NAME, audit.competing.BLOB)
        cls.catalogue = audit.frozen_catalogue()["source_event_blocks"]
        cls.fork_doc, cls.records = audit.forks.collect()

    def test_coverage_and_physical_offsets(self):
        self.assertEqual(self.doc["summary"], dict(
            openings=72, scripts=6, sections=18, section_digests=15, materials=24, scan_traces=19, trial_traces=36,
            widths={"1": 6, "4": 24, "7": 42}, outcomes=dict(debit_only=30, service_stop=42),
            returned_removals=30, partial_removals=42, inserted=0,
            replays=72, carried_digests=72, carried_flags={"2": 36, "17": 36}, carried_distinct=36))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "a54155d8c4deae2b0aea14830c778b392b4fd13e147b8d63cb6bcaf0f985695b")
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual([r["index"] for r in self.rows], [*range(229, 265), *range(378, 414)])
        self.assertEqual(Counter(r["index"]-r["input_index"] for r in self.rows), {5: 36, 6: 36})
        self.assertEqual(set(Counter(r["item"] for r in self.rows).values()), {3})

    def test_opening_and_all_four_phases_have_addresses(self):
        for i, row in enumerate(self.rows):
            trial = row["trial"]
            self.assertEqual(trial["position"], ["trials", i])
            self.assertEqual([row[k] for k in audit.OWNER], self.detail["keys"][i])
            self.assertEqual(row["before"], [[[5, row["item"]]], [], [], 1, 20])
            self.assertFalse(row["keyword"])
            self.assertEqual(row["status"], "selected")
            raw = self.detail["trials"][i]
            self.assertEqual(audit.digest(raw), trial["trace"])
            stages = trial["stages"]
            self.assertEqual(set(stages), {"open", "decline", "decision", "final"})
            for part, phase in stages.items():
                self.assertEqual(phase["position"], ["trials", i, part])
                self.assertEqual(phase["trace"], audit.digest(raw[part]))
            self.assertEqual(stages["open"]["selected"], row["physical_selected"])
            self.assertEqual(stages["open"]["header"], row["header"])
            self.assertEqual(stages["decline"]["reply"], 8)
            self.assertEqual(raw["decline"]["post"], row["before"])
            self.assertEqual(stages["decision"]["reply"], 4)
            self.assertEqual(stages["final"]["reply"], 1)
            self.assertEqual(trial["replies"], [4, 1])

    def test_stop_snapshot_is_not_a_return(self):
        for row in self.rows:
            r = row["trial"]
            self.assertEqual((r["removed"], r["cleared"]), (row["before"][0], [5]))
            self.assertEqual((r["debit"], r["grant"], r["credit"], r["inserted"]), (1, None, [], []))
            if row["width"] == 7:
                self.assertNotIn("post", r)
                self.assertEqual(r["partial_snapshot"], [[], [], [], 1, 20])
                self.assertEqual((r["stop"], r["returned"], r["outer"]), (audit.competing.RANDOM, False, None))
            else:
                self.assertNotIn("partial_snapshot", r)
                self.assertEqual((r["stop"], r["returned"], r["outer"]), ("return", True, 1))
                self.assertEqual(r["post"], [[], [], [], 1, 20])

    def test_replays_and_independent_digest_positions(self):
        self.assertEqual(sorted(r["carried"]["position"][1] for r in self.rows), list(range(72)))
        self.assertEqual(sorted(r[name]["record_index"] for r in self.rows for name in ("replay", "carried")),
                         list(range(144)))
        for row in self.rows:
            reused, carried = row["replay"], row["carried"]
            self.assertEqual(reused["reuses_trial"], row["trial"]["index"])
            self.assertEqual(reused["observation_sha256"], row["trial"]["trace"])
            self.assertNotIn("position", reused)
            self.assertEqual(carried["differences"], ["end"])
            self.assertEqual(carried["step"], reused["step"])
            self.assertNotEqual(carried["before"], row["before"])
            self.assertNotIn("stages", carried)
            self.assertNotIn("post", carried)
            field, i = carried["position"]
            self.assertEqual(carried["observation_sha256"], self.fork_doc[field][i])

    def test_swapping_indistinguishable_addresses_is_rejected(self):
        a, b = self.rows[0], self.rows[12]
        self.assertNotEqual(a["script"], b["script"])
        for k in ("trace", "input_trace"):
            self.assertEqual(a[k], b[k])
        self.assertEqual(a["trial"]["trace"], b["trial"]["trace"])
        for fields in (("index", "position"), ("input_index", "input_position")):
            parent = deepcopy(self.parent)
            x, y = [parent["entries"][r["input_index"]] for r in (a, b)]
            for k in fields:
                x[k], y[k] = y[k], x[k]
            parent["sha256"] = audit.digest([parent["entries"], parent["controls"]])
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                audit._join(parent, self.archive, self.detail, self.catalogue)

    def test_wrong_key_decline_and_invented_result(self):
        for fault in ("script", "group", "decline", "outer", "grant", "credit"):
            detail = deepcopy(self.detail)
            raw = detail["trials"][0]
            if fault == "script":
                detail["keys"][0] = detail["keys"][12]
            elif fault == "group":
                raw["decision"]["selected"][1] = True
            elif fault == "decline":
                raw["decline"]["post"][0] = []
            elif fault == "credit":
                raw["final"]["credit"] = [2558]
            else:
                raw["final"][fault] = 1
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                audit._join(self.parent, self.archive, detail, self.catalogue)

    def test_wrong_carried_flag_reuse_and_order(self):
        for fault in ("flag", "replay", "swap", "digest", "missing"):
            records, doc = deepcopy((self.records, self.fork_doc))
            if fault == "flag":
                records[0]["before"][2] = [17]
            elif fault == "replay":
                records[36]["observation_sha256"] = records[0]["observation_sha256"]
            elif fault == "swap":
                self.assertEqual(records[15]["observation_sha256"], records[16]["observation_sha256"])
                records[15], records[16] = records[16], records[15]
            elif fault == "digest":
                doc["marked_sha256"][0] = records[36]["observation_sha256"]
            else:
                records.pop()
            doc["entries_sha256"] = audit.digest(records)
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                audit._forks(deepcopy(self.rows), self.detail, doc, records)
