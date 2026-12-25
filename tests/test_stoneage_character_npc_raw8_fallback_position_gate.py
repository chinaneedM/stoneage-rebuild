import unittest
from tools.stoneage_character_npc_raw8_fallback_position_gate import disposition
class Raw8GateTests(unittest.TestCase):
    def test_strict_only_direction_exception(self):
        q="QUALIFIED_TEMPORARY_ADDITION"
        args=(1,True,False,False,False,False,["NON_OCTANT_RAW_DIRECTION"],q)
        self.assertEqual(disposition(*args),"ISOLATED_ANIMATED_REFERENCE_CANDIDATE")
        self.assertEqual(disposition(2,*args[1:]),"SOURCE_CELL_OVERLAP")
        self.assertEqual(disposition(*args[:6],[],q),"OTHER_OR_UNRESOLVED_SPAWN_GATE")
        self.assertEqual(disposition(1,True,False,False,True,False,[],q),"EXISTING_OCCUPANT")
