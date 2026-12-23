import unittest
from tools.stoneage_character_npc_generation_remaining_services import inspect
class RemainingGenerationServiceTests(unittest.TestCase):
    def test_fail_closed_and_no_execution(self):
        self.assertIsNone(inspect("WindowHealer",b"invalid",{})["parsed_config"])
        self.assertEqual(inspect("WindowHealer",b"10|1.0|2.0|1",{})["parameter_grammar"],"QUALIFIED")
        self.assertFalse(inspect("WindowHealer",b"10|1.0|2.0|1",{})["service_execution_enabled"])
        self.assertFalse(inspect("SavePoint",b"",{})["registration_enabled"])
        self.assertFalse(inspect("ItemShop",b"",{})["purchase_enabled"])
