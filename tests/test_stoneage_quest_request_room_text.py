from collections import Counter
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_text as text


class RoomTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = text.report()
        cls.rows = {key: rest for key, *rest in cls.data["rows"]}

    def test_last_three_ascii_periods_choose_facing(self):
        selected = {key for key, (_, mode, *_) in self.rows.items() if mode == "facing"}
        self.assertEqual(selected, {k for k, (body, _, _) in text.SAMPLES.items() if body.endswith(b"...")})
        self.assertEqual(len(selected), 10)
        for key in ("dots", "latin_dots", "chinese_dots", "digits_dots", "space_dots", "wide_space_dots",
                    "four_dots", "five_dots", "bang_dots", "ellipsis_dots"):
            self.assertEqual(self.rows[key][1:], ["facing", None, 2, [0, 0]])
        for look, step in enumerate(text.DIRECTIONS):
            self.assertEqual(text._scan("facing", None, look), [(0, 0), step])

    def test_digits_and_visually_similar_punctuation_stay_in_the_area_scan(self):
        for key in ("digits", "repeated_digits", "zeros", "decimal", "questions", "one_dot", "two_dots",
                    "dots_space", "dots_wide_space", "spaced_dots", "split_dots", "internal_dots",
                    "dots_latin", "dots_chinese", "dots_digits", "wide_dots", "ideographic_stops",
                    "wide_middle", "wide_first", "wide_last", "ellipsis", "double_ellipsis"):
            self.assertEqual(self.rows[key][1:], ["area", 3, 49, [-3, -3]])
        self.assertEqual(self.rows["digits"][0], self.rows["dots"][0])
        self.assertEqual(self.rows["wide_dots"][0], 6)
        self.assertEqual(self.rows["double_ellipsis"][0], 4)
        self.assertEqual(text.SAMPLES["dots_space"][0], b"... ")
        self.assertEqual(text.SAMPLES["dots_wide_space"][0], "...　".encode("cp950"))

    def test_trailing_ascii_exclamation_marks_extend_the_square(self):
        for i, cells in enumerate((81, 121, 169, 225), 1):
            r = 3+i
            self.assertEqual(self.rows[f"latin_bang_{i}"][1:], ["area", r, cells, [-r, -r]])
            square = text._scan("area", r, 7)
            self.assertEqual(len(set(square)), cells)
            self.assertEqual((square[0], square[-1]), ((-r, -r), (r, r)))
        self.assertEqual(self.rows["dots_bang"][1:], ["area", 4, 81, [-4, -4]])
        for key in ("wide_bang", "bang_inside", "bang_space", "bang_latin"):
            self.assertEqual(self.rows[key][2:4], [3, 49])

    def test_scans_are_confined_to_an_empty_plane(self):
        self.assertEqual((self.data["samples"], self.data["trials"], self.data["cell_lookups"]), (53, 848, 45040))
        self.assertEqual(Counter(r[3] for r in self.rows.values()), {2: 10, 49: 34, 81: 4, 121: 2, 169: 2, 225: 1})
        self.assertIs(self.data["body_preserved_during_scan"], True)
        self.assertFalse(any(self.data["limits"].values()))
        self.assertFalse({text.order.CHECK, text.order.INDEX, text.room.TALK, "_getfdFromCharaIndex",
                          "_CHAR_useChatMagic"} & text._Text.native_functions)

    def test_wrong_scan_origin_length_or_body_is_rejected(self):
        for i, value in ((1, 2), (2, "facing"), (3, None), (4, 2), (5, [0, 0])):
            rows = text._expected()
            rows[0][i] = value
            with patch.object(text, "_measure", return_value=rows), self.assertRaises(ValueError):
                text.report("unused")
        with patch.dict(text.SAMPLES, {"latin_dots": (b"...a", "facing", None)}), self.assertRaises(ValueError):
            text.report()

    def test_no_unmeasured_direction_or_radius(self):
        for args in (("area", 8, 0), ("area", None, 0), ("facing", 3, 0), ("facing", None, False),
                     ("facing", None, -1), ("facing", None, 8), ("other", 3, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                text._scan(*args)
        with TemporaryDirectory() as root, self.assertRaises(ValueError):
            text.report(root)

    def test_reject_boolean_byte_count_in_a_later_direction(self):
        def run(label, floor, look):
            row = [label, *self.rows[label]]
            if label == "latin" and floor == 4014 and look == 7:
                row[1] = True
            return row

        with patch.object(text, "checked", return_value=b"fixture"), \
             patch.object(text, "symbols", return_value=[]), patch.object(text, "_Text") as probe:
            probe.return_value.run.side_effect = run
            with self.assertRaisesRegex(ValueError, "room or orientation changes scan class"):
                text.report("unused")


if __name__ == "__main__":
    unittest.main()
