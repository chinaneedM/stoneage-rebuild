"""Independently held inputs, including comparisons before a service could select an offer."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_unnumbered_deliveries as audit


class UnnumberedDeliveries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.by_index = {r["index"]: r for r in cls.doc["entries"]}
        cls.ordinary = audit.minus.report()["entries"]

    def test_summary_and_original_keys(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "2c59e6eab140c0a9c83c3fad8f9dfbd09d0f6c76e9e6c1e38e14ef230bdb9491")
        self.assertEqual(self.doc["summary"], dict(
            groups=30, scripts=17, comparisons=172, by_kind=dict(anonymous=30, numbered=30, paired=11,
            minus=99, roster=2), same_five=2, one_field=dict(slots=44, end=10), one_slot=25, one_flag=2,
            forks=dict(marked_digest=2, reused_trial=2), independent_roster_stops=3))
        self.assertFalse(any(self.doc["limits"].values()))
        for original in audit.issues.report()["entries"]:
            row = self.by_index[original["opening"]["position"][1]]
            self.assertEqual({k: row[k] for k in original}, original)
        with self.assertRaises(ValueError):
            audit.report(index=177.0)

    def test_original_addresses_and_self_exclusion(self):
        locations = set()
        load = {}
        for row in self.by_index.values():
            seen = set()
            for ref in row["comparisons"]:
                key = ref["source"], tuple(ref["position"])
                self.assertNotIn(key, seen)
                self.assertNotEqual(key, (row["source"], tuple(row["position"])))
                self.assertEqual(row["script"], ref["script"])
                seen.add(key)
                locations.add(key)
                source = ref["source"], ref["blob"]
                if source not in load:
                    load[source] = audit._load(*source)
                raw = load[source]
                for part in ref["position"]:
                    raw = raw[part]
                self.assertEqual(audit.digest(raw), ref["trace"])
                self.assertEqual(ref["differences"], [k for k, x, y in
                    zip(audit.FIELDS, row["post"], ref["before"], strict=True) if x != y])
        own = {(r["source"], tuple(r["position"])) for r in self.by_index.values()}
        self.assertEqual(len(own | locations), 125)

    def test_identical_opening_and_marked_reference(self):
        links = [(r["index"], op) for r in self.by_index.values() for op in r["comparisons"] if "fork" in op]
        self.assertEqual([(n, op["index"]) for n, op in links], [(174, 240), (177, 240), (263, 389), (266, 389)])
        self.assertEqual([op["fork"]["position"] for n, op in links],
                         [["marked_sha256", 0], ["trials", 11], ["marked_sha256", 36], ["trials", 47]])
        for (n, op), end in zip(links, ([2], [], [17], []), strict=True):
            fork = op["fork"]
            self.assertIs(op["keyword"], False)
            self.assertIs(fork["keyword"], False)
            self.assertEqual(fork["end"], end)
            self.assertEqual(op["flags"]["end"], end)
            self.assertEqual(op["differences"], ["end"] if end else [])
            self.assertNotIn("post", fork)
            raw = audit._load(fork["source"], fork["blob"])
            for part in fork["position"]:
                raw = raw[part]
            self.assertEqual(audit.digest(raw), fork["trace"])
            self.assertEqual(fork["observation_sha256"], raw if end else fork["trace"])
            self.assertEqual(self.by_index[n]["post"][0], op["before"][0])

    def test_different_slots_and_flag_replacement(self):
        only, = self.by_index[122]["comparisons"]
        self.assertEqual((only["kind"], only["index"], only["slots"]), ("paired", 12, [[5, 2536, 2534]]))
        shifted, = [c for c in self.by_index[134]["comparisons"] if c["index"] == 177]
        self.assertEqual(shifted["differences"], ["slots"])
        self.assertEqual(shifted["slots"], [[5, 2467, 2478], [6, 2478, None]])
        self.assertEqual(shifted["changes_count"], 2)
        sibling, = [c for c in self.by_index[58]["comparisons"] if c["kind"] == "anonymous"]
        self.assertEqual((sibling["index"], sibling["differences"]), (61, ["end"]))
        self.assertEqual(sibling["flags"]["end"], [25, 26])
        self.assertEqual(sibling["changes_count"], 2)
        self.assertFalse(any(len(c["differences"]) <= 1 for r in self.by_index.values()
                             for c in r["comparisons"] if c["kind"] == "numbered"))

    def test_team_stops_are_separate_preselection_controls(self):
        row = self.by_index[172]
        self.assertEqual([c["index"] for c in row["comparisons"]], [65, 66])
        self.assertEqual([r["position"] for r in row["roster_stops"]], [["controls", i] for i in (11, 12, 13)])
        for c in row["comparisons"]:
            self.assertIsNone(c["selected"])
            self.assertEqual(c["slots"], [[5, 2456, None]])
        for r in row["roster_stops"]:
            self.assertIsNone(r["selected"])
            self.assertEqual(r["before"], row["post"])
            self.assertEqual(r["stop"], audit.switches.LOOKUP)
            self.assertNotIn("post", r)

    def test_reject_borrowed_marker_or_first_trial(self):
        for mode in ("wrong_end", "address", "keyword", "replayed", "different_actor"):
            row = self.by_index[174 if mode in ("wrong_end", "address") else 177]
            op = deepcopy(self.ordinary[240])
            if mode == "wrong_end":
                op["carried"]["before"][2] = [17]
            elif mode == "address":
                op["carried"]["position"][-1] = 36
            elif mode == "keyword":
                op["keyword"] = True
            elif mode == "replayed":
                op["replay"]["reuses_trial"] = 47
            else:
                op["before"][3] += 1
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._keyword(row, op)

    def test_reject_reused_or_cross_script_address(self):
        catalogue = audit.frozen_catalogue()["source_event_blocks"]
        original = self.doc["entries"]
        targets = {(r["source"], tuple(r["position"])): r for row in original for r in row["comparisons"]}
        for r in audit._requests({row["script"] for row in original}, original,
                                 audit.numbered.report()["entries"]):
            targets[r["source"], tuple(r["position"])] = r
        rows = list(targets.values())
        audit._targets(original, rows, catalogue)
        with self.assertRaises(ValueError):
            audit._targets(original, [*rows, rows[0]], catalogue)
        with self.assertRaises(ValueError):
            audit._targets(original, [dict(rows[0], section=original[0]["section"]), *rows[1:]], catalogue)
