import unittest
from collections import Counter
from copy import deepcopy

from tools import stoneage_quest_request_other_inputs as audit
from tools.stoneage_quest_request_probe import digest


class OtherInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.verify()
        cls.rows = cls.doc["entries"]
        cls.evidence = audit.services.report()
        cls.trials = cls.evidence["trials"]
        cls.blocks = {(b["script_path"], b["script_block_ordinal"]): b
                      for b in audit.frozen_catalogue()["source_event_blocks"]}

    def test_source_addresses_survive_identical_traces_and_states(self):
        self.assertEqual(Counter(r["kind"] for r in self.rows),
                         dict(anonymous=30, unpaired=11, carried=1, writer=11))
        self.assertEqual(len({(r["source"], tuple(r["position"])) for r in self.rows}), 53)
        anonymous = [r for r in self.rows if r["kind"] == "anonymous"]
        self.assertEqual(len({r["section"] for r in anonymous}), 23)
        self.assertEqual(len({tuple(r["owner"]) for r in anonymous}), 17)
        self.assertEqual(len({r["trace"] for r in anonymous}), 26)
        self.assertEqual(len({digest(r["post"]) for r in anonymous}), 24)
        self.assertEqual(Counter(r["group"] for r in anonymous), {1: 23, 2: 7})
        self.assertEqual(sum(bool(r["inserted"]) for r in anonymous), 21)
        self.assertEqual(sum(bool(r["cleared"]) for r in anonymous), 2)

    def test_comparisons_use_only_empty_rosters_and_verified_states(self):
        summary = self.doc["summary"]
        self.assertEqual((summary["request_matches"], summary["writer_matches"]), (6, 6))
        self.assertEqual((summary["variants"], summary["variant_matches"]), (111, 0))
        self.assertEqual(summary["service_inputs"], 162)
        self.assertEqual(summary["distinct_decision_positions"], 9)
        self.assertEqual(len(self.doc["excluded_roster_positions"]), 12)
        self.assertEqual(self.doc["excluded_roster_positions"], [t["position"] for t in self.trials if t["roster"]])
        for row in self.rows:
            direct = [t for t in self.trials if not t["roster"] and t["field30"] is None
                      and audit._same(row["post"], t["before"])]
            self.assertEqual([t["trace_sha256"] for t in direct],
                             [m["trace_sha256"] for m in row["comparisons"]])
            for match in row["comparisons"]:
                self.assertEqual(match["source"], audit.services.decisions.NAME)
                self.assertEqual(match["same_owner"], row["kind"] == "writer")
                self.assertNotIn("post", match)

    def test_reversed_groups_are_not_pending_openings(self):
        pairs = [(r, m) for r in self.rows if r["kind"] == "anonymous" for m in r["comparisons"]]
        self.assertEqual([(r["group"], m["position"], m["group"]) for r, m in pairs],
                         [(1, ["trials", 59], 2), (2, ["trials", 58], 1)])
        for r, m in pairs:
            self.assertEqual(r["script"], "seimu/event/event01_1")
            self.assertEqual(m["script"], "seimu/event/event01_2")
            self.assertEqual(m["ordinal"], 4)
            self.assertEqual(m["wrong_section_openings"], [59, 60])
            self.assertNotEqual(r["section"], m["section"])

    def test_request_72_and_writer_72_are_different_inputs(self):
        req, = (r for r in self.rows if r["kind"] == "unpaired" and r["number"] == 72)
        writer, = (r for r in self.rows if r.get("flag") == 72)
        a, = req["comparisons"]
        b, = writer["comparisons"]
        self.assertEqual((a["position"], a["end_flags"]), (["trials", 34], [71]))
        self.assertEqual((b["position"], b["end_flags"]), (["trials", 35], [72]))
        self.assertFalse(writer["prefix"])
        self.assertNotEqual(req["post"], writer["before"])
        self.assertNotEqual(a["script"], b["script"])

    def test_writer_refusals_and_conflicts_stay_separate(self):
        writers = [r for r in self.rows if r["kind"] == "writer"]
        self.assertEqual([r["position"][-1] for r in writers if r["overlap"]],
                         ["29/1", "30/6", "37/0", "54/3", "69/1"])
        self.assertEqual(next(r["prefix"] for r in writers if r["flag"] == 69), [70])
        for r in writers:
            self.assertEqual(bool(r["comparisons"]), r["refusal"])
            if r["refusal"]:
                self.assertEqual(r["before"], r["post"])
            else:
                self.assertEqual(r["overlap"], [r["flag"]])
        carried, = (r for r in self.rows if r["kind"] == "carried")
        ordinary, = (r for r in self.rows if r["kind"] == "unpaired" and r["number"] == 54)
        self.assertEqual(carried["before"][0], [[5, 2549]])
        self.assertEqual(ordinary["before"][0], [])
        self.assertNotEqual(carried["post"], ordinary["post"])

    def test_reject_wrong_trial_owner_changed_state_or_added_return(self):
        writer, = (r for r in self.rows if r.get("flag") == 72)
        trial = self.trials[35]
        for change in (dict(roster=[[1, 0, 1]]), dict(field30=0), dict(ordinal=True),
                       dict(section="a"*64), dict(before=self.trials[34]["before"]), dict(post=writer["post"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._link(writer, dict(trial, **change), self.blocks, self.evidence["same_script_pairs"])
        with self.assertRaises(ValueError):
            audit._link(dict(writer, overlap=[72]), trial, self.blocks, self.evidence["same_script_pairs"])

    def test_reject_promoted_opening_and_rehashed_provenance(self):
        first, = (r for r in self.rows if r["kind"] == "anonymous" and r["group"] == 1 and r["comparisons"])
        altered = deepcopy(self.evidence["same_script_pairs"])
        for pair in altered:
            if pair["position"] == ["trials", 59]:
                pair["exact_input"] = True
        with self.assertRaises(ValueError):
            audit._link(first, self.trials[59], self.blocks, altered)
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sources"]["pending_services_sha256"], self.evidence["sha256"])
        changed = audit.report()
        changed["entries"][0]["position"] = changed["entries"][1]["position"]
        changed["sha256"] = digest({k: v for k, v in changed.items() if k != "sha256"})
        with self.assertRaises(ValueError):
            audit.verify(changed)


if __name__ == "__main__":
    unittest.main()
