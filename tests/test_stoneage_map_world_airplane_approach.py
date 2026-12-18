import unittest
from tools.stoneage_map_world_airplane_approach import exact_field,route_points,PINS


class AirplaneApproachTest(unittest.TestCase):
    def test_exact_fields_and_route(self):
        raw=b"routenum:1|routeto1:2000,105,87;6000,46,84;|needstone:1000|"
        self.assertEqual(route_points(exact_field(raw,b"routeto1")),[(2000,105,87),(6000,46,84)])
        self.assertEqual(exact_field(raw,b"needstone"),b"1000")
        self.assertIsNone(exact_field(raw,b"stone"))
        with self.assertRaises(ValueError):exact_field(b"needstone:1|needstone:2",b"needstone")
        with self.assertRaises(ValueError):route_points(b"2000,10")
        with self.assertRaises(ValueError):route_points(b"2000,-1,0")
        with self.assertRaises(ValueError):route_points(None)

    def test_three_source_pins_not_three_new_maps(self):
        self.assertEqual({p[4][0] for p in PINS},{2000,4000,5100})
        self.assertEqual({p[5][0] for p in PINS},{6000})


if __name__=="__main__":
    unittest.main()
