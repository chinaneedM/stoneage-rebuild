import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_live_source_binding import binding_status,expected_object,live_source_present
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition

class BindingTests(unittest.TestCase):
    def test_exact_seed_and_live_identity(self):
        row=dict(floor=1000,x=3,y=4,role="TownPeople")
        seed=SimpleNamespace(object_id="npc-placement:1",position=MapPosition(1000,3,4),functionset="TownPeople",
                             spawn_integrity_eligible=True,overable=True,provenance="fixture")
        self.assertEqual(binding_status(row,seed,[],None),"exact_key_existing_unique")
        self.assertEqual(binding_status(row,seed,[object()],None),"exact_key_existing_with_other_occupants")
        self.assertEqual(binding_status(dict(row,role="SignBoard"),seed,[],None),"exact_key_position_or_role_differs")
        registry=RuntimeDynamicOccupancyRegistry()
        self.assertFalse(live_source_present(registry,seed))
        registry.upsert(expected_object(seed))
        self.assertTrue(live_source_present(registry,seed))
        registry.move(seed.object_id,MapPosition(1000,4,4))
        self.assertFalse(live_source_present(registry,seed))
    def test_missing_seed_is_not_position_match(self):
        row=dict(floor=1000,x=3,y=4,role="TownPeople")
        profile=SimpleNamespace(rules={"TownPeople":1},rule_for_functionset=lambda _:SimpleNamespace(initial_overable=True))
        self.assertEqual(binding_status(row,None,[],profile),"no_existing_key_known_role")
        self.assertEqual(binding_status(row,None,[object()],profile),"no_exact_key_existing_cell_occupant")
        self.assertEqual(binding_status(dict(row,role="Unknown"),None,[],profile),"no_existing_key_unresolved_role")
if __name__=="__main__":unittest.main()
