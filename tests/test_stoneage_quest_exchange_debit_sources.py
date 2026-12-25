from collections import Counter
import json
import unittest

from tools import stoneage_quest_exchange_debit_sources as src


class DebitSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = src.source_report()
        cls.rows = {src._key(s): s for s in cls.report["sections"]}

    def test_latest_conflicts_only(self):
        matrix = src.remaining.catalogue()
        self.assertEqual(list(self.rows), sorted(src._key(x) for x in matrix["rows"]
                                                if x["decision"] == "debit_conflict"))
        self.assertEqual(Counter(r["evidence"] for r in self.rows.values()),
                         {"site_checks": 13, "handoff": 5, "remaining": 3})
        self.assertEqual(len(self.rows), 21)
        self.assertEqual(len({k[0] for k in self.rows}), 11)
        self.assertEqual(json.loads(json.dumps(self.report)), self.report)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertNotIn(("jaruga/event/bait_03b2", 7), self.rows)
        self.assertFalse(any(k[0].endswith("bait_03c2") for k in self.rows))
        for r in self.rows.values():
            self.assertTrue(r["accepted"])
            self.assertEqual((r["outer"], r["cleared"]), (1, []))
            self.assertTrue(all(amount is not None for _, amount in r["DelItem"]))
            for field in ("script_sha256", "section_sha256", "condition_sha256", "trace_sha256"):
                self.assertRegex(r[field], "^[0-9a-f]{64}$")

    def test_earliest_receipt_preserves_order_and_minimum(self):
        original = src.load_outcomes()
        for (path, ordinal), row in self.rows.items():
            if row["evidence"] != "site_checks":
                continue
            ids = tuple(row["ids"])
            observed = original[path, ids]
            self.assertEqual((observed.kind, observed.ordinal), ("accepted", ordinal))
            self.assertEqual(len(ids), min(len(bag) for (p, bag), o in original.items()
                                           if p == path and o.ordinal == ordinal))
            self.assertEqual((row["requested"], row["inserted"], row["grant"]),
                             (list(observed.requested), list(observed.inserted), observed.grant))
        a = self.rows["jaruga/event/bait_03a2", 7]
        self.assertEqual(a["ids"], [2591, 2590, 2590])
        self.assertEqual(a["DelItem"], [[2590, 2], [2591, 1]])
        self.assertEqual(sum(r["unparsed_lines"] for r in self.rows.values()), 5)
        for i, qty, branch in ((2, 8, 2), (3, 5, 3)):
            r = self.rows["sainasu/event/nevent03_3", i]
            self.assertEqual((r["ids"], r["branch"]), ([2471] * qty, branch))

    def test_partial_is_not_the_configured_award(self):
        for i in (1, 2, 3):
            r = self.rows[f"sainasu/event/nevent03_{i}", 0]
            self.assertEqual(r["ids"], [2468 + i] * 14)
            self.assertEqual(r["GetItem"], [[2471 + i, 4]])
            self.assertEqual(r["requested"], [2471 + i] * 2)
            self.assertEqual((r["inserted"], r["grant"], r["outer"]), ([19], 0, 1))
            with self.assertRaisesRegex(ValueError, "award prefix"):
                src._check_operands(r, dict(r, requested=[2471 + i] * 4))
        s = self.report["summary"]
        self.assertEqual((s["accepted"], s["partial_grants"], s["requested"], s["inserted"]),
                         (21, 3, 38, 35))

    def test_baseline_precedes_permutations_and_controls(self):
        for name in ("garunaev3", "garunaev6"):
            r = self.rows["giiru/event/" + name, 0]
            self.assertEqual((r["ids"], r["condition_only"]), ([2414, 2503, 2504], [2414]))
            self.assertEqual([term[1] for term in r["predicate_ITEM"]], [2503, 2504, 2414])
            self.assertEqual((r["tag"], r["requested"], r["inserted"]), ("baseline", [2506], [8]))
        row = self.rows["jaruga/event/event01_2", 2]
        self.assertEqual((row["ids"], row["condition_only"]), ([1982, 1983], [1982]))
        self.assertEqual(sum(bool(r["condition_only"]) for r in self.rows.values()), 3)
        altered = src.handoff.load_report()
        target = altered["windows"][0]
        raw = next(r for r in target["original"] if r[0] == "baseline")
        raw[6] = [6, 7]
        with self.assertRaisesRegex(ValueError, "handoff baseline"):
            src._handoff(altered, self.rows)

    def test_ordered_multi_grants_and_configuration_count(self):
        for i, reward in enumerate(([2437, 11872, 11872, 11863], [2436, 11873, 11863], [2435, 11874, 11863])):
            r = self.rows["sainasu/event/nevent01_1", i]
            self.assertEqual(r["ids"], [2434 - i])
            self.assertEqual((r["requested"], r["inserted"]), (reward, list(range(6, 6 + len(reward)))))
            self.assertEqual([s["floor"] for s in r["sites"]], [2000, 4000])
        sites = [s for r in self.rows.values() for s in r["sites"]]
        self.assertEqual((len(sites), len({tuple(s["key"]) for s in sites})), (25, 13))
        self.assertEqual([s["key"][1] for s in self.rows["sainasu/event/nevent02_3", 0]["sites"]], [0, 2])

    def test_wrong_branch_extra_quantity_and_non_debit_are_rejected(self):
        row = self.rows["sainasu/event/nevent03_3", 2]
        for change in (dict(branch=1), dict(ids=[2471] * 9, branch=1)):
            with self.assertRaisesRegex(ValueError, "condition branch"):
                src._check_operands(row, dict(row, **change))
        with self.assertRaisesRegex(ValueError, "explicit debit"):
            src._check_operands(dict(row, DelItem=[[2471, None]]), row)


if __name__ == "__main__":
    unittest.main()
