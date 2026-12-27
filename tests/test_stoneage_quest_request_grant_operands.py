"""Cross-check static direct-grant syntax and reject plausible but altered receipts."""
from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_intermediate as middle
from tools import stoneage_quest_request_opening_outcomes as opening


class GrantOperands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = grants.report()
        cls.rows = {(r["script"], r["ordinal"]): r for r in cls.doc["grants"]}
        cls.world = grants._load(grants.NAME, grants.BLOB)
        cls.blocks = {(b["script_path"], b["source_type_line"]): b
                      for b in grants.frozen_catalogue()["source_event_blocks"]}

    def test_transfer_scope_and_quantities(self):
        self.assertFalse(any(self.doc["limits"].values()))
        self.assertEqual(self.doc["summary"], dict(
            operations=dict(GetItem=532, GetRandItem=55, DelItem=659),
            exchange_operations=dict(GetItem=420, GetRandItem=50, DelItem=442),
            roles=dict(REQUEST=47, MESSAGE=78, ACCEPT=295),
            direct=420, terms=434, items=222, multiple=9, shifted_context=125, omitted=287, above_one=24,
            unsorted=3))
        self.assertEqual(Counter(q for r in self.rows.values() for _, q in r["terms"]),
                         {None: 287, 1: 123, 2: 10, 3: 6, 4: 6, 5: 1, 15: 1})
        self.assertEqual(len({r["script"] for r in self.rows.values()}), 207)
        self.assertEqual(len({tuple(map(tuple, r["terms"])) for r in self.rows.values()}), 233)

    def test_type_line_not_context_ordinal_resolves_each_section(self):
        mistakes = Counter()
        for key, row in self.rows.items():
            i, j = row["position"]
            f = self.world["files"][i]
            op = f[6][j]
            self.assertEqual((op[0], op[1], op[3], op[4]), (row["line"], "GetItem", row["line_sha256"], row["context"]))
            block = grants._join(self.blocks, f, op[0], op[4])
            self.assertEqual((block["script_path"], block["script_block_ordinal"]), key)
            self.assertEqual(block[grants.random.SECTION], row["section"])
            if op[4] != key[1]:
                wrong = self.rows.get((f[0], op[4]))
                ids = sorted(i for i, _ in row["terms"])
                if wrong is None:
                    mistakes["absent"] += 1
                elif ids == sorted(i for i, _ in wrong["terms"]):
                    mistakes["same"] += 1
                else:
                    mistakes["different"] += 1
        self.assertEqual(mistakes, dict(absent=99, same=6, different=20))

    def test_changed_line_positions_and_nested_types(self):
        row = self.rows["giiru/event/giruev2_2", 3]
        i, j = row["position"]
        f = deepcopy(self.world["files"][i])
        line, _, raw, _, ctx, slots = f[6][j]
        self.assertEqual((ctx, line, row["terms"]), (0, 32, [[2535, None]]))
        for invalid in (False, 1, 999):
            with self.assertRaises(ValueError):
                grants._join(self.blocks, f, line, invalid)
        f[2] = "0" * 64
        with self.assertRaises(ValueError):
            grants._join(self.blocks, f, line, ctx)
        for k, v in ((0, True), (3, 2535.0), (4, 1)):
            altered = deepcopy(slots)
            altered[0][2][0][k] = v
            with self.assertRaises(ValueError):
                grants._components(raw, altered)

    def test_order_omitted_and_explicit_quantity(self):
        key = ("sainasu/event/nevent01_1", 0)
        row = self.rows[key]
        self.assertEqual(row["terms"], [[2437, None], [11872, 2], [11863, None]])
        sequence = [2437, 11872, 11872, 11863]
        grants.check_requests(key, row["section"], sequence)
        for altered in (sorted(sequence), sequence[:-1], sequence + [11863], [2437, 11872, 11863]):
            with self.assertRaises(ValueError):
                grants.check_requests(key, row["section"], altered)
        for changed in ((key[0], False), (key[0], 1), ("unknown", 0)):
            with self.assertRaises(ValueError):
                grants.check_requests(changed, row["section"], sequence)

    def test_compare_only_issued_items_and_preserve_unresolved_lines(self):
        for code, count in ((2533, 1), (2534, 1), (2766, 2), (2767, 1)):
            finding = grants.report(item=code)
            self.assertEqual(finding["operations"], dict(DelItem=count))
            self.assertFalse(finding["grants"])
        visits = grants.report(item=2766)["uses"]
        self.assertEqual([(v["position"][0], v["line"]) for v in visits], [(274, 15), (275, 15)])
        incomplete = [1, "1991*", "INCOMPLETE_QUANTITY", 1991, None]
        self.assertEqual(grants._components("1991*", [[1, "1991*", [incomplete]]]),
                         [[1991, None, "INCOMPLETE_QUANTITY"]])
        self.assertEqual(grants._components("EVDEL", [[1, "EVDEL", [[1, "EVDEL", "SYMBOLIC_OR_UNRESOLVED", None, None]]]]),
                         [[None, None, "SYMBOLIC_OR_UNRESOLVED"]])
        for item in (True, 2533.0, -5, 987654):
            with self.assertRaises(ValueError):
                grants.report(item=item)

    def test_full_membership_and_quantity_check_for_intermediate_returns(self):
        data = middle.report()["entries"]
        affected = 0
        for e in data:
            for witness in e["witnesses"]:
                if witness["outcome"] == "declined":
                    continue
                grants.check_requests(e["key"], e["section"], witness["requested"])
                affected += 1
        self.assertEqual(affected, 93)
        entry, = [r for r in data if r["number"] == 27]
        before = next(w["before"] for w in entry["witnesses"] if w["cleared"])
        row = deepcopy(middle.split.load_report()["observations"]["exchange_both"][1])
        self.assertEqual(middle._compare(entry, before, row)["requested"], [2535])
        row["requested"].append(2535)
        row["inserted"].append(7)
        row["post"][0].append([7, 2535])
        row["changes"][0][1].extend([["create"], ["insert"]])
        with self.assertRaisesRegex(ValueError, "grant order or quantity"):
            middle._compare(entry, before, row)

    def test_mismatched_grant_with_consistent_bag_cannot_pass_confirmation(self):
        entry = opening.report()["entries"][48]
        row = deepcopy(opening.branches.load_report()["observations"]["2"]["routes"]["2"][1])
        self.assertEqual(opening._outcome(entry, row), "inserted")
        moved = deepcopy(row)
        occupied = dict(moved["post"][0])
        source, = moved["inserted"]
        destination = next(k for k in range(19, 4, -1) if k not in occupied)
        occupied[destination] = occupied.pop(source)
        moved["inserted"] = [destination]
        moved["post"][0] = [list(kv) for kv in sorted(occupied.items())]
        with self.assertRaisesRegex(ValueError, "invalid grant slot"):
            opening._outcome(entry, moved)
        row["requested"] = [2535]
        slot, = row["inserted"]
        for pair in row["post"][0]:
            if pair[0] == slot:
                pair[1] = 2535
        with self.assertRaisesRegex(ValueError, "grant order or quantity"):
            opening._outcome(entry, row)

    def test_different_quantity_calls_and_independent_result_objects(self):
        for key, item, count in ((("jaruga/event/event04_2", 0), 2417, 15),
                                 (("jaruga/event/event06_2", 0), 2414, 2),
                                 (("poru/boy04", 0), 18544, 2)):
            section = self.rows[key]["section"]
            grants.check_requests(key, section, [item]*count)
            for n in (0, 1, count+1):
                with self.assertRaises(ValueError):
                    grants.check_requests(key, section, [item]*n)
        grants.report(item=2535)["grants"][0]["terms"].clear()
        self.assertEqual(grants.report(item=2535)["grants"][0]["terms"], [[2535, None]])


if __name__ == "__main__":
    unittest.main()
