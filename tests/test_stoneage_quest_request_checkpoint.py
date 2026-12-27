"""A normal return from save cannot advance a trial if the old image remains."""
import unittest
from unittest.mock import patch

from tests.test_stoneage_quest_request_jaruga_settlement import opened
from tools import stoneage_quest_request_collection_retry_lab as collection
from tools import stoneage_quest_request_jaruga_settlement as settlement
from tools import stoneage_quest_request_lab as lab
from tools import stoneage_quest_request_quartet_capacity_lab as capacity
from tools import stoneage_quest_request_relay_lab as relay
from tools import stoneage_quest_request_sequence_lab as sequence


class QuestCheckpointTests(unittest.TestCase):
    def _lost_write(self, trial, slot, action, *args):
        before = trial.store.load(slot)
        with patch.object(type(trial.store), "save", return_value=None) as save:
            with self.assertRaisesRegex(ValueError, "^unconfirmed quest checkpoint$"):
                action(*args)
            save.assert_called_once()
        self.assertEqual(trial.store.load(slot), before)

    def test_request_cannot_issue_receipt(self):
        with lab._Trial() as trial:
            step = lab._chain()[0]
            self._lost_write(trial, lab.SLOT, trial.respond, step.site.key, *lab._pending(trial, step))
            self.assertTrue(trial.unchanged())

    def test_relay_cannot_advance_page(self):
        with relay._Trial() as trial:
            leg = relay._legs()[0]
            site = leg.sites[0]
            page, button = relay._before_commit(trial, leg, site)
            self._lost_write(trial, relay.SLOT, trial.respond, site.key, page, button)
            self.assertTrue(trial.clean())

    def test_sequence_cannot_commit_or_advance_page(self):
        for name in sequence.ORDER:
            with self.subTest(name=name), sequence._Trial(name) as trial:
                leg = sequence._legs(name)[0]
                page, button = sequence._ready(trial, leg)
                self._lost_write(trial, sequence.SLOT, trial.respond, leg.path, page, button)
                self.assertTrue(trial.clean())

    def test_capacity_retry_stays_at_start(self):
        with capacity.Trial(13, (5,)) as trial:
            self._lost_write(trial, capacity.SLOT, trial.apply, 0, trial.steps[0])
            self.assertEqual(trial.reload(), (0,))

    def test_settlement_cannot_credit_actor(self):
        with opened("carried_0") as trial:
            token = trial.answer(trial.open(), 4)
            self._lost_write(trial, settlement.SLOT, trial.answer, token, 1)
            self.assertEqual(settlement.encode(trial.snapshot), trial.store.load(settlement.SLOT))

    def test_failed_read_after_write_does_not_authorize_a_second_reward(self):
        with collection.Trial(13, "open", 5) as trial:
            store_type = type(trial.store)
            save, load = store_type.save, store_type.load
            writes = []

            def persist(store, slot, payload):
                save(store, slot, payload)
                writes.append(payload)

            def read(store, slot):
                if writes:
                    raise OSError("readback unavailable")
                return load(store, slot)

            attempt = trial.begin()
            with patch.object(store_type, "save", persist), patch.object(store_type, "load", read), \
                    self.assertRaisesRegex(ValueError, "unconfirmed quest checkpoint"):
                trial.apply(attempt)
            self.assertEqual(len(writes), 1)
            self.assertFalse(trial.reopen())
            self.assertEqual(trial.store.load(collection.SLOT), writes[0])
            with self.assertRaises(ValueError):
                trial.apply(attempt)
            with self.assertRaises(ValueError):
                trial.begin()

    def test_unwritten_collection_item_requires_a_fresh_attempt(self):
        with collection.Trial(13, "open", 5) as trial:
            attempt = trial.begin()
            self._lost_write(trial, collection.SLOT, trial.apply, attempt)
            self.assertTrue(trial.reopen())
            with self.assertRaises(ValueError):
                trial.apply(attempt)
            self.assertTrue(trial.apply(trial.begin()))
            self.assertFalse(trial.reopen())
