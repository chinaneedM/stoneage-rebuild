from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import stoneage_quest_request_room_volume as volume


class RoomVolumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = volume.report()
        cls.rows = {(r[0], r[1]): r[2:] for r in cls.data["rows"]}

    def test_ordinary_volume_five_covers_eleven_by_eleven(self):
        self.assertEqual((self.data["argument"], self.data["zero_default"]), (5, 3))
        for sample in ("latin", "chinese", "digits", "wide_dots", "double_ellipsis", "dots_space"):
            for value, count in enumerate((49, 9, 25, 49, 81, 121)):
                r = value or 3
                self.assertEqual(self.rows[sample, value], ["area", r, count, [-r, -r]])
        self.assertEqual(volume._scan("latin", 5, 0), [(x, y) for x in range(-5, 6) for y in range(-5, 6)])

    def test_zero_and_three_agree_with_the_existing_baseline(self):
        earlier = {r[0]: r[2:] for r in volume.text.report()["rows"]}
        for label in volume.LABELS:
            self.assertEqual(self.rows[label, 0], earlier[label])
            self.assertEqual(self.rows[label, 3], earlier[label])

    def test_suffixes_expand_or_select_the_directional_branch(self):
        for n, counts in ((1, [81, 25, 49, 81, 121, 169]), (2, [121, 49, 81, 121, 169, 225])):
            for value, count in enumerate(counts):
                r = (value or 3)+n
                self.assertEqual(self.rows[f"latin_bang_{n}", value], ["area", r, count, [-r, -r]])
        for key in ("dots", "latin_dots"):
            for value in range(6):
                self.assertEqual(self.rows[key, value], ["facing", None, 2, [0, 0]])
                for look, d in enumerate(volume.text.DIRECTIONS):
                    self.assertEqual(volume._scan(key, value, look), [(0, 0), d])

    def test_no_client_or_delivery_claims(self):
        self.assertEqual((self.data["trials"], self.data["cell_lookups"], len(self.rows)), (960, 53120, 60))
        self.assertFalse(self.data["limits"]["client_binding"])
        self.assertFalse(any(self.data["limits"].values()))
        self.assertEqual(volume._Volume.native_functions, volume.text._Text.native_functions)

    def test_unmeasured_controls_and_changed_observations_fail_closed(self):
        for args in (("unknown", 3, 0), ("latin", -1, 0), ("latin", 6, 0), ("latin", True, 0),
                     ("latin", 5, 8), ("dots", 5, False)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                volume._scan(*args)
        for col, value in ((1, 0), (2, "facing"), (3, 3), (4, 49), (5, [-3, -3])):
            rows = volume._expected()
            rows[5][col] = value
            with patch.object(volume, "_measure", return_value=rows), self.assertRaises(ValueError):
                volume.report("unused")
        with TemporaryDirectory() as root, self.assertRaises(ValueError):
            volume.report(root)

    def test_reject_boolean_argument_in_a_later_direction(self):
        def sweep(label, floor, look):
            rows = [[label, v, *self.rows[label, v]] for v in volume.VALUES]
            if floor == 4014 and look == 7:
                rows[1][1] = True
            return rows

        with patch.object(volume, "checked", return_value=b"fixture"), \
             patch.object(volume, "symbols", return_value=[]), patch.object(volume, "_Volume") as probe:
            probe.return_value.sweep.side_effect = sweep
            with self.assertRaisesRegex(ValueError, "different volume response across rooms or directions"):
                volume.report("unused")


if __name__ == "__main__":
    unittest.main()
