"""Only repository evidence and derived rows, no native code or player files."""
from copy import deepcopy
from dataclasses import replace
import unittest

from tools import stoneage_quest_exchange_empty_tickets as audit


class EmptyTicketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = tuple(audit.exchange.catalogue().values())
        cls.report = audit.audit()
        cls.prior = audit.remaining.load_report()
        cls.current = audit.tickets.load_report()
        cls.sources = audit.tickets.source_report()
        cls.gates = audit._load(audit.GATES, audit.GATES_BLOB)
        cls.items = audit.exchange.item_sources()

    def crosswalk(self, **changes):
        data = dict(prior=self.prior, current=self.current, sources=self.sources,
                    gates=self.gates, plans=self.before, items=self.items)
        return audit._crosswalk(**dict(data, **changes))

    def test_four_empty_inputs_with_only_four_matching_bags_and_no_runtime_grants(self):
        rows = self.report["rows"]
        self.assertEqual(len(rows), 4)
        for i, row in enumerate(rows, 1):
            floor = i*1000 + 12
            self.assertEqual(row["site"]["key"], ("chatroom/chatroom.create", 2*i-2))
            self.assertEqual((row["site"]["floor"], row["site"]["x"], row["site"]["y"]), (floor, 18, 16))
            self.assertEqual(row["reference_counter"], (floor, 16, 16))
            self.assertEqual((row["level"], row["gold"], row["post"]), (1, 99, ((5, 2520+i),)))
        self.assertEqual([r["matching_input_floors"] for r in rows], [(2012, 3012, 4012), (1012,), (), ()])
        self.assertEqual(self.report["matching_bags"], 4)
        self.assertEqual(self.report["new_exchange_cases"], 0)
        self.assertFalse(any(self.report["limits"].values()))
        self.assertEqual(len(self.before), 55)
        self.assertTrue(all(p.ids for p in self.before))
        self.assertEqual(tuple(audit.exchange.catalogue().values()), self.before)

    def test_both_receipts_must_match_and_cannot_silently_substitute_a_birth_wallet(self):
        for column, value in ((1, [[1, 1]]*3), (4, 1), (7, 10_000_000), (9, [5]), (11, [6]),
                              (12, True), (12, 0), (14, [[5, 2521], [6, 2521]])):
            with self.subTest(column=column, value=value):
                first, second = deepcopy(self.prior), deepcopy(self.current)
                path = "chatroom/ticket1012"
                old = audit._one(first["windows"], path=path)["rows"][0]
                new = audit._one(second["windows"], path=path)["rows"][0][0]
                old[column] = value
                with self.assertRaisesRegex(ValueError, "different ticket windows"):
                    self.crosswalk(prior=first, current=second)
                new[column] = value
                with self.assertRaisesRegex(ValueError, "empty ticket observation drift"):
                    self.crosswalk(prior=first, current=second)

    def test_changed_own_repeat_and_creation_failures_stay_separate(self):
        for tag in ("changed", "own", "other", "factory", "insert", "zero"):
            second = deepcopy(self.current)
            rows = audit._one(second["windows"], path="chatroom/ticket1012")["rows"]
            target = next(r for r in rows if r[0][0] == tag)
            first = deepcopy(self.prior)
            if tag == "other":
                target[3] = None
            else:
                target[0][3 if tag == "zero" else -1] = "return" if tag == "zero" else [[5, 2521]]
                old = audit._one(first["windows"], path="chatroom/ticket1012")["rows"]
                old[rows.index(target)] = target[0]
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "control"):
                self.crosswalk(prior=first, current=second)

    def test_wrong_counter_duplicate_script_or_incorrect_item_rejected(self):
        for mismatch in (dict(direction=2), dict(x=16), dict(floor=1000), dict(time=1),
                         dict(key=["chatroom/chatroom.create", 2])):
            sources = deepcopy(self.sources)
            audit._one(sources["scripts"], path="chatroom/ticket1012")["site"].update(mismatch)
            with self.subTest(mismatch=mismatch), self.assertRaisesRegex(ValueError, "counter"):
                self.crosswalk(sources=sources)
        sources = deepcopy(self.sources)
        sources["scripts"].append(audit._one(sources["scripts"], path="chatroom/ticket1012"))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.crosswalk(sources=sources)
        with self.assertRaisesRegex(ValueError, "item source"):
            self.crosswalk(items={**self.items, 2521: self.items[2522]})

    def test_exact_inventory_not_subset_and_old_catalogue_kept_separate(self):
        candidates = list(self.before)
        i = next(i for i, p in enumerate(candidates) if p.ids == (2521,))
        candidates[i] = replace(candidates[i], ids=(2521, 2522))
        with self.assertRaisesRegex(ValueError, "complete single-ticket"):
            self.crosswalk(plans=candidates)
        candidates[i] = replace(candidates[i], ids=())
        with self.assertRaisesRegex(ValueError, "55-case"):
            self.crosswalk(plans=candidates)
