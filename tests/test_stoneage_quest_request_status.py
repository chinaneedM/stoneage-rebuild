from collections import Counter
import json
import unittest

from tools import stoneage_quest_request_handoff_recovery as recovery
from tools import stoneage_quest_request_status as audit


class RequestStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = audit.report()

    def test_all_observed_requests_and_no_invented_numbers(self):
        out = self.data
        self.assertEqual(out["sections"], 81)
        self.assertEqual(len(out["anonymous"]), 23)
        self.assertEqual(len(out["entries"]), 52)
        self.assertEqual(len({tuple(a["key"]) for r in out["entries"] for a in r["requests"]}), 58)
        self.assertEqual(sum(len(r["same_number_accepts"]) for r in out["entries"]), 134)
        self.assertEqual(out["groups"], {"multiple": 13, "no_same_number_accept": 11, "one_each": 28})
        self.assertFalse(any(out["limits"].values()))
        for n in (-1, 0, True, "28", 12, 999999):
            with self.subTest(n=n), self.assertRaises(ValueError):
                audit.lookup(n)

    def test_coverage_is_not_a_completion_claim(self):
        self.assertEqual(audit.lookup(4)["status"], "missing_reward")
        self.assertEqual(audit.lookup(65)["status"], "materials_preloaded")
        self.assertEqual(audit.lookup(173)["status"], "missing_writer")
        self.assertEqual(audit.lookup(45)["review"]["evidence"]["stop"], "_NPC_EventWarpNpc")
        row = audit.lookup(28)
        self.assertEqual(len(row["same_number_accepts"]), 70)
        self.assertEqual(len(row["review"]["windows"]), 1)
        self.assertEqual(row["status"], "retained_inputs")
        row["review"]["windows"].clear()
        self.assertEqual(len(audit.lookup(28)["review"]["windows"]), 1)

    def test_all_numbered_lookups_are_separate_from_anonymous_rows(self):
        for row in self.data["entries"]:
            n = row["number"]
            found = audit.lookup(n)
            self.assertEqual(found["review"], row["review"])
            self.assertIn(n, self.data["status_by_group"][found["group"]][found["status"]])
        self.assertNotIn("entries", audit.summary())
        self.assertNotIn("anonymous", audit.summary())

    def test_changed_images_and_end_flags_are_not_counts_of_completed_requests(self):
        # Count only newly present flags. Several fixtures start with unrelated
        # completed flags, and one real change may set two flags together.
        prefix = recovery.disk.base.CONTRACT + ":ENDEV:"
        additions = Counter()
        unchanged = 0
        for source in recovery.SOURCES:
            for name in source.names():
                plan = recovery._plan(name)
                snapshots = [set(json.loads(raw)["session"]["world_flags"]) for raw in plan.images]
                for i, step in enumerate(plan.steps):
                    flags = snapshots[i+1] - snapshots[i]
                    gained = {int(f[len(prefix):]) for f in flags if f.startswith(prefix)}
                    self.assertEqual(gained, set(step.after.end) - set(step.before.end), (name, i))
                    if step.commit_index < 0:
                        self.assertEqual(plan.images[i], plan.images[i+1])
                        unchanged += 1
                    else:
                        additions[tuple(sorted(gained))] += 1
        self.assertEqual((unchanged, additions.total(), additions[()]), (17, 157, 98))
        self.assertEqual({k: n for k, n in additions.items() if len(k) > 1},
                         {(10, 12): 6, (122, 123): 2})
        flags = {flag for batch in additions for flag in batch}
        index = {entry["number"]: entry["status"] for entry in self.data["entries"]}
        self.assertEqual(flags - index.keys(), {12, 122, 123})
        self.assertEqual(Counter(index[n] for n in flags & index.keys()),
                         {"same_sequence": 16, "returned": 4, "materials_preloaded": 4})
        self.assertEqual({n for n in flags if index.get(n) == "returned"}, {2, 7, 10, 11})
        self.assertTrue({17, 20}.isdisjoint(flags))  # Separate evidence outside these 44 profiles.
        self.assertEqual(Counter((row["selection"], row["debit"]) for row in self.data["anonymous"]),
                         {("issued", "none"): 11, ("issued", "retained"): 5,
                          ("issued", "cleared"): 2, ("no_issue", "none"): 5})

    def test_shared_conflict_has_one_source(self):
        writer, = audit.lookup(37)["review"]["writers"]
        ask, = audit.lookup(38)["requests"]
        self.assertEqual(writer["section_sha256"], ask["section"])
        data = json.loads(audit._sources())
        group = data["results"]["no_same_number_accept"]
        row = next(r for r in group["entries"] if r["number"] == 37)
        row["writers"][0]["section_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "shared conflict"):
            audit._join(data)

    def test_replaced_receipt_or_anonymous_class_refused(self):
        for label in ("multiple", "one_each", "minus_one"):
            data = json.loads(audit._sources())
            row = next(r for r in data["witnesses"] if r[3] == label)
            row[6] = "0"*40
            with self.subTest(label=label), self.assertRaises(ValueError):
                audit._join(data)

    def test_section_or_scope_drift_refused(self):
        data = json.loads(audit._sources())
        data["results"]["one_each"]["limits"]["player_write"] = True
        with self.assertRaises(ValueError):
            audit._join(data)
        data = json.loads(audit._sources())
        row = next(g for g in data["groups"] if g["event_number"] == 28)
        row["accept_keys"].pop()
        with self.assertRaises(ValueError):
            audit._join(data)
