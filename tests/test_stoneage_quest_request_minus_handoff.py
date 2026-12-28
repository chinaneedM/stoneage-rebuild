"""Keep HANDOFF baselines, compact trials, Break controls and cost contacts apart."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_handoff as audit


class MinusHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.parent = audit.positions.report()
        cls.data = audit.handoff.load_report()
        cls.sources = cls.data["sources"]["sections"]
        cls.windows = cls.data["windows"]
        cls.pairs = audit.links.report()
        cls.raw = audit.cost.load_report()

    def test_counts_and_boundaries(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "61dced788f239e3e07409c0b9e62f8328c95232843e728bed2b386d09129c7f5")
        self.assertEqual(self.doc["summary"], dict(
            groups=5, sites=6, baseline_same_slots=2, order_same_slots=3, different_reopen=2,
            original=104, original_traces=80, starts_at_target=81, changed_ordinal=29,
            stops={"return": 94, "_rand": 10}, declines=81, changed_fixtures=32, requests=52,
            inserted=37, failed_grant_with_outer_one=15, cleared=0, break_controls=5, break_cleared=7,
            break_inserted=5, cost_links=4, cost_same_actor=0, cost_inserted=4))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_physical_positions_even_when_equal(self):
        original = {r["index"]: r for r in self.parent["entries"]}
        self.assertEqual(list(self.rows), [70, 71, 161, 213, 345])
        positions = set()
        for i, (idx, op) in enumerate(self.rows.items()):
            self.assertEqual({k: op[k] for k in original[idx]}, original[idx])
            self.assertEqual(op["source_trace"], audit.digest(self.sources[i]))
            self.assertEqual(op["unknown"], ["now", "end", "level", "field17"])
            self.assertFalse({"post", "added", "removed", "grant"} & op.keys())
            for j, w in enumerate(op["witnesses"]):
                self.assertEqual(w["position"], ["windows", i, "original", j])
                self.assertEqual(w["trace"], audit.digest(self.windows[i]["original"][j]))
                self.assertFalse({"group", "header", "selected"} & w.keys())
                self.assertFalse(w["modified_break"])
                self.assertEqual(w["deletion_flags"], [0] if w["requested"] else [])
                positions.add(tuple(w["position"]))
        self.assertEqual(len(positions), 104)
        self.assertEqual(self.rows[70]["witnesses"][11]["trace"], self.rows[71]["witnesses"][11]["trace"])
        self.assertNotEqual(self.rows[70]["section"], self.rows[71]["section"])

    def test_full_baseline_and_slot_order_are_distinct(self):
        for i, (idx, op) in enumerate(self.rows.items()):
            b = op["baseline"]
            self.assertEqual(b["position"], ["windows", i, "baseline"])
            self.assertEqual(b["trace"], audit.digest(self.windows[i]["baseline"]))
            self.assertEqual(b["compact"], ["windows", i, "original", 2 if idx == 213 else 1])
            self.assertEqual((b["selected"], b["header"]), (op["selected"], op["header"]))
            self.assertEqual(b["same_slots"], idx in (161, 345))
            self.assertEqual(b["reopen_header"] == [0, 4, 231], idx in (161, 213))
            j = [11, 11, 1, 10, 1][i]
            self.assertEqual(op["slot_match"], ["windows", i, "original", j])
            w = op["witnesses"][j]
            self.assertEqual(w["tag"], ["order-3", "order-3", "baseline", "order-1", "baseline"][i])
            self.assertEqual(w["input_slots"], op["before"][0])
            self.assertEqual(w["scans"][0], op["ordinal"])
            self.assertEqual(w["masks"][0], op["header"][1])
            self.assertEqual(w["post"], [*w["input_slots"], *w["added"]])

    def test_fixture_removal_is_not_a_clear_and_stop_is_not_return(self):
        rows = [w for op in self.rows.values() for w in op["witnesses"]]
        removed = [w for w in rows if len(w["supplied_slots"]) < len(w["input_slots"])]
        self.assertEqual(len(removed), 26)
        for w in removed:
            self.assertIsNotNone(w["change_at"])
            self.assertFalse(w["ends_at_target"])
            self.assertEqual(w["removed"], [])
            self.assertEqual(w["post"], w["supplied_slots"])
        for w in rows:
            if w["stop"] == "_rand":
                self.assertEqual(w["scans"], [-1])
                self.assertIsNone(w["outer"])
            if w["grant"] == 0:
                self.assertEqual([w["outer"], w["added"]], [1, []])
                self.assertEqual(w["post"], w["supplied_slots"])

    def test_modified_script_uses_baseline_order(self):
        for i, op in enumerate(self.rows.values()):
            w = op["break_control"]
            self.assertTrue(w["modified_break"])
            self.assertEqual(w["position"], ["windows", i, "break_control"])
            self.assertEqual(w["trace"], audit.digest(self.windows[i]["break_control"]))
            self.assertEqual(w["input_slots"], op["baseline"]["input_slots"])
            self.assertEqual(w["deletion_flags"], [1])
            self.assertEqual([[n, 1] for _, n in w["removed"]], op["declared_debit"])
            self.assertIn(w["added"][0][0], w["cleared"])
            with self.assertRaises(ValueError):
                audit._effects(w, self.sources[i], w["input_slots"], False)

    def test_cost_contacts_have_their_own_inputs(self):
        for i, w in enumerate(w for op in self.rows.values() for w in op["cost_links"]):
            op = self.rows[70+i//2]
            self.assertEqual(w["position"], ["observation", "links", i, 1])
            self.assertEqual(w["trace"], audit.digest(self.raw["observation"]["links"][i][1]))
            self.assertEqual(w["differences"], ["slots", "end", "level"])
            self.assertEqual(w["slot_match"], ["windows", i//2, "original", 1 if i%2 else 9])
            self.assertNotEqual(w["slot_match"], op["slot_match"])
            self.assertEqual(w["before"], self.pairs["entries"][i]["first"]["post"])
            self.assertEqual(w["post"][0], [*w["before"][0], [8, 2506]])
            self.assertEqual([w["script"], w["section"], w["number"]], [op["script"], op["section"], -1])

    def test_reject_same_trace_foreign_owner_group_or_order(self):
        parent = deepcopy(self.parent)
        next(r for r in parent["entries"] if r["index"] == 70)["position"][-1] = 71
        parent["sha256"] = audit.digest([parent["entries"], parent["controls"]])
        with self.assertRaises(ValueError):
            audit._join(parent, self.data, self.pairs, self.raw)
        block = audit.frozen_catalogue()["source_event_blocks"][self.rows[70]["catalogue_index"]]
        with self.assertRaises(ValueError):
            audit._section(self.rows[70], 0, self.sources[0], self.windows[1], block)
        for modify in ("group", "header", "order"):
            window = deepcopy(self.windows[0])
            phase = window["baseline"]["phases"][0]
            if modify == "group":
                phase["returns"]["ExChangeManEventCheck"][0] = -1
            elif modify == "header":
                phase["header"][2] += 1
            else:
                window["original"][11], window["original"][9] = window["original"][9], window["original"][11]
            with self.assertRaises(ValueError):
                audit._section(self.rows[70], 0, self.sources[0], window, block)

    def test_reject_substituted_bag_or_cost_owner(self):
        w = next(r for r in self.rows[70]["witnesses"] if r["tag"] == "remove-2414-at-1")
        with self.assertRaises(ValueError):
            audit._effects(w, self.sources[0], w["input_slots"], False)
        pair = deepcopy(self.pairs["entries"][0])
        raw = self.raw["observation"]["links"][0][1]
        with self.assertRaises(ValueError):
            audit._cost_link(self.rows[71], 0, pair, raw)
        pair["second"]["before"] = pair["first"]["post"] = self.rows[70]["before"]
        with self.assertRaises(ValueError):
            audit._cost_link(self.rows[70], 0, pair, raw)
