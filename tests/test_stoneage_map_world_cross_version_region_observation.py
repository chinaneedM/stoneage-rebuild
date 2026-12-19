from unittest import TestCase
from tools.stoneage_map_world_cross_version_region_observation import (CrossVersionObservationProvider,
    TW85_PROFILE,DEC_PROFILE)
from tools.stoneage_local_runtime_core import WorldRegionRequest

class RegionObservationTests(TestCase):
    def test_profile_and_plane_isolation(self):
        planes=[(0,0),(0,0),(0,1)]
        p=CrossVersionObservationProvider({1214:(2,1,planes,set(),set())},{},
                                         pins={1214:("fixture",[2,1])})
        r=p.materialize_region(WorldRegionRequest(1214,1,0,1,0,TW85_PROFILE))
        self.assertEqual(r.payload.event_ids,(1,))
        self.assertFalse(p.reference_step(TW85_PROFILE,1214,0,0,1,0))
        for wrong in ("recovered25",DEC_PROFILE):
            with self.assertRaises(ValueError):p.materialize_region(WorldRegionRequest(1214,0,0,0,0,wrong))
        with self.assertRaises(ValueError):p.materialize_region(WorldRegionRequest(1214,0,0,2,0,TW85_PROFILE))
