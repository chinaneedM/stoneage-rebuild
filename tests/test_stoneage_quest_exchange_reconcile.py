"""Public site matrix, disposition and temporary-save regression checks."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.stoneage_local_runtime_save import decode_local_runtime_save, encode_local_runtime_save
from tools.stoneage_quest_exchange_audit import REC, ROOT, git_blob
from tools.stoneage_quest_exchange_lab import CONTRACT, PROFILE, SLOT, Trial, _eligible
from tools.stoneage_quest_exchange_receipt import assemble, measure, numbers, verify_fields
from tools.stoneage_quest_exchange_reconcile import CONFLICT, MISSING, REPLAY, report, sample_index

RECEIPT = ROOT / REC / "STONEAGE-QUEST-EXCHANGE-SITE-CHECKS-20261225.json"


class SiteEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrix = report()
        cls.receipt = json.loads(RECEIPT.read_bytes())

    def test_rebuild_public_part_and_exercise_every_site_sample(self):
        self.assertEqual(git_blob(RECEIPT.read_bytes()), "fc8465c351ead5bd136c7268e22025d6d13e13f2")
        observed = assemble(self.matrix, self.receipt["create_fields"])
        self.assertEqual(json.loads(json.dumps(observed)), self.receipt)
        self.assertEqual(observed["disposable_save_results"],
                         dict(ack_only=130, no_accept=13, debit_conflict=268, replayed=24))
        self.assertFalse(any(self.matrix["limits"].values()))

    def test_prior_qualification_is_independent_of_current_observation(self):
        rows = self.matrix["rows"]
        self.assertEqual(len({(r["path"], r["ordinal"]) for r in rows}), 51)
        self.assertEqual(Counter((r["prior"], r["decision"]) for r in rows), {
            ("fixture", CONFLICT): 13, ("fixture", "ack_only"): 3,
            ("fixture", "no_accept"): 1, ("fixture", MISSING): 5,
            ("missing_detail", MISSING): 21, ("mixed_alternatives", MISSING): 1,
            ("implicit_or_complex_deletion", MISSING): 2, ("implicit_or_complex_deletion", REPLAY): 5,
        })
        self.assertEqual(sum(r["windows"] for r in rows), 429)
        self.assertEqual(sum(r["grant_zero"] for r in rows), 40)
        self.assertEqual(sum(r["partial"] for r in rows), 6)
        self.assertTrue(all(r["decision"] == CONFLICT for r in rows if r["grant_zero"]))
        self.assertTrue(all(r["decision"] == MISSING for r in rows if not r["sites"]))
        self.assertEqual(sum(not r["sites"] for r in rows), 3)
        self.assertEqual(sum(len(r["sites"]) for r in rows if r["windows"]), 23)

    def test_original_configuration_fields_and_no_default_on_absence(self):
        fields = self.receipt["create_fields"]
        self.assertEqual(Counter(r["time"] for r in fields), {0: 29, None: 2})
        self.assertEqual(len({r["file_sha256"] for r in fields}), 13)
        for i, field, value in ((0, "direction", 999), (0, "population_cap", 2),
                                (0, "block_sha256", "0"*64), (0, "time", False),
                                (next(i for i, r in enumerate(fields) if r["time"] is None), "time", 0)):
            changed = deepcopy(fields)
            changed[i][field] = value
            with self.assertRaises(ValueError):
                verify_fields(changed, self.matrix)
        self.assertIsNone(numbers([], b"time", 1, optional=True))
        self.assertEqual(numbers([(b"time", b"0")], b"time", 1, optional=True), [0])
        for raw in ([b""], [b"0", b"0"], [b"0,0"], [b"off"]):
            with self.assertRaises(ValueError):
                numbers([(b"time", v) for v in raw], b"time", 1, optional=True)
        with TemporaryDirectory() as d:
            file = Path(d) / fields[0]["key"][0]
            file.parent.mkdir(parents=True)
            file.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "identity"):
                measure(Path(d), self.matrix)


class DisposableReplay(unittest.TestCase):
    def test_exact_inventory_and_placement_domain(self):
        index = sample_index()
        self.assertEqual(len(index), 435)
        allowed = [s for s in index.values() if s.decision == REPLAY]
        self.assertEqual(len({(s.path, s.ids) for s in allowed}), 18)
        self.assertEqual(len({(s.site.key, s.outcome.ordinal) for s in allowed}), 6)
        self.assertEqual(len(allowed), 24)
        self.assertEqual(Counter(s.ids[0] for s in allowed), {2446: 12, 2469: 6, 2470: 6})
        self.assertEqual({s.site.floor for s in allowed if s.ids[0] == 2446}, {3105, 3305})
        for s in allowed:
            with self.subTest(site=s.site.key, count=len(s.ids)), Trial(s) as lab:
                before = lab.store.load(SLOT)
                first = lab.open(s.site.key)
                self.assertEqual(lab.respond(s.site.key, first, 8), "cancelled")
                self.assertEqual(lab.store.load(SLOT), before)
                first = lab.open(s.site.key)
                last = lab.respond(s.site.key, first, 4)
                self.assertEqual(lab.store.load(SLOT), before)
                self.assertEqual(lab.respond(s.site.key, last, 1), "replayed")
                saved = lab.store.load(SLOT)
                self.assertNotEqual(saved, before)
                with self.assertRaises(ValueError):
                    decode_local_runtime_save(saved, expected_contract_id=CONTRACT,
                                              expected_world_profile="recovered25")
                with self.assertRaises(ValueError):
                    decode_local_runtime_save(saved, expected_contract_id="other", expected_world_profile=PROFILE)
                restored = decode_local_runtime_save(saved, expected_contract_id=CONTRACT,
                                                     expected_world_profile=PROFILE)
                self.assertEqual(restored, lab.snapshot)
                self.assertEqual(len(restored.occupancy.upserts), 8)
                self.assertEqual(len(restored.session.player_state.inventory), 2 if
                                 s.ids[0] != 2446 and len(s.ids) >= 8 else 1)
                self.assertEqual({v.template_id.value for v in restored.session.player_state.inventory.values()},
                                 {2446: {2449}, 2469: {2472}, 2470: {2473}}[s.ids[0]])
                root = lab.store.root
            self.assertFalse(root.exists())

    def test_exact_live_occupant_position_and_provenance(self):
        sample = next(s for s in sample_index().values() if s.decision == REPLAY)
        with Trial(sample) as lab:
            snap, site = lab.snapshot, sample.site
            delta = snap.occupancy
            target, = [v for v in delta.upserts if v.provenance == site.block_sha]
            others = tuple(v for v in delta.upserts if v != target)
            self.assertIs(_eligible(snap, site), sample)
            for wrong in ((), (replace(target, position=snap.session.player_position),),
                          (replace(target, provenance="different"),)):
                with self.subTest(target=wrong):
                    changed = replace(snap, occupancy=replace(delta, upserts=others + wrong))
                    self.assertIsNone(_eligible(changed, site))
            for where in (target.position, replace(target.position, floor_id=1),
                          replace(target.position, y=site.y+2)):
                changed = replace(snap, session=replace(snap.session, player_position=where))
                self.assertIsNone(_eligible(changed, site))

    def test_blocked_samples_never_prepare_a_write(self):
        with patch("tools.stoneage_quest_exchange_lab._stage", side_effect=AssertionError("unexpected staging")):
            n = 0
            for sample in sample_index().values():
                if sample.decision == REPLAY:
                    continue
                with Trial(sample) as lab:
                    self.assertEqual(lab.open(sample.site.key), sample.decision)
                    self.assertEqual(lab.respond(sample.site.key, None, 1), "stale")
                    self.assertEqual(encode_local_runtime_save(lab.snapshot), lab.initial)
                    self.assertEqual(lab.store.load(SLOT), lab.initial)
                    n += 1
            self.assertEqual(n, 411)

    def test_cannot_promote_an_invented_bag_or_mutated_effect(self):
        s = next(s for s in sample_index().values() if s.decision == REPLAY)
        for forged in (replace(s, ids=s.ids+(1,)), replace(s, site=replace(s.site, x=s.site.x+1)),
                       replace(s, outcome=replace(s.outcome, requested=(999,)))):
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                Trial(forged)


if __name__ == "__main__":
    unittest.main()
