from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_handoff_recovery as recovery
from tools import stoneage_quest_request_linked_handoffs as linked


class LinkedHistories(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = recovery.disk.LocalFilesystemPersistenceStore(Path(self.temp.name))

    def test_only_labeled_paths_are_admitted(self):
        result = linked.summary()
        self.assertEqual(result["profiles"], {"interlock": 4, "relay": 6, "last-slot": 1, "transfer": 5,
                                               "cancel-garuna-23-25": 1, "cancel-garuna-24-26": 1})
        self.assertEqual((result["steps"], result["pages"], result["faults"]), (18, 47, 24))
        self.assertFalse(any(result["limits"].values()))
        for name in ("reissue", "finish-factory", "1-missing-now", "3-duplicated", 0, None):
            with self.assertRaises(ValueError):
                linked.route(name)

    def test_matching_finish_from_a_damaged_history_cannot_commit(self):
        plan = recovery._plan("interlock")
        self.store.save(recovery.SLOT, plan.images[3])
        for chain in linked.damage.review().histories:
            impostor = linked._projection(chain[-1])
            self.assertEqual(impostor, plan.steps[3])
            self.assertIsNot(impostor, plan.steps[3])
            self.assertEqual(recovery._successor(plan.profile, plan.images[3], impostor, 4), plan.images[4])
            with patch.object(type(self.store), "save", side_effect=AssertionError("damaged write")):
                with self.assertRaises(ValueError):
                    recovery._publish(self.store, plan, 3, impostor)
            self.assertEqual(self.store.load(recovery.SLOT), plan.images[3])
        self.assertTrue(recovery._publish(self.store, plan, 3, plan.steps[3]))
        self.assertEqual(recovery._read(self.store, plan), (4,))

    def test_unfilled_rewards_and_damaged_chain_are_not_replayed(self):
        plan = recovery._plan("interlock")
        for name, i, _, target, step in linked.failed():
            if name != "interlock":
                continue
            self.assertEqual(target, 1)
            self.assertEqual(step.after.end, plan.steps[i].after.end)
            self.assertEqual(step.after.ids, ())
            self.assertEqual(step.after.field17, plan.steps[i].after.field17)
            self.store.save(recovery.SLOT, plan.images[i])
            self.assertFalse(recovery._publish(self.store, plan, i, step))
            self.assertEqual(recovery._read(self.store, plan), (i,))

    def test_last_slot_is_an_independent_profile(self):
        plan = recovery._plan("last-slot")
        step, = plan.steps
        self.assertEqual(step.replies, (32, 4, 32, 1))
        self.assertEqual(step.commit_index, 1)
        self.store.save(recovery.SLOT, plan.images[0])
        self.assertTrue(recovery._publish(self.store, plan, 0, step))
        start, post = [json.loads(s)["session"]["player_state"] for s in plan.images]
        self.assertEqual(start["inventory"], post["inventory"][:14])
        self.assertEqual(post["character"], dict(field17=20, level=1, gold=99))
        self.assertEqual(post["inventory"][-1]["template_id"], 2603)
        self.assertEqual(post["inventory"][-1]["slot"], 14)
        with self.assertRaises(ValueError):
            recovery._read(self.store, recovery._plan("relay"))

    def test_unnumbered_setter_never_writes_a_negative_flag(self):
        for name in linked.garuna.names():
            plan = recovery._plan(name)
            before, after = [json.loads(payload)["session"] for payload in plan.images[3:5]]
            self.assertEqual(before["world_flags"], after["world_flags"])
            self.assertFalse(any(x.endswith(":-1") for x in after["world_flags"]))
            self.assertEqual(before["player_state"]["inventory"][0], after["player_state"]["inventory"][0])
            self.assertNotEqual(before["player_state"]["inventory"][1], after["player_state"]["inventory"][1])
            self.assertEqual(plan.steps[3].cleared, (6,))

    def test_abandonment_is_not_an_exchange(self):
        for name, index, step in linked.garuna.abandoned():
            main, stop = recovery._plan(name), recovery._plan("cancel-" + name)
            self.assertEqual(step.after.field17, 19)
            self.assertEqual(step.after.now, ())
            self.assertEqual(step.before, main.steps[index].before)
            self.store.save(recovery.SLOT, main.images[index])
            with self.assertRaises(ValueError):
                recovery._publish(self.store, main, index, step)
            self.assertFalse(recovery._publish(self.store, main, index, replace(step, site=main.steps[index].site)))
            self.assertEqual(self.store.load(recovery.SLOT), main.images[index])
            self.store.save(recovery.SLOT, stop.images[0])
            self.assertTrue(recovery._publish(self.store, stop, 0, step))
            with self.assertRaises(ValueError):
                recovery._read(self.store, main)
