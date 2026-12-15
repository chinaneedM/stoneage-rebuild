"""Runtime metadata reads must work from any current directory."""
import inspect
import os
from pathlib import Path
import tempfile
import unittest
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology
from tools.stoneage_ordered_runtime_world_reachability_probe import load_ordered_runtime_reachability
from tools.stoneage_recovered25_world_profile_adapter import derive_recovered25_transition_bindings

class RuntimeMetadataRootTest(unittest.TestCase):
    def test_unrelated_working_directory(self):
        original=Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            try:
                os.chdir(folder)
                ordered=load_ordered_materializable_runtime_topology()
                reached=load_ordered_runtime_reachability()
                self.assertEqual(len(ordered.topology.maps),826)
                self.assertEqual(len(ordered.topology.legacy_warps),2724)
                self.assertEqual(ordered.topology.maps,reached.runtime.topology.maps)
                self.assertEqual(len(reached.reached_floor_ids),815)
                report=inspect.signature(derive_recovered25_transition_bindings).parameters["progression_report"].default
                self.assertTrue(report.is_absolute() and report.is_file())
            finally:os.chdir(original)

if __name__=="__main__":unittest.main()
