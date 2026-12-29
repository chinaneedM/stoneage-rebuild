"""Synthetic changes to the public village MESSAGE and generation receipts."""
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

from tools import stoneage_quest_village_message_evidence as evidence


class VillageMessageEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = evidence.frozen_catalogue()
        cls.npc = evidence.read(evidence.NPC)
        cls.index = evidence._load(*evidence.INDEX)
        cls.log = evidence._load(*evidence.OPENINGS)
        cls.defects = evidence._load(*evidence.DEFECTS)
        cls.special = evidence._load(*evidence.SPECIAL)
        cls.generated = evidence._load(evidence.GENERATION)["result"]
        cls.visuals = evidence._load(*evidence.REUSE)["result"]
        cls.interactions = evidence._load(*evidence.INTERACTIONS)["result"]
        cls.scripts = evidence._scripts(cls.cat, cls.index, cls.log, cls.defects, cls.special)

    def verify_scripts(self):
        return evidence._scripts(self.cat, self.index, self.log, self.defects, self.special)

    def verify_actors(self):
        return evidence._sites(self.cat, self.npc, self.scripts, self.generated, self.visuals, self.interactions)

    def test_two_openings_five_sources_and_no_new_execution(self):
        doc = evidence.audit()
        rows = doc["rows"]
        self.assertEqual((doc["openings"], doc["sites"], doc["earlier_controls"]), (2, 5, 7))
        self.assertEqual((doc["malformed_held"], doc["excluded_opening"], doc["excluded_sites"]), (1, 716, 4))
        self.assertEqual(doc["opening_changes"], 0)
        for field in ("reply_verified", "page_order_verified", "travel_verified"):
            self.assertIs(doc[field], False)
        self.assertEqual([r["site"] for r in rows], [[1000, 72, 48], [1003, 19, 15], [2003, 11, 12],
                                                     [3003, 16, 19], [4003, 14, 17]])
        self.assertEqual([(r["opening"], r["pattern"], r["ordinal"], r["scan_passes"], r["checks"],
                           r["header"], r["window_fields"]) for r in rows],
                         [(692, 14, 4, 2, 10, [0, 4, 231], 5)] + [(717, 119, 0, 1, 1, [0, 32, 231], 9)]*4)
        self.assertEqual(len({r["create_block_sha256"] for r in rows}), 5)
        self.assertEqual(len({r["section_sha256"] for r in rows}), 2)
        self.assertEqual(sha256(evidence._canonical(rows).encode()).hexdigest(),
                         "e4674cec03efee0d9a7b97881a25c25f45d18e802ecaa8c0131772074e48870d")

    def test_same_pattern_does_not_authorize_fighter_as_petmaster(self):
        keys, _ = evidence._addresses(self.cat, self.index, self.log)
        self.assertEqual(self.log["indices"][716], self.log["indices"][717])
        self.assertNotEqual(self.scripts[evidence.HELD]["section_sha256"],
                            self.scripts[evidence.PET]["section_sha256"])
        with self.assertRaises(ValueError):
            evidence._opening(self.log, keys, 716, evidence.PET, 0, 1, [], [], 1)
        other = dict(self.visuals["rows"][-1], key=[evidence.NEWBIE, 0])
        with patch.dict(self.visuals, rows=[other, *self.visuals["rows"][1:]]), self.assertRaises(ValueError):
            self.verify_actors()

    def test_independent_earlier_inputs_and_exact_empty_actor(self):
        for n in (*range(685, 693), 717):
            inputs = list(self.log["inputs"])
            inputs[n] = [[], [], [], 1] if n < 692 else [[], [], [], True]
            with self.subTest(address=n), patch.dict(self.log, inputs=inputs), self.assertRaises(ValueError):
                self.verify_scripts()

    def test_wrong_selection_header_or_post_never_counts(self):
        for address, column, value in ((692, 0, [0, 1, 2, 3, 4]), (692, 1, [-1, -1, -1, 1, -1]*2),
                                       (717, 0, [0, 0]), (717, 1, [1.0]), (717, 2, [0, 4, 231]),
                                       (692, 3, "_rand"), (692, 4, []), (717, 4, [["insert"]])):
            patterns = deepcopy(self.log["patterns"])
            patterns[self.log["indices"][address]][column] = value
            with self.subTest(address=address, column=column), patch.dict(self.log, patterns=patterns), \
                    self.assertRaises(ValueError):
                self.verify_scripts()

    def test_invalid_first_section_must_stay_held(self):
        blocks = [b for b in self.cat["source_event_blocks"] if b["script_path"] == evidence.PORU]
        for obj, change in ((self.defects["entries"][3], dict(defects=[])),
                            (self.special["entries"][18], dict(status="selected")),
                            (blocks[0], dict(source_operations=dict(evidence.META, GetItem=1))),
                            (blocks[2], {evidence.CONDITION: blocks[-1][evidence.CONDITION]}),
                            (blocks[3], dict(end_set_flags=[63])), (blocks[4], dict(source_type_line=29))):
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(ValueError):
                self.verify_scripts()

    def test_source_generation_and_window_controls_are_not_interchangeable(self):
        gen, = [r for r in self.generated["source_rows"] if r["key"] == [evidence.GRANDFATHER, 0]]
        visual, = [r for r in self.visuals["rows"] if r["key"] == [evidence.NEWBIE, 4]]
        pet, = [r for r in self.interactions["rows"] if r["key"] == [evidence.NEWBIE, 5]]
        for obj, change in ((gen, dict(birth_rect=[71, 48, 71, 48])), (gen, dict(population_cap=True)),
                            (visual, dict(point=[19, 16])), (visual, dict(status="QUALIFIED_TEMPORARY_ADDITION")),
                            (pet, dict(role="WarpMan")), (pet, dict(block_sha256="0"*64)),
                            (pet, dict(argument_ref=evidence.HELD)), (pet["field_keys"], dict(NomalWindowMsg8=0)),
                            (pet["field_keys"], dict(DelItem=1))):
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(ValueError):
                self.verify_actors()
