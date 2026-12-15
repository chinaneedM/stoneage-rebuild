"""Source-bounded shop opening position controls, not original runtime execution."""
import unittest
from tools.stoneage_map_world_shop_entry_smoke import SHOP, shop_talk_position, DIRECTION
from tools.stoneage_singleplayer_domain import MapPosition

class ShopPosition(unittest.TestCase):
    def test_adjacent_positions(self):
        for dx,dy in DIRECTION:
            with self.subTest(dx=dx,dy=dy):
                self.assertEqual(shop_talk_position(MapPosition(1001,17+dx,13+dy)),"ADJACENT")

    def test_only_two_cells_in_npc_facing_ray(self):
        self.assertEqual(shop_talk_position(MapPosition(1001,15,13)),"TWO_CELL_FACE_TO_FACE_POSITION")
        for direction,(dx,dy) in enumerate(DIRECTION):
            p=MapPosition(1001,17+2*dx,13+2*dy)
            self.assertEqual(shop_talk_position(p),
                             "TWO_CELL_FACE_TO_FACE_POSITION" if direction==6 else None)

    def test_other_floor_same_cell_and_window_radius_are_not_opening(self):
        for p in (SHOP,MapPosition(1000,15,13),MapPosition(1001,14,13),
                  MapPosition(1001,15,12)):
            self.assertIsNone(shop_talk_position(p))
        self.assertIsNone(shop_talk_position(MapPosition(1001,15,13),npc_direction=8))

if __name__=="__main__":
    unittest.main()
