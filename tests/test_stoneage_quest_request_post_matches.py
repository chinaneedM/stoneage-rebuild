"""The same five actor fields can occur without a reply at the requested opening."""
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from tools import stoneage_quest_request_post_matches as audit


class PostMatches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.entries = {e["index"]: e for e in cls.doc["entries"]}
        cls.known = {i: [p for p in e["positions"] if p["kind"] != "unreviewed"]
                     for i, e in cls.entries.items()}

    def test_reviewed_positions_keep_file_and_parent_address(self):
        summary = self.doc["summary"]
        self.assertGreaterEqual(summary["files"], 87)
        self.assertGreaterEqual(summary["posts"], 2032)
        self.assertEqual(summary["openings"], 72)
        self.assertEqual(len(self.entries), len(self.doc["entries"]))
        self.assertEqual(len(self.entries), 72)
        counts = {i: len(rows) for i, rows in self.known.items() if rows}
        self.assertEqual(counts, {7: 2, 8: 1, 9: 2, 10: 1, 11: 1, 31: 1, 32: 1, 36: 1, 47: 4})
        rows = [p for found in self.known.values() for p in found]
        self.assertEqual(len({(p["source"], tuple(p["position"])) for p in rows}), 14)
        self.assertEqual(Counter(p["kind"] for p in rows), {"changed": 8, "unchanged": 5, "stop": 1})
        self.assertEqual((summary["matched"], summary["positions"], summary["following"]), (9, 14, 4))
        self.assertEqual(summary["kinds"], {"changed": 8, "unchanged": 5, "stop": 1})

    def test_only_one_source_shares_the_opening_script(self):
        shared, following = [], []
        for i, rows in self.known.items():
            for p in rows:
                self.assertIs(p["same_script"], p["script"] == self.entries[i]["script"])
                self.assertEqual(p["stop"], "_rand" if p["kind"] == "stop" else "return")
                self.assertEqual(p["before"] == self.entries[i]["before"], p["kind"] != "changed")
                if p["same_script"]:
                    shared.append(i)
                if p["next"] is not None:
                    following.append(i)
        self.assertEqual(shared, [31])
        self.assertCountEqual(following, [31, 47, 47, 47])

    def test_exchange_and_reassertion_have_different_inputs(self):
        for i, number, site, item, result, flag in ((7, 25, 4, 2499, 2502, 18), (9, 26, 1, 2500, 2501, 6)):
            by_kind = {p["kind"]: p for p in self.known[i]}
            swap, same = by_kind["changed"], by_kind["unchanged"]
            script = f"giiru/event/garunaev{site}"
            self.assertEqual((swap["script"], same["script"]), (script, script))
            self.assertEqual(self.entries[i]["before"], [[[5, result]], [number], [], 1, 20])
            self.assertEqual(swap["before"], [[[5, item]], [number], [], 1, 20])
            self.assertEqual(swap["source"], "STONEAGE-QUEST-REQUEST-UNNUMBERED-20261226.json")
            self.assertEqual(swap["position"], ["observations", script+"#3"])
            self.assertEqual(same["source"], "STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json")
            self.assertEqual(same["position"], ["observations", flag])
            self.assertEqual((swap["selected"], same["selected"]), ([3, 1], [2, 1]))

    def test_two_message_credits_share_an_item_but_not_an_active_number(self):
        for i, number, credit, site in ((8, 23, 3, 2), (10, 24, 5, 5)):
            row, = self.known[i]
            self.assertEqual(row["source"], "STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json")
            self.assertEqual(row["position"], ["entries", credit])
            self.assertEqual(row["script"], f"giiru/event/garunaev{site}")
            self.assertEqual(row["selected"], [4, 1])
            self.assertEqual(row["before"], [[], [number], [], 1, 20])
            self.assertEqual(self.entries[i]["before"], [[[5, 2414]], [number], [], 1, 20])
            self.assertIsNone(row["next"])

    def test_stopped_snapshot_cannot_supply_a_reply(self):
        row, = self.known[11]
        self.assertEqual(row["source"], "STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json")
        self.assertEqual(row["position"], ["observations", 32])
        self.assertEqual(row["script"], "giiru/event/giruev2_2")
        self.assertEqual(row["before"], [[[5, 2533]], [], [], 1, 20])
        self.assertEqual((row["kind"], row["stop"], row["selected"]), ("stop", "_rand", [-1, -1]))
        self.assertIsNone(row["next"])

    def test_same_script_issues_2486_then_the_route_moves_elsewhere(self):
        entry = self.entries[31]
        row, = self.known[31]
        self.assertEqual(row["source"], "STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json")
        self.assertEqual(row["position"], ["observations", "initial", 0])
        self.assertEqual((entry["script"], row["selected"]), ("jaruga/event/event20_1", [2, 1]))
        self.assertEqual(row["before"], [[], [], [], 1, 20])
        self.assertEqual(entry["before"], [[[5, 2486]], [], [], 1, 20])
        after = row["next"]
        self.assertEqual(after["position"], ["observations", "initial", 1])
        self.assertEqual(after["script"], "jaruga/event/event20_2")
        self.assertEqual((after["selected"], after["replies"]), ([1, 1], [4, 1]))
        self.assertIsNone(after["field30"])

    def test_message_flag_matches_do_not_establish_the_other_completion_set(self):
        for i, flag, selected, bag, completed in ((32, 59, 1, [[5, 2488]], [20]), (36, 56, 2, [], [22])):
            row, = self.known[i]
            self.assertEqual(row["source"], "STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json")
            self.assertEqual(row["position"], ["observations", flag])
            self.assertEqual(row["script"], "jaruga/event/event20_4")
            self.assertEqual(row["before"], [bag, [21], completed, 1, 20])
            self.assertEqual((row["kind"], row["selected"]), ("unchanged", [selected, 1]))
            self.assertIsNone(row["next"])
        self.assertEqual(self.entries[37]["before"], [[[5, 2488]], [21], [22], 1, 20])
        self.assertFalse(self.known[37])

    def test_field30_and_route_ownership_distinguish_the_four_matches(self):
        opening = self.entries[47]
        self.assertEqual((opening["number"], opening["field30"]), (2, 2))
        self.assertEqual(opening["before"], [[[5, 2415]], [2], [], 1, 20])
        rows = {tuple(p["position"]): p for p in self.known[47]}
        self.assertEqual({p["source"] for p in rows.values()}, {"STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json"})
        self.assertEqual({p["script"] for p in rows.values()}, {"sainasu/event/event02_2"})
        active = rows["observations", "2", "controls", "active_1"]
        self.assertEqual((active["kind"], active["field30"]), ("unchanged", 1))
        self.assertIsNone(active["next"])
        for path, field, group in ((["2", "routes", "1"], 1, 1), (["2", "routes", "8"], 8, 2),
                                   (["cross", "1-2", "rows"], 1, 1)):
            row = rows["observations", *path, 0]
            self.assertEqual((row["field30"], row["selected"]), (field, [2, group]))
            self.assertEqual(row["before"], [[], [], [], 1, 20])
            after = row["next"]
            self.assertEqual(after["position"], ["observations", *path, 1])
            self.assertEqual(after["script"], opening["script"])
            self.assertEqual((after["selected"], after["replies"]), ([1, 1], [4, 1]))
            self.assertEqual(after["field30"], field)
            self.assertNotEqual(after["field30"], opening["field30"])

    def test_quartet_keeps_both_unmatched_openings(self):
        for i, number, item, active, completed in ((53, 10, 2419, [], [12]), (54, 11, 2420, [11], [10])):
            self.assertEqual(self.entries[i]["number"], number)
            self.assertEqual(self.entries[i]["before"], [[[5, item]], active, completed, 1, 20])
            self.assertFalse(self.known[i])

    def test_filters_retain_empty_entries_and_reject_non_openings(self):
        for i in (37, 47):
            entry, = audit.report(index=i)["entries"]
            self.assertEqual(entry, self.entries[i])
        for value in (True, False, 47.0, "47", -1, 2, 178):
            with self.assertRaises(ValueError):
                audit.report(index=value)

    def test_filtered_reports_cannot_mutate_cached_positions(self):
        entry, = audit.report(index=31)["entries"]
        entry["positions"].clear()
        self.assertEqual(audit.report(index=31)["entries"], [self.entries[31]])

    def test_scan_keeps_new_exact_matches_separate_and_preserves_types(self):
        state = self.entries[31]["before"]
        wrong_type = [*state[:3], True, state[4]]
        moved = [[[6, 2486]], *state[1:]]
        new = {"post": state, "steps": [{"post": wrong_type}, {"post": moved},
                                        {"post": state, "stop": "return", "replies": [4, 1]}]}
        paths = [audit.ROOT/audit.REC/name for name in audit.PINS]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"new.json"
            path.write_text(json.dumps(new), encoding="utf-8")
            pins, data, hits, _ = audit._scan([*paths, path], self.entries.values())
        entries = {i: dict(e, positions=[]) for i, e in self.entries.items()}
        known = audit._review(entries, data)
        audit._assemble(entries, known, hits, pins)
        unknown = [p for p in entries[31]["positions"] if p["kind"] == "unreviewed"]
        self.assertEqual([p["position"] for p in unknown], [[], ["steps", 2]])
        self.assertTrue(all(p["source"] == "new.json" and "next" not in p and "script" not in p
                            and "stop" not in p for p in unknown))
        self.assertEqual(len(known), 14)

    def test_reject_absent_or_changed_sources_and_duplicate_keys(self):
        paths = [audit.ROOT/audit.REC/name for name in audit.PINS]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/paths[0].name
            path.write_text("{}", encoding="utf-8")
            for files in (paths[1:], [path, *paths[1:]], [path, *paths]):
                with self.assertRaises(ValueError):
                    audit._scan(files, self.entries.values())
            path.write_text('{"a":{"post":[],"post":[]}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate receipt key"):
                audit._scan([path, *paths[1:]], self.entries.values())

    def test_missing_repeated_or_reassigned_parent_addresses_fail(self):
        paths = [audit.ROOT/audit.REC/name for name in audit.PINS]
        pins, data, hits, _ = audit._scan(paths, self.entries.values())
        known = audit._review(self.entries, data)
        self.assertEqual(audit.digest(hits), "cb90a81c167f91d58b5c4c8506b8801d695672183e818f57435215694335c485")
        _, name, path = hits[0]
        for bad in (hits[1:], hits + hits[:1], [(37, name, path), *hits[1:]]):
            with self.assertRaisesRegex(ValueError, "duplicate or missing"):
                audit._assemble({}, known, bad, pins)

    def test_new_identical_successor_demands_review(self):
        paths = [audit.ROOT/audit.REC/name for name in audit.PINS]
        _, data, _, _ = audit._scan(paths, self.entries.values())
        altered = dict(self.entries)
        altered[47] = dict(self.entries[47], field30=1)
        with self.assertRaisesRegex(ValueError, "review possible successor"):
            audit._review(altered, data)
        altered[47] = dict(self.entries[47], before=self.entries[31]["before"])
        with self.assertRaisesRegex(ValueError, "different target input"):
            audit._review(altered, data)


if __name__ == "__main__":
    unittest.main()
