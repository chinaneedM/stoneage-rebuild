import unittest
from tools.stoneage_character_npc_generation_source import scalar_shape,compiled_summary
class GenerationSourceTests(unittest.TestCase):
    def test_exact_time_shape(self):
        for entries,want in (([],("MISSING",None)),([(b"time",b"")],("EMPTY",None)),
            ([(b"time",b"-1")],("NEGATIVE",-1)),([(b"time",b"0")],("ZERO",0)),
            ([(b"time",b"100")],("POSITIVE",100)),([(b"time",b"x")],("NONINTEGER",None)),
            ([(b"time",b"0"),(b"time",b"1")],("DUPLICATE",None))):
            self.assertEqual(scalar_shape(entries,b"time"),want)
    def test_exact_generation_symbol(self):
        rows=compiled_summary([dict(symbol="_NPC_createCheckGenerateFromTime",va=4096,
                                     instructions=[(4096,"xor eax,eax"),(4098,"ret")]),
                               dict(symbol="_other",va=8192,instructions=[(8192,"ret")])])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["instruction_count"],2)
