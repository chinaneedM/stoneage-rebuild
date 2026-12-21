import unittest
from tools.stoneage_map_world_preserved_admission import evidence, HELD_LINES, SAFE_SOURCES

class PreservedAdmissionTests(unittest.TestCase):
    def test_closed_safe_scope(self):
        prior,chosen=evidence()
        self.assertEqual(len(chosen),42)
        self.assertEqual({r["origin"][0] for r in chosen},SAFE_SOURCES)
        self.assertFalse({r["line"] for r in chosen}&HELD_LINES)
        self.assertFalse(prior["birth_route_verified"])
