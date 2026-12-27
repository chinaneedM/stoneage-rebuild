from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_delivery_restart as lab


class DeliveryPages(unittest.TestCase):
    def test_one_write_on_the_observed_reply(self):
        for site, reward in ((171, 2462), (172, 2460), (173, 2461)):
            with self.subTest(site=site), lab._Trial(site) as trial:
                store = trial.store
                with patch.object(type(store), "save", wraps=store.save) as save:
                    first = trial.open(0)
                    self.assertEqual((first.header, trial.index), ((12, 234), 0))
                    closing = trial.respond(first, 4)
                    ready = store.load(lab.SLOT)
                    self.assertEqual((closing.header, trial.index, save.call_count), ((1, 231), 1, 1))
                    self.assertIsNone(trial.respond(closing, 1))
                    second = trial.open(1)
                    self.assertEqual(second.header, (12, 235))
                    confirm = trial.respond(second, 4)
                    self.assertEqual((confirm.header, trial.index, save.call_count), ((1, 430), 1, 1))
                    self.assertEqual(store.load(lab.SLOT), ready)
                    self.assertIsNone(trial.respond(confirm, 1))
                    self.assertEqual((trial.index, save.call_count), (2, 2))
                    session = json.loads(store.load(lab.SLOT))["session"]
                    player = session["player_state"]
                    item, = player["inventory"]
                    self.assertEqual((item["slot"], item["template_id"]), (0, reward))
                    self.assertEqual(item["view"]["origin"], {"source_slot": 5, "step": 2})
                    self.assertEqual(player["character"], {"level": 1, "gold": 99, "field17": 20})
                    self.assertCountEqual(session["world_flags"], ("fixture:keep", "other:unchanged",
                                          lab.base.CONTRACT + ":ENDEV:17"))
                    for index in (0, 1, 2, True, 1.0, -1):
                        with self.assertRaises(ValueError):
                            trial.commit(index)
                    self.assertEqual(save.call_count, 2)

    def test_cold_resume_never_reuses_an_old_window(self):
        with lab._Trial(171) as trial, lab._Trial(171) as other:
            page = trial.open(0)
            for wrong in (replace(page), other.open(0), None):
                with self.assertRaises(ValueError):
                    trial.respond(wrong, 4)
            close = trial.respond(page, 4)
            with self.assertRaises(ValueError):
                trial.open(1)
            self.assertEqual(trial.reload(), 1)
            with self.assertRaises(ValueError):
                trial.respond(close, 1)
            confirm = trial.respond(trial.open(1), 4)
            self.assertEqual(trial.reload(), 1)
            with self.assertRaises(ValueError):
                trial.respond(confirm, 1)
            trial.commit(1)
            self.assertEqual(other.index, 0)

    def test_same_site_page_stays_bound_to_its_disposable_store(self):
        for site in lab.evidence.SITES:
            for index in (0, 1):
                with self.subTest(site=site, step=index), lab._Trial(site) as trial, lab._Trial(site) as peer:
                    if index:
                        trial.commit(0)
                        peer.commit(0)
                    page = trial.open(index)
                    if index:
                        page = trial.respond(page, 4)
                    original = trial.store
                    before = original.load(lab.SLOT)
                    self.assertEqual(peer.store.load(lab.SLOT), before)
                    with self.assertRaises(AttributeError):
                        trial.store = peer.store
                    self.assertEqual(peer.store.load(lab.SLOT), before)
                    trial.respond(page, 1 if index else 4)
                    self.assertEqual(trial.index, index+1)
                    self.assertEqual(peer.store.load(lab.SLOT), before)

    def test_closing_a_cold_reader_only_retires_that_reader(self):
        for site in lab.evidence.SITES:
            with self.subTest(site=site), lab._Trial(site) as owner:
                with lab._Trial._resume(site, owner.store.root) as reader:
                    page = reader.open(0)
                for operation in (reader.reload, lambda: reader.respond(page, 4), lambda: reader.commit(0)):
                    with self.assertRaises(ValueError):
                        operation()
                self.assertEqual(owner.index, 0)
                owner.commit(0)
                self.assertEqual(owner.index, 1)

    def test_no_second_page_or_reload_while_staging_and_retry_after_interruption(self):
        for op in ("open", "reload"):
            with self.subTest(op=op), lab._Trial(171) as trial:
                page = trial.open(0)

                stage = lab._stage

                def reenter(*args):
                    if op == "open":
                        trial.open(0)
                    else:
                        trial.reload()
                    return stage(*args)

                with patch.object(lab, "_stage", side_effect=reenter), self.assertRaisesRegex(ValueError, "busy"):
                    trial.respond(page, 4)
                self.assertEqual(trial.index, 0)
                with self.assertRaises(ValueError):
                    trial.respond(page, 4)
                trial.commit(0)
                self.assertEqual(trial.index, 1)

    def test_foreign_or_damaged_checkpoint_stays_untouched(self):
        with lab._Trial(171) as trial, lab._Trial(172) as foreign:
            root = trial.store.root
            path = trial.store._slot_path(lab.SLOT)
            clean = path.read_bytes()
            for content in (None, b"\xff", b"", clean[:-1], clean + b"\n",
                            clean.replace(b'"gold":99', b'"gold":98'),
                            clean.replace(b'"source_slot":5', b'"source_slot":6'),
                            foreign.store.load(lab.SLOT).encode()):
                self.assertNotEqual(content, clean)
                if content is None:
                    path.unlink()
                else:
                    path.write_bytes(content)
                with self.assertRaises(ValueError):
                    lab._Trial._resume(171, root)
                with self.assertRaises(ValueError):
                    trial.open(0)
                self.assertEqual(path.read_bytes() if path.exists() else None, content)
            path.write_bytes(clean)
            with self.assertRaises(ValueError):
                lab._Trial._resume(172, root)
        with self.assertRaises(ValueError):
            lab._Trial._resume(171, root)
        self.assertFalse(root.exists())

    def test_old_writer_cannot_replay_against_new_bytes(self):
        with lab._Trial(171) as trial:
            for index in (0, 1):
                old = trial.open(index)
                if index:
                    old = trial.respond(old, 4)
                lab._Trial._resume(171, trial.store.root).commit(index)
                with patch.object(type(trial.store), "save", side_effect=AssertionError("double save")):
                    with self.assertRaises(ValueError):
                        trial.respond(old, 1 if index else 4)
                self.assertEqual(trial.reload(), index + 1)

    def test_bad_button_and_pre_replace_failure_require_fresh_pages(self):
        with lab._Trial(173) as trial:
            trial.commit(0)
            ready = trial.store.load(lab.SLOT)
            for invalid in (True, 1.0, 4, 8, None):
                confirm = trial.respond(trial.open(1), 4)
                with self.assertRaises(ValueError):
                    trial.respond(confirm, invalid)
                with self.assertRaises(ValueError):
                    trial.respond(confirm, 1)
                self.assertEqual(trial.store.load(lab.SLOT), ready)
            with patch("os.replace", side_effect=OSError("replace failed")), self.assertRaises(OSError):
                trial.commit(1)
            self.assertFalse(list(trial.store.root.glob("*.tmp")))
            self.assertEqual(trial.store.load(lab.SLOT), ready)
            trial.commit(1)

    def test_missing_reward_or_wrong_origin_rejected_even_when_flags_finished(self):
        original = lab._stage
        for site in lab.evidence.SITES:
            with lab._Trial(site) as trial:
                trial.commit(0)
                ready = trial.store.load(lab.SLOT)
                for missing in (True, False):
                    def incomplete(*args):
                        draft = original(*args)
                        inventory = draft.session.player_state.inventory
                        if missing:
                            inventory.clear()
                        else:
                            inventory[lab.seq._slot(5)].view["origin"]["step"] = 0
                        return draft
                    with patch.object(lab, "_stage", incomplete), self.assertRaises(ValueError):
                        trial.commit(1)
                    self.assertEqual(trial.store.load(lab.SLOT), ready)
                trial.commit(1)

    def test_same_template_replacement_is_not_an_unchanged_item(self):
        # Synthetic slot test only. No new branch is admitted to the trial.
        ask, _ = lab.evidence.route(171)
        step = replace(ask, cleared=(6,), grants=((6, 2458),), post_slots=ask.slots, after=ask.before)
        snapshot = lab.seq._decode(lab._name(171), lab._images(171)[0])
        draft = lab._stage(snapshot, step, 1)
        old, new = [s.session.player_state.inventory for s in (snapshot, draft)]
        slot = lab.seq._slot(6)
        self.assertEqual(old[slot].template_id, new[slot].template_id)
        self.assertNotEqual(old[slot].view, new[slot].view)
        new[lab.seq._slot(7)].view["origin"]["step"] = 99
        self.assertEqual(lab.encode(snapshot), lab._images(171)[0])
