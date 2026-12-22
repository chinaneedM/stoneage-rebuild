import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_live_visual import LiveVisualGate
from tools.stoneage_character_npc_live_source_binding import expected_object
from tools.stoneage_character_npc_visual_layer import NpcVisualPack
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition

class LiveVisualTests(unittest.TestCase):
    def test_current_registry_not_cached_or_position_guessed(self):
        key=("a.create",0);p=MapPosition(1000,3,4)
        seed=SimpleNamespace(object_id="npc-placement:1",position=p,overable=True,provenance="fixture")
        a,b=RuntimeDynamicOccupancyRegistry(),RuntimeDynamicOccupancyRegistry()
        a.upsert(expected_object(seed))
        current=[a]
        gate=LiveVisualGate({key:seed},lambda:current[0])
        self.assertTrue(gate.allows(key))
        self.assertFalse(gate.allows(("other.create",0)))
        current[0]=b
        self.assertFalse(gate.allows(key))
        b.upsert(expected_object(seed))
        self.assertTrue(gate.allows(key))
        b.move(seed.object_id,MapPosition(1000,4,4))
        self.assertFalse(gate.allows(key))
        # Same source reference is independently filtered on each frame.
        pack=object.__new__(NpcVisualPack)
        pack.by_floor={1000:[dict(key=key,floor=1000,x=3,y=4,index=1,offset=[0,0])]}
        pack.images={"1":{"size":[10,10]}};pack.live_gate=gate
        self.assertEqual(pack.visible(p,(3,4,3,4),(960,640)),[])
        current[0]=a
        self.assertEqual(len(pack.visible(p,(3,4,3,4),(960,640))),1)
        self.assertEqual(pack.visible(p,(3,4,3,4),(960,640),[(1000,3,4)]),[])
if __name__=="__main__":unittest.main()
