"""Keep independent ACCEPT scans, roster contrasts and actual replies separate."""
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_redirect_accepts as audit


class RedirectAccepts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.rows = {r["index"]: r for r in cls.doc["entries"]}
        cls.first = audit.conditions.load_report()
        cls.minus = audit.offers.collect()
        cls.refs = audit.conditions.request_index()["requests"]
        cls.groups = audit.conditions._resolve(cls.refs, cls.first["supplements"])
        cls.blocks = {(b["script_path"], b["script_block_ordinal"]): b
                      for b in audit.frozen_catalogue()["source_event_blocks"]}

    def test_absolute_positions_and_unchanged_inputs(self):
        self.assertEqual(self.doc["summary"], dict(
            redirects=7, sections=5, targets=5, opening_traces=5, early_changes=0,
            status=dict(opening=3, control=2, different_input=2), same_input=5, missing_indices=[6, 17]))
        self.assertEqual(self.doc["sha256"], audit.digest(self.doc["entries"]))
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(list(self.rows), [6, 7, 8, 17, 28, 192, 295])
        cases = list(audit.conditions._cases(self.groups))
        for i, r in self.rows.items():
            key, group, inv, state, bits = cases[i]
            self.assertEqual((key, group, inv, bits), (f'{r["script"]}#{r["ordinal"]}', 1, r["inverted"], 0))
            self.assertEqual(self.groups[key][group-1][inv-1], r["term"])
            self.assertEqual(audit._post(state), r["before"])
            self.assertEqual(r["position"], ["observations", i])
            self.assertEqual((r["source"], r["blob"]), (audit.conditions.NAME, audit.conditions.BLOB))
            raw = self.first["observations"][i]
            self.assertEqual(raw, [r["selected"], "return", r["header"], False, None])
            self.assertEqual(audit.digest(raw), r["trace"])
            self.assertEqual(r["selected_number"], -1)
            self.assertFalse({"replies", "post", "changes"} & r.keys())

    def test_parallel_vector_and_scan_offsets(self):
        pairs = [(34, 34), (34, 34), (34, 34), (59, 59), (65, 65), (286, 291), (410, 416)]
        for r, (i, j) in zip(self.rows.values(), pairs, strict=True):
            s = r["standard"]
            self.assertEqual((s["input_position"], s["position"]), (["inputs", i], ["scans", j]))
            self.assertEqual(s["section"], r["selected_section"])
            self.assertEqual((s["selected"], s["physical_selected"]), (r["selected"], r["selected"]))
            ids, now, end, level = self.minus["inputs"][i]
            self.assertEqual(s["before"], [[list(k) for k in enumerate(ids, 5)], now, end, level, 20])
            raw = self.minus["scans"][j]
            self.assertEqual(s["trace"], audit.digest(raw))
            self.assertEqual(([raw[0][-1], raw[1]], raw[2]), (r["selected"], r["header"]))
            self.assertEqual(s["same_input"], r["before"] == s["before"])
        self.assertEqual(self.minus["scans"][416][0], [1, 2, 4, 5, 6, 7])

    def test_equal_trace_does_not_join_the_three_mail_inputs(self):
        mail = [self.rows[k] for k in (6, 7, 8)]
        self.assertEqual(len({r["trace"] for r in mail}), 1)
        self.assertEqual(len({audit.digest(r["before"]) for r in mail}), 3)
        self.assertEqual([r["inverted"] for r in mail], [1, 2, 3])
        self.assertEqual(self.doc["baseline_control"]["before"], [[], [], [], 40, 20])
        self.assertEqual(mail[0]["standard"]["differences"], ["slots", "level"])
        self.assertIsNone(mail[0]["control"])
        for r, key, slot in ((mail[1], "low_38", 6), (mail[2], "no_letter", 5)):
            c = r["control"]
            self.assertEqual(c["position"], ["observations", "controls", key])
            self.assertEqual(c["before"], r["before"])
            self.assertEqual(c["changes"], [[2, [["create"], ["insert"]]]])
            self.assertEqual(c["post"], [[*r["before"][0], [slot, 2697]], *r["before"][1:]])
        self.assertEqual(self.rows[17]["standard"]["differences"], ["end", "level"])
        self.assertEqual(self.rows[17]["before"], [[[5, 2786]], [], [4], 30, 20])
        self.assertIsNone(self.rows[17]["control"])

    def test_reject_same_section_other_group_and_false_physical_position(self):
        r = self.rows[28]
        self.assertEqual(r["selected"], [6, 2])
        self.assertEqual([(v["group"], v["selected"]) for v in r["siblings"]], [(1, [6, 1]), (3, [6, 1])])
        for other in [*r["siblings"], dict(r["standard"], physical_selected=[6, 1]),
                      dict(r["standard"], keyword=True), dict(r["standard"], script=self.rows[17]["script"])]:
            with self.assertRaises(ValueError):
                audit._compare(r, other)
        doc = deepcopy(self.minus)
        doc["scans"][291] = doc["scans"][286]
        with self.assertRaises(ValueError):
            audit._standards(audit.offers._targets(), doc)

    def test_short_roster_is_a_distinct_trial(self):
        r = self.rows[295]
        short = r["roster_control"]
        self.assertEqual(short["position"], ["entries", 74, "short"])
        self.assertEqual((short["before"], short["header"], short["selected"]),
                         (r["before"], r["header"], r["selected"]))
        self.assertEqual(short["roster"], [[291, 0, 25]])
        self.assertFalse(short["same_input"])
        teams = deepcopy(audit.roster.load_report())
        teams["entries"][74]["roster"].pop()
        with self.assertRaises(ValueError):
            audit._roster_control(r, teams)

    def test_reject_early_effect_wrong_group_and_substituted_reply(self):
        for field, replacement in ((0, [2, True]), (3, 0), (4, self.first["observations"][39][4])):
            doc = deepcopy(self.first)
            doc["observations"][7][field] = replacement
            with self.assertRaises(ValueError):
                list(audit._redirects(self.refs, self.groups, doc, self.blocks))
        doc = deepcopy(audit.mail.load_report())
        data = doc["observations"]["controls"]
        data["low_38"] = data["no_letter"]
        with self.assertRaises(ValueError):
            audit._controls(doc)
        changed = audit.report()
        changed["entries"][0]["standard"]["before"].clear()
        self.assertEqual(audit.report(), self.doc)


if __name__ == "__main__":
    unittest.main()
