from collections import Counter
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_routes_lab as lab
from tools.stoneage_quest_request_routes import replay_steps


class RoutesLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transfer = lab._legs("transfer")
        cls.interlock = lab._legs("interlock")

    def test_public_summary_and_only_temporary_store_writes(self):
        writes = Counter()
        save = lab.LocalFilesystemPersistenceStore.save

        def observe(store, key, payload):
            self.assertEqual(key, lab.SLOT)
            self.assertTrue(store.root.name.startswith("quest-routes-"))
            save(store, key, payload)
            writes[store.root] += 1

        with patch.object(lab.LocalFilesystemPersistenceStore, "save", observe):
            report = lab.lab_report()
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual(report["external_inputs"], {"transfer": {"items": [2414]}, "interlock": {"end": [4]}})
        self.assertFalse(any(report["limits"].values()))
        self.assertEqual(report["transfer"]["terminal"], dict(items=[2414, 1206], now=[], end=[7, 8], field17=20))
        self.assertEqual(report["interlock"]["terminal"], dict(items=[2735], now=[], end=[4, 41, 42], field17=22))
        self.assertEqual(report["transfer"]["field17"], [20] * 6)
        self.assertEqual(report["interlock"]["field17"], [20, 20, 20, 21, 22])
        for route, steps, grants, held in (("transfer", 5, 4, 21), ("interlock", 4, 2, 16)):
            row = report[route]
            for key in ("cancelled", "changed_bag", "cross_route_rejected", "committed_and_reopened",
                        "stale_after_reload", "duplicates_rejected"):
                self.assertEqual(row[key], steps)
            self.assertEqual(row["terminal_locations"], 3)
            self.assertEqual(row["rollback_retried"], dict(factory=grants, insert=grants, prepublish=steps))
            self.assertEqual(sum(row["held_controls"].values()), held)
        # One seed per control. The two successful trials write only seed,
        # consecutive test positions, committed steps and two terminal moves.
        self.assertEqual(Counter(writes.values()), {1: 37, 11: 1, 10: 1})
        self.assertTrue(all(not path.exists() for path in writes))

    def test_bound_source_locations_types_and_exact_commit_pages(self):
        rows = replay_steps("transfer")
        for index, edit in (
                (0, dict(key=(rows[0]["key"][0], False))), (0, dict(commit_index=False)),
                (0, dict(site=rows[2]["site"])), (0, dict(headers=((12, 234), (True, 231)))),
                (1, dict(ordinal=1)), (1, dict(post_end=(7,))), (2, dict(replies=(4, True))),
                (3, dict(field17=21)), (4, dict(after=(1206,))), (4, dict(unreviewed=True))):
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "route evidence"):
                lab._bind("transfer", rows[:index] + ({**rows[index], **edit},) + rows[index + 1:])
        with self.assertRaises(ValueError):
            lab._bind("transfer", rows[:-1])
        for route in ("", "relay", "TRANSFER", 1, None):
            with self.assertRaises(ValueError):
                lab._Trial(route)
        for i in (True, 1.0, -1, 21):
            with self.assertRaises(ValueError):
                lab._Trial("transfer", control=i)

    def test_all_pages_and_adjacent_steps_at_the_same_actor(self):
        for route, legs in (("transfer", self.transfer), ("interlock", self.interlock)):
            with lab._Trial(route) as trial:
                for leg in legs:
                    key = leg.site.key
                    self.assertTrue(trial.approach(key))
                    initial = trial.store.load(lab.SLOT)
                    page = trial.open(key)
                    self.assertIs(page.leg, leg)
                    self.assertEqual(page.header, leg.pages[0])
                    final = trial.respond(key, page, 4)
                    self.assertEqual(final.header, leg.pages[1])
                    expected = lab._fixture(route, leg.after, leg.site)
                    if leg.commit_index == 0:
                        self.assertEqual(trial.snapshot, expected)
                        self.assertNotEqual(trial.store.load(lab.SLOT), initial)
                    else:
                        self.assertEqual(trial.store.load(lab.SLOT), initial)
                        self.assertEqual(trial.snapshot, lab._fixture(route, leg.before, leg.site))
                    self.assertEqual(trial.respond(key, final, 1), "closed" if leg.pages == lab.ASK else "committed")
                    self.assertEqual(trial.respond(key, final, 1), "stale")
                    trial.reload()
                    self.assertEqual(trial.snapshot, expected)
                    if route == "transfer":
                        held = trial.snapshot.session.player_state.inventory[lab.InventorySlot(0)]
                        self.assertEqual(held.template_id.value, 2414)
                self.assertEqual(trial.open(legs[-1].site.key), "complete")
        self.assertEqual(self.transfer[1].after.now, (7,))
        self.assertEqual(self.transfer[1].after.end, ())
        self.assertEqual(self.transfer[2].site, self.transfer[3].site)
        self.assertEqual(self.interlock[1].after.now, (41, 42))
        self.assertEqual(self.interlock[2].after.now, (42,))

    def test_reject_foreign_tokens_aliases_and_replayed_receipt(self):
        with lab._Trial("transfer") as a, lab._Trial("interlock") as b:
            key = self.transfer[0].site.key
            target = self.interlock[0].site.key
            self.assertEqual(a.open((key[0], False)), "stale")
            self.assertEqual(a.open(self.transfer[1].site.key), "stale")
            self.assertFalse(a.approach(target))
            original = a.store.load(lab.SLOT)
            actual, foreign = a.open(key), b.open(target)
            self.assertEqual(a.respond(key, foreign, 4), "stale")
            self.assertEqual(a.respond(key, actual, 4), "stale")
            self.assertEqual(a.respond(key, a.open(key), True), "stale")
            self.assertEqual(a.respond(key, a.open(key), 1), "invalid_response")
            token = a.open(key)
            self.assertTrue(a.approach(key))
            self.assertEqual(a.respond(key, token, 4), "stale")
            self.assertEqual(a.store.load(lab.SLOT), original)
            receipt = a.respond(key, a.open(key), 4)
            a.reload()
            self.assertEqual(a.respond(key, receipt, 1), "stale")
            self.assertEqual(a.open(key), "held")
            self.assertEqual(a.snapshot, lab._fixture("transfer", self.transfer[0].after, self.transfer[0].site))
            with self.assertRaises(ValueError):
                lab._decode("interlock", a.store.load(lab.SLOT))
            b.store.save(lab.SLOT, a.store.load(lab.SLOT))
            self.assertEqual(b.respond(target, foreign, 4), "stale")
            with self.assertRaisesRegex(ValueError, "foreign"):
                b.reload()

    def test_actor_presence_and_mid_confirmation_changes(self):
        leg = self.transfer[1]
        snapshot = lab._fixture("transfer", leg.before, leg.site)
        empty = replace(snapshot, occupancy=replace(snapshot.occupancy, upserts=()))
        self.assertFalse(lab.base._present(empty, leg.site))
        with self.assertRaises(ValueError):
            lab._stage(empty, leg, None)
        with lab._Trial("transfer") as t:
            key = self.transfer[0].site.key
            t.respond(key, t.respond(key, t.open(key), 4), 1)
            key = leg.site.key
            self.assertTrue(t.approach(key))
            page, button = lab._ready(t, leg)
            self.assertEqual(t.respond(key, page, 8), "invalid_response")
            page, button = lab._ready(t, leg)
            t.snapshot.session.player_state.character = lab.PlayerState({"level": 1, "gold": 99, "field17": 19})
            self.assertEqual(t.respond(key, page, button), "stale")
            t.reload()
            self.assertEqual(t.snapshot, snapshot)

    def test_detached_grant_failure_cannot_publish_a_completion(self):
        for leg in (self.transfer[-1], self.interlock[2], self.interlock[3]):
            for failure in ("factory", "insert"):
                before = lab._fixture(leg.route, leg.before, leg.site)
                payload = lab.encode_local_runtime_save(before)
                draft = lab._stage(before, leg, failure)
                self.assertEqual(lab.encode_local_runtime_save(before), payload)
                self.assertEqual(draft.session.world_flags, lab.base._flags(leg.after))
                self.assertEqual(draft.session.player_state.character.fields["field17"], leg.after.field17)
                self.assertNotEqual(draft, lab._fixture(leg.route, leg.after, leg.site))
                self.assertEqual(tuple(v.template_id.value for v in draft.session.player_state.inventory.values()),
                                 leg.after.ids[:-1])

    def test_atomic_store_replace_failure_reopens_at_original_state(self):
        with lab._Trial("interlock") as t:
            leg = self.interlock[0]
            key = leg.site.key
            initial = t.store.load(lab.SLOT)
            page, button = lab._ready(t, leg)
            with patch("tools.stoneage_local_filesystem_persistence.os.replace", side_effect=OSError):
                self.assertEqual(t.respond(key, page, button), "rejected")
            self.assertEqual(t.respond(key, page, button), "stale")
            self.assertEqual(t.store.load(lab.SLOT), initial)
            self.assertEqual(list(t.store.root.glob("*.tmp")), [])
            t.reload()
            self.assertTrue(t.clean())
            self.assertEqual(t.respond(key, t.open(key), 4).header, lab.base.RECEIPT)
            self.assertEqual(t.snapshot, lab._fixture("interlock", leg.after, leg.site))


if __name__ == "__main__":
    unittest.main()
