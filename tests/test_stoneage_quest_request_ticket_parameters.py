from pathlib import Path
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_ticket_parameters as params


class TicketParameterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = params.report()
        cls.cases = {(r[0], tuple(r[1]), r[2]): dict(zip(cls.doc["columns"], r, strict=True))
                     for r in cls.doc["rows"]}

    def test_original_arguments_have_no_ordinary_quote(self):
        self.assertEqual(self.doc["original_cases"], 2)
        self.assertEqual(self.doc["item"], 2422)
        self.assertEqual([s["floor"] for s in self.doc["sites"]], [4000, 1100])
        self.assertEqual([[i[:4] for i in s["issues"]] for s in self.doc["sites"]],
                         [[[6, 1, 10, 2]], [[7, 0, 16, 5], [9, 1, 3, 0]]])
        for floor in (4000, 1100):
            original = self.cases[floor, (), None]
            self.assertEqual(original["adapter"], "unknown_argument_grammar")
            self.assertIsNone(original["quote"])
            self.assertEqual(original["display"], 200)
            self.assertEqual(original["compared"], [200, 400])
            self.assertEqual(original["tax_inputs"], [80, 160])
        self.assertFalse(any(self.doc["limits"].values()))

    def test_all_single_omissions_and_second_reason(self):
        self.assertEqual(self.doc["cases"], 100)
        self.assertEqual(len(self.cases), 100)
        for floor in (4000, 1100):
            self.assertEqual(sum(k[0] == floor for k in self.cases), 50)
            for line in range(1, 24):
                row = self.cases[floor, (line,), None]
                if (floor, line) == (4000, 6):
                    self.assertEqual((row["adapter"], row["quote"]), ("ordinary", 200))
                elif (floor, line) == (1100, 7):
                    self.assertEqual(row["adapter"], "unknown_or_special_fields")
                    self.assertIsNone(row["quote"])
                else:
                    self.assertEqual(row["adapter"], "unknown_argument_grammar")
                    self.assertIsNone(row["quote"])
        self.assertEqual(self.cases[1100, (7, 9), None]["quote"], 200)

    def test_strict_route_fields_do_not_all_change_the_pc_selection(self):
        for floor, omitted, stock in ((4000, (6,), 16), (1100, (7, 9), 17)):
            for i in range(1, 24):
                if i in omitted:
                    continue
                row = self.cases[floor, tuple(sorted((*omitted, i))), None]
                reason = {1: "unqualified_rate", 3: "no_explicit_buy_route",
                          stock: "no_explicit_buy_route"}.get(i, "ordinary")
                self.assertEqual(row["adapter"], reason)
                self.assertEqual(row["quote"], 200 if reason == "ordinary" else None)
                self.assertEqual(row["rate_conversions"], int(i != 1))
                if i != stock:
                    self.assertEqual(row["effective_percent"], 100)
                    self.assertEqual(row["compared"], [200, 400])
                    self.assertEqual(row["tax_inputs"], [80, 160])

    def test_missing_list_has_no_selection_even_with_limit_number_present(self):
        missing = []
        for key, row in self.cases.items():
            if row["display"] is None:
                missing.append(key)
                self.assertIsNone(row["effective_percent"])
                self.assertEqual(row["compared"], [None, None])
                self.assertEqual(row["tax_inputs"], [None, None])
        self.assertEqual(missing, [(4000, (16,), None), (4000, (6, 16), None),
                                   (1100, (17,), None), (1100, (7, 9, 17), None)])

    def test_rate_controls_with_and_without_adapter_blockers(self):
        self.assertEqual(self.doc["one_below_reached_tax"], 0)
        self.assertEqual(self.doc["occupied"], 7)
        for floor, omitted in ((4000, (6,)), (1100, (7, 9))):
            for rate, amount, tax in ((50, 100, 40), (150, 300, 120)):
                for mask in ((), omitted):
                    row = self.cases[floor, mask, rate]
                    self.assertEqual(row["quote"], amount if mask else None)
                    self.assertEqual(row["effective_percent"], rate)
                    self.assertEqual(row["display"], amount)
                    self.assertEqual(row["compared"], [amount, 2*amount])
                    self.assertEqual(row["tax_inputs"], [tax, 2*tax])

    def test_in_memory_controls_are_independent_and_bounded(self):
        lines = [b"buy_rate:1.0\n", b"\n", b"\n"]
        self.assertEqual(params._control(lines, (2,), 50), b"buy_rate:0.5\n\n")
        self.assertEqual(params._control(lines, (), None), b"buy_rate:1.0\n\n\n")
        for mask, percent in (((1,), 50), ((), 90)):
            with self.assertRaisesRegex(ValueError, "rate control"):
                params._control(lines, mask, percent)
        with self.assertRaisesRegex(ValueError, "read-only"):
            params._Memory(b"").open("wb")
        with self.assertRaisesRegex(ValueError, "stock identity"):
            params._strict(b"ItemList:2423\n", {}, {})

    def test_missing_or_changed_input_never_falls_back(self):
        with self.assertRaisesRegex(ValueError, "missing or external"):
            params.report(Path(__file__))
        with patch.object(params, "_measure", return_value=[]), self.assertRaisesRegex(ValueError, "observations"):
            params.report(Path(__file__).parent)
        with patch.object(params, "INPUT", "0"*64), self.assertRaisesRegex(ValueError, "parameter inputs"):
            params.report()

    def test_numeric_report_contains_no_original_parameter_text(self):
        encoded = params.serialize(self.doc)
        self.assertTrue(encoded.isascii())
        for fragment in ("genout/", "ItemList:", "buy_rate:", "buy_msg:", "sellonly", "hint_msg"):
            self.assertNotIn(fragment, encoded)


if __name__ == "__main__":
    unittest.main()
