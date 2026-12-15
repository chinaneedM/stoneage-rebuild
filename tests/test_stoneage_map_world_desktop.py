"""Real Tk widgets, canonical coordinator and atomic disk saves; synthetic map fixture."""
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from PIL import Image
from tests.test_stoneage_local_application_facade import _Stack, ROOT
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalMapDefinition,HistoricalWorldTopology,LegacyWarpEdge
from tools.stoneage_map_world_desktop import MapWorldDesktop,SAVE_KEY


class FixtureViewport:
    def __init__(self):
        self.positions=[]
        self.poses=[]
        self.fail=False
    def set_actor_pose(self,key,index):self.poses.append((key,index))
    def frame(self,region,position,*,size):
        self.positions.append(position)
        if self.fail:raise ValueError("fixture missing visual source")
        return Image.new("RGBA",size,"red" if position.floor_id==1 else "blue"),{"fixture":True}
    def close(self):pass


class DesktopTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        profile=load_runtime_bootstrap_file(ROOT/"game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json")
        stack=_Stack(profile)
        stack.world_adapter.topology=HistoricalWorldTopology(
            maps={1:HistoricalMapDefinition(1,3,3),2:HistoricalMapDefinition(2,3,3)},
            legacy_warps=(LegacyWarpEdge(MapPosition(1,2,0),MapPosition(2,1,1)),))
        def verdict(**kwargs):
            destination=kwargs["destination"]
            return SimpleNamespace(decision=CollisionDecision(destination!=MapPosition(1,0,1),"fixture"),
                route=SimpleNamespace(provider_kind="TEST",evidence_class="TEST",
                    semantic_profile="TEST",exact_recovered25_binary_proof=None))
        stack.collision_router.routed_step_verdict=verdict
        self.stack=stack
        self.store=LocalFilesystemPersistenceStore(Path(self.temp.name))
        self.facade=LocalApplicationFacade(LocalRuntimeSessionCoordinator(stack=stack,persistence=self.store))
        self.viewport=FixtureViewport()
        self.app=MapWorldDesktop(self.root,self.facade,self.viewport,radius=1,size=(240,160))
        self.root.update()

    def test_actual_buttons_collision_warp_disk_restart(self):
        a=self.app
        a.new();self.root.update()
        self.assertTrue(a.ready)
        self.assertEqual(a.session.player_position,MapPosition(1,0,0))
        self.assertIsNotNone(a.photo)
        self.assertEqual(self.viewport.poses,[("Down",0)])
        a.move_buttons[7].invoke()  # c: blocked (0,1)
        self.assertEqual(a.session.player_position,MapPosition(1,0,0))
        self.assertEqual(self.viewport.poses,[("Down",0)])
        a.move_buttons[5].invoke()  # e: (1,0)
        self.assertEqual(a.session.player_position,MapPosition(1,1,0))
        a.move_buttons[5].invoke()  # e: classic overlap warp
        self.assertEqual(a.session.player_position,MapPosition(2,1,1))
        self.assertEqual(self.viewport.positions[-1],MapPosition(2,1,1))
        self.assertEqual(self.viewport.poses,[("Down",0),("e",0),("e",0)])
        a.save_button.invoke()
        self.assertFalse(a.dirty)
        self.assertIsNotNone(self.store.load(SAVE_KEY))
        reopened=LocalApplicationFacade(LocalRuntimeSessionCoordinator(stack=self.stack,
            persistence=LocalFilesystemPersistenceStore(Path(self.temp.name))))
        self.assertEqual(reopened.continue_game(SAVE_KEY).player_position,MapPosition(2,1,1))

    def test_same_direction_advances_only_after_authoritative_move(self):
        a=self.app
        a.new()
        a.move("e")
        a.move("c")
        a.move("c")
        self.assertEqual(a.session.player_position,MapPosition(1,1,2))
        self.assertEqual(self.viewport.poses,[("Down",0),("e",0),("c",0),("c",1)])
        a.save()
        a.resume()
        self.assertEqual(self.viewport.poses[-1],("Down",0))

    def test_missing_frame_clears_old_pixels_and_disables_commands(self):
        a=self.app
        a.new()
        a.save()
        self.viewport.fail=True
        a.move("e")
        self.assertEqual(a.session.player_position,MapPosition(1,1,0))
        self.assertFalse(a.ready)
        self.assertIsNone(a.photo)
        self.assertIsNone(a.frame_receipt)
        a.move("e");a.save()
        self.assertEqual(a.session.player_position,MapPosition(1,1,0))
        self.assertEqual(self.facade.continue_game(SAVE_KEY).player_position,MapPosition(1,0,0))
        self.viewport.fail=False
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):a.resume()
        self.assertTrue(a.ready)
        self.assertEqual(a.session.player_position,MapPosition(1,0,0))

if __name__=="__main__":unittest.main()
