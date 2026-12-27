"""A movement proof cannot authorize a second interaction or cross the 31204 break."""
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_garuna_lab as g


def advance(t):
    step = t.next
    if isinstance(step, g._Move):
        return t.travel(*step.ticket)
    page, button = g.seq._ready(t, step)
    result = t.respond(step.path, page, button)
    for reply in step.replies[step.commit_index+1:]:
        result = t.respond(step.path, result, reply)
    return result in ("closed", "committed")


class GarunaLab(unittest.TestCase):
    def test_two_near_and_four_independent_far_saves(self):
        report = g.lab_report()
        self.assertFalse(any(report["limits"].values()))
        data = report["profiles"]
        self.assertEqual(len(data), 6)
        self.assertEqual(sum(r["reopened"] for r in data.values()), 40)
        self.assertEqual(sum(r["aborts"] for r in data.values()), 28)
        for a in (23, 24):
            p = data[str(a)]
            self.assertEqual(p["end"], [31204, 43, 27])
            self.assertEqual(p["walk_steps"], 445 if a == 23 else 423)
            self.assertEqual(p["post"], [[[5, 2414]], [a], [], 31, 20])
            for b in (25, 26):
                r = data[f"{a}-{b}"]
                self.assertEqual(r["walk_steps"], 1500 if b == 25 else 1519)
                self.assertEqual((r["moves"], r["counter_stops"], r["commits"], r["balance"]), (5, 1, 4, 99))
                self.assertEqual(r["post"], [[[5, 2414], [6, 2504 if b == 25 else 2503]], [], [a,b], 31, 20])

    def test_no_synthetic_exit_or_cross_profile_injection(self):
        for a in ("23", "24"):
            with g._Trial(a) as near, g._Trial(a+"-25") as far:
                self.assertTrue(advance(near))
                target, ids, steps, proof = near.next.ticket
                self.assertEqual(target, 0)
                self.assertFalse(near.travel(False, ids, steps, proof))
                self.assertFalse(near.travel(target, ids + (2065,), steps, proof))
                self.assertFalse(near.travel(3, (2070,), steps, proof))
                self.assertTrue(advance(near))
                self.assertFalse(near.travel(*far.steps[1].ticket))
                self.assertEqual(near.open(far.next.path), "held")
                saved = near.store.load(g.SLOT)
                near.store.save(g.SLOT, far.store.load(g.SLOT))
                with self.assertRaises(ValueError):
                    near.reload()
                near.store.save(g.SLOT, saved)
                near.reload()
                self.assertIsNone(near.next)

    def test_failed_replace_at_every_confirm_and_move_preserves_retry(self):
        for name in g.NAMES:
            with g._Trial(name) as t:
                for step in t.steps:
                    src = t.store.load(g.SLOT)
                    with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                        if isinstance(step, g._Move):
                            self.assertFalse(t.travel(*step.ticket))
                        else:
                            page, reply = g.seq._ready(t, step)
                            self.assertEqual(t.respond(step.path, page, reply), "rejected")
                            self.assertEqual(t.respond(step.path, page, reply), "stale")
                    self.assertEqual(src, t.store.load(g.SLOT))
                    t.reload()
                    self.assertIs(t.next, step)
                    self.assertTrue(advance(t))
                    t.reload()
                    self.assertTrue(t.clean())
                self.assertIsNone(t.next)

    def test_one_commit_even_if_the_store_reenters_or_loses_its_ack(self):
        for name in g.NAMES:
            with self.subTest(name=name), g._Trial(name) as t:
                save = type(t.store).save
                writes = []
                for i, step in enumerate(t.steps):
                    def interrupt(store, slot, payload):
                        writes.append(payload)
                        self.assertFalse(t.clean())
                        with self.assertRaises(ValueError):
                            t.reload()
                        if isinstance(step, g._Move):
                            self.assertFalse(t.travel(*step.ticket))
                        else:
                            self.assertEqual(t.open(step.path), "stale")
                        save(store, slot, payload)
                        with self.assertRaises(ValueError):
                            t.reload()
                        raise OSError("acknowledgement lost")

                    with patch.object(type(t.store), "save", interrupt):
                        self.assertTrue(advance(t))
                    t.reload()
                    self.assertEqual((t.index, len(writes)), (i+1, i+1))
                    self.assertTrue(t.clean())
                self.assertEqual(writes, list(t.images[1:]))

    def test_readback_failure_authorizes_only_the_attempted_position(self):
        with g._Trial("23-26") as t:
            store_type = type(t.store)
            save, load = store_type.save, store_type.load
            writes = []

            def persist(store, slot, payload):
                save(store, slot, payload)
                writes.append(payload)

            def read(store, slot):
                if writes:
                    raise OSError("unavailable")
                return load(store, slot)

            with patch.object(store_type, "save", persist), patch.object(store_type, "load", read):
                with self.assertRaisesRegex(ValueError, "unconfirmed"):
                    advance(t)
            self.assertEqual(t.index, 0)
            self.assertFalse(t.clean())
            self.assertEqual(t.open(t.next.path), "stale")
            t.store.save(g.SLOT, t.images[2])
            with self.assertRaises(ValueError):
                t.reload()
            t.store.save(g.SLOT, writes[0])
            t.reload()
            self.assertEqual(t.index, 1)
            t.store.save(g.SLOT, t.images[0])
            with self.assertRaises(ValueError):
                t.reload()

    def test_position_facing_inventory_and_replay(self):
        with g._Trial("24-26") as t:
            first = t.store.load(g.SLOT)
            for field in ("facing", "level", "gold", "walk_sha256", "bag"):
                page, button = g.seq._ready(t, t.next)
                player = t.snapshot.session.player_state
                if field == "bag":
                    player.inventory.clear()
                else:
                    player.character = g.PlayerState({**player.character.fields, field: 7})
                self.assertEqual(t.respond(t.next.path, page, button), "stale")
                t.reload()
                self.assertTrue(t.clean())
            self.assertTrue(advance(t))
            move = t.next
            self.assertFalse(t.travel(*g._plan("23-26")[-1][1].ticket))
            self.assertTrue(t.travel(*move.ticket))
            t.store.save(g.SLOT, first)
            with self.assertRaises(ValueError):
                t.reload()

    def test_response_type_and_late_acknowledgement(self):
        with g._Trial("23") as t:
            path = t.next.path
            self.assertEqual(t.respond(path, t.open(path), True), "stale")
            self.assertEqual(t.respond(path, t.open(path), 1), "invalid_response")
            old = t.open(path)
            self.assertEqual(t.respond(g.events.PATHS[5], old, 4), "stale")
            ack = t.respond(path, t.open(path), 4)
            self.assertEqual(ack.index, 1)
            self.assertTrue(t.travel(*t.next.ticket))
            self.assertEqual(t.respond(path, ack, 1), "stale")
            self.assertTrue(t.clean())

    def test_rollback_after_exchange_and_after_completion_flag(self):
        for name in g.NAMES[2:]:
            with g._Trial(name) as t:
                for step in t.steps:
                    if isinstance(step, g.seq._Leg) and step.ordinal in (3, 6) and step.incoming:
                        for fault in ("factory", "insert"):
                            original = t.store.load(g.SLOT)
                            token, button = g.seq._ready(t, step)
                            self.assertEqual(t.respond(step.path, token, button, fault=fault), "aborted")
                            t.reload()
                            self.assertEqual(t.store.load(g.SLOT), original)
                            self.assertIs(t.next, step)
                    self.assertTrue(advance(t))
