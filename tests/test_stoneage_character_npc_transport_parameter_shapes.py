import unittest
from tools.stoneage_character_npc_transport_parameter_shapes import fields
class TransportParameterTests(unittest.TestCase):
    def test_no_replacement_or_prefix_coercion(self):
        a=fields(b"needstone:12\nwaittime:3 x\nmsg:\x81\n")
        self.assertEqual(a[0]["numeric"],12)
        self.assertIsNone(a[1]["numeric"])
        self.assertEqual(a[2]["encoding_status"],"ENCODING_HELD")
