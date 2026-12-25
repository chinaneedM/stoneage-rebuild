"""Poru numeric previews must not acquire a fixed actor through saved occupancy."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_exchange_presence_lab as presence
from tools import stoneage_quest_exchange_remaining_lab as fixed
from tools.stoneage_quest_exchange_audit import Site
from tools.stoneage_quest_exchange_reconcile import REPLAY, Sample

lab, prior = presence.lab, presence.prior


class PoruPresenceLab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases, _ = presence._observations()
        cls.sections = [s for s in prior.source_report()["sections"] if s["path"] in presence.VISUAL]
        cls.source = presence._load(presence.GENERATION)["result"]
        cls.receipts = presence._records()

    def test_only_controls_write_after_initialization(self):
        writes = Counter()
        save = presence.LocalFilesystemPersistenceStore.save

        def count(store, slot, payload):
            save(store, slot, payload)
            writes[store.root] += 1

        with patch.object(presence.LocalFilesystemPersistenceStore, "save", count):
            result = presence.lab_report()
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(result["sections"], 3)
        self.assertEqual(result["windows"], dict(stable=15, no_match=2, selection_changed=2,
                                                insert_failed=3, space_check=1))
        self.assertEqual((result["rejected"], result["rejected_after_reopen"]), (171, 171))
        self.assertEqual(result["by_scenario"]["raw_ordinal"], 6)
        self.assertEqual(result["unrelated_control"], {"vanished_rejected": 1, "replayed": 1})
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual(Counter(writes.values()), {1: 171, 2: 2})
        self.assertTrue(all(not folder.exists() for folder in writes))

    def test_generation_centre_and_script_receipts_are_not_interchangeable(self):
        centres = presence._centres(self.sections, self.source, self.receipts)
        self.assertEqual(centres[prior.MARY].key, ("poru/poru02.create", 15))
        self.assertEqual(centres[prior.MARY].raw_ordinal, 16)
        self.assertEqual(centres[prior.BOY].key, ("poru/poru01.create", 24))
        for name, field, fake in (("REUSE", "point", [44, 8]), ("REUSE", "status", "QUALIFIED_TEMPORARY_ADDITION"),
                                  ("INTERACTIONS", "argument_ref", "poru/mary13"),
                                  ("INTERACTIONS", "callback_execution_verified", True),
                                  ("INTERACTIONS", "block_sha256", centres[prior.BOY].block_sha)):
            receipts = deepcopy(self.receipts)
            row, = [r for r in receipts[name]["rows"] if tuple(r["key"]) == centres[prior.MARY].key]
            row[field] = fake
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "generation identity"):
                presence._centres(self.sections, self.source, receipts)

    def test_missing_is_not_a_zero_delay_or_a_native_admission(self):
        for field, fake in (("time_value", 0), ("time_field_occurrences", [{"numeric": 0}]),
                            ("population_cap", 2), ("issues", []), ("move_rect", [44, 7, 44, 7])):
            source = deepcopy(self.source)
            row, = [r for r in source["source_rows"] if r["key"] == ["poru/poru02.create", 15]]
            row[field] = fake
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "generation fields"):
                presence._centres(self.sections, source, self.receipts)
        for name, field in (("DEFAULT", "native_default_proven"), ("DEFAULT", "native_loader_path_proven"),
                            ("REUSE", "native_generation_verified"), ("INTERACTIONS", "new_live_interactions")):
            receipts = deepcopy(self.receipts)
            receipts[name][field] = True
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "generation evidence"):
                presence._centres(self.sections, self.source, receipts)

    def test_exact_copy_even_as_site_and_replay_record_is_denied(self):
        for case in self.cases:
            projected = case.site
            state, key, ordinal = presence._snapshot(case, "copied_centre")
            site = Site(key, projected.file_sha, projected.block_sha, projected.floor,
                        projected.x, projected.y, 16041 if case.path == prior.BOY else 16001)
            fake = Sample(case.path, site, case.ids, case.outcome, REPLAY)
            self.assertEqual(lab._inventory_ids(state, site), case.ids)
            self.assertEqual(presence._check(state, fake, key, ordinal), "centre_only")
            with self.assertRaises(ValueError):
                fixed._check(fake, 0, presence._sites())
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                lab.Trial(fake)
            with patch.object(presence, "_sites", return_value={(case.path, ordinal): (site,)}):
                self.assertEqual(presence._check(state, fake, key, ordinal), "unverified_sample")

    def test_configuration_key_section_identity_and_inventory(self):
        for case in self.cases:
            state, key, ordinal = presence._snapshot(case, "copied_centre")
            for wrong, number in ((list(key), ordinal), ((key[0], float(key[1])), ordinal),
                                  (key, bool(ordinal)), (key, 1 - ordinal)):
                self.assertEqual(presence._check(state, case, wrong, number), "wrong_configuration")
            if case.path == prior.MARY:
                self.assertEqual(presence._check(state, case, (key[0], 16), ordinal), "wrong_configuration")
            state.session.player_state.inventory.clear()
            self.assertEqual(presence._check(state, case, key, ordinal), "wrong_context")

    def test_only_the_canonical_control_can_pass_the_positive_gate(self):
        index, case = next((i, sample) for i, (sample, word) in enumerate(prior.replay_candidates())
                           if sample.path == "jaruga/event/20700_1" and not word and sample.ids == (2479,))
        with lab.Trial.for_remaining(index) as trial:
            key, ordinal = case.site.key, case.outcome.ordinal
            self.assertEqual(presence._check(trial.snapshot, case, key, ordinal), "isolated_control")
            self.assertEqual(presence._check(trial.snapshot, replace(case), key, ordinal), "unverified_sample")
            self.assertEqual(trial.store.load(lab.SLOT), trial.initial)

    def test_numeric_projection_preserves_unrelated_slots_and_never_mutates_the_save(self):
        expected = {
            (prior.BOY, "mixed"): ((5, 2414),),
            (prior.MARY, "both"): ((5, 18558), (6, 18561), (7, 18558)),
            (prior.MARY, "reverse"): ((5, 18561), (6, 18558), (7, 18558)),
        }
        for case in self.cases:
            state, _, _ = presence._snapshot(case, "empty")
            payload = presence.encode_local_runtime_save(state)
            post = presence._project(state, case)
            if (case.path, case.tag) in expected:
                self.assertEqual(post, expected.pop((case.path, case.tag)))
            with self.assertRaisesRegex(ValueError, "preview changed"):
                presence._project(state, replace(case, post=()))
            self.assertEqual(presence.encode_local_runtime_save(state), payload)
        self.assertFalse(expected)
