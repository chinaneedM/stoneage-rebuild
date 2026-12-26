from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_keyword_forks as forks


class AlternativeInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = list(forks._inputs())
        cls.raw = forks.competing._cases()
        cls.base, _ = forks.competing.collect()
        cls.doc, cls.records, cls.entries = forks._verified()

    def test_four_histories_have_three_separate_sites_per_step(self):
        sources = {(tuple(h["start"]), n): step["before"] for h in forks.paths.report()["entries"]
                   for n, step in enumerate(h["steps"], 1)}
        sites = defaultdict(set)
        flags = Counter()
        for r, e in zip(self.records, self.entries, strict=True):
            pos = tuple(r["start"]), r["step"]
            self.assertEqual(r["before"], sources[pos])
            self.assertEqual(e["before"], e["decline"]["post"])
            self.assertEqual(e["post"], [[], *sources[pos][1:]])
            flags[tuple(r["before"][2])] += 1
            sites[pos].add((r["script"], r["ordinal"], r["group"]))
        self.assertEqual(flags, {():72, (2,):36, (17,):36})
        self.assertEqual(set(sites), set(sources))
        self.assertEqual(Counter(map(len,sites.values())), {3:48})
        self.assertEqual(self.doc["paths_blob"], forks.paths.BLOB)
        self.assertEqual(self.doc["competing_blob"], forks.competing.BLOB)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_early_stop_is_not_a_return(self):
        per_start = defaultdict(Counter)
        for row, entry in zip(self.records, self.entries, strict=True):
            per_start[tuple(row["start"])][row["status"]] += 1
            self.assertEqual((row["observed_slots"], row["cleared"]), ([], [5]))
            self.assertFalse(entry["credit"] or entry["inserted"])
            self.assertIsNone(entry["grant"])
            if row["completed_callback"]:
                self.assertEqual((row["stop"], entry["outer"]), ("return", 1))
            else:
                self.assertEqual(row["stop"], "_NPC_RandItemGet")
                self.assertIsNone(entry["outer"])
        self.assertEqual(len(per_start), 4)
        for counts in per_start.values():
            self.assertEqual(counts, dict(debit_only=15, random_stop=21))

    def test_repeated_responses_keep_distinct_bindings(self):
        carried = [r for r in self.records if r["before"][2]]
        self.assertEqual([r["observation_sha256"] for r in carried], self.doc["marked_sha256"])
        self.assertEqual(len(set(self.doc["marked_sha256"])), 36)
        self.assertEqual(len({(r["script"], r["ordinal"], r["group"]) for r in carried}), 72)
        self.assertEqual(forks.digest(self.records), self.doc["entries_sha256"])

    def test_missing_extra_and_changed_samples_are_rejected(self):
        hashes = self.doc["marked_sha256"]
        with patch.object(forks.competing, "_cases", return_value=self.raw):
            for bad in (hashes[:-1], hashes+hashes[:1], ["0"*64]+hashes[1:]):
                with self.assertRaises(ValueError):
                    forks._package(self.cases, self.base, bad)
            start, n, key, state = self.cases[0]
            for changed in (replace(state, end=(99,)), replace(state, level=3), replace(state, now=(1,))):
                with self.assertRaises(ValueError):
                    forks._package([(start, n, key, changed), *self.cases[1:]], self.base, hashes)
            with self.assertRaises(ValueError):
                forks._package([self.cases[1], *self.cases[1:]], self.base, hashes)

    def test_forged_return_fails_even_with_recomputed_response_digest(self):
        base = deepcopy(self.base)
        index = next(i for i,t in enumerate(base["trials"]) if t["final"]["stop"] == forks.competing.RANDOM)
        trial = base["trials"][index]
        trial["final"].update(stop="return", outer=1)
        target = tuple(base["keys"][index][:3])
        marked = [(key,s) for _,_,key,s in self.cases if s.end]
        hashes = self.doc["marked_sha256"].copy()
        for pos, (key, state) in enumerate(marked):
            if key == target:
                hashes[pos] = forks.digest(forks._expected(trial, state))
        with patch.object(forks.competing, "_cases", return_value=self.raw), self.assertRaises(ValueError):
            forks._package(self.cases, base, hashes)


if __name__ == "__main__":
    unittest.main()
