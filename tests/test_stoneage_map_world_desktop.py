"""Real Tk widgets, canonical coordinator and atomic disk saves; synthetic map fixture."""
from dataclasses import replace
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from threading import Event, get_ident
from unittest.mock import patch
from types import SimpleNamespace
from PIL import Image
from tests.test_stoneage_local_application_facade import _Stack, ROOT
from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_local_runtime_session_coordinator import LocalRuntimeSessionCoordinator
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_encounter_frequency_model import EncounterFrequencyState
from tools.stoneage_singleplayer_domain import (
    MapPosition, PetSlot, PetActor, PetTemplateId, EnemyVariantId, PetSkill,
    PetGrowthState, InventorySlot, InventoryItem, ItemTemplateId,
)
from tools.stoneage_singleplayer_world import HistoricalMapDefinition,HistoricalWorldTopology,LegacyWarpEdge
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY, LEGACY_SAVE_KEY, status_reference_fields
from tools.stoneage_map_world_start import load_with_status


class StartupTest(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.root.withdraw()

    def test_tk_pumps_events_before_worker_returns_and_cleans_up(self):
        ui = get_ident()
        release = Event()
        observations = []

        def ready():
            observations.append((get_ident(), self.root.title(), len(self.root.winfo_children())))
            release.set()

        def build():
            if not release.wait(5):
                raise TimeoutError("Tk stalled during input verification")
            return get_ident()

        self.root.after(10, ready)
        worker = load_with_status(self.root, build)
        self.assertNotEqual(worker, ui)
        self.assertEqual(observations, [(ui, "石器时代 · 正在启动", 1)])
        self.assertEqual(self.root.winfo_children(), [])
        self.assertFalse(self.root.tk.call("after", "info"))

    def test_cancel_before_ready_does_not_open_game_or_block_ui(self):
        release, stopped = Event(), Event()

        def build():
            try:
                release.wait(5)
                return object()
            finally:
                stopped.set()

        def close():
            self.root.tk.call(self.root.protocol("WM_DELETE_WINDOW"))

        self.root.after(10, close)
        try:
            self.assertIsNone(load_with_status(self.root, build))
        finally:
            release.set()
        self.assertTrue(stopped.wait(5))
        self.assertEqual(self.root.winfo_children(), [])
        self.assertFalse(self.root.tk.call("after", "info"))

    def test_runtime_error_propagates_to_launcher(self):
        def reject():
            raise ValueError("fixture input rejected")

        with self.assertRaisesRegex(ValueError, "fixture input rejected"):
            load_with_status(self.root, reject)
        self.assertEqual(self.root.winfo_children(), [])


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

    def test_priority_dialogue_desktop_dispatch_and_failed_frame_recovery(self):
        from tools.stoneage_map_world_priority_gate import extend_profile,IDS
        from tools.stoneage_local_runtime_core import TransitionGateDecision
        self.stack.profile=extend_profile(self.facade.coordinator.profile)
        tid=IDS[(100,11101)]
        a=self.app
        allowed=SimpleNamespace(transition_id=tid,allowed=True,execution_supported=True)
        def discover(session):
            return (allowed,) if session.player_position==MapPosition(1,0,0) else ()
        def dispatch(session,_tid):
            self.assertEqual(_tid,tid)
            return SimpleNamespace(decision=TransitionGateDecision(True,"fixture",{}),
                                  session=replace(session,player_position=MapPosition(2,1,1)))
        with patch.object(self.facade,"discover_interactions",side_effect=discover), \
             patch.object(self.facade,"dispatch_interaction",side_effect=dispatch) as call:
            a.new()
            self.assertEqual(a.priority_button.winfo_manager(),"pack")
            a.save();before=self.store.load(SAVE_KEY)
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False):
                a.priority_button.invoke()
            call.assert_not_called()
            self.viewport.fail=True
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                a.priority_button.invoke()
            self.assertEqual(call.call_count,1)
            self.assertFalse(a.ready)
            self.assertEqual(a.priority_button.winfo_manager(),"")
            self.assertEqual(self.store.load(SAVE_KEY),before)
            self.viewport.fail=False
            a.back_button.invoke()
            self.assertTrue(a.ready)
            self.assertEqual(a.session.player_position,MapPosition(1,0,0))
            self.assertFalse(a.dirty)
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                a.priority_button.invoke()
            self.assertTrue(a.ready)
            self.assertTrue(a.dirty)
            self.assertEqual(a.session.player_position,MapPosition(2,1,1))
            self.assertEqual(a.priority_button.winfo_manager(),"")
            self.assertEqual(self.store.load(SAVE_KEY),before)
            a.save()
            self.assertNotEqual(self.store.load(SAVE_KEY),before)

    def test_isolated_legacy_refused_and_paid_reference_recovery(self):
        from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference
        a=self.app
        a.allow_legacy=False
        a.new()
        before=a.session
        a.load_legacy()
        self.assertEqual(a.session,before)
        a.paid_return=PaidReturnReference(((1,8),))
        # Existing fixture has no floor40; exercise the actual control's
        # confirmation and failure recovery with a bounded mock dispatch.
        a.paid_return=SimpleNamespace(qualified=((1,8),))
        landed=replace(before,player_position=MapPosition(31401,92,27))
        with patch.object(a,"_paid_return_sites",return_value=((1,8),)), \
             patch.object(a,"_prepare_frame",side_effect=ValueError("frame rejected")):
            a.paid_return.dispatch=lambda *args,**kwargs:(landed,"REFERENCE_COMPLETE",300)
            a._refresh_paid_return(True)
            self.assertEqual(a.paid_return_button.winfo_manager(),"pack")
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=False):
                a.paid_return_button.invoke()
            self.assertEqual(a.session,before)
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True):
                a.paid_return_button.invoke()
            self.assertFalse(a.ready)
            self.assertEqual(a._pending_move.previous,before)
        a.paid_return=None
        a.back_button.invoke()
        self.assertTrue(a.ready)
        self.assertEqual(a.session,before)

    def test_source_menu_skin_preserves_existing_gates_and_callbacks(self):
        # Synthetic images test wiring only; actual private pixels remain owner-local.
        sizes={9200:(248,240),**{n:(92 if n<9261 else 88,24) for n in range(9249,9263)}}
        art={n:Image.new("RGB",size,(n%256,30,50)) for n,size in sizes.items()}
        with patch("tools.stoneage_map_world_desktop.load_classic_ui",return_value=art):
            a=MapWorldDesktop(self.root,self.facade,self.viewport,radius=1,
                              size=(960,640),classic_ui=Path("synthetic.zip"))
        self.assertEqual(str(a.map_button.cget("image")),str(a.classic_art[9250]))
        self.assertEqual(a.classic_buttons["宠物"].cget("state"),"disabled")
        a.new()
        self.assertTrue(a.ready)
        self.assertEqual(str(a.map_button.cget("image")),str(a.classic_art[9249]))
        a.save()
        raw=self.store.load(SAVE_KEY)
        a.map_button.invoke()
        self.assertTrue(a.map_open and a.map_art)
        source=a.map_grid.find_withtag("source_map_frame")
        self.assertEqual(len(source),1)
        self.assertEqual(a.map_grid.itemcget(source[0],"image"),str(a.classic_art[9200]))
        self.assertEqual(a.map_grid.coords(source[0]),[0.0,0.0])
        self.assertEqual(len(a.map_grid.find_withtag("reference_grid")),6)
        self.assertEqual(len(a.map_grid.find_withtag("player")),1)
        self.assertEqual(len(a.map_grid.coords(a.map_grid.find_withtag("player")[0])),8)
        first=a.map_grid.coords(a.map_grid.find_withtag("player")[0])
        a.move("e")
        self.assertNotEqual(a.map_grid.coords(a.map_grid.find_withtag("player")[0]),first)
        a.move("e")
        self.assertIn("地图 2  (1, 1)",a.map_info.get())
        self.assertEqual(len(a.map_grid.find_withtag("source_map_frame")),1)
        self.assertEqual(len(a.map_grid.find_withtag("reference_grid")),8)
        self.assertEqual(self.store.load(SAVE_KEY),raw)
        a.details_button.invoke()
        self.assertFalse(a.map_open)
        self.assertEqual(a.map_grid.find_all(),())
        self.assertTrue(a.details.get())
        a.map_button.invoke()
        self.assertEqual(a.details.get(),"")
        self.viewport.fail=True
        a.move("e")
        self.assertFalse(a.ready)
        self.assertFalse(a.map_open)
        self.assertEqual(a.map_grid.find_all(),())
        self.assertEqual(str(a.map_button.cget("image")),str(a.classic_art[9250]))
        self.viewport.fail=False
        a.retry_button.invoke()
        a.map_button.invoke()
        self.assertTrue(a.map_open)
        self.assertEqual(len(a.map_grid.find_withtag("source_map_frame")),1)
        a._close_classic_menu()
        self.assertEqual(a.map_grid.find_all(),())
        self.assertEqual(self.store.load(SAVE_KEY),raw)

    def _shop_app(self, *, image=None, names=False):
        from tests.test_stoneage_map_world_shop import reference, APPROACH
        from tools.stoneage_map_world_shop import COUNTER
        self.stack.world_adapter.topology = HistoricalWorldTopology(
            maps={1001:HistoricalMapDefinition(1001,30,30),
                  1000:HistoricalMapDefinition(1000,100,100)},
            legacy_warps=(LegacyWarpEdge(MapPosition(1001,14,13),MapPosition(1000,12,14)),))
        seed = self.stack.create_fresh_start(1)
        seed.position = APPROACH
        self.stack.create_fresh_start = lambda _ordinal: seed
        self.facade.initial_reference_objects = (COUNTER,)
        self.app = a = MapWorldDesktop(self.root, self.facade, self.viewport,
                                        shop=reference(names=names, image=image))
        a.new()
        self.assertTrue(a.ready, a.status.get())
        a.save()
        self.root.deiconify()
        self.root.update()
        return a

    def _click_counter(self, a):
        box = a.canvas.bbox("shop_label")
        self.assertIsNotNone(box)
        x, y = (box[0]+box[2])//2, (box[1]+box[3])//2
        a.canvas.event_generate("<Motion>", x=x, y=y)
        self.root.update()
        a.canvas.event_generate("<Button-1>", x=x, y=y)
        self.root.update()
        a.canvas.event_generate("<ButtonRelease-1>", x=x, y=y)
        self.root.update()

    def test_shop_turn_click_unchanged_save_and_no_stale_rows_on_warp(self):
        a = self._shop_app()
        original, before = a.session, self.store.load(SAVE_KEY)
        self.assertNotIn("gold", original.player_state.character.fields)
        self._click_counter(a)
        self.assertIs(a.session, original)
        self.assertEqual(self.viewport.poses[-1], ("e",0))
        self.assertTrue(a.shop_table.winfo_ismapped())
        self.assertEqual(len(a.shop_table.get_children()),17)
        first = a.shop_table.get_children()[0]
        self.assertEqual(a.shop_table.set(first, "name"), "名称未载入")
        self.assertEqual(str(a.shop_table.set(first, "id")), "0")
        self.assertFalse(a.dirty)
        self.assertEqual(self.store.load(SAVE_KEY), before)
        table = a.shop_table
        a.toggle_details()
        self.assertFalse(table.winfo_exists())
        a._close_classic_menu()
        self._click_counter(a)
        self.assertIsNotNone(a.shop_table)
        a.move("z")
        self.assertEqual(a.session.player_position.floor_id,1000)
        self.assertIsNone(a.shop_panel)
        self.assertFalse(a.canvas.find_withtag("shop_counter"))
        a._open_shop()
        self.assertIsNone(a.shop_table)
        self.assertEqual(self.store.load(SAVE_KEY), before)

    def test_shop_single_buy_and_existing_r2_save(self):
        from tools.stoneage_singleplayer_domain import PlayerState
        a=self._shop_app(names=True)
        p=a.session.player_state
        fields=dict(p.character.fields)
        fields["gold"]=130
        a.session=replace(a.session,player_state=replace(p,character=PlayerState(fields)))
        self.assertTrue(a.render())
        a.save()
        old=self.store.load(SAVE_KEY)
        self._click_counter(a)
        self.assertEqual(str(a.shop_buy_button.cget("state")),"normal")
        a.shop_table.selection_set("0")
        a.shop_buy_button.invoke()
        self.assertTrue(a.dirty)
        self.assertEqual(a.session.player_state.character.fields["gold"],65)
        self.assertEqual(a.session.player_state.inventory[InventorySlot(0)].template_id.value,0)
        self.assertIn("1/15",a.shop_balance.get())
        self.assertEqual(self.store.load(SAVE_KEY),old)
        a.shop_buy_button.invoke()
        self.assertEqual(a.session.player_state.character.fields["gold"],0)
        after=a.session
        a.shop_buy_button.invoke()
        self.assertIs(a.session,after)
        self.assertIn("石币不足",a.status.get())
        a.save()
        self.assertEqual(self.facade.continue_game(SAVE_KEY),after)
        self.assertFalse(a.dirty)

    def test_sale_quote_after_purchase_does_not_mutate(self):
        from tools.stoneage_singleplayer_domain import PlayerState
        a=self._shop_app(names=True)
        a.shop=replace(a.shop,normal_sell_rate=0.2,sell_type="OFFENCE")
        p=a.session.player_state
        fields=dict(p.character.fields)
        fields["gold"]=130
        a.session=replace(a.session,player_state=replace(p,character=PlayerState(fields)))
        self.assertTrue(a.render())
        a.save()
        self._click_counter(a)
        a.shop_table.selection_set("0")
        a.shop_buy_button.invoke()
        original,raw=a.session,self.store.load(SAVE_KEY)
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as modal:
            a.shop_sale_quote_button.invoke()
            self.assertIn("13 石币",modal.call_args.args[1])
            self.assertIn("暂不执行出售",modal.call_args.args[1])
        self.assertIs(a.session,original)
        self.assertEqual(self.store.load(SAVE_KEY),raw)

    def test_sale_selected_slot_and_save_reopen(self):
        from tools.stoneage_singleplayer_domain import PlayerState
        a=self._shop_app(names=True)
        a.shop=replace(a.shop,normal_sell_rate=0.2,sell_type="OFFENCE")
        p=a.session.player_state
        fields={**p.character.fields,"gold":130,"transmigrations":0}
        a.session=replace(a.session,player_state=replace(p,character=PlayerState(fields)))
        self.assertTrue(a.render())
        a.save()
        raw=self.store.load(SAVE_KEY)
        self._click_counter(a)
        a.shop_table.selection_set("0")
        a.shop_buy_button.invoke()
        owned=a.session
        with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=None):
            a.shop_sale_quote_button.invoke()
        self.assertIs(a.session,owned)
        with patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=1):
            a.shop_sale_quote_button.invoke()
        self.assertFalse(a.session.player_state.inventory)
        self.assertEqual(a.session.player_state.character.fields["gold"],78)
        self.assertEqual(self.store.load(SAVE_KEY),raw)
        a.save()
        self.assertEqual(self.facade.continue_game(SAVE_KEY),a.session)

    def test_shop_detail_button_reads_selected_offer_without_mutation(self):
        from tools.stoneage_map_world_shop import COUNTER
        a = self._shop_app()
        original, before = a.session, self.store.load(SAVE_KEY)
        self._click_counter(a)
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as modal:
            a.shop_detail_button.invoke()
            modal.assert_not_called()
            a.shop_table.selection_set("0")
            a.shop_detail_button.invoke()
            self.assertIn("编号 0", modal.call_args.args[1])
            self.assertIn("攻击字段原值 9 / 9", modal.call_args.args[1])
            a.shop_table.selection_set("620")
            a.shop_detail_button.invoke()
            self.assertIn("编号 620", modal.call_args.args[1])
            self.assertIn("敏捷字段原值 1 / 1", modal.call_args.args[1])
            self.facade.coordinator.occupancy_registry.remove(COUNTER.object_id)
            a.shop_detail_button.invoke()
            self.assertEqual(modal.call_count, 2)
        self.assertIs(a.session, original)
        self.assertFalse(a.dirty)
        self.assertEqual(self.store.load(SAVE_KEY), before)
        a._hide_shop()
        self.assertIsNone(a.shop_detail_button)

    def test_shop_reference_art_facing_failure_and_moved_occupant(self):
        from tools.stoneage_map_world_shop import COUNTER
        a = self._shop_app(image=Image.new("RGBA",(36,79),"green"),names=True)
        self.assertEqual(a.canvas.coords("shop_source_art"),[529.0,202.0])
        original = a.session
        self.viewport.fail = True
        self._click_counter(a)
        self.assertEqual((a.pose_key, a.pose_index), ("Down",0))
        self.assertTrue(a.ready)
        self.assertIsNone(a.shop_table)
        self.viewport.fail = False
        a.dirty = True
        self._click_counter(a)
        self.assertIs(a.session, original)
        self.assertTrue(a.dirty)
        self.assertEqual(a.shop_table.set(a.shop_table.get_children()[0],"name"),"fixture 0")
        self.facade.coordinator.occupancy_registry.move(COUNTER.object_id, MapPosition(1001,17,15))
        a._open_shop()
        self.assertIsNone(a.shop_table)
        a.render()
        self.assertFalse(a.canvas.find_withtag("shop_counter"))

    def test_repeated_frames_do_not_accumulate_npc_bindings(self):
        from tools.stoneage_village_npc_reference import VillageNpcReference
        from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject
        from tools.stoneage_map_collision_model import CHARACTER
        npc = VillageNpcReference(MapPosition(1,1,1),16207,"Fixture","Synthetic text","fixture")
        self.facade.initial_reference_objects = (LiveRuntimeObject(
            npc.object_id,CHARACTER,npc.position,True,"fixture"),)
        a = MapWorldDesktop(self.root,self.facade,self.viewport,radius=2,npc_references=(npc,))
        a.new()
        self.root.deiconify()
        self.root.update()
        original = a.canvas.tag_bind("npc_reference_0","<Button-1>")
        self.assertTrue(original)
        for _ in range(8):
            self.assertTrue(a.render())
            self.assertEqual(a.canvas.tag_bind("npc_reference_0","<Button-1>"),original)
        label = next(i for i in a.canvas.find_withtag("npc_reference_0") if a.canvas.type(i)=="text")
        x, y = map(int, a.canvas.coords(label))
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as dialog:
            a.canvas.event_generate("<Motion>",x=x,y=y)
            self.root.update()
            a.canvas.event_generate("<Button-1>",x=x,y=y)
            self.root.update()
            dialog.assert_called_once()

    def test_npc_reference_readonly_near_floor_and_save_boundary(self):
        from tools.stoneage_village_npc_reference import VillageNpcReference
        npc=VillageNpcReference(MapPosition(1,1,1),16207,"Fixture","Synthetic text","fixture")
        from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject
        from tools.stoneage_map_collision_model import CHARACTER
        self.facade.initial_reference_objects=(LiveRuntimeObject(
            npc.object_id,CHARACTER,npc.position,True,"fixture"),)
        a=MapWorldDesktop(self.root,self.facade,self.viewport,radius=2,size=(960,640),
                          npc_references=(npc,))
        a.new();a.save()
        before=self.store.load(SAVE_KEY)
        self.assertEqual(len(a.canvas.find_withtag("npc_reference")),2)
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as msg:
            # Adjacent on the current floor. No state change or file write.
            a._talk_npc(npc)
            msg.assert_called_once()
            self.assertEqual(msg.call_args.args[1],"Synthetic text")
            self.assertEqual(self.store.load(SAVE_KEY),before)
            self.assertFalse(a.dirty)
            a.move("e")
            a.move("e")
            self.assertEqual(a.session.player_position.floor_id,2)
            self.assertFalse(a.canvas.find_withtag("npc_reference"))
            a._talk_npc(npc)
            msg.assert_called_once()
            self.assertEqual(self.store.load(SAVE_KEY),before)
        self.assertFalse(npc.near(MapPosition(1,1,1)))
        self.assertFalse(npc.near(MapPosition(1,3,3)))
        self.assertFalse(npc.near(MapPosition(2,1,1)))

    def test_npc_source_art_anchor_dialogue_and_warp(self):
        from tools.stoneage_village_npc_reference import VillageNpcReference
        npc=VillageNpcReference(MapPosition(1,1,1),16207,"Fixture","Synthetic text","fixture")
        from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject
        from tools.stoneage_map_collision_model import CHARACTER
        self.facade.initial_reference_objects=(LiveRuntimeObject(
            npc.object_id,CHARACTER,npc.position,True,"fixture"),)
        with patch("tools.stoneage_map_world_desktop.load_npc_preview",
                   return_value=Image.new("RGBA",(44,94),"white")):
            a=MapWorldDesktop(self.root,self.facade,self.viewport,radius=2,size=(960,640),
                              npc_references=(npc,),npc_preview=Path("synthetic.png"))
        a.new()
        pos=a.session.player_position
        art=a.canvas.find_withtag("npc_source_art")
        self.assertEqual(len(art),1)
        self.assertEqual(a.canvas.coords(art[0]),
                         [480+(2-pos.x-pos.y)*32-23,320+(pos.x-pos.y)*24-84])
        self.assertEqual(a.canvas.itemcget(art[0],"image"),str(a.npc_photo))
        a.save()
        before=self.store.load(SAVE_KEY)
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as msg:
            a._talk_npc(npc)
            msg.assert_called_once()
        a.move("e");a.move("e")
        self.assertEqual(a.session.player_position.floor_id,2)
        self.assertFalse(a.canvas.find_withtag("npc_source_art"))
        self.assertEqual(self.store.load(SAVE_KEY),before)

    def test_village_occupancy_requires_exact_template_and_existing_rule(self):
        from hashlib import sha256
        from tools.stoneage_village_npc_reference import (
            VillageNpcReference,load_village_npc_occupancy)
        root=Path(self.temp.name)/"npc"
        (root/"genout").mkdir(parents=True)
        raw=b"{\ntemplatename=npcgen_man\nfunctionset=TownPeople\n}\n"
        path=root/"genout/npcgen.template";path.write_bytes(raw)
        refs=tuple(VillageNpcReference(MapPosition(1000,x,y),16207,"Fixture","Fixture",
                    f"genout/msg_1000_{x}_{y}") for x,y in ((97,43),(97,46)))
        rule=SimpleNamespace(classification="INHERITED_DEFAULT_OVERABLE",initial_overable=True)
        profile=SimpleNamespace(source_version="recovered25",rule_for_functionset=lambda k:rule)
        with patch("tools.stoneage_village_npc_reference.TEMPLATE_SHA",sha256(raw).hexdigest()):
            objects=load_village_npc_occupancy(root,refs,profile)
            self.assertEqual([x.object_id for x in objects],[x.object_id for x in refs])
            self.assertTrue(all(x.overable for x in objects))
            rule.initial_overable=False
            with self.assertRaisesRegex(ValueError,"source rule mismatch"):
                load_village_npc_occupancy(root,refs,profile)
            rule.initial_overable=True
            path.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                load_village_npc_occupancy(root,refs,profile)

    def test_npc_preview_hash_dimensions_and_pixels(self):
        from hashlib import sha256
        from tools.stoneage_village_npc_reference import load_npc_preview
        p=Path(self.temp.name)/"npc.png"
        im=Image.new("RGBA",(44,94),"white")
        im.save(p)
        with patch("tools.stoneage_village_npc_reference.NPC_PREVIEW_BYTES",p.stat().st_size), \
             patch("tools.stoneage_village_npc_reference.NPC_PREVIEW_SHA",sha256(p.read_bytes()).hexdigest()), \
             patch("tools.stoneage_village_npc_reference.NPC_PREVIEW_RGBA_SHA",sha256(im.tobytes()).hexdigest()):
            self.assertEqual(load_npc_preview(p).tobytes(),im.tobytes())
            p.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"identity"):
                load_npc_preview(p)

    def test_npc_source_exact_digest_and_two_distinct_placements(self):
        from hashlib import sha256
        from tools.stoneage_village_npc_reference import load_village_npc_references
        root=Path(self.temp.name)/"npc"
        (root/"genout").mkdir(parents=True)
        blocks=[]
        for x,y in ((97,43),(97,46)):
            ref=f"genout/msg_1000_{x}_{y}"
            (root/ref).write_bytes(b"fixture\n")
            blocks.append("{\nfloorid=1000\nborncorner="+f"{x},{y},{x},{y}"+
                          "\ngraphicname=16207\nname=Fixture\ncreatenum=1\ntime=0\n"+
                          "enemy=npcgen_man|file:"+ref+"\n}\n")
        raw="".join(blocks).encode("ascii")
        (root/"genout/1000npc_m.create").write_bytes(raw)
        with patch("tools.stoneage_village_npc_reference.CREATE_SHA",sha256(raw).hexdigest()), \
             patch("tools.stoneage_village_npc_reference.TEXT_SHA",sha256(b"fixture\n").hexdigest()):
            refs=load_village_npc_references(root)
            self.assertEqual([x.position for x in refs],[MapPosition(1000,97,43),MapPosition(1000,97,46)])
            self.assertEqual([x.dialogue for x in refs],["fixture","fixture"])
            (root/refs[0].source_ref).write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                load_village_npc_references(root)

    def test_classic_pack_hash_members_and_dimensions(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile
        from tools.stoneage_map_world_classic_ui import load_classic_ui,DIMENSIONS
        p=Path(self.temp.name)/"classic-ui.zip"
        with ZipFile(p,"w") as z:
            for n,size in DIMENSIONS.items():
                buf=BytesIO()
                Image.new("RGB",size,"red").save(buf,format="PNG")
                z.writestr(f"{n}.png",buf.getvalue())
        with self.assertRaisesRegex(ValueError,"校验"):
            load_classic_ui(p)
        with patch("tools.stoneage_map_world_classic_ui.PACK_SHA256",
                   sha256(p.read_bytes()).hexdigest()):
            self.assertEqual({n:im.size for n,im in load_classic_ui(p).items()},DIMENSIONS)
        with ZipFile(p,"a") as z:
            z.writestr("unexpected.txt","not admitted")
        with patch("tools.stoneage_map_world_classic_ui.PACK_SHA256",
                   sha256(p.read_bytes()).hexdigest()):
            with self.assertRaisesRegex(ValueError,"目录"):
                load_classic_ui(p)

    def test_source_status_art_uses_same_session_and_keeps_unknowns_blank(self):
        from tools.stoneage_player_creation_model import build_creation_state
        from tools.stoneage_singleplayer_domain import PlayerState
        from types import MappingProxyType
        sizes={9192:(272,360),9200:(248,240),
               **{n:(92 if n<9261 else 88,24) for n in range(9249,9263)}}
        art={n:Image.new("RGB",size,"black") for n,size in sizes.items()}
        with patch("tools.stoneage_map_world_desktop.load_classic_ui",return_value=art):
            a=MapWorldDesktop(self.root,self.facade,self.viewport,radius=1,
                              size=(960,640),classic_ui=Path("synthetic.zip"))
        a.new()
        fields=build_creation_state(1,2,3,14,6,4,0,0)
        fields.update(name="fixture",exp=17)
        a.session.player_state.character=PlayerState(MappingProxyType(fields))
        a.save()
        raw=self.store.load(SAVE_KEY)
        a.details_button.invoke()
        self.assertTrue(a.status_art)
        self.assertEqual(len(a.details_grid.find_withtag("source_status_frame")),1)
        expected={"name":"fixture","level":"1","exp":"17","mp":"100/100",
                  "charm":"60","vital":"1","strength":"2","toughness":"3",
                  "dexterity":"14","earth":"6","water":"4","fire":"0","wind":"0"}
        self.assertEqual(status_reference_fields(a.session),expected)
        for key,value in expected.items():
            items=a.details_grid.find_withtag("status_"+key)
            self.assertEqual(len(items),1)
            self.assertEqual(a.details_grid.itemcget(items[0],"text"),value)
        for key in ("hp","max_hp","attack","defense","next_exp","free_stat_points"):
            self.assertEqual(a.details_grid.find_withtag("status_"+key),())
        a.move("e")
        self.assertEqual(len(a.details_grid.find_withtag("source_status_frame")),1)
        a.map_button.invoke()
        self.assertEqual(a.details_grid.find_all(),())
        a.details_button.invoke()
        self.assertEqual(len(a.details_grid.find_withtag("status_exp")),1)
        self.viewport.fail=True
        a.move("e")
        self.assertEqual(a.details_grid.find_all(),())
        self.assertFalse(a.ready)
        self.assertEqual(self.store.load(SAVE_KEY),raw)

    def test_status_art_pack_r2_adds_exact_member_and_keeps_r1(self):
        from hashlib import sha256
        from io import BytesIO
        from zipfile import ZipFile
        from tools.stoneage_map_world_classic_ui import load_classic_ui,DIMENSIONS
        p=Path(self.temp.name)/"classic-ui-r2.zip"
        sizes={**DIMENSIONS,9192:(272,360)}
        with ZipFile(p,"w") as z:
            for n,size in sizes.items():
                buf=BytesIO()
                Image.new("RGB",size,"black").save(buf,format="PNG")
                z.writestr(f"{n}.png",buf.getvalue())
        with patch("tools.stoneage_map_world_classic_ui.PACK_R2_SHA256",
                   sha256(p.read_bytes()).hexdigest()):
            self.assertEqual({n:im.size for n,im in load_classic_ui(p).items()},sizes)
        with patch("tools.stoneage_map_world_classic_ui.PACK_SHA256",
                   sha256(p.read_bytes()).hexdigest()):
            with self.assertRaisesRegex(ValueError,"目录"):
                load_classic_ui(p)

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

    def test_old_map_is_read_only_across_warp_and_fresh_reopen(self):
        # Synthetic existing world. No standalone PET save or private files.
        original = replace(self.facade.new_game(3), world_flags=frozenset({"test-flag"}))
        state = original.player_state
        pet = PetSlot(2)
        item = InventorySlot(4)
        state.pets[pet] = PetActor(pet, EnemyVariantId(32), PetTemplateId(9), None,
                                   {"name":"fixture"}, (PetSkill(7, {}),),
                                   PetGrowthState(2, 3, 4, 5, 6, 7))
        state.default_pet_slot = pet
        state.inventory[item] = InventoryItem(item, ItemTemplateId(88), {"count":2})
        self.facade.coordinator.occupancy_registry.register_character(
            object_id="fixture", position=MapPosition(2, 0, 0),
            overable=False, provenance="fixture")
        self.facade.save_game(LEGACY_SAVE_KEY, original)
        source = self.store.load(LEGACY_SAVE_KEY)
        a = self.app
        a.resume()
        self.assertEqual(a.session, original)
        self.assertIn("facade-test", a.summary.get())
        self.assertIn("持有宠物 1", a.summary.get())
        self.assertIn("默认第 3 栏", a.summary.get())
        self.assertIn("物品 1 格", a.summary.get())
        a.details_button.invoke()
        self.assertIn("第 3 栏（默认）", a.details.get())
        self.assertIn("fixture", a.details.get())
        self.assertIn("等级 未记录", a.details.get())
        self.assertIn("已记录技能 1 项", a.details.get())
        self.assertIsNone(self.store.load(SAVE_KEY))
        a.move("e")
        a.move("e")
        self.assertIn("地图 2    (1, 1)", a.details.get())
        a.save_button.invoke()
        self.assertFalse(a.dirty)
        self.assertEqual(self.store.load(LEGACY_SAVE_KEY), source)
        other = LocalApplicationFacade(LocalRuntimeSessionCoordinator(
            stack=self.stack, persistence=LocalFilesystemPersistenceStore(Path(self.temp.name))))
        reopened = MapWorldDesktop(self.root, other, FixtureViewport(), radius=1, size=(240,160))
        reopened.resume()
        self.assertEqual(reopened.session, replace(original, player_position=MapPosition(2,1,1)))
        self.assertEqual(reopened.summary.get(), a.summary.get())
        reopened.details_button.invoke()
        self.assertEqual(reopened.details.get(), a.details.get())
        self.assertIn("fixture", other.coordinator.occupancy_registry.objects)
        newer = self.store.load(SAVE_KEY)
        reopened.legacy_button.invoke()
        self.assertEqual(reopened.session, original)
        self.assertIn("地图 1    (0, 0)", reopened.details.get())
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=False):
            reopened.save()
        self.assertEqual(self.store.load(SAVE_KEY), newer)
        self.assertEqual(self.store.load(LEGACY_SAVE_KEY), source)

    def test_new_game_needs_explicit_replacement_and_rechecks_after_question(self):
        a = self.app
        a.new()
        a.move("e")
        a.save()
        first = self.store.load(SAVE_KEY)
        a.new()
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=False) as ask:
            a.save()
        self.assertEqual(ask.call_count, 1)
        self.assertEqual(ask.call_args.kwargs["default"], "no")
        self.assertTrue(a.dirty)
        self.assertEqual(self.store.load(SAVE_KEY), first)

        def external_change(*args, **kwargs):
            self.store.save(SAVE_KEY, first + "\n")
            return True

        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", side_effect=external_change):
            a.save()
        self.assertTrue(a.dirty)
        self.assertEqual(self.store.load(SAVE_KEY), first + "\n")
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True):
            a.save()
        self.assertFalse(a.dirty)
        self.assertEqual(self.facade.continue_game(SAVE_KEY).player_position, MapPosition(1,0,0))

    def test_invalid_current_never_falls_back_or_destroys_live_session(self):
        a = self.app
        a.new()
        self.facade.save_game(LEGACY_SAVE_KEY, a.session)
        a.save()
        a.move("e")
        previous, frame = a.session, a.photo
        for bad in ('{', '{"schema":"standalone-pet-fixture"}'):
            self.store.save(SAVE_KEY, bad)
            with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True):
                a.resume()
            self.assertIn("读档失败", a.status.get())
            self.assertIs(a.session, previous)
            self.assertIs(a.photo, frame)
            self.assertTrue(a.dirty and a.ready)
            a.save()
            self.assertIn("别处更改", a.status.get())
            self.assertEqual(self.store.load(SAVE_KEY), bad)

    def test_rejected_first_frame_restores_occupancy_frequency_pose_and_progress(self):
        a = self.app
        a.new()
        a.save()
        a.move("e")
        previous, frame, summary = a.session, a.photo, a.summary.get()
        c = self.facade.coordinator
        registry = c.occupancy_registry
        registry.register_character(object_id="unsaved", position=MapPosition(2,0,0),
                                    overable=False, provenance="fixture")
        frequency = c.encounter_frequency = EncounterFrequencyState(7,1,9)
        self.viewport.fail = True
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True):
            for action in (a.resume, a.new):
                action()
                self.assertIs(c.occupancy_registry, registry)
                self.assertIs(c.encounter_frequency, frequency)
                self.assertIn("unsaved", registry.objects)
                self.assertIs(a.session, previous)
                self.assertIs(a.photo, frame)
                self.assertEqual(self.viewport.poses[-1], ("e",0))
                self.assertEqual(a.summary.get(), summary)
                self.assertTrue(a.dirty and a.ready)
        self.viewport.fail = False
        a.move("e")
        self.assertEqual(a.session.player_position, MapPosition(2,1,1))
        a.save()
        self.assertFalse(a.dirty)
        self.facade.continue_game(SAVE_KEY)
        self.assertIn("unsaved", c.occupancy_registry.objects)

    def test_failed_npc_overlay_cannot_replace_active_character_or_saved_revision(self):
        a = self.app
        a.new()
        a.save()
        original = self.store.load(SAVE_KEY)
        a.move("e")
        a.toggle_details()
        previous, revision = a.session, a.revision
        registry = self.facade.coordinator.occupancy_registry
        details = a.details.get()
        a.hometown.set("2")
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True):
            for action in (a.new, a.resume):
                with patch.object(a, "_draw_npc_references", side_effect=[ValueError("late draw"), None]) as draw:
                    action()
                self.assertEqual(draw.call_count, 2)
                self.assertIs(a.session, previous)
                self.assertTrue(a.ready and a.dirty)
                self.assertEqual(a.revision, revision)
                self.assertEqual(a.details.get(), details)
                self.assertIn("已恢复原角色", a.status.get())
                self.assertIs(self.facade.coordinator.occupancy_registry, registry)
                self.assertEqual(self.viewport.positions[-1], previous.player_position)
                self.assertEqual(self.viewport.poses[-1], ("e", 0))
                self.assertEqual(self.store.load(SAVE_KEY), original)
        a.save()
        self.assertFalse(a.dirty)
        self.assertEqual(self.facade.continue_game(SAVE_KEY), previous)

    def test_persistent_overlay_failure_disables_commands_and_recovers_the_right_character(self):
        a = self.app
        with patch.object(a, "_draw_npc_references", side_effect=ValueError("first overlay")):
            a.new()
        self.assertIsNone(a.session)
        self.assertFalse(a.ready)
        self.assertIsNone(a.photo)
        self.assertFalse(a.canvas.find_all())
        a.save()
        self.assertIsNone(self.store.load(SAVE_KEY))
        a.new()
        a.save()
        original = self.store.load(SAVE_KEY)
        a.move("e")
        previous = a.session
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True), \
                patch.object(a, "_draw_npc_references", side_effect=ValueError("late overlay")):
            a.resume()
            self.assertFalse(a.ready)
            self.assertIs(a.session, previous)
            self.assertTrue(a.dirty)
            self.assertFalse(a.npc_visible_keys)
            self.assertEqual(str(a.save_button.cget("state")), "disabled")
            self.assertIn("存档暂停", a.status.get())
            a.save()
            a.move("e")
            self.assertIs(a.session, previous)
            self.assertEqual(self.store.load(SAVE_KEY), original)
        a._recover()
        self.assertTrue(a.ready and a.dirty)
        self.assertIs(a.session, previous)
        self.assertEqual(self.store.load(SAVE_KEY), original)

    def test_rejected_back_and_game_switch_preserve_pending_walk_and_both_retry_choices(self):
        a = self.app
        a.new()
        a.save()
        original = self.store.load(SAVE_KEY)
        with patch.object(a, "_draw_npc_references", side_effect=ValueError("overlay")), \
                patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True):
            a.move("e")
            pending, target = a._pending_move, a.session
            self.assertIsNotNone(pending)
            self.assertFalse(a.ready)
            for action in (lambda: a._recover(back=True), a.resume, a.new):
                action()
                self.assertIs(a.session, target)
                self.assertFalse(a.ready)
                self.assertIs(a._pending_move, pending)
                self.assertEqual(str(a.back_button.cget("state")), "normal")
                a.save()
                self.assertEqual(self.store.load(SAVE_KEY), original)
        a._recover(back=True)
        self.assertIs(a.session, pending.previous)
        self.assertTrue(a.ready)
        self.assertFalse(a.dirty)
        self.assertIsNone(a._pending_move)

    def test_write_failure_keeps_progress_and_old_disk_bytes(self):
        a = self.app
        a.new()
        a.save()
        original = self.store.load(SAVE_KEY)
        a.move("e")
        with patch("tools.stoneage_local_filesystem_persistence.os.replace",
                   side_effect=OSError("test write failed")):
            a.save()
        self.assertTrue(a.ready and a.dirty)
        self.assertIn("存档失败", a.status.get())
        self.assertEqual(self.store.load(SAVE_KEY), original)
        self.assertFalse(list(self.store.root.glob("*.tmp")))
        a.save()
        self.assertFalse(a.dirty)
        self.assertEqual(self.facade.continue_game(SAVE_KEY), a.session)

    def test_rejected_actor_pose_after_move_never_shows_stale_frame(self):
        a = self.app
        a.new()
        with patch.object(self.viewport, "set_actor_pose", side_effect=ValueError("fixture pose")):
            a.move("e")
        self.assertEqual(a.session.player_position, MapPosition(1,1,0))
        self.assertFalse(a.ready)
        self.assertIsNone(a.photo)
        self.assertEqual(a.summary.get(), "")
        a.save()
        self.assertIsNone(self.store.load(SAVE_KEY))
        a.retry_button.invoke()
        self.assertTrue(a.ready)
        self.assertEqual(self.viewport.poses[-1], ("e", 0))

    def test_rejected_warp_retry_never_replays_walk_or_writes_disk(self):
        a = self.app
        a.new()
        a.move("e")
        a.save()
        before = self.store.load(SAVE_KEY)
        a.details_button.invoke()
        with patch.object(self.facade, "move_one_cell", wraps=self.facade.move_one_cell) as walk:
            self.viewport.fail = True
            a.move("e")
            self.assertEqual(a.session.player_position, MapPosition(2,1,1))
            a.details_button.invoke()
            self.assertEqual(a.details.get(), "")
            a.retry_button.invoke()
            a.back_button.invoke()
            self.assertFalse(a.ready)
            self.assertIsNone(a.photo)
            self.assertEqual(a.session.player_position, MapPosition(2,1,1))
            a.move("q")
            a.save()
            self.viewport.fail = False
            a.retry_button.invoke()
            self.assertTrue(a.ready and a.dirty)
            self.assertEqual(self.viewport.positions[-1], MapPosition(2,1,1))
            self.assertEqual(a.session.player_position, MapPosition(2,1,1))
            self.assertEqual(self.viewport.poses[-1], ("e",0))
            self.assertEqual(walk.call_count, 1)
        self.assertEqual(self.store.load(SAVE_KEY), before)
        a.back_button.invoke()
        self.assertEqual(a.session.player_position, MapPosition(2,1,1))

    def test_unavailable_warp_can_restore_unsaved_position_then_save(self):
        a = self.app
        a.new()
        a.save()
        before = self.store.load(SAVE_KEY)
        a.move("e")
        previous = a.session
        self.viewport.fail = True
        a.move("e")
        self.assertFalse(a.ready)
        self.viewport.fail = False
        a.back_button.invoke()
        self.assertTrue(a.ready and a.dirty)
        self.assertIs(a.session, previous)
        self.assertEqual(self.viewport.positions[-1], previous.player_position)
        self.assertEqual(self.store.load(SAVE_KEY), before)
        a.save()
        self.assertFalse(a.dirty)
        self.assertEqual(self.facade.continue_game(SAVE_KEY), previous)

    def test_return_to_saved_step_is_clean_and_new_session_forgets_failed_move(self):
        a = self.app
        a.new()
        a.save()
        self.viewport.fail = True
        a.move("e")
        self.viewport.fail = False
        a.back_button.invoke()
        self.assertTrue(a.ready)
        self.assertFalse(a.dirty)
        self.assertEqual(self.viewport.poses[-1], ("Down",0))
        a.move("e")
        self.viewport.fail = True
        a.move("e")
        self.viewport.fail = False
        a.hometown.set("3")
        with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True):
            a.new()
        a.back_button.invoke()
        a.retry_button.invoke()
        self.assertEqual(a.session.hometown_ordinal, 3)
        self.assertEqual(a.session.player_position, MapPosition(1,0,0))
        self.assertIsNone(a._pending_move)

    def test_details_only_read_this_session_and_follow_real_widget_commands(self):
        a = self.app
        a.details_button.invoke()
        self.assertEqual(a.details.get(), "")
        a.new()
        a.save()
        raw = self.store.load(SAVE_KEY)
        self.store.save("other", "standalone pet fixture")
        with patch.object(LocalFilesystemPersistenceStore, "load",
                          side_effect=AssertionError("display read another file")):
            a.details_button.invoke()
            self.assertIn("尚未持有宠物", a.details.get())
            self.assertIn("等级 1", a.details.get())
            self.assertIn("经验 未记录", a.details.get())
            self.assertFalse(a.dirty)
            a.move("e")
            self.assertIn("地图 1    (1, 0)", a.details.get())
            a.details_button.invoke()
            self.assertEqual(a.details.get(), "")
        self.assertEqual(self.store.load(SAVE_KEY), raw)

    def test_source_bounded_classic_menu_is_read_only_and_keeps_locked_actions_disabled(self):
        a = self.app
        self.root.deiconify()
        self.root.update()
        a._hide_classic_menu()
        self.root.update_idletasks()
        self.assertEqual(tuple(a.classic_buttons), ("地图", "状况", "宠物", "道具", "邮件", "相簿", "系统"))
        self.assertTrue(a.menu_reveal.winfo_ismapped())
        self.assertFalse(a.classic_menu.winfo_ismapped())
        a.menu_reveal.event_generate("<Enter>")
        self.root.update()
        self.assertTrue(a.classic_menu.winfo_ismapped())
        self.assertTrue(all(str(b.cget("state"))=="disabled" for b in a.classic_buttons.values()))
        a.new()
        a.save()
        raw = self.store.load(SAVE_KEY)
        before = a.session
        for name, button in a.classic_buttons.items():
            if name not in ("地图", "状况", "道具"):
                self.assertEqual(str(button.cget("state")), "disabled")
                button.invoke()
        with patch("tools.stoneage_map_world_desktop.messagebox.showinfo") as modal:
            self.assertEqual(str(a.inventory_button.cget("state")),"normal")
            a.inventory_button.invoke()
            self.assertIn("石币 未记录",modal.call_args.args[1])
            self.assertIn("尚未持有道具",modal.call_args.args[1])
            self.assertEqual(modal.call_count,1)
        a.details_button.invoke()
        self.assertIn("尚未持有宠物", a.details.get())
        a._close_classic_menu()
        self.root.update_idletasks()
        self.assertFalse(a.classic_menu.winfo_ismapped())
        self.assertTrue(a.menu_reveal.winfo_ismapped())
        self.assertEqual(a.details.get(), "")
        self.assertIs(a.session, before)
        self.assertFalse(a.dirty)
        self.assertEqual(self.store.load(SAVE_KEY), raw)

    def test_inventory_live_snapshot_with_source_id_zero_and_unknown_balance(self):
        from dataclasses import replace
        from types import MappingProxyType
        from tools.stoneage_map_world_desktop import inventory_reference_text
        from tools.stoneage_singleplayer_domain import PlayerState
        a=self.app
        a.new();a.save()
        before=self.store.load(SAVE_KEY)
        p=a.session.player_state
        fields=dict(p.character.fields)
        fields["gold"]=65
        slot=InventorySlot(4)
        owned=InventoryItem(slot,ItemTemplateId(0),{"name":"fixture"})
        snapshot=replace(a.session,player_state=replace(p,
            character=PlayerState(MappingProxyType(fields)),inventory={slot:owned}))
        view=inventory_reference_text(snapshot)
        self.assertIn("石币 65",view)
        self.assertIn("第 5 格  fixture  ID 0",view)
        self.assertIn("已占用物品栏 1 格",view)
        self.assertIn("武器  空",view)
        from tools.stoneage_singleplayer_domain import EquipmentSlot, EquippedItem
        eslot=EquipmentSlot(2)
        equipped=replace(snapshot,player_state=replace(snapshot.player_state,
            equipment={eslot:EquippedItem(eslot,ItemTemplateId(0),{"name":"weapon fixture"})}))
        view=inventory_reference_text(equipped)
        self.assertIn("第 5 格  fixture  ID 0",view)
        self.assertIn("武器  weapon fixture  ID 0",view)
        self.assertIn("头部  空",view)
        self.assertIn("原始穿戴、卸下及属性重算尚未开放",view)
        self.assertEqual(self.store.load(SAVE_KEY),before)
        self.assertFalse(a.dirty)
        self.assertNotEqual(a.session,snapshot)

    def test_map_panel_tracks_admitted_region_warp_and_failure_without_writes(self):
        a=self.app
        self.root.deiconify()
        a.new();a.save()
        raw=self.store.load(SAVE_KEY)
        a._show_classic_menu()
        with patch.object(self.facade,"read_viewport",side_effect=AssertionError("map panel re-read world")):
            a.map_button.invoke()
            self.assertTrue(a.map_open)
            self.assertIn("地图 1  (0, 0)",a.map_info.get())
            self.assertIn("2 × 2",a.map_info.get())
            self.assertEqual(len(a.map_grid.find_withtag("player")),1)
            a.details_button.invoke()
            self.assertFalse(a.map_open)
            a.map_button.invoke()
            self.assertEqual(a.details.get(),"")
            self.assertFalse(a.dirty)
        a.move("e")
        self.assertIn("地图 1  (1, 0)",a.map_info.get())
        self.assertIn("3 × 2",a.map_info.get())
        a.move("e")
        self.assertIn("地图 2  (1, 1)",a.map_info.get())
        self.assertIn("3 × 3",a.map_info.get())
        self.viewport.fail=True
        a.move("e")
        self.assertFalse(a.map_open)
        self.assertEqual(a.map_info.get(),"")
        self.assertEqual(a.map_grid.find_all(),())
        self.assertEqual(str(a.map_button.cget("state")),"disabled")
        self.viewport.fail=False
        a.retry_button.invoke()
        a.map_button.invoke()
        self.assertIn("地图 2",a.map_info.get())
        a._close_classic_menu()
        self.assertFalse(a.map_open)
        self.assertEqual(self.store.load(SAVE_KEY),raw)

    def test_full_roster_panel_and_recovery_buttons_fit_real_canvas(self):
        a = self.app
        a.size = (960,640)
        a.canvas.configure(width=960,height=640)
        self.root.deiconify()
        a.new()
        for i in range(5):
            slot = PetSlot(i)
            a.session.player_state.pets[slot] = PetActor(
                slot, EnemyVariantId(i+1), PetTemplateId(i+1), None,
                {"name":"甲乙丙丁"*5, "level":i+1}, ())
        a.session.player_state.default_pet_slot = PetSlot(4)
        self.assertTrue(a.render())
        a.details_button.invoke()
        self.root.update()
        self.assertIn("第 5 栏（默认）", a.details.get())
        self.assertTrue(a.panel.winfo_ismapped())
        self.assertGreaterEqual(a.panel.winfo_x(), 0)
        self.assertLessEqual(a.panel.winfo_y() + a.panel.winfo_height(), a.canvas.winfo_height())
        self.viewport.fail = True
        a.move("e")
        self.root.update()
        self.assertFalse(a.panel.winfo_ismapped())
        self.assertTrue(a.retry_button.winfo_ismapped() and a.back_button.winfo_ismapped())
        self.viewport.fail = False
        a.back_button.invoke()
        self.root.update()
        self.assertFalse(a.recovery.winfo_ismapped())
        self.assertEqual(a.session.player_state.default_pet_slot, PetSlot(4))


if __name__=="__main__":unittest.main()
