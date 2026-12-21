"""Check current versus historical counts without installing any routes."""
from copy import deepcopy
import json
from types import SimpleNamespace
from unittest import TestCase

from tools.stoneage_map_world_active_source_difference import (
    CANDIDATE, HISTORICAL, HISTORICAL_BLOB, MapPosition, pinned, reconcile,
)
from tools.stoneage_map_world_six_table_admission import LINES, REPLAY


class CurrentDifferenceTests(TestCase):
    def setUp(self):
        self.old = json.loads(pinned(HISTORICAL, HISTORICAL_BLOB))["result"]
        self.new = deepcopy(self.old)
        rows = [r for r in json.loads(REPLAY.read_bytes())["result"]["rows"] if r["line"] in LINES]
        self.added = [SimpleNamespace(source=MapPosition(*r["origin"]), destination=MapPosition(*r["destination"]),
                                      time_token=None, active=True) for r in rows]
        lines = {n for r in rows for n in r["source_lines"]}
        self.new["active_profile_edges"] = 2814
        self.new["non_exact_rows"] = [r for r in self.new["non_exact_rows"] if r["line"] not in lines]
        self.new["counts"].update(ACTIVE_EXACT_PLAIN=2866, TABLE_ONLY_PLAIN_CANDIDATE=27)

    def test_source_duplicates_do_not_create_extra_directions(self):
        delta = reconcile(self.old, self.new, self.added)
        self.assertEqual(delta["added_directions"], 6)
        self.assertEqual(delta["matched_source_rows"], 8)
        self.assertEqual(delta["admitted_line_groups"], [[537], [538], [1661], [1662], [2940,2980], [2941,2981]])
        self.assertEqual(delta["remaining_candidate_lines"], [*range(401,423), *range(2930,2935)])
        self.assertEqual(self.old["counts"][CANDIDATE], 35)

    def test_reject_stale_counts_or_coincidentally_equal_totals(self):
        with self.assertRaisesRegex(ValueError, "did not advance"):
            reconcile(self.old, self.old, [])
        bad = deepcopy(self.new)
        bad["counts"][CANDIDATE] += 2
        bad["counts"]["ACTIVE_EXACT_PLAIN"] -= 2
        with self.assertRaisesRegex(ValueError, "count changed"):
            reconcile(self.old, bad, self.added)
        self.new["non_exact_rows"][0]["line_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "source row"):
            reconcile(self.old, self.new, self.added)

    def test_reject_duplicate_timed_or_unmatched_directions(self):
        for field, value in (("active", False), ("time_token", 1), ("destination", MapPosition(1,1,1))):
            with self.subTest(field=field):
                edges = deepcopy(self.added)
                setattr(edges[0], field, value)
                with self.assertRaises(ValueError):
                    reconcile(self.old, self.new, edges)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            reconcile(self.old, self.new, self.added + self.added[:1])

    def test_accepted_redirects_match_arrivals_and_preserve_the_onward_goals(self):
        from tools.stoneage_map_world_six_table_admission import CONTINUATION
        audit = HISTORICAL.with_name("STONEAGE-MAP-WORLD-EXPANSION-DESKTOP-AUDIT-CI-20261221.json")
        result = json.loads(audit.read_bytes())["six"]["result"]
        prior = {r["line"]:r for r in json.loads(CONTINUATION.read_bytes())["result"]["rows"]}
        self.assertEqual(result["expansion_edges"], self.new["active_profile_edges"])
        self.assertEqual(result["previous_to_active_reopens"], len(prior))
        self.assertEqual({r["line"] for r in result["onward"]}, set(prior))
        self.assertEqual(sum(r["commands"] for r in result["onward"]), result["active_onward_commands"])
        redirects = {}
        for row in result["onward"]:
            line = row["line"]
            old = prior[line]["continuation"]
            self.assertEqual((row["target"], row["commands"]), (prior[line]["target"],old["commands"]))
            self.assertEqual(row["active_digest"] == old.get("command_sha256"), row["identical_commands"])
            if row["legacy_redirect"]:
                self.assertFalse(row["identical_commands"])
                redirects[line] = row["legacy_redirect"]
        self.assertEqual(redirects, {line:dict(line=line,command=2) for line in (538,2941)})
