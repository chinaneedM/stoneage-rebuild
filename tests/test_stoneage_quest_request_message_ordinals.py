from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import stoneage_quest_request_message_ordinals as audit
from tools.stoneage_quest_exchange_probe import Probe


class OrdinalBindings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc, cls.entries = audit.collect()
        cls.targets, cls.cases = audit._cases()

    def test_same_bytes_same_input_different_targets(self):
        a, b, c = self.entries[7:]
        self.assertEqual(a["section"], b["section"])
        self.assertEqual(a["input_sha256"], b["input_sha256"])
        self.assertEqual([r["ordinal"] for r in (a,b,c)], [2,3,4])
        self.assertEqual([r["selected"] for r in (a,b,c)], [[2,1],[2,1],[4,1]])
        self.assertEqual([r["status"] for r in (a,b,c)], ["selected","redirected","selected"])
        self.assertEqual({r["prior"] for r in (a,b,c)}, {"held"})
        self.assertEqual(self.doc["summary"]["matched_reads"], 62)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_uncatalogued_physical_position_never_fills_gap(self):
        extra = self.entries[2]
        self.assertEqual(extra["physical_selected"], [2,1])
        self.assertIsNone(extra["selected"])
        self.assertEqual(extra["status"], "redirected")
        self.assertEqual([r["physical_selected"] for r in self.entries[3:5]], [[4,1],[5,1]])
        self.assertEqual([r["selected"] for r in self.entries[3:5]], [[3,1],[4,1]])

    def test_position_replay_and_swapped_trace_fail_closed(self):
        for ix, field in ((7,0), (8,1), (9,2)):
            traces = deepcopy(self.doc["traces"])
            traces[ix][field][-1] += 1
            with self.assertRaises(ValueError):
                audit._package(self.targets,self.cases,traces)
        with self.assertRaises(ValueError):
            audit._package(self.targets,self.cases,self.doc["traces"][:-1])

    def test_binding_is_one_use_and_default_remains_strict(self):
        probe = object.__new__(audit._ByPosition)
        probe.blocks = [b"a", b"b", b"b"]
        probe.history, probe.extract, probe.binding = [], None, (2, 11)
        probe.string = lambda pos: b"b"
        with self.assertRaises(ValueError):
            Probe._section_index(probe, 11)
        with self.assertRaises(ValueError):
            probe._section_index(12)
        self.assertEqual(probe._section_index(11), 2)
        self.assertEqual(probe.history, [3])
        with self.assertRaises(ValueError):
            probe._section_index(11)
        probe.binding = (0, 11)
        with self.assertRaises(ValueError):
            probe._section_index(11)

    def test_private_mode_never_falls_back_to_receipt(self):
        with TemporaryDirectory() as d, self.assertRaises((FileNotFoundError, ValueError)):
            audit._measure(Path(d),self.targets,self.cases)


if __name__ == "__main__":
    unittest.main()
