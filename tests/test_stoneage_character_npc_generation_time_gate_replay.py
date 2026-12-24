import unittest
from tools.stoneage_character_npc_generation_time_gate_replay import expected_gate,fixtures

class GenerationTimeGateTests(unittest.TestCase):
    def test_strict_delay_threshold_and_cap(self):
        a=dict(index=0,count=1,cap=1,occupied=0,blocked=0,delay=0,last=(10,0),now=(10,0))
        self.assertEqual(expected_gate(**a),0)
        self.assertEqual(expected_gate(**dict(a,now=(10,1))),1)
        self.assertEqual(expected_gate(**dict(a,delay=1,now=(10,1000))),0)
        self.assertEqual(expected_gate(**dict(a,delay=1,now=(10,1001))),1)
        self.assertEqual(expected_gate(**dict(a,now=(10,1),occupied=1)),0)
        self.assertEqual(expected_gate(**dict(a,now=(10,1),index=-1)),0)
    def test_complete_fixture_count(self):
        self.assertEqual(len(fixtures()),28)
