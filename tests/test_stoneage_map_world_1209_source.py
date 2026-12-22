import unittest
from tools.stoneage_map_world_1209_source import SOURCE, TARGET, LINES, HASHES, pair, git_blob
from tools.stoneage_map_world_mapwarp_frontier import PLAIN


class Map1209SourceTest(unittest.TestCase):
    def rows(self):
        return [dict(line=n, origin=a, destination=b, flags=PLAIN, line_sha256=h)
                for n, a, b, h in zip(LINES, (SOURCE,TARGET), (TARGET,SOURCE), HASHES, strict=True)]

    def test_exact_reciprocal_and_conflicts(self):
        rows = self.rows()
        self.assertEqual(pair([], rows), rows)
        with self.assertRaises(ValueError):
            pair(rows[:1], rows)
        with self.assertRaises(ValueError):
            pair([], rows + [dict(rows[0], line=5500)])
        with self.assertRaises(ValueError):
            pair([], [dict(rows[0], destination=(1209,31,35)), rows[1]])

    def test_git_blob_is_not_raw_sha1(self):
        self.assertEqual(git_blob(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
