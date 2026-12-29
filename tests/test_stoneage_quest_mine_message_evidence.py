"""Public mining evidence and synthetic changes to copies of the numeric records."""
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

from tools import stoneage_quest_mine_message_evidence as evidence


class MineMessageEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = evidence.frozen_catalogue()
        cls.npc = evidence.read(evidence.NPC)
        cls.mining = evidence._load(*evidence.Q08)
        cls.index = evidence._load(*evidence.INDEX)
        cls.openings = evidence._load(*evidence.OPENINGS)
        cls.keys, _ = evidence._addresses(cls.cat, cls.index, cls.openings)

    def check_documents(self):
        return evidence._audit(self.cat, self.npc, self.mining, self.index, self.openings)

    def test_only_the_two_empty_bag_openings_are_exported(self):
        result = evidence.audit()
        rows = result["rows"]
        self.assertEqual([(r["site"], r["key"][1], r["ordinal"], r["source_line"], r["group"],
                           r["opening"], r["pattern"], r["byte_range"]) for r in rows], [
            ([1212, 17, 15], 4, 2, 21, 1, 763, 13, [737, 951]),
            ([1212, 11, 4], 5, 0, 9, 1, 764, 10, [194, 458])])
        self.assertEqual(result["item_controls"], 6)
        self.assertEqual(result["header"], [0, 4, 231])
        self.assertEqual(result["opening_changes"], 0)
        self.assertIs(result["reply_verified"], False)
        self.assertIs(result["gameplay_verified"], False)
        self.assertTrue(all(r["raw_sha256"] != r["section_sha256"] for r in rows))
        self.assertEqual(sha256(evidence._canonical(rows).encode()).hexdigest(),
                         "9511fede093a6aa2b3723bffb47ce1042e9cbc06aa44dfb1d181715dfb022f97")

    def test_shared_window_pattern_cannot_identify_the_speaker_or_authorize_an_item_input(self):
        # The control for 2472 and the single-section speaker share pattern 10.
        doc = deepcopy(self.openings)
        self.assertEqual(doc["indices"][757], doc["indices"][764])
        with self.assertRaises(ValueError):
            evidence._check_opening(doc, self.keys, 757, *self.keys[764], [])
        for value in ([[2472], [], [], 1], [[], [1], [], 1], [[], [], [1], 1],
                      [[], [], [], True], [[], [], [], 1.0], [[], [], [], 2]):
            doc["inputs"][764] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                evidence._check_opening(doc, self.keys, 764, *self.keys[764], [])

    def test_both_scans_group_window_return_and_no_change_are_required(self):
        doc = deepcopy(self.openings)
        key = doc["indices"][763]
        for index, value in ((0, [0, 1, 2]), (0, [0, 1, 2, 1, 0, 2]),
                             (1, [-1, -1, True, -1, -1, 1]), (1, [-1, 1, -1]*2),
                             (2, None), (2, [0, 32, 231]), (3, "_rand"), (4, []), (4, [["take"]])):
            record = deepcopy(self.openings["patterns"][key])
            record[index] = value
            doc["patterns"][key] = record
            with self.subTest(index=index, value=value), self.assertRaises(ValueError):
                evidence._check_opening(doc, self.keys, 763, *self.keys[763], [])

    def test_each_single_item_control_must_keep_its_own_input(self):
        for address in range(757, 763):
            inputs = list(self.openings["inputs"])
            inputs[address] = self.openings["inputs"][763]
            with self.subTest(address=address), patch.dict(self.openings, inputs=inputs), self.assertRaises(ValueError):
                self.check_documents()

    def test_changed_create_binding_source_ranges_or_operations_fail_closed(self):
        path = self.keys[763][0]
        script, = [r for r in self.mining["source_scripts"] if r["path"] == path]
        create, = [r for r in self.mining["source_creates"] if r["parameter_file"] == path]
        event = script["events"][2]
        block, = [r for r in self.cat["source_event_blocks"]
                  if r["script_path"] == path and r["script_block_ordinal"] == 2]
        for row, changes in ((create, dict(source_start_byte=694)), (create, dict(source_block_ordinal=5)),
                             (create, dict(borncorner=[17, 13, 17, 13])), (script, dict(sha256="0"*64)),
                             (event, dict(start_byte=738)), (event, dict(end_byte=950)),
                             (event, dict(event="LV>1")), (event, dict(commands=[{"name": "GetItem"}])),
                             (block, dict(source_type_line=9)), (block, dict(end_set_flags=[1])),
                             (block, dict(source_operations=dict(evidence.META, DelItem=1)))):
            with self.subTest(changes=changes), patch.dict(row, changes), self.assertRaises(ValueError):
                self.check_documents()

    def test_opening_scope_and_group_order_cannot_drift(self):
        shapes = list(self.index["shapes"])
        shapes[607] = ["parsed", [2, 2], False]
        for row, changes in ((self.index, dict(shapes=shapes)), (self.openings, dict(keys_sha256="0"*64)),
                             (self.openings["limits"], dict(reply=True)), (self.openings, dict(index_blob=""))):
            with self.subTest(fields=tuple(changes)), patch.dict(row, changes), self.assertRaises(ValueError):
                self.check_documents()
