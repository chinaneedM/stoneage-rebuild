from copy import deepcopy
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_interlock_damage as audit
from tools import stoneage_quest_request_routes_lab as lab


class InterlockDamageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(audit.pair, "sources", side_effect=AssertionError("private source")):
            cls.data = audit.routes.load_report()["observation"]["interlock"]
            cls.review = audit.review()

    def test_exact_coverage_and_disjoint_origins(self):
        result = audit.summary()
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertFalse(any(result["limits"].values()))
        self.assertEqual((result["main_steps"], result["histories"], result["affected"]), (4, 2, 10))
        self.assertEqual((result["faults"], result["failed_but_finished"], result["failed_reissues"],
                          result["independent_42_failures"]), (6, 4, 2, 2))
        self.assertEqual(result["same_as_clean_after"],
                         ["retry-factory", "finish-factory", "retry-insert", "finish-insert"])
        self.assertEqual(result["same_as_clean_pair"], ["finish-factory", "finish-insert"])
        result["same_as_clean_pair"].clear()
        self.assertEqual(len(audit.summary()["same_as_clean_pair"]), 2)

    def test_two_contiguous_histories_but_no_continuation_after_42_failure(self):
        good41, good42 = self.review.main[2:]
        for kind, chain, terminal in zip(("factory", "insert"), self.review.histories,
                                         self.review.failed_42, strict=True):
            first, second, retry, finish = chain
            self.assertEqual([r.fault for r in chain], [kind, kind, None, None])
            self.assertEqual([r.ordinal for r in chain], [3, 2, 2, 0])
            self.assertEqual([r.change_index for r in chain], [1] * 4)
            self.assertEqual({r.first_failure for r in chain}, {f"41-{kind}"})
            self.assertEqual([r.before for r in chain],
                             [good41.before, first.after, second.after, retry.after])
            self.assertEqual(first.after, replace(good41.after, ids=()))
            self.assertEqual(second.after, first.after)
            self.assertEqual(second.operations, (("create",),) if kind == "factory" else
                             (("create",), ("insert",)))
            self.assertEqual(retry.after, good41.after)
            self.assertEqual(retry.operations, (("create",), ("insert",)))
            self.assertEqual((finish.cleared, finish.inserted, finish.after), ((5,), (5,), good42.after))
            self.assertEqual((terminal.first_failure, terminal.before, terminal.after),
                             (f"42-{kind}", good42.before, replace(good42.after, ids=())))
            for r in (first, second, terminal):
                self.assertEqual(r.inserted, ())
                self.assertEqual(("insert",) in r.operations, kind == "insert")

    def test_matching_whole_fixture_cannot_approve_a_damaged_history(self):
        legs = lab._legs("interlock")
        for i, (leg, step) in enumerate(zip(legs, self.review.main, strict=True)):
            self.assertIs(audit.clean_step(i, step), step)
            self.assertEqual((leg.before, leg.after, leg.commit_index),
                             (step.before, step.after, step.change_index))
            with self.assertRaises(ValueError):
                audit.clean_step(i, replace(step))
        for bad in (False, True, 0.0, -1, 4):
            with self.assertRaises(ValueError):
                audit.clean_step(bad, self.review.main[0])

        def image(leg, state):
            return lab.encode_local_runtime_save(lab._fixture("interlock", state, leg.site))

        for chain, terminal in zip(self.review.histories, self.review.failed_42, strict=True):
            for index, record in ((2, chain[2]), (3, chain[3])):
                leg = legs[index]
                self.assertEqual(image(leg, record.after), image(leg, leg.after))
                self.assertEqual(image(leg, record.before) == image(leg, leg.before), index == 3)
            for record in (*chain, terminal):
                for index in range(4):
                    with self.assertRaises(ValueError):
                        audit.clean_step(index, record)
            forged = replace(chain[3], first_failure=None, tag="main-3")
            self.assertEqual(forged, self.review.main[3])
            with self.assertRaises(ValueError):
                audit.clean_step(3, forged)

    def test_all_affected_and_reference_callback_fields_are_bound(self):
        data = deepcopy(self.data)
        names = [r.tag for chain in self.review.histories for r in chain]
        names += [r.tag for r in self.review.failed_42] + ["reissue", "missing-2735"]
        rows = data["main"][:4] + [data["controls"][key] for key in names]
        self.assertEqual(len(rows), 16)
        for i, row in enumerate(rows):
            for key, old in row.items():
                with self.subTest(index=i, field=key), self.assertRaises(ValueError):
                    row[key] = ([*old, 0] if type(old) is list else
                                int(old) if type(old) is bool else "changed")
                    audit._bind(data)
                row[key] = old
        self.assertEqual(data, self.data)

    def test_lookalikes_order_and_silent_changes_rejected(self):
        for change in ("missing", "unrelated", "swap", "retry", "finish", "field17", "slot", "followup"):
            data = deepcopy(self.data)
            c = data["controls"]
            if change == "missing":
                del c["retry-insert"]
            elif change == "unrelated":
                c["retry-insert"] = c["reissue"]
            elif change == "swap":
                c["reissue-insert"] = c["reissue-factory"]
            elif change == "retry":
                c["retry-factory"]["changes"][0][1].append(["finish", 41])
            elif change == "finish":
                c["finish-insert"] = data["main"][3]
            elif change == "field17":
                c["41-factory"]["post"][4] = 21.0
            elif change == "slot":
                c["42-insert"]["inserted"] = [5]
            else:
                c["missing-2735"] = c["finish-factory"]
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._bind(data)


if __name__ == "__main__":
    unittest.main()
