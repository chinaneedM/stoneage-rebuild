"""Blank, missing and post-state references must retain their own addresses."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_keyword_links as audit


class MessageKeywordLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.raw = audit._load(audit.keywords.NAME, audit.keywords.BLOB)

    def test_scope_and_source_order(self):
        self.assertEqual(audit.digest(self.rows), self.doc["sha256"])
        self.assertEqual(self.doc["sha256"], "dd0d7bb444fd469d3a1a9f1843dd8ce0709ec01fef4e010664757326e0ad1a86")
        self.assertEqual(self.doc["summary"], dict(
            groups=48, trial_addresses=317, blank_links=dict(debit=60, long=23, ordinary=48),
            blank_long_redirects=11, with17=12, split_controls=5, missing_slots_only=35, missing_slots_end=13,
            silent=[37], post_groups=37, post_links=dict(long=16, ordinary=31), post_pairs=10, post_redirects=10,
            post_end_differences=46, no_equal_post=[1, 3, 5, 7, 8, 12, 14, 16, 18, 20, 22]))
        self.assertFalse(any(self.doc["limits"].values()))
        for n, r in enumerate(self.rows):
            self.assertEqual(r["index"], n)
            self.assertEqual(r["position"], ["observations", n, "primary"])
            raw = self.raw["observations"][n]
            self.assertEqual(set(r["trials"]), set(raw))
            for tag, ref in r["trials"].items():
                self.assertEqual(ref["position"], ["observations", n, tag])
                self.assertEqual(ref["trace"], audit.digest(raw[tag]))
        self.assertEqual(audit.report(index=37), self.rows[37])
        for bad in (False, -1, 48):
            with self.assertRaises(ValueError):
                audit.report(index=bad)

    def test_real_positions_including_compressed_aliases(self):
        docs = {}
        addresses = set()
        for r in self.rows:
            for w in r["empty_links"] + r["with17_links"] + [r["missing_link"]] + r["post_links"] + r["post_differences"]:
                self.assertEqual(w["script"], r["script"])
                source = w["source"]
                if source not in docs:
                    docs[source] = audit._load(source, w["blob"])
                key = source, tuple(w["position"])
                self.assertNotIn(key, addresses)
                addresses.add(key)
                raw = docs[source]
                if w["kind"] != "debit":
                    pos = w["position"][1]
                    self.assertEqual(w["pattern_position"], ["patterns", raw["indices"][pos]])
                for field in w.get("pattern_position", w["position"]):
                    raw = raw[field]
                self.assertEqual(w["trace"], audit.digest(raw))
        self.assertEqual(len(addresses), 60+23+48+48+47+46)
        link, = self.rows[9]["post_links"]
        self.assertEqual(link["position"], ["indices", 147])
        self.assertEqual(link["targets"], [[1, 1], [4, 3]])
        self.assertEqual(link["selected"], [1, 1])

    def test_same_actor_is_not_a_keyword(self):
        for r in self.rows:
            empty = r["controls"]["empty"]
            self.assertEqual(empty["before"], r["before"])
            self.assertNotEqual(empty["selected"], r["selected"])
            for w in r["empty_links"]:
                for field in ("before", "checks", "groups", "selected", "header"):
                    self.assertEqual(w[field], empty[field])
                self.assertNotEqual(w["selected_section"], r["section"])
            self.assertEqual(r["empty_links"][0]["target_section"], r["section"])
            self.assertNotIn("outer", r["empty_links"][0])
            trials = r["trials"]
            for a, b in (("empty", "split_control"), ("with17_empty", "with17")):
                if b in trials:
                    self.assertEqual(trials[a]["trace"], trials[b]["trace"])
                    self.assertNotEqual(trials[a]["position"], trials[b]["position"])
        self.assertEqual([r["index"] for r in self.rows if "split_control" in r], [15, 20, 21, 23, 47])
        self.assertEqual([x["position"] for x in self.rows[37]["with17_links"]], [["openings", 55], ["indices", 582]])

    def test_silent_and_missing_have_different_checks(self):
        for r in self.rows:
            w = r["missing_link"]
            trial = r["controls"]["missing"]
            self.assertIn("slots", w["differences"])
            self.assertNotEqual(trial["before"], w["before"])
            self.assertEqual(trial["selected"], w["selected"])
            self.assertEqual(len(trial["checks"]), 1+len(w["checks"]))
            self.assertEqual(trial["checks"][w["omitted_check"]], r["ordinal"])
        silent = self.rows[37]
        self.assertEqual(silent["missing_link"]["position"], ["indices", 894])
        self.assertIsNone(silent["missing_link"]["header"])
        self.assertIsNone(silent["controls"]["missing"]["outer"])
        fake = deepcopy(silent["missing_link"])
        fake["before"] = silent["controls"]["missing"]["before"]
        with self.assertRaises(ValueError):
            audit._missing(silent, [fake])

    def test_post_state_comparisons_and_distinct_redirect(self):
        for r in self.rows:
            self.assertEqual(r["post"], r["controls"]["extra"]["post"])
            self.assertNotEqual(r["before"], r["controls"]["extra"]["before"])
            for w in r["post_links"]:
                self.assertEqual(r["post"], w["before"])
            for w in r["post_differences"]:
                self.assertEqual(w["differences"], ["end"])
                self.assertEqual(w["before"][0], r["post"][0])
                self.assertNotEqual(w["before"][2], r["post"][2])
        first, second = self.rows[2]["post_links"]
        self.assertEqual([first["position"], second["position"]], [["indices", 237], ["indices", 66]])
        self.assertEqual(first["trace"], second["trace"])
        self.assertNotEqual(first["target"], second["target"])
        self.assertEqual(first["selected_section"], second["selected_section"])
        self.assertTrue(second["redirected"])

    def test_reject_reassigned_prior_and_duplicate_sources(self):
        r = self.rows[0]
        wrong = deepcopy(r["empty_links"])
        wrong[0]["case"] = "with17"
        with self.assertRaises(ValueError):
            audit._blank(r, "empty", wrong)
        wrong = deepcopy(r["empty_links"])
        wrong[1]["groups"][1] = True
        with self.assertRaises(ValueError):
            audit._blank(r, "empty", wrong)
        paths = {row["script"] for row in self.rows}
        candidates = [*audit._prior(paths), *audit._inputs(audit.ordinary, paths), *audit._inputs(audit.long, paths)]
        self.assertEqual(audit.digest(candidates), self.doc["sources"]["candidates"])
        candidates[0], candidates[1] = candidates[1], candidates[0]
        _, original = audit.keywords.collect()
        with self.assertRaises(ValueError):
            audit._join(self.raw, original, candidates, audit.frozen_catalogue()["source_event_blocks"])
