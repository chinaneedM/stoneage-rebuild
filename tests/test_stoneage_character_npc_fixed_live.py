import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from tools.stoneage_character_npc_live_visual import LiveVisualGate
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry,LiveRuntimeObject
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_start import configure_expansion,fixed_npc_saves

class FixedLiveTests(unittest.TestCase):
    def test_addition_exact_live_id(self):
        registry=RuntimeDynamicOccupancyRegistry()
        gate=LiveVisualGate({},lambda:registry)
        key=("a.create",0)
        obj=LiveRuntimeObject("npc-fixed-source:fixture",CHARACTER,MapPosition(1000,3,4),True,"fixture")
        gate.additions[key]=obj
        self.assertFalse(gate.allows(key))
        registry.upsert(obj)
        self.assertTrue(gate.allows(key))
        registry.set_overable(obj.object_id,False)
        self.assertFalse(gate.allows(key))
        registry.remove(obj.object_id)
        self.assertFalse(gate.allows(key))

    def test_save_roots_are_disjoint(self):
        with TemporaryDirectory() as d:
            p=Path(d)
            for name in ("carrier","first","residual"):(p/name).touch()
            def args(fixed):
                return SimpleNamespace(expansion_1067=True,npc_fixed_reference=fixed,
                    expansion_carrier=p/"carrier",expansion_first=p/"first",expansion_residual=p/"residual",
                    saves=None,priority_ingress=None)
            with patch("tools.stoneage_map_world_start.default_saves",return_value=p/"map-reference-r1"):
                old=args(False);new=args(True)
                configure_expansion(old);configure_expansion(new)
                self.assertNotEqual(old.saves,new.saves)
                self.assertEqual(new.saves,fixed_npc_saves())
                forbidden=SimpleNamespace(expansion_1067=False,npc_fixed_reference=False,
                    saves=new.saves,priority_ingress=None)
                with self.assertRaises(ValueError):configure_expansion(forbidden)
if __name__=="__main__":unittest.main()
