import unittest
from tools.stoneage_character_npc_native_collision_bit import argument3,bit_access,scan
class NativeCollisionBitTests(unittest.TestCase):
    def test_no_stale_argument(self):
        s=[(1,"mov    DWORD PTR [esp+0xc],0x3"),(2,"call   42e190 <__CHAR_getFlg>")]
        self.assertEqual(argument3(s,1),3)
        self.assertIsNone(argument3([s[0],(2,"call   100 <_other>"),s[1]],2))
        self.assertTrue(bit_access("test   BYTE PTR [eax+esi*1+0x4bc],0x8"))
        self.assertFalse(bit_access("mov eax,0x4bc"))
        direct,c,inline,u=scan([dict(symbol="_MAP_walk",instructions=s)])
        self.assertEqual(len(c),1)
