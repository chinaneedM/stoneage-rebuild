"""A single temporary save from each empty-bag origin through both events."""
from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_continuation_lab as lab


def attempt(trial, action):
    key = action.key
    if action.kind == "move":
        return trial.travel(key, action.place.digest)
    if action.kind == "pay":
        return trial.pay(key, trial.quote(key, 4), True)
    result = trial.respond(key, *lab.sequence._ready(trial, action.leg))
    if isinstance(result, lab.sequence._Page):
        return trial.respond(key, result, 1)
    return result


def advance(trial, count):
    for action in trial.plan[1:count+1]:
        if attempt(trial, action) not in (True, "closed", "committed"):
            raise AssertionError("unexpected travel or dialogue rejection")
        trial.reload()


class ContinuationTests(unittest.TestCase):
    def test_one_slot_matrix_and_public_results(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def count(instance, slot, payload):
            save(instance, slot, payload)
            writes[instance.root, slot] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", count):
            report = lab.lab_report()
        # Initial save, origin request, two movements. Paid cases add one
        # charge, two crossings, five approaches and five interactions.
        self.assertEqual(Counter(writes.values()), {4: 4, 17: 4})
        self.assertTrue(all(slot == lab.SLOT and not root.exists() for root, slot in writes))
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual([report[k] for k in ("paid", "insufficient", "postfare_steps", "transfer_steps")],
                         [4, 4, 695, 536])
        self.assertEqual([report[k] for k in ("arrivals_reopened", "dialogues_reopened", "cancelled",
                                              "stale_after_reload", "balance_windows_checked")], [44, 28, 28, 28, 24])
        self.assertEqual({k for k, v in report["limits"].items() if v}, {"aggregate_moves", "supplied_balance"})
        for row in report["cases"]:
            first, short = row["origin"] == 23, row["balance"] < 300
            self.assertEqual(row["insufficient"], short)
            self.assertEqual(row["remaining"], row["balance"] - (0 if short else 300))
            self.assertEqual(row["steps"], (439 if first else 382) + (0 if short else 1231))
            self.assertEqual([row["level"], row["field17"], row["now"]], [31, 20, [row["origin"]]])
            self.assertEqual(row["slots"], [[5, 2414]] if short else [[5, 2414], [6, 1206]])
            self.assertEqual(row["end"], [] if short else [7, 8])

    def test_exact_origin_and_north_stand_only(self):
        origins, desks = lab._sources()
        case = lab.fare._cases()[0]
        a, b = origins["23"], desks[0]
        for bad in (dict(start=[31003, 17, 8]), dict(facing=4), dict(steps=366),
                    dict(placements=origins["24"]["placements"]), dict(walk_sha256="0"*64)):
            with self.subTest(change=bad), self.assertRaises(ValueError):
                lab._upstream(case, {**a, **bad}, b)
        for bad in (dict(stand=[40, 13, 18]), dict(facing=6), dict(east_usable=True), dict(offset=[-1, 0]),
                    dict(steps=22), dict(walk_sha256=b["cardinal_sha256"])):
            with self.subTest(change=bad), self.assertRaises(ValueError):
                lab._upstream(case, a, {**b, **bad})
        with self.assertRaises(ValueError):
            lab._upstream(case, a, desks[1])

    def test_insufficient_cases_end_at_the_counter_and_never_enter_31501(self):
        for name in lab.NAMES:
            for amount in (99, 299):
                with lab._Trial(name, amount) as trial:
                    advance(trial, 3)
                    key = trial.case.site.key
                    before = trial.store.load(lab.SLOT)
                    self.assertEqual(trial.snapshot.session.player_position, lab.MapPosition(40, 12, 17))
                    self.assertEqual(trial.quote(key, 6), "held")
                    self.assertEqual(trial.pay(key, trial.quote(key, 4), 1), "stale")
                    self.assertEqual(trial.pay(key, trial.quote(key, 4), True), "insufficient")
                    for link in lab._crossings():
                        self.assertFalse(trial.travel(link.placement, link.proof))
                    self.assertEqual(trial.store.load(lab.SLOT), before)
                    self.assertEqual(trial.index, 3)

    def test_no_skipping_or_alternate_landing(self):
        rows = lab.postfare.source_scope()["segments"]
        for change in (dict(landing=[20401, 28, 49]), dict(steps=575), dict(walk_sha256="0"*64),
                       dict(start=[200, 470, 128]), dict(trigger=[200, 99, 425]), dict(placement=1824)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                lab._bind_crossings([rows[0], {**rows[1], **change}])
        with lab._Trial("from23", 300) as trial:
            request, ingress, desk, payment, a, b, visit = trial.plan[1:8]
            self.assertFalse(attempt(trial, ingress))
            self.assertEqual(trial.quote(payment.key, 4), "held")
            self.assertEqual(attempt(trial, request), "closed")
            self.assertFalse(attempt(trial, desk))
            self.assertFalse(trial.travel(ingress.key, lab._sources()[0]["24"]["walk_sha256"]))
            self.assertTrue(attempt(trial, ingress))
            self.assertTrue(attempt(trial, desk))
            self.assertFalse(attempt(trial, a))
            self.assertEqual(attempt(trial, payment), "committed")
            self.assertFalse(attempt(trial, b))
            self.assertTrue(attempt(trial, a))
            self.assertFalse(trial.travel(1824, rows[2]["walk_sha256"]))
            self.assertFalse(attempt(trial, visit))
            self.assertTrue(attempt(trial, b))
            self.assertTrue(attempt(trial, visit))

    def test_actual_state_survives_every_reload_even_before_receipt(self):
        for n in (23, 24):
            with lab._Trial(f"from{n}", 301) as trial:
                self.assertEqual(lab._state(trial.snapshot.session), [[], [], [], 31, 20])
                for i, action in enumerate(trial.plan[1:], 1):
                    if action.kind == "talk":
                        page, reply = lab.sequence._ready(trial, action.leg)
                        result = trial.respond(action.key, page, reply)
                        trial.reload()
                        self.assertEqual(trial.respond(action.key, result, 1), "stale")
                    else:
                        self.assertIn(attempt(trial, action), (True, "committed"))
                        trial.reload()
                    session = trial.snapshot.session
                    slots, now, done, level, field = lab._state(session)
                    self.assertIn(n, now)
                    self.assertEqual((level, field, slots[0]), (31, 20, [5, 2414]))
                    self.assertEqual(session.player_state.character.fields["gold"], 301 if i < 4 else 1)
                    self.assertEqual(session.player_position, action.place.stand)
                    self.assertEqual(trial.index, i)
                self.assertEqual((slots, now, done), ([[5, 2414], [6, 1206]], [n], [7, 8]))

    def test_cross_profile_foreign_quote_page_and_modified_balance(self):
        for name, amount in (("relay_first", 300), ("from25", 301), ("from23", 300.0), ("from24", 0)):
            with self.assertRaises(ValueError):
                lab._Trial(name, amount)
        with lab._Trial("from23", 301) as a, lab._Trial("from24", 301) as b:
            for trial in (a, b):
                advance(trial, 3)
            key = a.case.site.key
            mine = a.quote(key, 4)
            self.assertEqual(a.pay(key, b.quote(key, 4), True), "stale")
            self.assertEqual(a.pay(key, mine, True), "stale")
            for trial in (a, b):
                for action in trial.plan[4:8]:
                    self.assertIn(attempt(trial, action), (True, "committed"))
            path = a.plan[8].key
            mine = a.open(path)
            self.assertEqual(a.respond(path, b.open(path), 4), "stale")
            self.assertEqual(a.respond(path, mine, 4), "stale")
            for field, value in (("gold", 99), ("level", 1), ("field17", 21), ("walk_sha256", "0"*64)):
                token = a.open(path)
                player = a.snapshot.session.player_state
                player.character = lab.PlayerState({**player.character.fields, field: value})
                self.assertEqual(a.respond(path, token, 4), "stale")
                a.reload()
                self.assertTrue(a.clean())
            a.store.save(lab.SLOT, b.store.load(lab.SLOT))
            with self.assertRaises(ValueError):
                a.reload()

    def test_partial_payment_and_changed_dialogue_flags_cannot_publish(self):
        with lab._Trial("from23", 300) as trial:
            advance(trial, 3)
            before = trial.snapshot
            wrong = replace(before, session=replace(before.session, player_position=trial.case.target))
            with patch.object(lab.fare, "_draft", return_value=wrong):
                self.assertEqual(attempt(trial, trial.plan[4]), "rejected")
            for action in trial.plan[4:8]:
                self.assertIn(attempt(trial, action), (True, "committed"))
            action = trial.plan[8]
            draft = lab.sequence._stage(trial.snapshot, action.leg, None)
            draft = replace(draft, session=replace(draft.session, world_flags=lab.sequence.KEEP))
            with patch.object(lab.sequence, "_stage", return_value=draft):
                self.assertEqual(attempt(trial, action), "rejected")
            self.assertTrue(trial.clean())

    def test_disk_replace_retries_every_one_of_sixteen_updates(self):
        with lab._Trial("from24", 300) as trial:
            path, = trial.store.root.iterdir()
            self.assertEqual(len(trial.plan), 17)
            for i, action in enumerate(trial.plan[1:]):
                before = path.read_bytes()
                with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                    self.assertEqual(attempt(trial, action), False if action.kind == "move" else "rejected")
                self.assertTrue(trial.clean())
                self.assertEqual(list(trial.store.root.iterdir()), [path])
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(trial.index, i)
                trial.reload()
                self.assertIn(attempt(trial, action), (True, "closed", "committed"))
                trial.reload()
                self.assertEqual(trial.index, i+1)
                self.assertEqual(lab.encode(trial.snapshot), action.expected)
