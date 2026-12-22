import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_external_ingress_sources import (
    TABLES, checked, directions, inventory, positive_sources, scan_table,
)


class ExternalIngressTest(unittest.TestCase):
    def test_decimal_fields_keep_larger_ids_out(self):
        data = b"15580,25582,0005580,5582|5582,24221\n2422,24220,1,2,2422"
        self.assertEqual(scan_table(data), [[2422, 0, 1], [2422, 4, 1], [5580, 2, 1], [5582, 3, 2]])
        self.assertEqual(scan_table(b"155800,1542422,25582,00055801"), [])

    def test_direction_is_not_reversible(self):
        rows = [dict(line=417, origin=[5580], destination=[5575]),
                dict(line=2930, origin=[200], destination=[817])]
        self.assertEqual(directions(rows), {
            "5580": {"inbound": [], "outbound": [417]},
            "5582": {"inbound": [], "outbound": []},
            "817": {"inbound": [2930], "outbound": []}})

    def test_first_id_and_positive_weight(self):
        inactive = dict(id=8, itemids=[2422], itemprobs=[0])
        active = dict(inactive, itemprobs=[2])
        groups = [dict(id=9, enemyids=[8], enemyprobs=[3])]
        areas = [dict(floor=10, pmax=5, enemymax=1, groupids=[9], groupprobs=[1],
                      event_now=0, event_end=0)]
        for records, result in (([inactive, active], []), ([active, inactive], [10])):
            chain, = positive_sources(records, groups, areas, items=(2422,))
            self.assertEqual(chain["floor_ids"], result)

    def test_inventory_identity_and_local_change(self):
        index = inventory()
        self.assertEqual(sum(k.startswith("npc/") for k in index), 2205)
        self.assertTrue(TABLES <= index.keys())
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = dict(path="fixture", size=4, sha256=sha256(b"1234").hexdigest())
            (root / "fixture").write_bytes(b"1234")
            self.assertEqual(checked(root, row), b"1234")
            (root / "fixture").write_bytes(b"4321")
            with self.assertRaises(ValueError):
                checked(root, row)
