"""Evidence boundaries for 232 windows, separate sources and actual slot debits."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase

from tools import stoneage_quest_request_cancellations as audit


def rows(n):
    return audit.lookup(n)["entries"]


class CancellationTests(TestCase):
    def test_reply_depth_and_source_positions(self):
        self.assertNotIn("entries", audit.report())
        result = audit.report(details=True)
        entries = result["entries"]
        self.assertEqual(result["counts"], dict(opened=7, first_reply_only=10, kept=65, cancelled=27))
        self.assertEqual(result["cancelled_bags"], dict(held=12, removed=8, initially_empty=7))
        self.assertEqual((result["positions"], len(entries), result["removed_slots"]), (111, 109, 9))
        self.assertEqual(len(result["numbers"]), 27)
        self.assertFalse(any(result["limits"].values()))
        positions = {(r[k]["file"], tuple(r[k]["path"])) for r in entries for k in ("source", "also") if k in r}
        self.assertEqual(len(positions), 111)
        self.assertEqual({f for f, _ in positions}, {m.NAME for m in audit.SOURCES})
        self.assertEqual(Counter(r["input_kind"] for r in entries if r["outcome"] == "cancelled"),
                         {"sequence": 5, "fixture": 22})
        self.assertEqual(sum("keep_path" in r for r in entries), 19)
        self.assertEqual({r["number"] for r in entries if r["outcome"] == "cancelled"
                          and "keep_path" not in r}, {7, 23, 24, 25, 26})
        for row in entries:
            if row["outcome"] != "cancelled":
                self.assertEqual(row["before"], row["post"])
                self.assertFalse(row["removed"])

    def test_equal_results_keep_their_own_prefix(self):
        cancelled = [r for r in rows(10) if r["outcome"] == "cancelled"]
        self.assertEqual([r["source"]["path"][2] for r in cancelled], ["10", "11"])
        for row in cancelled:
            self.assertEqual(row["keep_path"][2:], row["source"]["path"][2:])
            self.assertEqual(row["post"], [[[5, 2419], [6, 2420]], [9, 11], [4], 30, 19])
        missing, follow = (r for r in rows(7) if r["source"]["path"][-1] in ("0-missing-4", "follow"))
        self.assertEqual(missing["post"], follow["post"])
        self.assertEqual(missing["keep_path"][-1], "0-missing-8")
        self.assertNotIn("keep_path", follow)
        self.assertEqual(follow["input_kind"], "sequence")
        middle, = (r for r in rows(7) if r["source"]["path"][-1] == "middle-abandon")
        self.assertEqual(middle["removed"], [[6, 2425]])
        self.assertEqual(middle["post"][0], [[5, 2414], [7, 2424]])

    def test_same_empty_after_image_cannot_hide_absent_or_removed_items(self):
        a, b = (r for r in rows(3) if r["outcome"] == "cancelled")
        self.assertEqual(a["post"], b["post"])
        self.assertEqual([a["removed"], b["removed"]], [[[5, 2416]], []])
        for n in (23, 24):
            cases = {r["source"]["path"][-1]: r for r in rows(n)}
            self.assertEqual(cases["lost"]["before"][0], [])
            self.assertEqual(cases["double"]["removed"], [] if n == 23 else [[5, 2414], [6, 2414]])
            self.assertEqual(cases[2]["keep_path"], cases[1]["source"]["path"])
            self.assertEqual(cases[2]["post"][0], ([[5, 2414]] if n == 23 else []) + [[6, 1206]])
            self.assertEqual(cases[2]["post"][1:], [[], [7, 8], 31, 19])

    def test_open_only_and_partially_observed_replies(self):
        for n in (15, 16):
            group = rows(n)
            self.assertEqual(len(group), 5)
            self.assertTrue(all(r["outcome"] == "first_reply_only" for r in group))
        self.assertEqual(len(rows(35)), 7)
        self.assertTrue(all(r["outcome"] == "opened" for r in rows(35)))
        left, = (r for r in rows(35) if "also" in r)
        self.assertEqual(left["source"]["path"][-1], "left")
        self.assertEqual(left["also"]["path"], ["entries", 71, "short"])
        kept, = (r for r in rows(4) if r["outcome"] == "kept")
        self.assertEqual(len(kept["post"][0]), 14)
        self.assertEqual(kept["also"]["file"], audit.fullbag.NAME)

    def test_wrong_slots_and_changed_values_fail_before_counting(self):
        data = audit.sequence.load_report()["observation"]["origin"]["results"]["24"]["reopen"]
        for change in ("compressed", "absent", "end", "field", "phase", "receipt", "keep", "issue"):
            with self.subTest(change=change):
                row = deepcopy(data[2])
                if change == "compressed":
                    row["post"][0][0][0] = 5
                elif change == "absent":
                    row["cleared"] = [7]
                elif change == "end":
                    row["post"][2] = [7, 8, 24]
                elif change == "field":
                    row["post"][4] = 20
                elif change == "phase":
                    row["changes"][0][0] = True
                elif change == "receipt":
                    row["replies"][1] = True
                elif change == "keep":
                    row["replies"][0] = 8
                else:
                    row["requested"] = [2414]
                with self.assertRaises(ValueError):
                    audit._compare(24, data[1]["post"], row)

    def test_changed_selection_and_predecessor_cannot_borrow_a_valid_result(self):
        data = {s: audit._load(s.NAME, s.BLOB) for s in audit.SOURCES}
        keep, cancel = data[audit.sequence]["observation"]["origin"]["results"]["24"]["reopen"][1:3]
        for value in ([3, True], None, [-1, 1], [3, 0]):
            with self.assertRaisesRegex(ValueError, "invalid cancellation selection"):
                audit._compare(24, keep["post"], dict(cancel, selected=[value, value, None]))
        before = deepcopy(keep["post"])
        before[0][0][0] = 5.0
        with self.assertRaisesRegex(ValueError, "unbound"):
            audit._compare(24, before, cancel)
        controls = data[audit.quiz]["observations"]["controls"]
        controls["cancel"], controls["revisit"] = controls["revisit"], controls["cancel"]
        with self.assertRaisesRegex(ValueError, "changed cancellation positions"):
            audit._join(data)
        opening = data[audit.routes]["observation"]["transfer"]["numbered_message"]["openings"][0]
        opening[1] = "_rand"
        with self.assertRaisesRegex(ValueError, "no-window predecessor"):
            audit._join(data)

    def test_changed_reference_or_ambiguous_keep_is_rejected(self):
        for source in (audit.fullbag, audit.minus):
            data = {s: audit._load(s.NAME, s.BLOB) for s in audit.SOURCES}
            if source is audit.fullbag:
                data[source]["quantity"]["windows"][0]["held"] = 15
            else:
                data[source]["entries"][71]["roster"][0][2] += 1
            with self.assertRaises(ValueError):
                audit._join(data)
        keep, = (r for r in rows(1) if r["outcome"] == "kept")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            audit._pair([keep, deepcopy(keep)])

    def test_number_lookup_is_strict_and_detached(self):
        for n in (True, 1.0, "1", -1, 0, 9):
            with self.subTest(number=n), self.assertRaises(ValueError):
                audit.lookup(n)
        result = rows(41)
        result[0]["before"][1].clear()
        self.assertIn(41, rows(41)[0]["before"][1])
