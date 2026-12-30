"""Cross-check the independent archived observations. Never join them into a playthrough."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_quiz_result_observation as result
from tools import stoneage_quest_request_other_accept as other
from tools import stoneage_quest_request_quiz as request
from tools import stoneage_quest_request_random_audit as audit
from tools import stoneage_quest_request_random_recovery as recovery
from tools import stoneage_quest_request_service_decisions as service
from tools.stoneage_quest_exchange_sites import _load

COUPON = "quiz/equiz_03"
RECEIVER = "quiz/equiz_04"


class StopDraft(Exception):
    pass


class QuizItemEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = _load("STONEAGE-INTEGRATION36-QUIZ-THREE-BROTHERS-ORIGINAL-SOURCE-R1.json",
                           "21c1ad6a2f69891d93adbc9869230a8a5c0c9e48")
        cls.blocks = {(r["script_path"], r["ordinal"]): r for r in cls.source["twenty_three_source_blocks"]}

    def test_candidate_identity_and_separate_destinations(self):
        world = _load("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-25-QUIZ-ITEM-ROLE-R1.json",
                      "781f9de204d11c2181e28b0c9dbd3a44ca2e837e")
        dual = dict(world["item01_source_joins"])
        items = {row["id"]: row for row in self.source["original_six_item_rows"]}
        for item in (2753, 2754, 2759):
            self.assertEqual(dual[item][0], item)
            self.assertEqual(dual[item][1:3], [items[item]["raw_two_itemset_full_line_SHA256"]]*2)
            self.assertEqual(dual[item][3:5], [items[item]["alias"]]*2)
        self.assertEqual(items[2753]["alias"], items[2754]["alias"])
        self.assertNotEqual(dual[2753][1], dual[2754][1])
        receipt, rows = result.archived_rows()
        sources = _load(receipt["score_source"], receipt["score_source_git_blob"])["configurations"]
        expected = {}
        for source in world["source_Quiz_GetItem_rows"]:
            config, = [c for c in sources if c["source_sha256"] == source["source_sha256"]]
            pair, = source["GetItem_source_pairs"]
            candidate, = pair["ordered_dot_candidate_item_ids"]
            expected[config["floor"]] = (pair["comparison_threshold"], candidate)
        actual = [(r["floor"], (r["score"], r["events"][-1][1])) for r in rows if r["status"] == "before_reward"]
        self.assertEqual(actual, sorted(expected.items()))
        self.assertEqual(expected, {800: (1, 2754), 820: (1, 2754), 840: (1, 2754), 812: (100, 2759)})
        refs = self.source["eleven_CREATE_refs"]
        for path, coords in ((COUPON, [(810, 27, 16), (850, 27, 16)]), (RECEIVER, [(812, 32, 24)])):
            self.assertEqual(sorted((r["floorid"], *r["source_xy"]) for r in refs
                                    if r["original_script_path"] == path), coords)
        self.assertEqual([c["site"] for c in sources if c["floor"] == 812], [[28, 14]])

    def test_exchange_candidates_keep_the_empty_field(self):
        operands = audit.operands.by_section()
        terms = audit.debit.by_section()
        pools = self.source["item_private_row_source_qualification"]["random_pools"]
        seen = []
        self.assertEqual(len(pools), 3)
        for i, size in enumerate((12, 20, 17)):
            key = COUPON, i
            block, arg, debit = self.blocks[key], operands[key], terms[key]
            self.assertEqual((block["event_number"], block["type"]), (-1, "ACCEPT"))
            self.assertEqual(block["source_section_sha256"], arg["section"])
            self.assertEqual(debit["section"], arg["section"])
            self.assertEqual(debit["terms"], [[2754, None]])
            self.assertEqual(block["item_refs"]["predicate_ITEM"], [2754])
            self.assertEqual(arg["empty_positions"], [2] if i == 0 else [])
            ids = [v for v in arg["slots"] if v is not None]
            self.assertEqual(len(ids), size)
            self.assertEqual(ids, pools[i]["numeric_ids"])
            self.assertEqual(sorted(ids), block["item_refs"]["GetRandItem"])
            seen.extend(ids)
        self.assertEqual(len(set(seen)), 49)
        self.assertFalse(set(seen).intersection({2753, 2754, 2759}))

    def test_confirmed_handoffs_stop_before_debit(self):
        _, entries = service.collect()
        for index, key, event, item, done in ((47, (request.GIVE, 4), 44, 2753, []),
                                              (51, (RECEIVER, 1), 47, 2759, [44])):
            block, row = self.blocks[key], entries[index]
            self.assertEqual((row["script"], row["ordinal"]), key)
            self.assertEqual(row["section"], block["source_section_sha256"])
            self.assertEqual(block["event_number"], event)
            self.assertEqual(block["item_refs"]["DelItem"], [item])
            self.assertEqual(row["before"], [[[5, item]], [event], done, 1, 20])
            self.assertEqual((row["stop"], row["debit"]), (service.PET, "not_entered"))
            self.assertTrue(all(scan[5:] == [[], [], []] for scan in row["scans"]))
        controls = request.load_report()["observations"]["controls"]
        for i in (0, 1):
            row = controls[f"with47_{i}"]
            self.assertEqual(row["selected"], [[1, 1], None])
            self.assertEqual(row["changes"], [])
            self.assertEqual(row["post"], [[[5, 2759]], [47], [44], 1, 20])
        offers = other.collect()
        tested = [(case[-1], row["selected"], row["declined"], row["stop"])
                  for case, row in zip(offers["cases"], offers["observations"], strict=True)
                  if case[0] == RECEIVER]
        self.assertEqual(tested, [("full", [1, 1], True, "return")] +
                         [(f"miss-{i}", [-1, -1], False, "_rand") for i in range(3)])

    def test_coupon_only_changes_the_uncommitted_copy(self):
        cases = {key: r for key, r in recovery.cases().items() if r["script"] == COUPON}
        self.assertEqual(len(cases), 12)
        layouts = {(2754,), (2416, 2754), (2754, 2416), (2754, 2754)}
        observed = set()
        with TemporaryDirectory(prefix="quest-random-") as tmp:
            root = Path(tmp).resolve()
            for key, row in cases.items():
                slots, now, done, level, _ = row["before"]
                ids = tuple(item for _, item in slots)
                observed.add((level, ids))
                self.assertEqual((now, done), ([], []))
                self.assertEqual(row["ordinal"], {70: 0, 50: 1, 30: 2}[level])
                self.assertEqual(row["section"], self.blocks[COUPON, row["ordinal"]]["source_section_sha256"])
                self.assertEqual(row["stop"], service.RANDOM)
                self.assertEqual(row["cleared"], [pos for pos, item in slots if item == 2754])
                self.assertEqual(row["remaining"], [pair for pair in slots if pair[1] != 2754])
                recovery.seed(root, key)
                original = recovery.inspect_slot(root, key)
                for _ in range(2):
                    self.assertEqual(recovery.attempt(root, key, row), "service_refused")
                    self.assertEqual(recovery.inspect_slot(root, key), original)
                if ids == (2754, 2754):
                    for cut in (1, 2):
                        steps = []

                        def interrupt(tag, remaining):
                            self.assertEqual(tag, "removed")
                            steps.append(remaining)
                            if len(steps) == cut:
                                raise StopDraft

                        with self.assertRaises(StopDraft):
                            recovery.attempt(root, key, row, observe=interrupt)
                        self.assertEqual(steps, [[[6, 2754]], []][:cut])
                        self.assertEqual(recovery.inspect_slot(root, key), original)
        self.assertEqual(observed, {(level, ids) for level in (70, 50, 30) for ids in layouts})

    def test_double_coupon_process_exit_and_cold_retry(self):
        from contextlib import ExitStack
        import sys
        import threading
        from tests import test_stoneage_quest_request_random_crash as crash

        pairs = [key for key, row in recovery.cases().items() if row["script"] == COUPON
                 and row["before"][0] == [[5, 2754], [6, 2754]]]
        self.assertEqual(len(pairs), 3)
        runner = crash.RandomServiceCrashTests()
        writer = "fork" if sys.platform == "linux" and threading.active_count() == 1 else "spawn"
        snapshots = {}
        with ExitStack() as stack:
            for key in pairs:
                for left in (1, 0):
                    directory = stack.enter_context(TemporaryDirectory(prefix="quest-random-"))
                    root = Path(directory).resolve()
                    recovery.seed(root, key)
                    saved = runner._image(root, key)
                    snapshots[root, key] = saved
                    runner._child(writer, crash._attempt, (root, key, ("removed", left)), crash.INTERRUPTED)
                    self.assertEqual(runner._image(root, key), saved)
            runner._child("spawn", crash._retry, (tuple(snapshots),), 0)
            for (root, key), saved in snapshots.items():
                self.assertEqual(runner._image(root, key), saved)
        self.assertEqual(len(snapshots), 6)
        self.assertTrue(all(not root.exists() for root, _ in snapshots))
