import struct
from unittest import TestCase

from tools.stoneage_client_hitmap_core import ClientHitMap
from tools.stoneage_map_world_floor40_qualification import collision_signatures, local_frontier


class Floor40QualificationTests(TestCase):
    def test_alias_collision_duplicates_are_compared_by_attributes_not_bitmap(self):
        def row(bitmap, hit):
            b=bytearray(80)
            struct.pack_into("<I",b,0,bitmap)
            b[28:30]=bytes([2,3])
            struct.pack_into("<Hh",b,30,hit,1)
            struct.pack_into("<I",b,76,15999)
            return b
        sigs,counts=collision_signatures(row(1,0)+row(2,0),{15999,100})
        self.assertEqual(counts[15999],2)
        self.assertEqual(len(sigs[15999]),1)
        self.assertNotIn(100,sigs)
        sigs,_=collision_signatures(row(1,0)+row(2,2),{15999})
        self.assertEqual(len(sigs[15999]),2)
        with self.assertRaises(ValueError):
            collision_signatures(b"x",{15999})

    def test_static_frontier_never_crosses_event_or_gate(self):
        hit=ClientHitMap(3,3,(0,1,0,0,1,0,0,1,0))
        self.assertFalse(local_frontier(hit,[0]*9,(0,1),gate=(2,1))["reaches_gate_neighbor"])
        self.assertFalse(local_frontier(hit,[0]*9,(1,1),gate=(2,1))["start_plain_walkable"])
        hit=ClientHitMap(3,3,(0,)*9)
        result=local_frontier(hit,[0,3,0,0,3,0,0,3,0],(0,0),gate=(2,1))
        self.assertEqual(result["cells"],3)
        self.assertFalse(result["reaches_gate_neighbor"])
        self.assertTrue(local_frontier(hit,[0]*9,(0,0),gate=(2,1))["reaches_gate_neighbor"])
