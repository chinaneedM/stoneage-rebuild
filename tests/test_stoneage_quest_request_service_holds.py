from copy import deepcopy
import unittest

from tools import stoneage_quest_request_service_holds as audit


class ServiceHolds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = audit._sources()
        cls.doc = audit._join(*cls.src)
        cls.rows = cls.doc["entries"]

    def test_eight_targets_without_new_coverage(self):
        self.assertEqual(len({(r["script"],r["ordinal"],r["group"]) for r in self.rows}),8)
        self.assertEqual(self.doc["summary"], dict(groups=8,name_inputs=1,direct_condition_matches=4,
            reasons=dict(name_lookup=2,random_fallback=1,pet_service=4,earlier_pet_service=1),
            service_returns=0,added_coverage=0))
        self.assertFalse(any(r["service_return"] or r["baseline_selected"] for r in self.rows))
        self.assertFalse(any(self.doc["limits"].values()))

    def test_no_name_supplied_and_no_missing_number_repaired(self):
        first, second, fallback = self.rows[:3]
        self.assertEqual([first["ordinal"],second["ordinal"]],[0,1])
        self.assertEqual([first["last_visited"],second["last_visited"]],[0,0])
        self.assertTrue(all(r["selected"] is None for r in (first,second,fallback)))
        self.assertEqual((fallback["ordinal"],fallback["last_visited"],fallback["stop"]),(3,14,"_rand"))

    def test_earlier_call_is_already_a_direct_owner(self):
        direct = [r for r in self.rows if r["reason"]=="pet_service"]
        self.assertEqual(len(direct),4)
        self.assertTrue(all(r["selected"] == [r["ordinal"],r["group"]] for r in direct))
        other, = [r for r in self.rows if r["reason"]=="earlier_pet_service"]
        owner, = [r for r in direct if r["script"] == other["script"]]
        self.assertEqual(other["selected"],owner["selected"])
        self.assertNotEqual(other["ordinal"],owner["ordinal"])

    def test_reject_substituted_or_partial_sources(self):
        for i in range(4):
            args = list(deepcopy(self.src))
            if i == 0:
                args[0].pop()
            else:
                args[i]["unexpected"] = True
            with self.assertRaises(ValueError):
                audit._join(*args)


if __name__ == "__main__":
    unittest.main()
