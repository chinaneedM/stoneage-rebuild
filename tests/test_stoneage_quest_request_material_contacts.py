"""A matching state on its own does not establish the next contact."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_material_contacts as audit


class MaterialContacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.cases = {r["case"]: r["contacts"] for r in cls.doc["samples"]}

    def test_source_positions_and_coverage(self):
        self.assertEqual(self.doc["summary"], dict(samples=132, positions=172, adjacent=40,
                         stops={"return": 148, "_rand": 20, "opening_only": 4},
                         preset_2414=42, last_visible_2414=67, opening_only_2414=2,
                         grants_2414=26, failed_2414=4, removed_2414=3, external_2414=2))
        rows = [r for seq in self.cases.values() for r in seq]
        self.assertEqual(len({(r["source"], tuple(r["position"])) for r in rows}), 172)
        self.assertEqual(set(self.doc["sources"]), {r["source"] for r in rows})
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["sha256"], self._digest(self.doc))

    def _digest(self, doc):
        return audit.digest({k: doc[k] for k in ("samples", "openings", "branches", "exchanges")})

    def test_only_observed_steps_can_continue(self):
        for rows in self.cases.values():
            self.assertIsNone(rows[-1]["next_step"])
            for i, s in enumerate(rows[:-1]):
                self.assertEqual((s["step"], s["stop"], s["next_step"]), (i, "return", i+1))
                self.assertEqual(s["post"], rows[i+1]["before"])
            if rows[-1]["stop"] == "_rand":
                self.assertEqual(rows[-1]["post"], rows[-1]["before"])
                expected = None if rows[-1]["source"] == audit.history.flags.NAME else []
                self.assertEqual(rows[-1]["replies"], expected)

    def test_common_first_contact_has_distinct_next_scripts(self):
        self.assertEqual([b["number"] for b in self.doc["branches"]], [23, 24])
        for b in self.doc["branches"]:
            n = b["number"]
            groups = [self.cases[f"{n}-25"], self.cases[f"{n}-26"], self.cases[f"origin-{n}"]]
            self.assertEqual([len(r) for r in groups], [5, 5, 10])
            self.assertEqual({r[0]["trace"] for r in groups}, {b["common_first"]})
            self.assertEqual(len({r[1]["script"] for r in groups}), 2)
            self.assertEqual([r[1]["post"][2] for r in groups], [[n], [n], []])
            self.assertEqual([s["next_script"] for s in b["after_first"]], [r[1]["script"] for r in groups])

    def test_seven_eight_keep_the_original_slot(self):
        for n in (23, 24):
            group = self.cases[f"origin-{n}"]
            self.assertTrue(all(s["held_2414"] == [[5, "grant", 0]] for s in group[:8]))
            self.assertEqual(group[3]["cleared"], [6, 7])
            self.assertEqual(group[5]["post"], [[[5, 2414], [6, 1206]], [n], [7, 8], 31, 20])
            self.assertEqual(group[6]["post"], group[5]["post"])
            self.assertEqual(group[7]["replies"], [8, 1])
            self.assertEqual(group[7]["post"], group[5]["post"])

    def test_abandon_and_retake_preserve_physical_hole(self):
        a, b = self.cases["origin-23"], self.cases["origin-24"]
        self.assertEqual(a[8]["post"], [[[5, 2414], [6, 1206]], [], [7, 8], 31, 19])
        self.assertEqual(a[9]["held_2414"], [[5, "grant", 0], [7, "grant", 9]])
        self.assertEqual(b[8]["post"], [[[6, 1206]], [], [7, 8], 31, 19])
        self.assertEqual(b[8]["removed_2414"], [[5, "grant", 0]])
        self.assertEqual(b[9]["before"][0], [[6, 1206]])
        self.assertEqual(b[9]["held_2414"], [[5, "grant", 9]])
        self.assertEqual(b[9]["post"], [[[5, 2414], [6, 1206]], [24], [7, 8], 31, 19])

    def test_two_preset_items_have_the_same_asymmetry(self):
        pair = [[5, "input", -1], [6, "input", -1]]
        a, b = self.cases["origin-23.double"][0], self.cases["origin-24.double"][0]
        self.assertEqual((a["removed_2414"], a["held_2414"]), ([], pair))
        self.assertEqual((b["removed_2414"], b["held_2414"]), (pair, []))

    def test_retry_belongs_to_fault_trial_only(self):
        for n in (23, 24):
            for fault in ("factory", "insert"):
                a, b = self.cases[f"origin-{n}.{fault}"]
                self.assertEqual((a["requested"], a["inserted"], a["held_2414"]), ([2414], [], []))
                self.assertEqual(a["before"], b["before"])
                self.assertEqual(b["held_2414"], [[5, "grant", 1]])
                first = self.cases[f"origin-{n}"][0]
                self.assertEqual(b["post"], first["post"])
                self.assertEqual(b["replies"], first["replies"])
                self.assertIs(first["decline"], True)
                self.assertIs(b["decline"], False)
                self.assertNotEqual(b["trace"], first["trace"])
                self.assertIsNone(b["next_step"])

    def test_equal_traces_keep_preload_and_fixture_change_distinct(self):
        for n in (23, 24):
            a, b = (self.cases[f"origin-{n}.{key}"][0] for key in ("already", "arrives"))
            self.assertEqual(a["trace"], b["trace"])
            self.assertEqual(a["held_2414"], [[5, "input", -1], [6, "grant", 0]])
            self.assertEqual(b["held_2414"], [[5, "replacement", 0], [6, "grant", 0]])
            self.assertEqual(b["replacement"], {"before_reply": 1, "slots": [[5, 2414]]})
            full, fills = (self.cases[f"origin-{n}.{key}"][0] for key in ("full", "fills"))
            self.assertEqual(full["trace"], fills["trace"])
            self.assertEqual([len(r["before"][0]) for r in (full, fills)], [15, 0])
            self.assertEqual(len(fills["replacement"]["slots"]), 15)

    def test_level_and_progress_matter_at_the_same_script(self):
        for n, key in ((23, 3), (24, 5)):
            low, = self.cases[f"origin-{n}.level-30"]
            msg, stop = self.cases[f"origin-{n}.message"]
            credit, = self.cases[f"credit:{key}"]
            self.assertEqual(low["before"], [[], [], [], 30, 20])
            self.assertEqual(low["stop"], "_rand")
            self.assertEqual(msg["before"], [[], [n], [], 30, 20])
            self.assertEqual(msg["replies"], [4])
            self.assertEqual(msg["changes"][0][0], 0)
            self.assertEqual(stop["stop"], "_rand")
            self.assertEqual(credit["before"], [[], [n], [], 1, 20])
            self.assertIsNone(credit["replies"])
            self.assertIsNone(credit["next_step"])
            self.assertNotEqual(msg["post"], credit["post"])

    def test_capacity_controls_separate_no_request_from_insertion_failure(self):
        for i in range(2, 8):
            base, last, full = (self.cases[f"credit:{i}"+suffix][0] for suffix in ("", ".one_free", ".full"))
            self.assertEqual([base["inserted"], last["inserted"]], [[5], [19]] if i < 6 else [[], []])
            self.assertEqual(full["requested"], [])
            self.assertEqual(full["post"][0], full["before"][0])
            if i >= 6:
                self.assertEqual(base["held_2414"], [[5, "input", -1]])

    def test_indexed_opening_has_no_invented_result(self):
        self.assertEqual([o["index"] for o in self.doc["openings"]], [7, 8, 9, 10])
        for o in self.doc["openings"]:
            w, = self.cases[f"opening:{o['index']}"]
            self.assertEqual(w["stop"], "opening_only")
            self.assertFalse({"post", "replies", "held_2414"} & w.keys())
            self.assertEqual(w["before"], o["before"])
            self.assertEqual(len(o["matching_outputs"]), 2 if o["number"] in (25, 26) else 1)
            for m in o["matching_outputs"]:
                key, i = m["at"]
                self.assertEqual(self.cases[key][i]["post"], w["before"])
                self.assertIsNone(m["next_step"])

    def test_reassertion_is_not_an_item_grant(self):
        for k, index in ((18, 7), (6, 9)):
            tag = f"flag:{k}"
            row, = self.cases[tag]
            w, = self.cases[f"opening:{index}"]
            self.assertEqual(row["before"], row["post"])
            self.assertEqual(row["before"], w["before"])
            self.assertNotEqual(row["script"], w["script"])
            self.assertEqual(row["changes"], [[0, [["take", row["before"][1][0]]]]])
            self.assertEqual(row["inserted"], [])
            o, = audit.report(opening=index)["openings"]
            self.assertEqual(o["other_inputs"], [[tag, 0]])
            self.assertEqual([m["effect"] for m in o["matching_outputs"]], ["inserted", "unchanged"])

    def test_three_independent_positions_have_two_exact_state_matches(self):
        self.assertEqual(len(self.doc["exchanges"]), 2)
        for x in self.doc["exchanges"]:
            source, = self.cases[x["credit"]]
            change, = self.cases[x["exchange"]]
            w, = self.cases[f"opening:{x['opening']}"]
            self.assertEqual(source["post"], change["before"])
            self.assertEqual(change["post"], w["before"])
            self.assertEqual(change["replies"], [4, 1])
            self.assertEqual(change["changes"][0][1][-1], ["take", -1])
            self.assertEqual((change["cleared"], change["inserted"]), ([5], [5]))
            self.assertFalse(x["continuous"])
            self.assertEqual(len({r["source"] for r in (source, change, w)}), 3)

    def test_filter_preserves_scope_and_cache_isolation(self):
        for index, groups in ((7, 4), (8, 2), (9, 4), (10, 2)):
            d = audit.report(opening=index)
            self.assertEqual(d["summary"]["samples"], groups)
            self.assertEqual(d["summary"]["adjacent"], 0)
            self.assertEqual(d["scope_sha256"], self.doc["sha256"])
            self.assertEqual(d["sha256"], self._digest(d))
            self.assertEqual(len(d["exchanges"]), int(groups == 4))
        d = audit.report(case="origin-24")
        self.assertEqual(d["summary"]["adjacent"], 9)
        d["samples"].clear()
        self.assertEqual(len(audit.report(case="origin-24")["samples"]), 1)
        for kw in (dict(case="absent"), dict(opening=10.0), dict(opening=38), dict(opening=7, case="23-25")):
            with self.assertRaises(ValueError):
                audit.report(**kw)

    def test_balance_separates_openings_and_external_changes(self):
        w = audit.report(opening=8)["summary"]
        self.assertEqual([w["preset_2414"], w["opening_only_2414"], w["last_visible_2414"]], [0, 1, 1])
        seq = audit.report(case="origin-23.arrives")["summary"]
        self.assertEqual([seq["preset_2414"], seq["external_2414"], seq["grants_2414"],
                          seq["last_visible_2414"]], [0, 1, 1, 2])
        changed = deepcopy(self.cases["origin-23"])
        changed[-1]["held_2414"].pop()
        with self.assertRaisesRegex(ValueError, "unbalanced"):
            audit._summary([dict(contacts=changed)])

    def test_reject_unrecorded_fault_bad_slot_and_continuation(self):
        row = self.cases["origin-24.factory"][0]
        with self.assertRaises(ValueError):
            audit._run("ordinary", row["before"], [deepcopy(row)])
        for key, value in (("inserted", [True]), ("inserted", [6]), ("cleared", [5]), ("requested", [True])):
            step = deepcopy(self.cases["origin-23"][0])
            step[key] = value
            with self.assertRaises(ValueError):
                audit._run("ordinary", step["before"], [step])
        stop = deepcopy(self.cases["origin-23.message"][-1])
        with self.assertRaises(ValueError):
            audit._run("ordinary", stop["before"], [stop, deepcopy(stop)])

    def test_reject_changed_replacement_time_or_invented_reply(self):
        label = "origin-24.arrives"
        drift, = deepcopy(self.cases[label])
        drift["replacement"]["before_reply"] = True
        with self.assertRaises(ValueError):
            audit._run(label, drift["before"], [drift])
        w, = deepcopy(self.cases["opening:8"])
        w["replies"] = []
        with self.assertRaises(ValueError):
            audit._run("opening:8", w["before"], [w])


if __name__ == "__main__":
    unittest.main()
