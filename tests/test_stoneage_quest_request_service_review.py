from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_service_review as audit


class IntegratedServices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = audit.scope.report()
        cls.new = audit.decisions.report()
        cls.controls = audit.variants.collect()[1]
        cls.doc = audit._join(cls.base,cls.new,cls.controls)
        cls.rows = cls.doc["entries"]
        cls.index = {(r["script"],r["ordinal"]):r for r in cls.rows}

    def test_partition_and_no_write(self):
        self.assertEqual(len(self.rows),len(self.index))
        self.assertEqual(Counter(r["source"] for r in self.rows),dict(scope=17,decisions=59))
        summary = self.doc["summary"]
        self.assertEqual((summary["sections"],summary["selected_groups"],summary["declared_call_sections"]),
                         (76,116,65))
        self.assertEqual(summary["section_boundaries"],dict(random_call=39,pet_call=21,clear_call=5,
                         roster_check=9,name_lookup=1,malformed=1))
        self.assertEqual(summary["group_boundaries"],dict(random_call=76,pet_call=21,clear_call=7,roster_check=12))
        self.assertEqual(summary["verified_service_returns"],0)
        self.assertFalse(any(r["service_return"] or r["write_allowed"] for r in self.rows))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_six_prior_random_sections_and_four_joint_terminals_only_once(self):
        previous = [r for r in self.rows if r["prior"] == "after_debit"]
        self.assertEqual(len(previous),6)
        self.assertTrue(all(r["source"] == "scope" and r["observed_call"] == "GetRandItem"
                            and len(r["groups"]) == 7 for r in previous))
        self.assertEqual(sum(g["inputs"] for r in previous for g in r["groups"]),84)
        joint = [r for r in self.rows if len(r["declared"]) == 2]
        self.assertEqual(len(joint),4)
        self.assertTrue(all(r["observed_call"] == "GetPet" and r["unobserved"] == ["GetRandItem"]
                            and r["groups"][0]["debit"] is None for r in joint))
        self.assertEqual(self.index["jaruga/event/oev_ed1",0]["also_selected_from"],[1,1])
        self.assertNotIn(("jaruga/event/oev_ed1",1),self.index)

    def test_exact_inputs_bind_two_confirmations_without_rewriting_history(self):
        mail, other = (self.index[k] for k in (audit.MAIL,audit.OTHER))
        for r in (mail,other):
            self.assertEqual(r["stop"],audit.decisions.RANDOM)
            self.assertEqual(r["groups"],[dict(group=1,inputs=2 if r is mail else 1,debit="not_entered")])
        self.assertEqual(mail["comparison"]["before"],[[],[],[37],50,20])
        self.assertEqual(mail["comparison"]["alternate_confirmed"],[[[5,2697]],[38],[37],50,20])
        self.assertEqual(other["comparison"]["before"],[[],[21],[20],1,20])
        self.assertIsNone(other["comparison"]["prior_ordinal"])
        self.assertIsNone(self.base["unassigned"][0]["ordinal"])

    def test_controls_add_106_ordered_inputs_and_no_groups(self):
        summary = self.doc["summary"]
        self.assertEqual((summary["decision_inputs"],summary["repeated_controls"]),(169,5))
        groups = [g for r in self.rows if r["source"]=="decisions" for g in r["groups"]]
        self.assertEqual((len(groups),sum(g["inputs"] for g in groups)),(63,169))
        self.assertEqual(Counter(g["inputs"] for g in groups),{1:31,2:5,4:26,24:1})
        changed = deepcopy(self.controls)
        changed[-1]["before"][1] = []
        for rows in (self.controls[:-1],self.controls*2,changed):
            with self.assertRaises(ValueError):
                audit._join(self.base,self.new,rows)

    def test_team_and_name_guards_do_not_imply_grants(self):
        team = [r for r in self.rows if r["stop"] == audit.decisions.TEAM]
        self.assertEqual(len(team),9)
        self.assertEqual(sum(len(r["groups"]) for r in team),12)
        self.assertTrue(all(r["observed_call"] is None and r["declared"] == r["unobserved"] for r in team))
        self.assertEqual(self.index["jaruga/event/kikukuev",0]["stop"],audit.NAME_LOOKUP)
        self.assertEqual(self.index["sainasu/event/genou_2",0]["boundary"],"malformed")
        self.assertEqual(sum(not r["groups"] for r in self.rows),2)
        self.assertEqual(self.doc["summary"]["accept_group_debits"],
                         dict(slot_cleared=68,returned_without_clear=5,not_entered=32))

    def test_pet_calls_cannot_change_source_or_effect_before_grouping(self):
        index = {(r["script"], r["ordinal"]): r for r in self.base["entries"]}
        rows = self.new["entries"]
        positions = [i for i, r in enumerate(rows) if r["stop"] == audit.decisions.PET]
        self.assertEqual(len(positions), 17)
        for i in positions:
            original = rows[i]
            cancel, confirm = deepcopy(original), deepcopy(original)
            next(scan for scan in cancel["scans"] if scan[0] == 8)[2] = {"EventDelItem": [1]}
            confirm["scans"][-2][1] = []
            for altered in (cancel, confirm, dict(original, award=1), dict(original, service_return=True),
                            dict(original, reads_sha256="0"*64), dict(original, source="other"),
                            dict(original, before=rows[0]["before"])):
                changed = rows.copy()
                changed[i] = altered
                with self.subTest(position=i), self.assertRaises(ValueError):
                    audit._decisions(index, changed)

    def test_equal_traces_at_five_distinct_sites_do_not_allow_reordering(self):
        index = {(r["script"], r["ordinal"]): r for r in self.base["entries"]}
        rows = self.new["entries"]
        self.assertEqual(len({r["section"] for r in rows[13:18]}), 5)
        self.assertEqual(len({audit.digest([r["before"], r["scans"], r["reads_sha256"]])
                              for r in rows[13:18]}), 1)
        for first in range(13, 18):
            for second in range(first+1, 18):
                changed = rows.copy()
                changed[first], changed[second] = changed[second], changed[first]
                with self.subTest(first=first, second=second), self.assertRaises(ValueError):
                    audit._decisions(index, changed)
        with self.assertRaises(ValueError):
            audit._decisions(index, rows[:-1])

    def test_unchanged_entries_cannot_hide_a_claimed_return_in_metadata(self):
        for which, count in (("scope", "verified_service_returns"), ("decisions", "verified_returns")):
            doc = self.base if which == "scope" else self.new
            for changed in (dict(doc, service_return=True),
                            dict(doc, summary={**doc["summary"], count: 1}),
                            dict(doc, limits=dict(doc["limits"], service_return=True))):
                prior = changed if which == "scope" else self.base
                current = changed if which == "decisions" else self.new
                with self.subTest(which=which), self.assertRaises(ValueError):
                    audit._join(prior, current, self.controls)

    def test_reject_cross_section_replay_or_prior_group_as_new(self):
        entries = self.new["entries"]
        for delta in (dict(section=""),dict(group=True),dict(ordinal=False),
                      dict(script="jaruga/event/oev_ed1",ordinal=2,section=self.index["jaruga/event/oev_ed1",2]["section"])):
            with self.assertRaises(ValueError):
                audit._join(self.base, dict(self.new, entries=[dict(entries[0],**delta),*entries[1:]]),self.controls)
        for changed in (entries[:-1],entries+entries[:1]):
            with self.assertRaises(ValueError):
                audit._join(self.base,dict(self.new,entries=changed),self.controls)

    def test_reject_forged_result_and_input_substitution(self):
        for key, field in ((audit.MAIL,"before"), (audit.OTHER,"post"), (audit.MAIL,"selection")):
            changed = deepcopy(self.new)
            trial, = [r for r in changed["entries"] if (r["script"],r["ordinal"]) == key]
            if field == "selection":
                trial["scans"][-1][2]["ExChangeManEventCheck"][-1] = 2
            else:
                trial[field] = [[],[],[37],51,20]
            with self.assertRaises(ValueError):
                audit._join(self.base,changed,self.controls)
        altered = deepcopy(self.base)
        altered["unassigned"][0]["ordinal"] = 1
        with self.assertRaises(ValueError):
            audit._join(altered,self.new,self.controls)


if __name__ == "__main__":
    unittest.main()
