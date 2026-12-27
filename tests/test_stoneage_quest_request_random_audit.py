"""Protect declaration, group and input denominators independently."""
import unittest
from copy import deepcopy
import json

from tools import stoneage_quest_request_random_audit as audit


class RandomSourceJoinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()

    def test_reached_and_held_are_disjoint(self):
        summary = self.doc["summary"]
        self.assertEqual(summary["reached"], dict(sections=39, groups=76, inputs=226, observations=232,
                                                  fields=847, ids=618, repeats=228, empty=1))
        self.assertEqual(summary["held"], dict(sections=11, groups=0, inputs=0, observations=0,
                                               fields=113, ids=100, repeats=13, empty=0))
        self.assertEqual(summary["earlier_stops"], dict(roster_check=5, name_lookup=1, malformed=1, pet_call=4))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_denominators_and_omitted_quantities(self):
        rows = self.doc["summary"]["by_debit"]
        self.assertEqual({form: (r["sections"], r["groups"], r["inputs"]) for form, r in rows.items()},
                         {"omitted": (31, 68, 188), "explicit": (5, 5, 32), "absent": (3, 3, 6)})
        empty, = [r for r in self.doc["entries"] if r["empty"]]
        self.assertEqual((empty["script"], empty["ordinal"], empty["empty"], empty["boundary"]),
                         ("quiz/equiz_03", 0, [2], "random_call"))

    def test_reject_declared_only_and_misbound_operands(self):
        arg = audit.operands.by_section()["quiz/equiz_03", 0]
        source = audit.debit.by_section()[arg["script"], arg["ordinal"]]
        row = next(r for r in audit.inputs.cases().values()
                   if r["section"] == arg["section"] and r["script"] == arg["script"])
        ref = dict(arg, service_return=False, write_allowed=False, observed_call="GetRandItem",
                   boundary="random_call", groups=[dict(group=row["group"], debit="slot_cleared")],
                   stop=row["stop"])
        self.assertEqual(audit._entry(ref, arg, source, [row])["inputs"], 1)
        for declaration, debit, cases in ((dict(arg, section="bad"), source, [row]),
                                          (arg, dict(source, ordinal=1), [row]),
                                          (arg, source, []), (arg, source, [dict(row, cleared=[])]),
                                          (arg, dict(source, terms=[[999999, None]]), [row])):
            with self.assertRaises(ValueError):
                audit._entry(ref, declaration, debit, cases)

    def test_random_prefix_cannot_drop_a_result_or_forge_a_debit(self):
        rows = audit.inputs.service.report()["entries"]
        baseline = [r for r in rows if r["stop"] == audit.inputs.service.RANDOM]
        variants = [json.loads(raw) for _, raw in audit.inputs.variants._plans().values()]
        self.assertEqual((len(baseline), len(variants)), (34, 111))
        for row in baseline + variants:
            for field, value in (("post", row["before"]), ("award", True), ("reads_sha256", "0"*64)):
                with self.subTest(script=row["script"], field=field), self.assertRaises(ValueError):
                    audit.inputs._prefix(dict(row, **{field:value}))
        source = rows[28]
        for phase, col, value in ((-2, 1, []), (-1, 0, True), (-1, 2, dict(source["scans"][-1][2], EventDelItem=[1]))):
            changed = deepcopy(source)
            changed["scans"][phase][col] = value
            with self.assertRaises(ValueError):
                audit.inputs._prefix(changed)
        with self.assertRaises(ValueError):
            audit.inputs._prefix(source, carried="normal")

    def test_identical_histories_keep_distinct_origins(self):
        rows = audit.inputs.cases().values()
        source = [r for r in rows if r["kind"] == "carried" and r["control"] != "normal"]
        self.assertEqual(len(source), 2)
        a, b = source
        self.assertEqual(audit.inputs.identity(a), audit.inputs.identity(b))
        self.assertEqual(a["observation_sha256"], b["observation_sha256"])
        self.assertNotEqual(a["history_sha256"], b["history_sha256"])
