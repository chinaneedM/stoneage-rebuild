"""Test the two static references independently of the observed item callbacks."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_material_gates as audit


class MaterialGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {e["case"]: e for e in cls.doc["inputs"]}

    def test_separate_guardians_and_offers(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["summary"], dict(guards=2, locations=4, inputs=10,
                         selections=dict(ACCEPT=9, MESSAGE=1), with_insertion=7, fault_controls=2,
                         missing_direct_and_random=[2533, 2534, 2766, 2767]))
        g, h = self.doc["guards"]
        self.assertEqual((g["ordinal"], g["point"], g["target"], g["active"], g["ended"], g["items"]),
                         (252, [21308, 20, 10], [21308, 20, 7], [46], [4], [2767, 2768]))
        self.assertEqual((h["ordinal"], h["point"], h["target"], h["active"], h["ended"], h["items"]),
                         (254, [200, 316, 711], [21301, 7, 3], [], [46], [2766]))
        for guard in (g, h):
            self.assertEqual((guard["level_above"], guard["money_literal"]), (64, -1))
        self.assertEqual([r["point"] for r in self.doc["locations"]],
                         [[3400, 63, 72], [21215, 25, 30], [21308, 20, 3], [31302, 27, 31]])
        self.assertEqual([(d["item"], d["line"]) for d in self.doc["direct"]], [(2768, 24), (2769, 25), (2770, 17)])

    def test_direct_declaration_and_random_coverage(self):
        self.assertEqual(self.doc["absent"], dict(items=[2533, 2534, 2766, 2767], random_sections=50,
                         positions=960, numeric=959, distinct=328))
        self.assertEqual([(r["item"], r["line"], r["number"]) for r in self.doc["mining"]],
                         [(2527, 17, -1), (2527, 29, 27), (2535, 32, 27), (2536, 51, -1)])
        swap = self.doc["mining"][2]
        self.assertEqual(swap["predicate_items"], [2534])
        self.assertEqual(swap["debit_terms"], [dict(item_id=2534, explicit_quantity=1),
                                               dict(item_id=2536, explicit_quantity=None)])
        raw = audit.split.load_report()["observations"]
        for case, cleared in (("exchange27", []), ("exchange_both", [6])):
            row = raw[case][1]
            self.assertEqual((row["selected"][0][0], row["cleared"]), (swap["ordinal"], cleared))
            self.assertEqual(row["post"][0], [[5, 2534], [6, 2535]])

    def test_gate_cases_resolve_to_same_history(self):
        from tools import stoneage_quest_request_material_history as history

        histories = {h["case"]: h for h in history.report()["histories"]}
        for r in self.rows.values():
            origin = histories[r["case"]]
            self.assertEqual(origin["initial"], r["initial"])
            step = origin["steps"][r["contact"]]
            for k in ("trace", "before", "post", "script", "requested", "replies"):
                self.assertEqual(step[k], r[k])
            self.assertEqual([v[0] for v in step["removed"]], r["cleared"])
            self.assertEqual([v[0] for v in step["inserted"]], r["inserted"])

    def test_distinct_histories_can_share_one_exchange_line(self):
        via, supplied = self.rows["via_aux"], self.rows["items1-2768"]
        self.assertEqual((via["before"], via["trace"]), (supplied["before"], supplied["trace"]))
        self.assertEqual(via["initial"], self.rows["from39"]["before"])
        self.assertEqual(via["previous"]["script"], audit.split.PATHS[12])
        self.assertEqual(via["initial"][0], [])
        self.assertIsNone(supplied["previous"])
        self.assertEqual(supplied["initial"][0], [[5, 2768]])
        self.assertEqual((via["cleared"], via["inserted"], via["post"][0]), ([5], [5], [[5, 2769]]))
        for n in (39, 40, 42):
            row = self.rows[f"from{n}"]
            self.assertEqual(row["before"], [[], [46], [4, n], 65, 20])
            self.assertEqual((row["group"], row["cleared"], row["inserted"]), (2, [], [5]))
            self.assertEqual(row["previous"]["script"], audit.split.PATHS[9])

    def test_same_after_is_not_a_grant_or_a_retry(self):
        held, both = self.rows["items1-2769"], self.rows["items2-2767"]
        self.assertEqual(held["post"], both["post"])
        self.assertEqual((held["type"], held["number"], held["inserted"]), ("MESSAGE", -1, []))
        self.assertEqual((both["group"], both["cleared"], both["inserted"]), (1, [5, 6], [5]))
        factory, insert = self.rows["swap_factory"], self.rows["swap_insert"]
        for failed in (factory, insert):
            self.assertEqual(failed["before"], both["before"])
            self.assertEqual((failed["cleared"], failed["inserted"], failed["post"][0]), ([5, 6], [], []))
        self.assertNotEqual(factory["trace"], insert["trace"])

    def test_source_indices_resolve(self):
        data = audit.split.load_report()
        for r in self.rows.values():
            self.assertEqual(data["cases"][r["case_index"]][0], r["case"])
            history = data["observations"][r["case"]]
            self.assertEqual(audit.digest(history[r["contact"]]), r["trace"])
            if r["previous"] is not None:
                previous = history[r["previous"]["contact"]]
                self.assertEqual((audit.digest(previous), previous["post"]), (r["previous"]["trace"], r["before"]))
        warp = audit._load(audit.WARP, audit.SOURCES[audit.WARP])
        for r in self.doc["guards"]:
            self.assertEqual(warp["source_control_segments"][r["segment_index"]]["original_file_sha256"], r["sha256"])

    def test_guard_source_edits_fail_before_final_digest(self):
        args = [audit.read(audit.NPC)] + [audit._load(k, audit.SOURCES[k])
                                         for k in (audit.EVENTS, audit.WARP, audit.GUARDS)]
        for key, value in (("source_segment_ordinal", False), ("source_NOWEV_number_values", [46.0]),
                           ("source_item_numbers_by_operation", {"condition_ITEM": [2767]}),
                           ("source_warp_coordinate_triples", [[21308, 20, 3]])):
            warp = deepcopy(args[2])
            warp["source_control_segments"][self.doc["guards"][0]["segment_index"]][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                list(audit._guards(*args[:2], warp, args[3]))

    def test_swaps_and_relabels_rejected_and_reads_isolated(self):
        for field, key, value in (("guards", "items", [2766]), ("locations", "site", 9.0),
                                  ("direct", "line", 25), ("inputs", "contact", True),
                                  ("inputs", "previous", self.rows["via_aux"]["previous"])):
            details = {k: v for k, v in audit.report().items() if k in ("guards", "locations", "direct", "inputs", "mining", "absent")}
            details[field][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit._validate(details)
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
