import unittest
from tools.stoneage_character_npc_same_carrier_client_selector_discovery import hits,pe_sections
class ClientSelectorDiscoveryTests(unittest.TestCase):
    def test_literals_and_invalid_header(self):
        self.assertEqual(hits(b"SPRADRN--spradrn",b"spradrn"),[0,9])
        with self.assertRaises(ValueError):pe_sections(b"not a PE")
