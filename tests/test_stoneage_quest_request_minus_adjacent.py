"""Independent evidence cannot fill missing actor fields or unreturned calls."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_adjacent as audit


class MinusAdjacent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.sources = {s.NAME: s.load_report() for s in (audit.remaining, audit.sink, audit.material)}

    def witness(self, index, tag):
        return next(w for w in self.rows[index]["witnesses"] if w["tag"] == tag)

    def test_distinct_addresses_and_original_positions(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "f6e742bc88bb3edd353f33c86e33677dc4d1ac7dbb9015277bd70fefdf4d1463")
        self.assertEqual(self.doc["summary"], dict(
            groups=29, observations=49, closed=42, same_input=1, same_input_closed=0,
            incomplete_inputs=20, unknown_only=2, material_same_slots=15,
            by_source={audit.remaining.NAME: 20, audit.sink.NAME: 7, audit.material.NAME: 22},
            statuses=dict(blocked=1, complete=28, debit_only=10, failed=2, open_notice=1,
                          reselected=1, service_stop=6),
            differences=dict(end=28, gold=8, keyword=10, level=24, slots=16)))
        self.assertFalse(any(self.doc["limits"].values()))
        parent = {r["index"]: r for r in audit.positions.report()["entries"]}
        seen = set()
        for index, op in self.rows.items():
            self.assertEqual({k: op[k] for k in parent[index]}, parent[index])
            for r in op["witnesses"]:
                key = r["source"], tuple(r["position"])
                self.assertNotIn(key, seen)
                seen.add(key)
                raw = self.sources[r["source"]]
                for part in r["position"]:
                    raw = raw[part]
                self.assertEqual(audit.digest(raw), r["trace"])
                self.assertEqual(r["same_input"], not (r["unknown"] or r["differences"]))
        self.assertEqual(len(seen), 49)

    def test_old_rows_outside_the_section_ledger(self):
        self.assertEqual([r["position"] for r in self.rows[2]["witnesses"]],
                         [["windows", 2, "rows", j] for j in range(10, 18)])
        paid = self.witness(2, "paid-empty")
        self.assertEqual(paid["differences"], ["gold"])
        self.assertEqual([paid["initial_gold"], paid["gold"], paid["added"]], [33, 0, [[5, 2601]]])
        changed = self.witness(2, "arrives")
        self.assertFalse(changed["same_selection"])
        self.assertEqual(changed["selection"][2], [1, 1])
        self.assertEqual(changed["confirmation_slots"], paid["post_slots"])
        self.assertEqual(changed["added"], [])
        for i, j, item in ((178, 10, 2480), (337, 13, 2479)):
            row, = self.rows[i]["witnesses"]
            self.assertEqual(row["position"], ["windows", j, "rows", 0])
            self.assertEqual(row["differences"], [])
            self.assertEqual(row["before"], [[], None, None, 1, None])
            self.assertEqual(row["unknown"], ["now", "end", "field17"])
            self.assertFalse(row["same_input"])
            self.assertEqual(row["added"], [[5, item]])

    def test_ten_old_keyword_differences(self):
        for j in range(10):
            op = self.rows[75+j]
            row, = op["witnesses"]
            self.assertEqual(row["position"], ["windows", 9, "rows", 23+j])
            self.assertEqual(row["differences"], ["keyword"])
            self.assertFalse(op["keyword"])
            self.assertEqual(row["keyword"], 1)
            self.assertEqual(row["removed"], [[5, 2708]])
            self.assertEqual(row["post_slots"], [[6, 2709+j]])
            self.assertEqual([row["outer"], row["grant"], row["writes"]], [1, None, [1248]])

    def test_partial_service_calls_and_open_notice(self):
        carried = self.witness(73, "boundary")
        bare = self.witness(73, "without_4")
        self.assertEqual(carried["trace"], bare["trace"])
        self.assertEqual(carried["differences"], ["end"])
        self.assertEqual(carried["predecessor"]["position"], ["observations", "route", 0])
        self.assertTrue(bare["same_input"])
        self.assertEqual(bare["stop"], "_NPC_EventWarpNpc")
        self.assertEqual(self.witness(73, "last")["inserted"], [19])
        full = self.witness(73, "full")
        self.assertEqual(full["stop"], "return")
        self.assertEqual(full["next_header"], [0, 1, 231])
        for r in self.rows[73]["witnesses"]:
            self.assertFalse(r["closed"])
            self.assertFalse({"post", "post_slots", "added", "grant"} & r.keys())

    def test_slot_order_and_separate_material_controls(self):
        for qty in range(15):
            row = self.witness(177-qty, f"count_{qty}" if qty else "token_only")
            self.assertEqual(row["differences"], ["end", "level"])
            self.assertEqual(row["before"][2:4], [[18, 19], 15])
            self.assertEqual(row["cleared"], [*range(6, 6+qty), 5])
            self.assertEqual(row["reopen"], [[-1, -1], None, "_rand"])
            self.assertTrue(row["closed"])
        self.assertEqual(self.witness(163, "count_14")["added"], [[5, 2481]])
        self.assertEqual(self.witness(165, "tool_12")["post"][0], [[5, 2467]])
        self.assertEqual(self.witness(165, "tool_12")["reopen"], [[16, 1], [0, 12, 234], "return"])
        self.assertEqual(self.witness(177, "carried_0")["differences"], ["slots", "end", "level"])
        self.assertEqual(self.witness(177, "carried_0")["cleared"], [8])
        self.assertEqual(self.witness(176, "carried_1")["cleared"], [9, 8, 6])

    def test_refuse_changed_stop_or_owner(self):
        data = deepcopy(self.sources[audit.sink.NAME])
        key = audit.sink.PATHS[1], 1, 1
        data["observations"]["service_controls"]["without_4"]["post"] = self.rows[73]["before"]
        with self.assertRaises(ValueError):
            list(audit._sink({key: self.rows[73]}, data))
        wrong = dict(self.rows[73], selected=[0, 1])
        with self.assertRaises(ValueError):
            list(audit._sink({key: wrong}, self.sources[audit.sink.NAME]))
        targets = {(op["script"], op["ordinal"], op["group"]): op for op in self.rows.values()}
        targets[audit.material.PATH, 1, 1] = self.rows[164]
        with self.assertRaises(ValueError):
            list(audit._materials(targets, self.sources[audit.material.NAME]))
