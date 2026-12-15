import itertools
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_stoneage_server_static_map import _ls2map
from tools.stoneage_server_static_map import parse_mapset_collision_profile
from tools import stoneage_shadowed_branch_fresh_start_coordinate_probe as probe
from tools.stoneage_shadowed_branch_coordinate_access_probe import (
    SelectedStaticMap, _neighbors,
)
from tools.stoneage_shadowed_branch_fresh_start_coordinate_probe import (
    FloorComponents,
)


def _map(width,height,blocked_static=()):
    static_blocked=set(blocked_static)
    return SelectedStaticMap(
        floor_id=1,
        width=width,
        height=height,
        walkable=tuple(
            (x,y) not in static_blocked
            for y in range(height)
            for x in range(width)
        ),
        copy_status="UNIQUE",
        payload_sha256="0"*64,
    )


class FreshStartCoordinateProbeTests(unittest.TestCase):

    def test_image_pairs_reuse_rules_only_within_one_floor_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "floor"
            path.write_bytes(_ls2map(5,4,1,(1,1,2,1),(3,3,3,4)))
            catalog = {5: (dict(path=path, width=4, height=1),)}
            def read(mode):
                meta = parse_mapset_collision_profile(
                    f"1 x x {mode} 0\n2 x x 0 0\n3 x x 1 0\n4 x x 2 0\n".encode())
                return probe._select_from_catalog(catalog, meta, 5)
            with patch.object(probe, "static_point_walkable",
                              wraps=probe.static_point_walkable) as rule:
                self.assertEqual(read(1).static_map.walkable, (True,True,False,True))
                self.assertEqual(rule.call_count, 3)
                self.assertEqual(read(0).static_map.walkable, (False,False,False,True))
                self.assertEqual(rule.call_count, 6)
                path.write_bytes(_ls2map(5,4,1,(1,1,2,1),(3,3,3,9)))
                self.assertEqual(read(1).status, "MISSING_METADATA")
                self.assertEqual(rule.call_count, 6)

    def test_components_match_reference_neighbors_for_all_three_by_three_masks(self):
        # Each cell is independently open, static blocked or dynamic blocked.
        # Exercise the original eight-neighbor rule as an independent oracle.
        points = list(itertools.product(range(3), repeat=2))
        for cells in itertools.product(range(3), repeat=9):
            floor = _map(3, 3, [p for p, kind in zip(points, cells) if kind == 1])
            blocked = frozenset(p for p, kind in zip(points, cells) if kind == 2)
            nav = FloorComponents(floor, blocked)
            expected = {}
            label = 0
            for point in points:
                if not floor.allowed(*point) or point in blocked or point in expected:
                    continue
                label += 1
                expected[point] = label
                queue = [point]
                while queue:
                    for nxt in _neighbors(floor, *queue.pop(), blocked):
                        if nxt not in expected:
                            expected[nxt] = label
                            queue.append(nxt)
            self.assertEqual([nav.component(p) for p in points],
                             [expected.get(p) for p in points], cells)

    def test_row_edges_and_invalid_points_never_wrap(self):
        for w, h in ((1, 1), (1, 4), (4, 1), (5, 2)):
            nav = FloorComponents(_map(w, h), frozenset({(-1, 0), (w, 0)}))
            self.assertEqual(nav.component((0,0)), nav.component((w-1,h-1)))
            for point in ((-1,0), (0,-1), (w,0), (0,h)):
                self.assertIsNone(nav.component(point))
        nav = FloorComponents(_map(3,2,{(1,0),(1,1)}), frozenset())
        self.assertNotEqual(nav.component((2,0)), nav.component((0,1)))

    def test_admission_does_not_override_a_static_wall(self):
        origin = frozenset({(0,0)})
        nav = FloorComponents(_map(2,2,origin), origin, admitted_origins=origin)
        self.assertIsNone(nav.component((0,0)))

    def test_component_respects_conservative_dynamic_blockers(self):
        nav=FloorComponents(
            _map(5,3),
            frozenset({(2,0),(2,1),(2,2)}),
        )
        left=nav.component((0,1))
        right=nav.component((4,1))
        self.assertIsNotNone(left)
        self.assertIsNotNone(right)
        self.assertNotEqual(left,right)

    def test_spawn_origin_may_be_admitted_despite_birth_mask(self):
        nav=FloorComponents(
            _map(3,3),
            frozenset({(1,1)}),
            admitted_origins=frozenset({(1,1)}),
        )
        center=nav.component((1,1))
        side=nav.component((2,1))
        self.assertIsNotNone(center)
        self.assertEqual(center,side)

    def test_diagonal_corner_rule_splits_corner_touch(self):
        nav=FloorComponents(
            _map(2,2,blocked_static={(1,0),(0,1)}),
            frozenset(),
        )
        first=nav.component((0,0))
        diagonal=nav.component((1,1))
        self.assertIsNotNone(first)
        self.assertIsNotNone(diagonal)
        self.assertNotEqual(first,diagonal)

    def test_nonadmitted_blocked_point_has_no_component(self):
        nav=FloorComponents(
            _map(3,3),
            frozenset({(1,1)}),
        )
        self.assertIsNone(nav.component((1,1)))


if __name__=="__main__":
    unittest.main()
