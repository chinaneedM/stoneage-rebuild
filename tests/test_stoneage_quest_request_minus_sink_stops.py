"""Interrupted callbacks do not establish a returned inventory or a final choice."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_sink_stops as audit


class MinusSinkStops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.parent = audit.positions.report()
        cls.catalogue = audit.frozen_catalogue()["source_event_blocks"]
        cls.q18 = audit._report("18")
        cls.data = audit.exceptions.collect()

    def test_counts_and_limits(self):
        self.assertEqual(list(self.rows), [94, 104, 115, 126])
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "ba3e39c798bce485489ce0ef4848daabd74773ca7ad8943230bdb51b8015ddb6")
        self.assertEqual(self.doc["summary"], dict(
            groups=4, observations=20, result_traces=5, same_input=12, different_input=8, same_input_normal=4,
            tags=dict(reverse=4, duplicate=4, normal=4, factory=4, insert=4), stops={"_NPC_EventWarpNpc": 20},
            cleared=48, inserted=12, reused=12, same_input_cleared=12, same_input_inserted=4,
            insert_calls=16, posts=0))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_equal_scans_and_results_preserve_physical_owners(self):
        entries = {r["index"]: r for r in self.parent["entries"]}
        self.assertEqual(len({op["trace"] for op in self.rows.values()}), 1)
        self.assertEqual(len({op["section"] for op in self.rows.values()}), 4)
        seen = set()
        for j, (index, op) in enumerate(self.rows.items()):
            self.assertEqual({k: op[k] for k in entries[index]}, entries[index])
            self.assertEqual(op["line_position"], ["lines", j])
            self.assertEqual(op["line_trace"], audit.digest(self.data["lines"][j]))
            self.assertEqual(op["owner"]["line"], [48, 48, 47, 47][j])
            self.assertEqual(op["owner"]["script_position"], ["original_script_rows", j+3])
            self.assertEqual(op["owner"]["site_position"], ["active_changeevent_npc_rows", j+5])
            self.assertFalse({"post", "cleared", "inserted", "stop"} & op.keys())
            for k, w in enumerate(op["witnesses"]):
                i = j*5+k
                self.assertEqual([w["index"], w["position"], w["input_position"]], [i, ["trials", i], ["inputs", i]])
                self.assertEqual(w["trace"], audit.digest(self.data["trials"][i]))
                self.assertEqual(w["result_trace"], audit.digest(self.data["trials"][i][2]))
                self.assertEqual(w["input_trace"], audit.digest(self.data["inputs"][i]))
                self.assertEqual(w["before"], self.data["inputs"][i][2])
                self.assertEqual(w["selected"], [op["selected"], op["selected"]])
                self.assertFalse({"post", "headers", "replies", "again", "grant", "outer"} & w.keys())
                seen.add(w["trace"])
        self.assertEqual(len(seen), 20)

    def test_reverse_and_duplicate_do_not_borrow_the_ordinary_input(self):
        for op in self.rows.values():
            reverse, duplicate, *same = op["witnesses"]
            for w in (reverse, duplicate):
                self.assertFalse(w["same_input"])
                self.assertEqual(w["differences"], ["slots"])
                self.assertEqual(w["added"], [[5, 2708]])
                self.assertEqual(w["reused_slots"], [5])
            self.assertEqual(reverse["cleared"], [11, 10, 9, 8, 7, 6, 5])
            self.assertEqual(reverse["removed"], list(reversed(reverse["before"][0])))
            self.assertEqual(duplicate["removed"], [[5, 2710], [6, 2710]])
            for w in same:
                self.assertTrue(w["same_input"])
                self.assertEqual(w["before"], op["before"])
                self.assertEqual(w["removed"], [[5, 2710]])
                self.assertEqual(w["requested"], [2708])

    def test_insert_attempt_and_receipt(self):
        for op in self.rows.values():
            normal, factory, insert = op["witnesses"][2:]
            self.assertEqual([w["fault"] for w in (normal, factory, insert)], [None, "factory", "insert"])
            self.assertEqual(factory["ops"], [["remove"], ["create"]])
            self.assertEqual(insert["ops"], normal["ops"])
            self.assertEqual(normal["added"], [[5, 2708]])
            for w in (factory, insert):
                self.assertEqual([w["inserted"], w["added"], w["reused_slots"]], [[], [], []])

    def test_reject_foreign_owner_and_redirect(self):
        op = self.rows[104]
        block = self.catalogue[op["catalogue_index"]]
        other = next(e for e in self.parent["entries"] if e["index"] == 106)
        for target, line in ((op, self.data["lines"][2]), (other, self.data["lines"][1])):
            with self.assertRaises(ValueError):
                audit._owner(target, block, line, self.q18)
        changed = deepcopy(self.q18)
        changed["original_script_rows"][4]["original_sha256"] = self.rows[115]["owner"]["script_sha256"]
        with self.assertRaises(ValueError):
            audit._owner(op, block, self.data["lines"][1], changed)

    def test_reject_duplicate_and_swapped_trials(self):
        for j in (1, 5, 20):
            data = deepcopy(self.data)
            data["trials"][0] = data["trials"][j]
            with self.assertRaises(ValueError):
                audit._join(self.parent, self.catalogue, data, self.q18)
        data = deepcopy(self.data)
        data["inputs"][0], data["inputs"][2] = data["inputs"][2], data["inputs"][0]
        with self.assertRaises(ValueError):
            audit._join(self.parent, self.catalogue, data, self.q18)

    def test_reject_changed_group_clearing_and_invented_post(self):
        op = self.rows[94]
        refs = self.catalogue[op["catalogue_index"]]["item_numeric_refs"]
        vector = next(audit.exceptions._cases(op["script"]))
        for key, value in (("selected", [[3, 1], [3, 2]]), ("selected", [[3, 1]]*3),
                           ("cleared", list(range(5, 12))), ("inserted", [11]), ("ops", [["insert"]]),
                           ("stop", "return"), ("post", op["before"])):
            trial = deepcopy(self.data["trials"][0])
            trial[2][key] = value
            with self.assertRaises(ValueError):
                audit._witness(op, refs, 0, vector, self.data["inputs"][0], trial)
