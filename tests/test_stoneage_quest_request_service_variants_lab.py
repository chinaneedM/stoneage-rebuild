from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_service_variants_lab as lab


class ServiceVariantSaves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {name: json.loads(text) for name, (_, text) in lab._plans().items()}

    def example(self, tag):
        return next((name, row) for name, row in self.rows.items() if row["control"] == tag)

    def test_only_initial_images_are_written_and_repeats_are_explicit(self):
        store = lab.LocalFilesystemPersistenceStore
        save = store.save
        initial = set()

        def only_initial(instance, slot, payload):
            self.assertIsNone(instance.load(slot))
            self.assertNotIn(payload, initial)
            initial.add(payload)
            return save(instance, slot, payload)

        with patch.object(store, "save", only_initial):
            doc = lab.report()
        self.assertEqual((len(initial), doc["profiles"], doc["service_refused"]), (111, 111, 111))
        self.assertEqual((doc["cleared_slots"], doc["remaining_slots_before_stop"]), (104, 165))
        self.assertEqual((doc["holes"], doc["duplicate_templates"]), (26, 26))
        self.assertEqual((doc["new_inputs"], doc["repeated_inputs"]), (106, 5))
        expected = [["giiru/event/nev1_5", 0, 1]] + [["king/event69_7", i, 1] for i in range(7, 11)]
        self.assertEqual(doc["repeated_groups"], expected)
        self.assertFalse(any(doc["limits"].values()))
        self.assertEqual([r["control"] for r in self.rows.values() if r["repeated_input"]],
                         ["permutation"] * 5)

    def test_each_variant_rejects_fabricated_effects_and_rehashed_scans(self):
        for name, row in self.rows.items():
            bad = deepcopy(row)
            bad["scans"][-2][1] = []
            bad["scan_sha256"] = lab.digest([bad["scans"], bad["reads_sha256"]])
            with self.subTest(name=name), lab._Trial(name) as trial:
                player = trial.reopen()
                for altered in (bad, dict(row, service_return=True), dict(row, award=1),
                                dict(row, repeated_input=not row["repeated_input"])):
                    with self.assertRaises(ValueError):
                        lab._prefix(altered, player)
                    self.assertEqual(trial.apply(altered), "unexpected")
                self.assertEqual(lab._slots(player), row["before"][0])
                self.assertEqual(trial.apply(row), "service_refused")
                self.assertEqual(lab._slots(trial.reopen()), row["before"][0])

    def test_gap_is_preserved_only_on_the_detached_copy(self):
        for tag, slot in (("earlier", 6), ("later", 5)):
            name, row = self.example(tag)
            with self.subTest(tag=tag), lab._Trial(name) as trial:
                player = trial.reopen()
                self.assertEqual(lab._prefix(row, player), [[slot, lab.audit.CONTROL_ITEM]])
                self.assertEqual(lab._slots(player), row["before"][0])
                wrong = dict(row, observed_remaining=[[11 - slot, lab.audit.CONTROL_ITEM]])
                with self.assertRaises(ValueError):
                    lab._prefix(wrong, player)
                self.assertEqual(trial.apply(wrong), "unexpected")
                self.assertEqual(trial.apply(row), "service_refused")
                self.assertEqual(lab._slots(trial.reopen()), row["before"][0])
                self.assertEqual(trial.apply(row), "closed")

    def test_two_copies_have_distinct_physical_origins(self):
        name, row = self.example("two")
        with lab._Trial(name) as trial:
            player = trial.reopen()
            a, b = (player.inventory[lab.seq._slot(i)] for i in (5, 6))
            self.assertEqual(a.template_id, b.template_id)
            self.assertNotEqual(a.view, b.view)
            self.assertEqual(lab._prefix(row, player), [])
            self.assertEqual(lab._slots(player), row["before"][0])
            player.inventory[b.slot] = replace(b, view=a.view)
            with self.assertRaises(ValueError):
                lab._prefix(row, player)
            self.assertEqual(trial.apply(dict(row, cleared=[5])), "unexpected")
            self.assertEqual(trial.apply(row), "service_refused")
            self.assertEqual(len(trial.reopen().inventory), 2)

    def test_forged_wrong_slot_even_with_consistent_retirement(self):
        name, row = self.example("earlier")
        with lab._Trial(name) as trial:
            wrong = deepcopy(row)
            wrong["cleared"] = [6]
            wrong["observed_remaining"] = wrong["before"][0][:1]
            wrong["scans"][-1][6:] = [[6], [1006]]
            wrong["scan_sha256"] = lab.digest([wrong["scans"], wrong["reads_sha256"]])
            with self.assertRaises(ValueError):
                lab._prefix(wrong, trial.reopen())
            self.assertEqual(trial.apply(wrong), "unexpected")
            self.assertEqual(trial.apply(row), "service_refused")

    def test_identical_scans_do_not_authorize_another_order(self):
        name, row = self.example("permutation")
        other, reordered = next((n, r) for n, r in self.rows.items()
                                if n != name and r["script"] == row["script"]
                                and r["ordinal"] == row["ordinal"] and r["group"] == row["group"])
        self.assertEqual(row["scans"], reordered["scans"])
        self.assertNotEqual(row["before"], reordered["before"])
        with lab._Trial(name) as trial, lab._Trial(other) as peer:
            self.assertEqual(trial.apply(reordered), "unexpected")
            self.assertEqual(trial.apply(dict(row, before=reordered["before"])), "unexpected")
            self.assertEqual(trial.apply(dict(row, repeated_input=False)), "unexpected")
            self.assertEqual(trial.apply(row), "service_refused")
            peer.store.save(lab.SLOT, trial.original)
            with self.assertRaises(ValueError):
                peer.reopen()
            with self.assertRaises(ValueError):
                peer.apply(reordered)

    def test_no_assumed_delivery_or_service_return(self):
        name, row = self.example("supplied_38")
        self.assertEqual(row["before"], [[[5, 2697]], [38], [37], 50, 20])
        self.assertNotIn("EventDelItem", row["scans"][-1][2])
        with lab._Trial(name) as trial:
            for change in (dict(post=row["before"]), dict(reads_sha256="0" * 64),
                           dict(scan_sha256="0" * 64), dict(group=True), dict(service_return=True)):
                self.assertEqual(trial.apply(dict(row, **change)), "unexpected")
            for field, forged in ((4, "return"), (2, {"AcceptDel": [1]}), (7, [1005])):
                bad = deepcopy(row)
                bad["scans"][-1][field] = forged
                bad["scan_sha256"] = lab.digest([bad["scans"], bad["reads_sha256"]])
                with self.assertRaises(ValueError):
                    lab._prefix(bad, trial.reopen())
                self.assertEqual(trial.apply(bad), "unexpected")
            self.assertEqual(trial.apply(row), "service_refused")
            self.assertEqual(lab._slots(trial.reopen()), [[5, 2697]])


if __name__ == "__main__":
    unittest.main()
