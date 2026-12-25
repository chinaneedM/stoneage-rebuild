"""Check retained numeric projections, legacy disagreement and save boundaries."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_handoff as h
from tools import stoneage_quest_exchange_handoff_probe as probe


class HandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = h.load_report()
        cls.windows = cls.data["windows"]
        cls.rows = [{r[0]: h._fields(r) for r in w["original"]} for w in cls.windows]

    def test_overlay_and_isolated_reloads(self):
        summary = h.verify(self.data)
        self.assertEqual(summary["overlay"]["counts"], {
            "no_window_evidence": 24, "debit_conflict": 18, "observed_bag_only": 5,
            "ack_only": 3, "no_accept": 1})
        self.assertEqual({k: v for k, v in summary.items() if k != "overlay"}, dict(
            configurations=6, original=104, controls=5, requests=52, inserted=37, cleared=0,
            decline_forks=81, removed_before_response=26, failed_grant_with_outer_one=15,
            inherited=6, reloads=12))
        self.assertTrue(all(not v for v in self.data["limits"].values()))
        self.assertFalse(any(s.path in {w["path"] for w in self.windows}
                             for s in h.sample_index().values()))

    def test_masks_and_rechecks(self):
        for w, rows in zip(self.windows[:2], self.rows[:2], strict=True):
            phases = w["baseline"]["phases"]
            self.assertEqual([p["header"] for p in phases], [[0, 32, 235], [0, 12, 235], [0, 1, 430], None])
            self.assertEqual([p["modes"][0][1] for p in phases], [6, 66, 81, 8])
            self.assertEqual(w["baseline"]["decline"]["response"], 8)
            self.assertEqual(rows["remove-2414-at-32"]["scans"], [0, None, 1, 1])
            self.assertEqual(rows["remove-2414-at-4"]["scans"], [0, None, 1, 1])
            self.assertEqual(rows["remove-2414-at-1"]["scans"], [0, None, 0, 1])
        for rows in self.rows:
            for tag, row in rows.items():
                if tag.startswith(("remove-", "subset-")):
                    self.assertEqual((row["cleared"], row["requested"], row["inserted"]), ([], [], []))

    def test_message_priority_is_not_an_exchange(self):
        for i, item, selected in [(2, 2464, 0), (3, 1984, 1), (3, 2401, 0)]:
            start, late = (self.rows[i][f"{k}-{item}"] for k in ("present", "arrive"))
            self.assertEqual((start["scans"], start["masks"]), ([selected, None], [4]))
            self.assertEqual(late["scans"][-1], selected)
            self.assertFalse(start["requested"] or late["requested"])
        self.assertEqual(self.rows[3]["both-earlier"]["scans"], [0, None])
        self.assertEqual([h._scan(w["baseline"]["reopen"]) for w in self.windows], [0, 0, 0, 1, 0])
        self.assertEqual(self.rows[2]["subset-0-0"]["stop"], "_rand")
        self.assertEqual(self.rows[4]["subset-0-0"]["scans"], [1, None])

    def test_originals_and_controls_are_distinct(self):
        for w, rows, cleared in zip(self.windows, self.rows, [[6, 7], [6, 7], [5], [6], [5]], strict=True):
            baseline = rows["baseline"]
            control = h._fields(w["break_control"])
            self.assertEqual((control["deletion_flags"], control["cleared"]), ([1], cleared))
            self.assertEqual((baseline["deletion_flags"], baseline["cleared"]), ([0], []))
            self.assertEqual(control["requested"], baseline["requested"])
            for key in ("capacity-15", "insert", "factory"):
                row = rows[key]
                self.assertEqual((row["outer"], row["grant"], row["inserted"]), (1, 0, []))
            self.assertEqual(rows["capacity-14"]["inserted"], [19])
        self.assertIn([5, 2414], self.rows[0]["baseline"]["post"])
        self.assertIn([5, 1982], self.rows[3]["baseline"]["post"])

    def test_reject_changed_evidence(self):
        for key, value in (("cleared", [5]), ("requested", [2506]), ("post", []), ("grant", 0),
                           ("declined", False), ("scans", [0, 0, 1]), ("deletion_flags", [1])):
            record = deepcopy(self.windows[-1])
            row, = [r for r in record["original"] if r[0] == "baseline"]
            row[h.COLUMNS.index(key)] = value
            with self.assertRaises(ValueError):
                h._check_case(h.cases()[-1], record)
        for bad in ("missing", "duplicated", "control"):
            record = deepcopy(self.windows[0])
            rows = record["original"]
            if bad == "missing":
                rows.pop()
            else:
                rows[0] = rows[1] if bad == "duplicated" else record["break_control"]
            with self.assertRaisesRegex(ValueError, "vector"):
                h._check_case(h.cases()[0], record)
        for key in ("completion", "downstream_replay", "player_write"):
            report = deepcopy(self.data)
            report["limits"][key] = True
            with self.assertRaisesRegex(ValueError, "scope"):
                h.verify(report)

    def test_reject_wrong_scan_timing_and_empty_outer_return(self):
        record = deepcopy(self.windows[0])
        record["baseline"]["phases"][0]["checks"][0] = 6
        with self.assertRaisesRegex(ValueError, "prefix"):
            h._check_case(h.cases()[0], record)
        for tag, key, bad in (("remove-2414-at-4", "scans", [0, None, 0, 1]),
                              ("subset-0-0", "outer", 1)):
            record = deepcopy(self.windows[0])
            row, = [r for r in record["original"] if r[0] == tag]
            row[h.COLUMNS.index(key)] = bad
            with self.assertRaises(ValueError):
                h._check_case(h.cases()[0], record)

    def test_inherited_inputs_and_matching_sites(self):
        left, right = self.data["sources"]["q28_pairs"]
        link, other = self.data["links"][:2]
        key, target = tuple(left["upstream_key"]), tuple(left["downstream_key"])
        with h.Trial(h.sample_index()[key, (2446,) * 10]) as lab:
            with self.assertRaises(ValueError):
                h.review(lab, target, left, link)
            last = lab.respond(key, lab.open(key), 4)
            self.assertEqual(lab.respond(key, last, 1), "replayed")
            lab.reload()
            saved = lab.store.load(h.SLOT)
            self.assertEqual(h.review(lab, target, left, link), h.CONFLICT)
            for bad in (tuple(right["downstream_key"]), key, (target[0], False), list(target)):
                with self.assertRaises(ValueError):
                    h.review(lab, bad, left, link)
            with self.assertRaises(ValueError):
                h.review(lab, target, left, other)
            with self.assertRaises(ValueError):
                h.review(lab, target, dict(left, downstream_xy=[0, 0]), link)
            session = lab.snapshot.session
            wrong = replace(session, player_position=replace(session.player_position, x=0))
            with patch.object(type(lab), "snapshot", replace(lab.snapshot, session=wrong)):
                with self.assertRaises(ValueError):
                    h.review(lab, target, left, link)
            self.assertEqual(lab.store.load(h.SLOT), saved)
            self.assertIsNone(lab.pending)
            lab.store.save(h.SLOT, lab.initial)
            with self.assertRaisesRegex(ValueError, "persisted"):
                h.review(lab, target, left, link)
            self.assertEqual(lab.store.load(h.SLOT), lab.initial)

    def test_private_probe_scope_and_input_integrity(self):
        self.assertNotIn(32, probe.WindowProbe.responses)
        self.assertNotIn("_rand", probe.WindowProbe.terminals)
        self.assertEqual(probe.HandoffProbe.responses - probe.WindowProbe.responses, {32})
        self.assertEqual(probe.HandoffProbe.terminals - probe.WindowProbe.terminals, {"_rand"})
        with TemporaryDirectory() as tmp, patch.object(probe, "symbols") as symbols:
            (Path(tmp) / "gmsv.exe").write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "identity"):
                probe.measure(tmp)
            symbols.assert_not_called()
        with self.assertRaisesRegex(ValueError, "control"):
            probe.variant(b"Break:1|DelItem:1", 0)


if __name__ == "__main__":
    unittest.main()
