from collections import Counter
from copy import deepcopy
from unittest import TestCase

from tools import stoneage_quest_message_effect_evidence as audit


class MessageEffects(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=audit.report()
        cls.rows=cls.doc["entries"]

    def family(self,name):
        return [r for r in self.rows if r["family"]==name]

    def test_disjoint_sources_and_preserved_exceptions(self):
        self.assertEqual(len({audit._key(r) for r in self.rows}),147)
        self.assertEqual(self.doc["targets"],"28f5079cbd4c1b82985807dc755ad0cf1d2f126982568d5301fa99f8c5283fce")
        holds=self.doc["exceptions"]
        self.assertTrue(all(r["group"] is None for r in holds))
        self.assertEqual(Counter(r["status"] for r in holds),
                         dict(malformed_preserved=4,before_clock_conversion=1))
        self.assertEqual(self.doc["summary"]["outcomes"]["special"],
                         dict(message_window=17,selection_without_window=1,earlier_accept=1))
        for name,total in (("special",24),("flags",107),("credit",31),("debit",62)):
            records=[r for r in self.rows+holds if r["family"]==name]
            self.assertEqual(sorted(i for r in records for i in r["offsets"]),list(range(total)))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_silent_activation_and_reassertion(self):
        rows=self.family("flags")
        self.assertEqual(Counter(r["status"] for r in rows),dict(reasserted=33,activated=1,missing_number=1))
        self.assertEqual(sum(r.get("silent",False) for r in rows),6)
        self.assertTrue(next(r["silent"] for r in rows if r["status"]=="activated"))
        self.assertEqual(Counter(r["chosen"] for r in rows),{"base":31,"item":2,"ended22":1,None:1})
        self.assertEqual(sum(r["cases"] for r in rows),107)

    def test_capacity_and_preloaded_ownership(self):
        rows=self.family("credit")
        self.assertEqual(Counter(tuple(r["slots"]) for r in rows),{(1,1,0):28,(2,0,0):1,(0,0,0):2})
        changed=[r for r in rows if r["chosen"]=="preloaded"]
        self.assertEqual(len(changed),2)
        self.assertTrue(all(r["redirected_slots"]==[1,1,0] for r in changed))
        self.assertEqual(sum(r["slots"][0] for r in rows),30)

    def test_retain_inputs_and_unknown_callbacks(self):
        rows=self.family("debit")
        self.assertEqual(Counter(r["status"] for r in rows),
                         dict(removed=3,removed_and_inserted=48,reasserted=5,retained_and_inserted=2,service=4))
        self.assertEqual(sum(r["chosen"]=="keyword" for r in rows),48)
        for r in rows:
            if r["status"]=="service":
                self.assertIsNone(r["removed"])
                self.assertIsNone(r["inserted"])
            if r["status"]=="retained_and_inserted":
                self.assertEqual((r["removed"],r["inserted"]),(0,1))

    def test_do_not_attribute_a_redirect_to_its_target(self):
        trial=deepcopy(next(r for r in audit.credits.load_report()["entries"] if r["preloaded"]))
        del_target=deepcopy(trial)
        del_target["preloaded"]=None
        with self.assertRaisesRegex(ValueError,"wrong preloaded"):
            audit._credit(del_target)
        trial["preloaded"]["selected"]=trial["selected"]
        with self.assertRaisesRegex(ValueError,"different credit"):
            audit._credit(trial)

    def test_unknown_count_must_not_be_zero(self):
        trial=deepcopy(next(r for r in audit.debits.report()["entries"] if r["result"]=="service"))
        trial["baseline"]["inserted"]=0
        with self.assertRaisesRegex(ValueError,"unknown callback"):
            audit._debit(trial)

    def test_reject_duplicates_and_wrong_sections(self):
        trial=audit.special.report()["entries"][0]
        k=audit._key(trial)
        target={k:("special",trial["section"],"no_item_operation")}
        args=(target,{}) if k[2] is not None else ({},target)
        with self.assertRaisesRegex(ValueError,"duplicate effect"):
            audit._bind(*args,dict(special=[trial,trial]))
        with self.assertRaisesRegex(ValueError,"wrong family"):
            audit._bind(*args,dict(special=[dict(trial,section="other")]))
