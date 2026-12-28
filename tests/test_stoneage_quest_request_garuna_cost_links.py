"""Regression cases for the four independent Garuna pairs and their comparison addresses."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_garuna_cost_links as audit


class GarunaCostLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]
        cls.source = audit.cost.load_report()
        cls.parent = audit.trials.report()
        cls.route = audit.garuna.load_report()
        cls.q11 = audit._report("11")
        cls.blocks = {(b["script_path"], b["script_block_ordinal"]): b
                      for b in audit.frozen_catalogue()["source_event_blocks"]}

    def test_scope(self):
        self.assertEqual(self.doc["summary"], dict(
            links=4, addresses=8, comparisons=8, trial_addresses=4, equal_outputs=4, equal_controlled_inputs=2,
            links_with_equal_output=2, accept_sections=2, retained_debit_slots=8, cleared_slots=0,
            zero_deletion_flags=4, second_insertions=4))
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "87700b5cef7a80b6b675243095700b93642373b920e8f6c773d45829597a029b")
        self.assertFalse(any(self.doc["limits"].values()))

    def test_two_physical_records_and_independent_funding(self):
        self.assertEqual([r["route"] for r in self.rows], ["23-25", "23-26", "24-25", "24-26"])
        self.assertEqual([r["joint_index"] for r in self.rows], [110, 105, 110, 105])
        for i, row in enumerate(self.rows):
            prior, first, second = row["prior"], row["first"], row["second"]
            self.assertEqual((prior["controlled_balance"], first["gold_before"]), (99, 3000))
            original = self.route["observations"]["routes"][row["route"]][4]
            self.assertEqual(first["before"], original["post"])
            self.assertEqual(first["post"], second["before"])
            self.assertEqual((first["gold_after"], second["gold_before"], second["gold_after"]), (0, 0, 0))
            self.assertEqual(first["writes"], [0])
            self.assertEqual(second["writes"], [])
            for j, step in enumerate((first, second)):
                self.assertEqual(step["position"], ["observation", "links", i, j])
                self.assertEqual(step["trace"], audit.digest(self.source["observation"]["links"][i][j]))
                self.assertEqual(step["number"], -1)
                self.assertEqual(step["role"], ("REQUEST", "ACCEPT")[j])
                self.assertEqual(step["ordinal"], 0)

    def test_exact_zero_and_end_only_differences(self):
        for i, row in enumerate(self.rows):
            exact, zero = row["comparisons"]
            self.assertEqual((exact["index"], zero["index"]), (32, 39) if i in (0, 2) else (22, 29))
            self.assertEqual(exact["trace"], zero["trace"])
            self.assertNotEqual(exact["position"], zero["position"])
            self.assertEqual((row["first"]["sentinel_result_control"],
                              exact["sentinel_result_control"], zero["sentinel_result_control"]), (1, 1, 0))
            match = i in (1, 2)
            self.assertEqual(exact["same_controlled_input"], match)
            self.assertFalse(zero["same_controlled_input"])
            for c in row["comparisons"]:
                self.assertEqual(c["same_actor"], match)
                self.assertEqual(c["same_output"], match)
                self.assertEqual(c["differences"], [] if match else ["end"])
                self.assertNotEqual(c["position"], row["first"]["position"])

    def test_original_debit_and_observed_slots(self):
        for i, row in enumerate(self.rows):
            second = row["second"]
            self.assertEqual(second["site"], 3 if i < 2 else 6)
            self.assertEqual(second["declared_debit"], [[2503, 1], [2504, 1]])
            self.assertEqual(second["predicate_only"], [[5, 2414]])
            ids = [2504, 2503] if i in (0, 2) else [2503, 2504]
            self.assertEqual(second["retained"], [[6, ids[0]], [7, ids[1]]])
            self.assertEqual(second["retained"][1:], row["first"]["added"])
            self.assertEqual(second["added"], [[8, 2506]])
            self.assertEqual((second["cleared"], second["removed"], second["deletion_flags"]), ([], [], [0]))
            self.assertEqual(second["before"][1:], second["post"][1:])
            self.assertEqual(second["post"][0], [*second["before"][0], [8, 2506]])

    def test_swapped_sources_and_fictitious_wallet(self):
        for mode in ("swapped", "funds", "clear", "flag", "wrong_slot", "second_charge"):
            doc = deepcopy(self.source)
            first, second = doc["observation"]["links"][0]
            if mode == "swapped":
                doc["observation"]["links"][0][1] = doc["observation"]["links"][1][1]
            elif mode == "funds":
                first["gold"] = 1
            elif mode == "clear":
                second["cleared"] = [6, 7]
            elif mode == "flag":
                second["deletion_flags"] = [False]
            elif mode == "wrong_slot":
                second["post"][0][1][1] = 2503
            else:
                second["writes"] = [0]
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._join(self.parent, doc, self.route, self.q11, self.blocks)

    def test_same_trace_cannot_substitute_for_same_address(self):
        first = self.rows[1]["first"]
        raw = self.source["observation"]["links"][1][0]
        exact, zero = self.parent["entries"][22], self.parent["entries"][29]
        self.assertEqual(first["trace"], exact["trace"])
        for bad in (dict(exact, position=zero["position"]), dict(exact, case="zero"),
                    self.parent["entries"][32], dict(exact, input_position=zero["input_position"])):
            with self.assertRaises(ValueError):
                audit._compare(first, raw, bad, self.source)
        with self.assertRaises(ValueError):
            audit._summary([self.rows[0]]*4)

    def test_numbered_or_misattributed_accept_is_rejected(self):
        for mode in ("number", "operand", "section", "create"):
            q11 = deepcopy(self.q11)
            accept = q11["source_event_scripts"][2]["events"][0]
            if mode == "number":
                accept["event_number"] = 23
            elif mode == "operand":
                accept["commands"][0]["operands"][0]["explicit_quantity"] = None
            elif mode == "section":
                accept["block_sha256"] = self.rows[3]["second"]["q11_block"]
            else:
                q11["source_creates"][2] = q11["source_creates"][5]
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                audit._owners(q11, self.blocks, self.source["sources"])
