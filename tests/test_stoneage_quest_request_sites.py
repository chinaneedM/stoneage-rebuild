from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_sites as sites


class RequestSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(json.dumps(sites.site_report()))
        cls.numbers = {row["number"]: row for row in cls.report["pairs"]}
        cls.sources = {tuple(row["key"]): row for row in cls.report["sites"]}

    def test_unique_numbers_and_all_exact_create_owners(self):
        self.assertEqual(list(self.numbers), [
            1, 3, 5, 8, 9, 13, 15, 16, 18, 19, 23, 24, 25, 26, 32, 33, 34, 35,
            38, 39, 40, 41, 42, 44, 45, 63, 64, 65,
        ])
        self.assertEqual(self.report["summary"], dict(
            numbers=28, scripts=36, sections=216, create_files=19, sites=39, same_script=12,
            floors=30, graphics=30, graphic_directions=31, indexed_spr_sites=17,
            site_states=dict(fixed_reference=32, center_missing_time=5, random_region=1, shared_cell=1),
            pair_states=dict(unique_fixed=19, multiple_fixed=4, center_missing_time=3,
                             random_region=1, shared_cell=1)))
        referenced = set()
        for row in self.numbers.values():
            for role in ("request", "accept"):
                end = row[role]
                self.assertEqual([r[0] for r in end["earlier"]], list(range(end["ordinal"])))
                for key in end["keys"]:
                    referenced.add(tuple(key))
                    self.assertEqual(self.sources[tuple(key)]["path"], end["path"])
        self.assertEqual(referenced, self.sources.keys())
        self.assertFalse(any(self.report["limits"].values()))

    def test_reciprocal_pair_starts_after_other_accept(self):
        request, accept = sites.paired_sites(3)
        self.assertEqual((accept, request), sites.paired_sites(5))
        for row, index, suffix, floor, x, y, graphic in (
                (request, 0, "2", 1400, 69, 89, 16057), (accept, 1, "1", 1300, 18, 42, 16048)):
            self.assertEqual(row["key"], ["sainasu/event/event03.create", index])
            self.assertEqual(row["path"], "sainasu/event/event03_" + suffix)
            self.assertEqual((row["floor"], row["x"], row["y"], row["graphic"]), (floor, x, y, graphic))
            self.assertEqual(row["spr_index_positions"], [])
        for number, earlier in ((3, 5), (5, 3)):
            row = self.numbers[number]
            self.assertEqual(row["request"]["earlier"], [[0, earlier, "ACCEPT", {"ITEM": 1, "NOWEV": 1}]])
            self.assertEqual(row["accept"]["earlier"], [])
        request["key"][1] = 9
        self.assertEqual(sites.paired_sites(3)[0]["key"][1], 0)
        links = [(n, m) for n, row in self.numbers.items() for m in row["other_requests_at_accept"]]
        self.assertEqual(links, [(3, 5), (5, 3), (15, 16), (16, 15), (42, 41)])

    def test_shared_and_random_cells_never_supply_a_unique_position(self):
        shared = self.sources["extra/event/marju.create", 0]
        self.assertEqual(shared["same_cell"], [["genout/1300npc_m.create", 1]])
        random = self.sources["seimu/event/event02_n.create", 0]
        self.assertEqual(random["birth_rect"], [230, 180, 525, 200])
        self.assertEqual((random["x"], random["y"]), (None, None))
        quiz = self.numbers[44]
        for role in ("request", "accept"):
            self.assertEqual([self.sources[tuple(key)]["floor"] for key in quiz[role]["keys"]], [810, 850])
        for n in (32, 33, 34, 35, 38, 44, 63, 64, 65, True, 3.0, -1):
            with self.subTest(number=n), self.assertRaisesRegex(ValueError, "unique fixed pair"):
                sites.paired_sites(n)

    def test_missing_controls_are_retained_at_original_offsets(self):
        self.assertEqual(self.report["missing_controls"], [
            ["giiru/event/garunaev6", 3, "EventNo"], ["poru/titan", 7, "EventEnd"]])
        self.assertEqual(self.numbers[24]["accept"]["earlier"][3][:3], [3, None, "MESSAGE"])
        self.assertFalse(self.numbers[65]["request"]["closed"])
        req, _ = sites.paired_sites(40)
        self.assertEqual((req["key"], req["raw_brace_ordinal"]),
                         (["giiru/event/sink/sink.create", 12], 14))

    def test_mixed_owners_and_duplicate_events_are_rejected(self):
        cat = sites.frozen_catalogue()
        pairs = sites._groups(cat["source_event_blocks"])
        req, acc = pairs[3]
        self.assertNotIn(3, sites._groups([req, acc, req]))
        scripts, _ = sites._scripts(cat, pairs)
        ref, = [r for r in cat["source_creation_references"] if r["original_script_path"] == req["script_path"]]
        ref["original_script_sha"] = acc["source_file_sha"]
        with self.assertRaisesRegex(ValueError, "CREATE linkage"):
            sites._sites(cat, scripts)

    def test_observed_create_projection_detects_missing_time_and_ordinal_drift(self):
        rows = [[s["key"], s["raw_brace_ordinal"], s["floor"], s["birth_rect"], s["graphic"],
                 s["direction"], 1, None if s["path"].startswith("poru/") else 0, s["block_sha256"]]
                for s in self.report["sites"]]
        sample = sites._projection(self.report, rows)
        # Compare to the private pass over all 19 CREATE files, without reading them in CI.
        self.assertEqual(sites.digest(sample), "111757ff94fa0e0398ebdd0f04e05b5df92d6ead51da5eb1615c2cc019a54fb6")
        with patch.object(sites, "site_report", return_value=self.report):
            self.assertEqual(sites.verify_private(sample),
                             dict(blocks=39, explicit_zero=34, missing_time=5, ordinal_drift=1))
            for row, column, wrong in ((next(i for i, r in enumerate(rows) if r[7] is None), 7, 0),
                                       (next(i for i, r in enumerate(rows) if r[1] == 14), 1, 12),
                                       (0, 7, False), (0, 8, "0" * 64)):
                bad = deepcopy(sample)
                bad["rows"][row][column] = wrong
                with self.assertRaisesRegex(ValueError, "CREATE observations"):
                    sites.verify_private(bad)


if __name__ == "__main__":
    unittest.main()
