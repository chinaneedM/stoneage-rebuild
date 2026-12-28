import unittest
from copy import deepcopy

from tools import stoneage_quest_request_pending_services as audit
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest


class PendingServicesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.summary = cls.doc["summary"]
        cls.trials = cls.doc["trials"]
        cls.pairs = cls.doc["same_script_pairs"]

    def test_all_openings_and_declarations_are_retained(self):
        targets = self.doc["targets"]
        self.assertEqual(len(targets), 72)
        self.assertEqual(sum(t["station"] for t in targets), 45)
        self.assertTrue({11, 32, 53, 54}.issubset({t["index"] for t in targets}))
        self.assertEqual(len({(t["script"], t["ordinal"]) for t in targets}), 49)
        self.assertEqual(len({t["script"] for t in targets}), 45)
        self.assertTrue(all(not t["operations"] and t["status"] == "opening_only" for t in targets))
        self.assertEqual(self.summary["catalogue_sections"], 1349)
        self.assertEqual(self.summary["declared_sections"], 115)
        self.assertEqual(self.summary["shared_sections"], 0)
        self.assertEqual(self.summary["shared_scripts"], 1)
        declared = self.doc["declarations"]
        self.assertEqual({t["script"] for t in targets} & declared.keys(), {audit.SHARED})
        block, = declared[audit.SHARED]
        self.assertEqual((block["number"], block["ordinal"], block["operations"]), (-1, 4, ["GetRandItem"]))

    def test_all_positions_are_bound_to_their_receipts(self):
        base = _load(audit.decisions.NAME, audit.decisions.BLOB)
        extra = _load(audit.variants.NAME, audit.variants.BLOB)
        self.assertEqual(len(self.trials), 174)
        self.assertEqual(self.summary["distinct_inputs"], 169)
        self.assertEqual(self.summary["input_trial_pairs"], 12528)
        self.assertEqual(self.summary["cross_script_pairs"], 12512)
        for i, trial in enumerate(self.trials):
            if i < 63:
                self.assertEqual(trial["position"], ["trials", i])
                self.assertEqual(trial["source"], audit.decisions.NAME)
                self.assertIsNone(trial["pattern"])
                raw = base["trials"][i]
            else:
                self.assertEqual(trial["position"], ["indices", i-63])
                self.assertEqual(trial["source"], audit.variants.NAME)
                pattern = extra["indices"][i-63]
                self.assertEqual(trial["pattern"], ["patterns", pattern])
                raw = extra["patterns"][pattern]
            self.assertEqual(trial["trace_sha256"], digest(raw))
            self.assertEqual(trial["stop"], raw[0][-1][4])
            self.assertNotIn("post", trial)

    def test_two_decisions_and_six_controls_use_a_different_section(self):
        shared = [r for r in self.trials if r["script"] == audit.SHARED]
        self.assertEqual([r["position"] for r in shared],
                         [["trials", 58], ["trials", 59]] + [["indices", i] for i in range(104, 110)])
        self.assertEqual([r["decision_position"] for r in shared], [58, 59, 58, 58, 58, 59, 59, 59])
        self.assertEqual([r["pattern"] for r in shared[2:]], [["patterns", i] for i in range(35, 41)])
        self.assertEqual([r["cleared"] for r in shared[2:]], [[6], [5], [5, 6]]*2)
        self.assertTrue(all(r["ordinal"] == 4 and r["stop"] == audit.decisions.RANDOM for r in shared))
        expected = {(i, r["source"], tuple(r["position"])) for i in (59, 60) for r in shared}
        self.assertEqual(len(self.pairs), 16)
        self.assertEqual({(r["target_index"], r["source"], tuple(r["position"])) for r in self.pairs}, expected)
        self.assertEqual(sum(r["equal"]["group"] for r in self.pairs), 8)
        for row in self.pairs:
            self.assertTrue(row["equal"]["header"])
            self.assertFalse(row["equal"]["ordinal"])
            self.assertFalse(row["equal"]["section"])
            self.assertFalse(row["equal"]["end"])
            self.assertFalse(row["exact_input"])

    def test_typed_identity_checks_cover_the_complete_input(self):
        target = next(t for t in self.doc["targets"] if t["index"] == 59)
        trial = dict(target, source="test", position=["trials", 0], roster=[])
        self.assertTrue(audit._compare(target, trial)["exact_input"])
        for field, value in (("ordinal", True), ("group", True), ("section", None), ("script", ""),
                             ("header", [0, 12, 235]), ("field30", 0), ("roster", [[1, 0, 3]])):
            with self.subTest(field=field):
                self.assertFalse(audit._compare(target, dict(trial, **{field: value}))["exact_input"])
        for i, value in enumerate(([[6, 2603]], [34], [], True, 21)):
            changed = deepcopy(trial)
            changed["before"][i] = value
            self.assertFalse(audit._compare(target, changed)["exact_input"])

    def test_rehashed_wrong_owner_or_claimed_return_is_rejected(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.summary["exact_input_pairs"], 0)
        self.assertEqual(self.doc["sha256"], digest({k: v for k, v in self.doc.items() if k != "sha256"}))
        for field in ("trials", "limits"):
            changed = audit.report()
            if field == "trials":
                changed["trials"][58]["ordinal"] = 1
            else:
                changed["limits"]["service_return"] = True
            changed["sha256"] = digest({k: v for k, v in changed.items() if k != "sha256"})
            with self.assertRaises(ValueError):
                audit.verify(changed)


if __name__ == "__main__":
    unittest.main()
