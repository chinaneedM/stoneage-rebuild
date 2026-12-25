"""Synthetic cell tests plus the public commitments to four private walks."""
import unittest
from copy import deepcopy

from tools import stoneage_quest_request_walk as walk
from tools.stoneage_map_collision_model import (
    CollisionProfile, ImageCollisionMeta, MapCellImages, StaticCollisionMap,
)


def floor(number, walls=()):
    cells = {(x, y): MapCellImages(1, 0 if (x, y) in walls else 1)
             for x in range(4) for y in range(4)}
    return StaticCollisionMap(number, 4, 4, cells), CollisionProfile(
        {i: ImageCollisionMeta(i, i) for i in (0, 1)})


class WalkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = walk.load_report()
        cls.path = walk.replay_walk()

    def test_primary_segments_and_returns(self):
        self.assertEqual([r["event"] for r in self.path], [7, 7, 7, 8, 8])
        self.assertEqual([r["steps"] for r in self.path], [50, 160, 89, 0, 237])
        self.assertEqual([r["facing"] for r in self.path], [1, 1, 3, 3, 0])
        self.assertEqual([r["warps"] for r in self.path],
                         [(), (1828, 1830, 1834), (1836, 1838), (), (1839, 1837, 1835, 1831, 1829)])
        self.assertEqual(self.path[0]["start"], walk.ENTRY)
        for a, b in zip(self.path, self.path[1:]):
            self.assertEqual(a["stand"], b["start"])
            self.assertNotEqual(a["walk_sha256"], b["walk_sha256"])
        self.assertEqual(self.path[0]["site"], self.path[-1]["site"])
        self.assertNotEqual(self.path[0]["stand"], self.path[-1]["stand"])
        self.assertFalse(any(self.data["limits"].values()))

    def test_alternate_landing_and_no_diagonals(self):
        report = self.data["observation"]
        self.assertEqual(report["adjacent_east"], [False, True, False])
        self.assertEqual([report["paths"][k][0]["steps"] for k in walk.MODES], [50, 50, 62, 61])
        self.assertEqual(report["paths"]["secondary"][0]["start"], list(walk.OTHER))
        self.assertEqual(len(walk._avoid(walk._geometry())), 16)

    def test_landing_does_not_immediately_bounce_back(self):
        a, b = walk.FLOORS[:2]
        maps = {n: floor(n) for n in (a, b)}
        start, source, dest, site = (a, 0, 1), (a, 1, 1), (b, 1, 1), (b, 3, 1)
        warps = {source: (1, dest), dest: (2, source)}
        stand, facing, moves = walk._search(maps, warps, {site}, start, site, diagonal=False)
        self.assertEqual([m[3] for m in moves], [1, None])
        walk._replay(maps, warps, {site}, start, site, stand, facing, moves, False)
        for occupied in ({dest, site}, {source, site}, {stand, site}):
            with self.assertRaises(ValueError):
                walk._replay(maps, warps, occupied, start, site, stand, facing, moves, False)
        with self.assertRaises(ValueError):
            walk._search(maps, warps, {dest, site}, start, site)

    def test_blocked_diagonal_is_not_a_shortcut(self):
        f = walk.FLOORS[0]
        maps = {f: floor(f, [(1, 0), (0, 1)])}
        start, dest, site = (f, 0, 0), (f, 1, 1), (f, 2, 1)
        with self.assertRaises(ValueError):
            walk._search(maps, {}, {site}, start, site)
        with self.assertRaisesRegex(ValueError, "corner"):
            walk._replay(maps, {}, {site}, start, site, dest, 2, [(start, 3, dest, None, dest)], True)
        with self.assertRaises(ValueError):
            walk._replay({f: floor(f)}, {}, {site}, start, site, dest, 2,
                         [(start, 3, dest, None, dest)], False)

    def test_wrong_gate_direction_distance_or_scope_fails(self):
        for field, value in (("steps", False), ("facing", 0), ("stand", [20404, 44, 13]),
                             ("start", list(walk.ENTRY)), ("warps", [1829, 1830, 1834]),
                             ("walk_sha256", "f" * 64)):
            forged = deepcopy(self.data)
            forged["observation"]["paths"]["primary"][1][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                walk.verify(forged)
        forged = deepcopy(self.data)
        forged["limits"]["dynamic_presence"] = True
        with self.assertRaises(ValueError):
            walk.verify(forged)
