"""Fixture contract and reject-before-emulation tests."""
import unittest
from tools.stoneage_recovered25_carried_slot_replay import fixtures, replay


class ReplayTest(unittest.TestCase):
    def test_fixture_coverage(self):
        rows=list(fixtures())
        self.assertEqual(len(rows),20)
        self.assertEqual([expected for _,expected in rows[:15]],list(range(5,20)))
        for values,expected in rows:
            self.assertEqual(len(values),20)
            self.assertEqual(next((i for i in range(5,20) if values[i]==-1),None),expected)

    def test_wrong_executable_rejected_before_import_or_emulation(self):
        with self.assertRaisesRegex(ValueError,"identity"):
            replay(b"MZ")


if __name__=="__main__":
    unittest.main()
