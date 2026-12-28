"""Archive addresses, confirmation changes and terminal flag collisions."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_minus_compact as audit


class MinusCompact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.sources = {s.NAME: s.load_report() for s in audit.SOURCES}
        cls.catalogue = audit.frozen_catalogue()["source_event_blocks"]

    def test_archived_addresses_and_traces(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertEqual(self.doc["sha256"], "b084f034894b2e10c21f308351ace4f5f2a2a2bcf5b21455034d1f5b89a641f5")
        self.assertEqual(self.doc["summary"], dict(
            groups=10, observations=18, same_input=11, same_input_complete=8, same_input_cleared=1,
            same_input_inserted=6, different_only=[69, 276], carried=6, overlap=[29, 30, 54, 69],
            statuses=dict(complete=14, factory=1, insert=1, notice=1, reselected=1)))
        self.assertEqual(list(self.rows), [34, 69, 214, 215, 216, 217, 219, 274, 276, 290])
        self.assertFalse(any(self.doc["limits"].values()))
        parent = {op["index"]: op for op in audit.positions.report()["entries"]}
        seen = set()
        for index, op in self.rows.items():
            self.assertEqual({k: op[k] for k in parent[index]}, parent[index])
            self.assertFalse({"post", "replies", "inserted"} & op.keys())
            for r in op["witnesses"]:
                address = r["source"], tuple(r["position"])
                self.assertNotIn(address, seen)
                seen.add(address)
                data = self.sources[r["source"]]
                raw = audit._at(data, r["position"])
                self.assertEqual(audit.digest(raw), r["trace"])
                self.assertEqual({k: r[k] for k in raw}, raw)
                self.assertEqual(r["same_input"], op["before"] == r["before"])
                self.assertEqual(r["selected"][0], op["selected"])
                self.assertEqual(r["same_selection"], r["selected"][r["confirmation_phase"]] == op["selected"])
                prev = r["predecessor"]
                if prev:
                    prior = audit._at(data, prev["position"])
                    self.assertEqual(audit.digest(prior), prev["trace"])
                    self.assertEqual(prior["post"], r["before"])
        self.assertEqual(len(seen), 18)

    def test_scalar_and_slot_differences(self):
        direct, lower, empty = self.rows[34]["witnesses"]
        self.assertEqual(direct["before"], [[], [], [], 40, 20])
        self.assertEqual(lower["differences"], ["slots", "now", "level"])
        self.assertEqual(empty["differences"], ["now", "level"])
        self.assertEqual(self.rows[217]["witnesses"][0]["added"], [[5, 2414]])
        self.assertEqual(self.rows[219]["witnesses"][0]["added"], [[5, 2486]])
        self.assertNotIn(222, self.rows)

    def test_paged_controls_and_reselection(self):
        route, last, full, both, arrives, factory, insert = self.rows[214]["witnesses"]
        self.assertEqual(route["added"], [[5, 2401]])
        self.assertEqual(last["added"], [[19, 2401]])
        self.assertEqual(full["confirmation_phase"], 6)
        self.assertEqual(full["selected"][-1], None)
        self.assertEqual(full["headers"][-1], [1, 231])
        self.assertEqual(both["differences"], ["now"])
        self.assertEqual([r["selected"][0] for i in (214, 215, 216) for r in self.rows[i]["witnesses"][:1]],
                         [[3, 1], [3, 2], [3, 3]])
        self.assertEqual(arrives["before"], route["before"])
        self.assertEqual(arrives["post"], route["post"])
        self.assertEqual(arrives["confirmation_before"], arrives["post"])
        self.assertEqual(arrives["selected"][-1], [0, 1])
        self.assertFalse(arrives["added"])
        self.assertEqual(factory["changes"], [[6, [["create"]]]])
        self.assertEqual(insert["changes"], [[6, [["create"], ["insert"]]]])
        self.assertEqual(factory["post"], insert["post"])

    def test_final_flag_does_not_cancel_active(self):
        for index, flag in ((69, 29), (276, 30), (274, 54), (290, 69)):
            r, = self.rows[index]["witnesses"]
            self.assertEqual(r["before"][1], r["post"][1])
            self.assertIn(flag, r["post"][1])
            self.assertIn(flag, r["post"][2])
            self.assertEqual(r["overlap"], [flag])
        carried, = self.rows[276]["witnesses"]
        self.assertEqual(carried["predecessor"]["position"], ["observations", "carried_54"])
        self.assertEqual(carried["before"][0], [[5, 2549]])
        self.assertEqual(self.rows[69]["witnesses"][0]["before"][0], [[5, 2548]])
        self.assertEqual(self.rows[274]["witnesses"][0]["removed"], [[5, 2532]])

    def test_reject_wrong_group_or_drift_phase(self):
        op = self.rows[214]
        for row, drift in ((self.rows[215]["witnesses"][0], None), (op["witnesses"][4], None),
                           (op["witnesses"][4], (5, (2401,)))):
            with self.assertRaises(ValueError):
                audit._confirmation(op, row, row["before"], drift)

    def test_reject_substituted_predecessor_and_repaired_overlap(self):
        op = self.rows[276]
        witness, = op["witnesses"]
        block = self.catalogue[op["catalogue_index"]]
        other = self.sources[audit.writers.NAME]["observations"]["requests"]["54"]["post"]
        with self.assertRaises(ValueError):
            audit._witness(op, block, witness, other, {})
        modified = deepcopy(witness)
        modified["post"][1].remove(30)
        with self.assertRaises(ValueError):
            audit._witness(op, block, modified, witness["before"], {})
