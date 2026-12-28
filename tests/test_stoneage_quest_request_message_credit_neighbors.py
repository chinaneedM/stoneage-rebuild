"""Check independent opening, flag and Poru addresses against all credit trials."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_message_credit_neighbors as audit


class MessageCreditNeighbors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = cls.doc["entries"]

    def test_all_credit_positions_and_separate_counts(self):
        self.assertEqual(self.doc["sha256"], audit.digest(self.rows))
        self.assertEqual(self.doc["sha256"], "5d439fdd99bebd07e590ae7e58eab28871cfc9d0bb21db463aee21bd3cd2981f")
        self.assertEqual(self.doc["summary"], dict(
            comparisons=822, flag_grants=6, flag_inputs=dict(roster=3, same=1, slots=2), flag_links=8,
            opening_traces=3, poru_comparisons=59, poru_different_flags=1, poru_replies=[4, 1],
            poru_same_inputs=2, positions=100, post_to_opening=12, without_match=86,
            rejections=dict(different_roster=2, reordered_input=1, reordered_return=1)))
        self.assertEqual(self.doc["same_script_addresses"], dict(alternate=26, flag=52, ordinary=95, poru=18))
        self.assertFalse(any(self.doc["limits"].values()))
        for r, old in zip(self.rows, audit.effects.report()["entries"], strict=True):
            self.assertEqual({k: r[k] for k in old}, old)
            self.assertNotIn("replies", r)
        self.assertEqual(audit.report(index=64), self.rows[64])
        for index in (True, -1, 100):
            with self.assertRaises(ValueError):
                audit.report(index=index)

    def test_original_addresses_and_patterns(self):
        archives = {}
        seen = set()
        for r in self.rows:
            for w in r["flags"] + r["openings"] + r["rejections"] + r["poru"]:
                self.assertEqual(w["script"], r["script"])
                source = w["source"]
                if source not in archives:
                    archives[source] = audit._load(source, w["blob"])
                raw = archives[source]
                if w["position"][0] == "indices":
                    self.assertEqual(w["pattern_position"], ["patterns", raw["indices"][w["position"][1]]])
                for part in w.get("pattern_position", w["position"]):
                    raw = raw[part]
                self.assertEqual(audit.digest(raw), w["trace"])
                seen.add((source, tuple(w["position"])))
        self.assertEqual(len(seen), 6+12+4+18)

    def test_flag_selection_and_retained_party(self):
        main = [r for r in self.rows if r["flags"] and r["status"] == "selected"]
        self.assertEqual([r["index"] for r in main], [67, 82, 85, 88])
        self.assertEqual([w["position"][1] for r in main for w in r["flags"]], [82, 88, 94, 100, 103, 106])
        for r in main[:3]:
            w, = r["flags"]
            self.assertEqual(w["roster_reads"], 0)
            self.assertTrue(w["roster"])
            self.assertEqual(w["differences"], ["roster"])
            self.assertFalse(w["same_input"])
            self.assertEqual(w["early_change"][-1], r["post"])
            self.assertEqual(w["selected_section"], r["selected_section"])
            self.assertNotEqual(w["target_section"], r["section"])
        for i in (70, 76):
            self.assertEqual(self.rows[i]["flags"], self.rows[67]["flags"])
            self.assertEqual(self.rows[i]["status"], "redirected")
        a, b, c = self.rows[88]["flags"]
        self.assertEqual([a["before"][0], b["before"][0]], [[[5, 18551]], [[5, 18552]]])
        self.assertEqual([x["early_change"][3] for x in (a, b, c)], [[6], [6], [5]])
        self.assertEqual([x["same_input"] for x in (a, b, c)], [False, False, True])
        self.assertEqual(c["early_change"][-1], self.rows[88]["post"])

    def test_distinct_openings_even_when_patterns_agree(self):
        observations = [r for r in self.rows if r["openings"]]
        self.assertEqual([r["index"] for r in observations], [24, 27, 30, 33, 36, 39, 42, 45, 82, 85, 88, 97])
        self.assertEqual([r["openings"][0]["position"][1] for r in observations],
                         [92, 93, 94, 95, 97, 98, 99, 100, 697, 699, 701, 756])
        for r in observations:
            w, = r["openings"]
            self.assertEqual(w["before"], r["post"])
            self.assertNotEqual(w["selected_section"], r["selected_section"])
            self.assertIsNone(w["early_change"])
        self.assertEqual(self.rows[24]["openings"][0]["trace"], self.rows[27]["openings"][0]["trace"])
        with self.assertRaises(ValueError):
            audit._calls(self.rows[24], self.rows[27]["openings"])

    def test_reordered_input_and_reordered_result(self):
        earlier, = self.rows[73]["rejections"]
        later, = self.rows[79]["rejections"]
        self.assertEqual(earlier["position"], ["indices", 694])
        self.assertEqual(earlier["early_change"][-1][0], [[5, 18554], [6, 18556]])
        self.assertEqual(self.rows[73]["post"][0], [[5, 18556], [6, 18554]])
        self.assertEqual(later["position"], ["indices", 45])
        self.assertEqual(later["before"][0], [[5, 18554], [6, 18555], [7, 18556]])
        self.assertEqual(self.rows[79]["post"][0], [[5, 18556], [6, 18554], [7, 18555]])
        for w in self.rows[91]["rejections"]:
            self.assertEqual(w["before"], self.rows[91]["before"])
            self.assertNotEqual(w["roster"], self.rows[91]["roster"])
            self.assertEqual(w["reason"], "different_roster")

    def test_poru_refusal_and_independent_replies(self):
        matches = [(r["index"], w) for r in self.rows for w in r["poru"] if w["same_input"]]
        self.assertEqual([i for i, _ in matches], [63, 64])
        for (i, w), tag in zip(matches, ("refill", "last_slot"), strict=True):
            self.assertEqual(w["position"], ["observations", "63", "controls", tag])
            self.assertEqual(w["observation"]["post"], self.rows[i]["post"])
            self.assertEqual(w["observation"]["replies"], [4] if i == 63 else [1])
        offer, = [w for w in self.rows[63]["poru"] if w["position"][-1] == "offer"]
        self.assertEqual(offer["selected_type"], "ACCEPT")
        self.assertIsNone(offer["observation"]["declined_header"])
        self.assertNotIn("replies", offer["observation"])
        titan = {w["position"][-1]: w for w in self.rows[88]["poru"]}
        self.assertEqual(titan["refill"]["differences"], ["now", "end"])
        self.assertFalse(titan["refill"]["same_input"])
        self.assertTrue(titan["independent"]["observation"]["decline"])
        self.assertEqual(titan["independent"]["selected_type"], "ACCEPT")
        self.assertFalse(titan["repeat"]["same_selection"])

    def test_reject_changed_grant_or_confirmation(self):
        w = deepcopy(self.rows[88]["flags"][0])
        w["early_change"][3] = [5]
        with self.assertRaises(ValueError):
            audit._flag(self.rows[88], w)
        w = deepcopy(next(w for w in self.rows[64]["poru"] if w["same_input"]))
        w["observation"]["replies"] = [True]
        with self.assertRaises(ValueError):
            audit._poru_compare(self.rows[64], w)
        control = deepcopy(self.rows[24]["openings"][0])
        control["roster"] = [[720, 29]]
        with self.assertRaises(ValueError):
            audit._calls(self.rows[24], [control])
