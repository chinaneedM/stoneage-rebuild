import unittest
from tools.stoneage_map_world_npc_full_desktop import metadata_files,save_selftest,PINS
class FullDesktopTests(unittest.TestCase):
    def test_metadata_exact(self):
        self.assertEqual(metadata_files(),set(PINS))
    def test_isolated_saves(self):
        self.assertTrue(save_selftest())
