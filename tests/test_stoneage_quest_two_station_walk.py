"""Synthetic terrain, actors and widgets. Exercise planning, handlers and real temp saves."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_two_station_walk as trial
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import MapPosition


class WalkFacade(FixtureFacade):
    def __init__(self, path, registry):
        super().__init__(path)
        physical = trial.geometry_rows(trial.geometry())
        self.edges = {MapPosition(*r["source"]): SimpleNamespace(
            active=True, destination=MapPosition(*r["target"]), time_token=None, ref=r["placement"])
            for r in physical if r["placement"] in {4053, 4054, 4183, 4184, 861, 866, 870, 856}}
        self.coordinator.topology.active_warp_at = self.edges.get
        self.coordinator.topology.is_valid_position = lambda p: 0 <= p.x < 800 and 0 <= p.y < 800
        self.coordinator.occupancy_registry = registry
        self.coordinator.stack = SimpleNamespace(collision_router=object())
        self.gates, self.departures, self.reads = [], [], {}

    def new_game(self, i):
        state = super().new_game(i)
        pos = MapPosition(1006, 15, 22) if i == 1 else MapPosition(2006, 20, 16)
        self.births[-1] = replace(state, player_position=pos)
        return self.births[-1]

    def move_one_cell(self, current, *, destination):
        if tuple(trial.point(current.player_position)) in ((1000, 56, 124), (2000, 55, 93)):
            self.departures.append(current)
        edge = self.edges.get(destination)
        if edge:
            self.gates.append(edge.ref)
        return SimpleNamespace(session=replace(current, player_position=edge.destination if edge else destination),
                               resolution=SimpleNamespace(moved=True, warp_triggered=bool(edge),
                                                          encounter_suppressed=True))

    def continue_game(self, slot):
        self.reads[slot] = super().continue_game(slot)
        return self.reads[slot]


class TwoStationWalkTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        pack = self.pack = combined_pack()
        reg = self.registry = pack.live_gate.registry_provider()
        self.facade = WalkFacade(Path(self.temp.name), reg)
        self.sites = trial.stations()
        for site in self.sites.values():
            pack.live_gate.additions[site.key] = reg.register_character(
                object_id=f"synthetic-{site.floor}", position=MapPosition(site.floor, site.x, site.y),
                overable=False, provenance="synthetic")
            parts = [dict(number=n, branch=b, source_line=i, operation_keys=(), condition_keywords=(), literal={})
                     for n, b, i in ((1, "CLEAN", 9), (2, "ACCEPT", 18), (3, "REQUEST", 30))]
            pack.exchanges[site.key] = dict(key=site.key, floor=site.floor, x=site.x, y=site.y,
                    graphic=site.graphic, role="ExChangeMan", indexed=True, name="synthetic", sections=parts)
        pack.draw = lambda canvas, p, rect, size: [s.key for s in self.sites.values() if s.floor == p.floor_id]
        app = self.app = object.__new__(MapWorldDesktop)
        app.facade, app.root, app.npc_visuals = self.facade, object(), pack
        app.status, app.canvas, app.size = Mock(), Mock(), (960, 640)
        self.views = []

        def display(root, row):
            self.assertIs(root, app.root)
            win, text = Mock(), Mock()
            text.cget.return_value = "disabled"
            text.get.return_value = trial.reference.exchange_text(row)
            self.views.append((row["floor"], app.pose_key, win))
            return win, text

        def collision(**kw):
            return SimpleNamespace(decision=trial.CollisionDecision(not kw["destination_occupants"]))
        for mock in (patch.object(trial, "resolve_runtime_collision_with_occupancy", collision),
                     patch.object(trial.reference, "show_exchange", display)):
            mock.start()
            self.addCleanup(mock.stop)

    def run_walk(self):
        return trial.verify(self.app, self.facade, self.pack, self.temp)

    def test_actual_direction_gates_readonly_and_first_save_departures(self):
        result = self.run_walk()
        rows = result.pop("rows")
        self.assertEqual(result, dict(reference_views=8, save_reloads=4, position_substitutions=0,
                                     actor_changes=0, timed_entries=0, requests=0, deliveries=0))
        self.assertEqual([(r["birth"], r["station"], r["stop"]) for r in rows], [
            (1, 22, [1000, 56, 124]), (1, 21, [2000, 55, 93]),
            (2, 21, [2000, 55, 93]), (2, 22, [1000, 56, 124])])
        self.assertTrue(all(len(r["steps"]) == 1 + len(r["placements"]) and min(r["steps"]) > 0 for r in rows))
        self.assertEqual(self.facade.gates, [4054, 861, 866, 4184, 870, 856])
        self.assertEqual([(floor, pose) for floor, pose, _ in self.views],
                         [(1000, "e")]*2 + [(2000, "q")]*4 + [(1000, "e")]*2)
        self.assertTrue(all(win.destroy.call_count == 1 for _, _, win in self.views))
        self.assertEqual(len(self.facade.reads), 4)
        self.assertEqual(len(self.facade.departures), 2)
        self.assertIs(self.facade.departures[0], self.facade.reads["quest-two-station-1-22"])
        self.assertIs(self.facade.departures[1], self.facade.reads["quest-two-station-2-21"])
        for state in self.facade.reads.values():
            self.assertFalse(state.world_flags or state.player_state.inventory)
            self.assertEqual(state.player_state.character.fields["gold"], 10_000_000)
        self.assertEqual(self.facade.store.load(trial.SAVE_KEY), "preserved")

    def test_time_condition_or_wrong_landing_cannot_fall_back_to_another_gate(self):
        edge = self.facade.edges[MapPosition(1006, 10, 20)]
        for changes in (dict(time_token="M"), dict(destination=MapPosition(1000, 98, 45))):
            with patch.dict(vars(edge), changes), self.assertRaisesRegex(ValueError, "ordinary"):
                self.run_walk()
        self.assertFalse(self.facade.reads)

    def test_no_movement_substitution_or_flag_mutation(self):
        start = self.facade.new_game(1)
        self.assertRaisesRegex(ValueError, "start", trial.approach, self.facade, start, 21)
        advance = self.facade.move_one_cell

        def wrong(*args, **kwargs):
            result = advance(*args, **kwargs)
            result.session = replace(result.session, world_flags=frozenset({"modified"}))
            return result
        with patch.object(self.facade, "move_one_cell", wrong), self.assertRaises(ValueError):
            self.run_walk()
        self.assertFalse(self.views or self.facade.reads)

    def test_ambiguous_character_wrong_source_or_missing_click_binding(self):
        key = self.sites[22].key
        actor = self.pack.live_gate.additions[key]
        self.registry.upsert(replace(actor, object_id="unrelated"))
        self.assertRaisesRegex(ValueError, "actor", self.run_walk)
        self.registry.remove("unrelated")
        section = self.pack.exchanges[key]["sections"][0]
        for changes in (dict(number=True), dict(source_line=9.0), dict(branch="REQUEST")):
            with patch.dict(section, changes), self.assertRaises(ValueError):
                self.run_walk()
        self.app.canvas.tag_bind.return_value = ""
        self.assertRaisesRegex(ValueError, "registered interaction", self.run_walk)
        self.assertFalse(self.views or self.facade.reads)

    def test_no_foreign_store_occupied_slot_or_unexpected_save(self):
        other = TemporaryDirectory()
        self.addCleanup(other.cleanup)
        for workspace in (other, self.temp.name):
            self.assertRaises(ValueError, trial.verify, self.app, self.facade, self.pack, workspace)
        self.assertFalse(self.facade.births)
        slot = "quest-two-station-1-22"
        self.facade.store.save(slot, "prior")
        self.assertRaisesRegex(ValueError, "already exists", self.run_walk)
        self.assertEqual(self.facade.store.load(slot), "prior")
        with patch.object(self.app, "_open_original_exchange",
                          lambda k: self.facade.save_game(trial.SAVE_KEY, self.app.session)):
            self.assertRaisesRegex(AssertionError, "unexpected action", self.run_walk)
        self.assertEqual(self.facade.store.load(trial.SAVE_KEY), "preserved")

    def test_wrong_window_contents_close_before_any_save(self):
        win, text = Mock(), Mock()
        text.cget.return_value = "disabled"
        text.get.return_value = "unrelated"
        with patch.object(trial.reference, "show_exchange", return_value=(win, text)):
            self.assertRaisesRegex(ValueError, "editable", self.run_walk)
        win.destroy.assert_called_once_with()
        self.assertFalse(self.facade.reads)

class ThreeFiveGuardProbeTests(unittest.TestCase):
    """Synthetic collision controls, separate from private source acceptance."""

    def setUp(self):
        from tools import stoneage_quest_station_three_five as guard
        self.guard = guard
        self.origin = MapPosition(*guard.SOUTH)
        self.target = MapPosition(*guard.GUARD)
        self.occupant = object()
        self.objects = {self.origin: (), self.target: (self.occupant,)}
        self.registry = SimpleNamespace(query=lambda p: SimpleNamespace(
            objects=self.objects[p], occupants=self.objects[p]))
        self.topology = SimpleNamespace(active_warp_at=Mock(return_value=None))
        self.facade = SimpleNamespace(coordinator=SimpleNamespace(
            topology=self.topology, occupancy_registry=self.registry,
            stack=SimpleNamespace(collision_router=object())), move_one_cell=Mock())
        self.pack = SimpleNamespace(live_gate=object())
        from dataclasses import make_dataclass
        State = make_dataclass("ProbeState", [("player_position", MapPosition), ("flags", tuple)])
        self.state = State(self.origin, ())
        self.patch_actor = patch.object(guard, "_live_object", return_value=self.occupant)
        self.patch_encode = patch.object(guard.shared, "encode", side_effect=repr)
        self.collision = Mock()
        for p in (self.patch_actor, self.patch_encode,
                  patch.object(guard.shared, "resolve_runtime_collision_with_occupancy", self.collision)):
            p.start()
            self.addCleanup(p.stop)

    def outcome(self, allowed, *, moved=None, warp=False, mutate=False):
        self.collision.return_value = SimpleNamespace(decision=SimpleNamespace(
            allowed=allowed, reason="synthetic"))
        actual = allowed if moved is None else moved
        self.facade.move_one_cell.return_value = SimpleNamespace(
            resolution=SimpleNamespace(moved=actual, warp_triggered=warp),
            session=replace(self.state, player_position=self.target if actual else self.origin,
                            flags=("drift",) if mutate else ()))

    def test_guard_refusal_and_open_tile_not_original_clearance(self):
        for allowed in (False, True):
            with self.subTest(allowed=allowed):
                self.outcome(allowed)
                result = self.guard.guard_probe(self.facade, self.pack, self.state)
                self.assertEqual(result["local_step_allowed"], allowed)
                self.assertTrue(result["source_actor_present"])
                self.assertFalse(result["original_clearance_verified"])
                self.assertFalse(result["diagnostic_saved"])

    def test_absent_source_actor_does_not_claim_clearance(self):
        self.objects[self.target] = ()
        self.outcome(True)
        result = self.guard.guard_probe(self.facade, self.pack, self.state)
        self.assertFalse(result["source_actor_present"])
        self.assertFalse(result["original_clearance_verified"])

    def test_warp_collision_disagreement_and_mutation_rejected(self):
        for kwargs in ({"warp": True}, {"moved": False}, {"mutate": True}):
            with self.subTest(kwargs=kwargs):
                self.outcome(True, **kwargs)
                with self.assertRaises(ValueError):
                    self.guard.guard_probe(self.facade, self.pack, self.state)

    def test_wrong_departure_or_warp_fails_before_movement(self):
        with self.assertRaises(ValueError):
            self.guard.guard_probe(self.facade, self.pack,
                                   replace(self.state, player_position=self.target))
        self.topology.active_warp_at.return_value = object()
        with self.assertRaises(ValueError):
            self.guard.guard_probe(self.facade, self.pack, self.state)
        self.facade.move_one_cell.assert_not_called()

class ThreeFiveNativeScreenTests(unittest.TestCase):
    def test_derived_symbols_only_and_reference_counts(self):
        from tools import stoneage_quest_station_three_five_native as native
        funcs = [dict(va=100, symbol="_NPC_NPCEnemyInit", instructions=[
            (100, "push 0x1234"), (101, "call 0x5678 <" + native.ENTRY + ">")]),
            dict(va=200, symbol=native.ENTRY, instructions=[(200, "ret")]),
            dict(va=300, symbol="_unrelated", instructions=[(300, "push 0x1234")])]
        result = native.screen(funcs, {"time": [{"va": 0x1234}]})
        self.assertEqual(result["enemy_functions"], 1)
        self.assertTrue(result["numeric_entry_present"])
        self.assertEqual(result["functions"][0]["literal_references"], {"time": 1})
        self.assertEqual(result["functions"][0]["direct_targets"], {native.ENTRY: 1})
        self.assertTrue(all("instructions" not in row for row in result["functions"]))
        self.assertFalse(result["dynamic_path_verified"])

    def test_missing_or_duplicate_symbol_is_not_native_behavior(self):
        from tools import stoneage_quest_station_three_five_native as native
        self.assertFalse(native.screen([], {})["numeric_entry_present"])
        f = dict(va=100, symbol=native.ENTRY, instructions=[(100, "ret")])
        with self.assertRaises(ValueError):
            native.screen([f, f], {})



class ThreeFiveNorthRouteTests(unittest.TestCase):
    def test_source_direction_bound_and_guard_excluded(self):
        from types import SimpleNamespace
        from tools import stoneage_quest_station_three_five_north as north
        a = SimpleNamespace(source=(100,260,170),destination=(1400,20,30),condition=None)
        b = SimpleNamespace(source=(1400,20,31),destination=(100,261,171),condition=None)
        rows=north.segments({north.FORWARD:a,north.BACK:b})
        self.assertEqual(rows[0][0],north.NORTH)
        self.assertEqual(rows[1][1],north.STATION)
        self.assertEqual(rows[2][0],north.STATION)
        self.assertEqual(rows[3][1],north.NORTH)
        a.condition="clock"
        with self.assertRaises(ValueError):
            north.segments({north.FORWARD:a,north.BACK:b})
        a.condition=None
        b.destination=(100,472,297)
        with self.assertRaises(ValueError):
            north.segments({north.FORWARD:a,north.BACK:b})

class ThreeFiveWalkBranchTests(unittest.TestCase):
    def test_bounded_walk_screen_only_reports_local_numeric_evidence(self):
        from tools import stoneage_quest_three_five_walk_branch as branch
        from tools.stoneage_quest_exchange_probe import digest
        ins=[(100,"push 0x0"),(101,"push ebx"),(102,"call 900 <_CHAR_getInt>"),
             (103,"cmp eax,0x9"),(104,"jne 70 <_CHAR_walk+0xc>"),
             (105,"push edx"),(106,"push 0x5"),(107,"push ebx"),(108,"push 0x20"),
             (109,"push 0x30"),(110,"call 901 <__CHAR_setInt>"),
             (111,"jmp 71 <_CHAR_walk+0xd>"),(112,"ret"),
             (113,"push edx"),(114,"push 0x6"),(115,"push ebx"),(116,"push 0x20"),
             (117,"push 0x30"),(118,"call 901 <__CHAR_setInt>"),(119,"call 902 <_lssproto_XYD_send>")]
        result=branch.screen(ins,100,expected_hash=digest(ins))
        self.assertEqual(result["last_two_write_fields"],[5,6])
        self.assertTrue(result["coordinate_field_pair_identified"])
        self.assertEqual(result["direct_return_predicates"],1)
        pred=result["calls"][0]["local_return_predicate"]
        self.assertEqual(pred["compared_return"],9)
        self.assertFalse(pred["target_reaches_local_write"])
        self.assertTrue(pred["fallthrough_reaches_local_write"])
        self.assertFalse(result["native_walk_executed"])
        self.assertFalse(result["actual_guard_clearance_verified"])
        with self.assertRaises(ValueError):
            branch.screen(ins,100)
        self.assertIsNone(branch.argument_before([(1,"push 0x5"),(2,"push eax"),(3,"call 4 <x>")],2,0))

class ThreeFiveNativeInitTests(unittest.TestCase):
    def test_exact_controls_do_not_change_original_or_other_fields(self):
        from tools import stoneage_quest_three_five_init as init
        arg = b"dieact:0|entype:2|time=60|#warpfl:100|fixture:keep"
        rows = dict(init.variants(arg))
        self.assertEqual(rows["original"],arg)
        self.assertEqual(rows["dieact_1"],arg.replace(b"dieact:0",b"dieact:1"))
        self.assertEqual(rows["timer_61"],arg.replace(b"time=60",b"time=61"))
        self.assertEqual(rows["timer_absent"],arg.replace(b"time=60|",b""))
        self.assertEqual(rows["entype_1"],arg.replace(b"entype:2",b"entype:1"))
        with self.assertRaises(ValueError):
            init.variants(arg+b"|time=60")

    def test_unmeasured_init_never_promotes_control_differences_or_clearance(self):
        from tools import stoneage_quest_three_five_init as init
        base = dict(status="returned",result=1,work_writes=[[17,60]],coordinate_checks=[])
        rows = {k:dict(base) for k in ("original","dieact_1","timer_61","timer_absent","entype_1")}
        rows["timer_61"]["work_writes"]=[[17,61]]
        rows["dieact_1"]["coordinate_checks"]=[[100,472,293]]
        result=init.compare(rows)
        self.assertEqual(result["field_differences"]["timer_61"],[[17,60,61]])
        self.assertFalse(result["original_coordinate_validation_called"])
        self.assertTrue(result["dieact_control_coordinate_validation_called"])
        self.assertFalse(result["live_npc_initialized"])
        self.assertFalse(result["native_guard_clearance_verified"])
        rows["timer_61"]["status"]="unmeasured_contract_boundary"
        result=init.compare(rows)
        self.assertFalse(result["all_controls_returned"])
        self.assertEqual(result["field_differences"],{})


class ThreeFiveLifecycleTests(unittest.TestCase):
    def test_strict_revival_requires_every_observed_boundary(self):
        from tools import stoneage_quest_three_five_lifecycle as life
        for timer in (60,120):
            death = dict(status="returned", result=1, image=0, event=0,
                         loop_marker_present=True, clock_reads=[[0,4]],
                         character_writes=[[1,0]],work_writes=[[91,life.START]])
            rows = [dict(offset=o,status="returned",image=0,event=0,
                         loop_marker_present=True,clock_reads=[[0,4]]) for o in life.offsets(timer)]
            rows[-1].update(image=life.IMAGE,event=2,loop_marker_present=False)
            self.assertTrue(life.summarize(timer,death,rows)["strict_revival_boundary_observed"])
            rows[2].update(image=life.IMAGE,event=2,loop_marker_present=False)
            self.assertFalse(life.summarize(timer,death,rows)["strict_revival_boundary_observed"])
            rows[-1]["status"]="unmeasured_external_boundary"
            result=life.summarize(timer,death,rows)
            self.assertFalse(result["all_revival_controls_returned"])
            self.assertFalse(result["live_clearance_verified"])

    def test_unmeasured_death_never_qualifies_revival(self):
        from tools import stoneage_quest_three_five_lifecycle as life
        result=life.summarize(60,dict(status="unmeasured_cpu_boundary"),[])
        self.assertFalse(result["victory_callback_hidden_with_stubs"])
        self.assertFalse(result["strict_revival_boundary_observed"])
        self.assertFalse(result["original_battle_won"])
        with self.assertRaises(ValueError):
            life.offsets(True)


class SixJourneyTrialTests(unittest.TestCase):
    def test_detached_issue_keeps_prior_reward_and_holds_delivery(self):
        from tests.test_stoneage_quest_one_runtime import setup_pack
        from tools import stoneage_quest_station_six_trial as six
        from tools.stoneage_singleplayer_domain import InventoryItem,InventorySlot,ItemTemplateId
        from tools.stoneage_quest_one_items import marked
        from tools.stoneage_quest_one_runtime import _flag
        from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
        from tools.stoneage_quest_one_runtime import stage as one_stage
        from tools.stoneage_quest_two_station_walk import MapPosition
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tests.test_stoneage_quest_ticket_walk import FixtureFacade
        pack=setup_pack()
        binding=pack.quest_exchange_transactions.one
        facade=FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        for home in (3,4):
            state=facade.new_game(home)
            slot=InventorySlot(0)
            reward=InventoryItem(slot,ItemTemplateId(2427),marked(binding.items,home,1))
            state=replace(state,player_position=MapPosition(*six.STANDS[0][0]),
                          world_flags=_flag(home,"completed"),
                          player_state=replace(state.player_state,inventory={slot:reward}))
            self.assertEqual(one_stage(binding,state),"completed")
            before=encode(state)
            view=dict(name="fixture",image_alias=1,raw_type=16,raw_level=0,
                      source_row_sha256="a"*64,quest_six_trial=True)
            self.assertIsNone(six.transition(binding,view,state,0,(4,True)))
            active=six.transition(binding,view,state,0,(4,1))
            self.assertEqual(six.stage(binding,view,active),"active")
            self.assertEqual(encode(state),before)
            self.assertIsNone(six.transition(binding,view,active,0,(4,1)))
            active=replace(active,player_position=MapPosition(*six.STANDS[1][0]))
            carrying=six.transition(binding,view,active,1,(4,1))
            self.assertEqual(six.stage(binding,view,carrying),"carrying")
            self.assertEqual(carrying.player_state.inventory[slot],reward)
            self.assertFalse(six.offer_ready(binding,view,carrying))
            at=replace(carrying,player_position=MapPosition(*six.STANDS[0][0]))
            self.assertTrue(six.offer_ready(binding,view,at))
            self.assertTrue(all(six.transition(binding,view,at,i,(4,1)) is None for i in (0,1)))
            bad=replace(at,player_state=replace(at.player_state,inventory={slot:reward}))
            self.assertFalse(six.offer_ready(binding,view,bad))


class SeventeenJourneyTrialTests(unittest.TestCase):
    def test_request_and_missing_material_gate_hold_exact_prior_reward(self):
        from tests.test_stoneage_quest_one_runtime import setup_pack
        from tools import stoneage_quest_station_seventeen_trial as task
        from tools.stoneage_singleplayer_domain import InventoryItem,InventorySlot,ItemTemplateId,MapPosition
        from tools.stoneage_quest_one_items import marked
        from tools.stoneage_quest_one_runtime import _flag
        from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from tests.test_stoneage_quest_ticket_walk import FixtureFacade
        binding=setup_pack().quest_exchange_transactions.one
        facade=FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        for home in (3,4):
            state=facade.new_game(home)
            slot=InventorySlot(0)
            reward=InventoryItem(slot,ItemTemplateId(2427),marked(binding.items,home,1))
            state=replace(state,player_position=MapPosition(*task.route.START),
                          world_flags=_flag(home,"completed"),
                          player_state=replace(state.player_state,inventory={slot:reward}))
            view=dict(name="fixture",image_alias=1,raw_type=16,raw_level=0,
                      source_row_sha256="a"*64,quest_seventeen_trial=True)
            before=encode(state)
            self.assertIsNone(task.request(binding,view,state,(4,True)))
            successor=task.request(binding,view,state,(4,1))
            self.assertEqual(task.stage(binding,view,successor),"active")
            self.assertEqual(encode(state),before)
            self.assertEqual(successor.player_state.inventory[slot],reward)
            self.assertIsNone(task.request(binding,view,successor,(4,1)))
            self.assertIsNone(task.gate_missing(binding,view,successor))
            at=replace(successor,player_position=MapPosition(*task.route.STAND))
            self.assertEqual(task.gate_missing(binding,view,at),(2457,2458,2459))
            self.assertIsNone(task.request(binding,view,at,(4,1)))
            bad=replace(at,world_flags=at.world_flags|{"unrelated"})
            self.assertIsNone(task.gate_missing(binding,view,bad))


class SeventeenMaterialPredicateTests(unittest.TestCase):
    def test_subset_and_slot_controls_cover_exact_original_condition(self):
        from tools import stoneage_quest_seventeen_predicate as p
        cases=p.cases()
        self.assertEqual(len(cases),13)
        self.assertEqual([v for _,_,v in cases[:8]],[0]*7+[1])
        self.assertEqual(sum(v for _,_,v in cases),3)
        self.assertEqual(dict((k,v) for k,_,v in cases)["missing_in_equipped"],0)
        self.assertEqual(dict((k,v) for k,_,v in cases)["reversed_tail"],1)
        rows=[dict(case=k,items=[[s,i] for s,i in sorted(bag.items())],
                   result=want,fields=["free"],visited=[p.PASS],slots=[5],work=[[p.PERSON,96,want]],
                   item_reads=[5]) for k,bag,want in cases]
        self.assertEqual(p.compare(rows)["passed"],3)
        rows[0]["result"]=1
        with self.assertRaises(ValueError):
            p.compare(rows)


class SevenEightCarriedTrialTests(unittest.TestCase):
    def test_original_projection_keeps_both_event6_items_and_flags(self):
        from tools import stoneage_quest_station_seven_eight_trial as t
        self.assertEqual(t.expected(0),[[[5,2427],[6,2414],[7,2414]],[6],[1],1,20])
        self.assertEqual(t.expected(5),[[[5,2427],[6,2414],[7,2414],[8,1206]],[6],[1,7,8],1,20])
        self.assertEqual(t.flags(2),t.flags(1))
        self.assertEqual(t.flags(5),frozenset(("quest:seven-eight-trial:end:7","quest:seven-eight-trial:end:8")))

    def test_detached_chain_rejects_repeat_and_keeps_actual_upstream_items(self):
        from tests.test_stoneage_quest_one_runtime import setup_pack
        from tools import stoneage_quest_station_seven_eight_trial as t
        from tools import stoneage_quest_station_six_trial as six
        from tools.stoneage_quest_one_items import marked
        from tools.stoneage_quest_one_runtime import _flag
        from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,ItemTemplateId,MapPosition
        from tests.test_stoneage_quest_ticket_walk import FixtureFacade
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        binding=setup_pack().quest_exchange_transactions.one
        facade=FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        home=3
        state=facade.new_game(home)
        slot=InventorySlot(0)
        reward=InventoryItem(slot,ItemTemplateId(2427),marked(binding.items,home,1))
        view=dict(name="fixture",image_alias=1,raw_type=16,raw_level=0,
                  source_row_sha256="a"*64,quest_six_trial=True)
        state=replace(state,world_flags=_flag(home,"completed"),
                      player_position=MapPosition(*six.STANDS[0][0]),
                      player_state=replace(state.player_state,inventory={slot:reward}))
        state=six.transition(binding,view,state,0,(4,1))
        state=replace(state,player_position=MapPosition(*six.STANDS[1][0]))
        state=six.transition(binding,view,state,1,(4,1))
        views={n:dict(view,quest_seven_eight_trial=True) for n in t.NEW_IDS}
        before=dict(state.player_state.inventory)
        for i in range(5):
            stand=(20401,14+i,11)
            state=replace(state,player_position=MapPosition(*stand))
            self.assertEqual(t.stage(binding,view,views,state),i)
            self.assertIsNone(t.transition(binding,view,views,state,i,stand,(4,True)))
            result=t.transition(binding,view,views,state,i,stand,(4,1))
            self.assertIsNotNone(result)
            self.assertTrue(all(result.player_state.inventory[k]==v for k,v in before.items()))
            self.assertIsNone(t.transition(binding,view,views,result,i,stand,(4,1)))
            state=result
        self.assertEqual(t.stage(binding,view,views,state),5)
        self.assertIn(six.FLAG,state.world_flags)
        self.assertEqual(state.player_state.inventory[InventorySlot(3)].template_id.value,1206)
        broken=replace(state,world_flags=state.world_flags|{"foreign"})
        self.assertIsNone(t.stage(binding,view,views,broken))


class SeventeenConfirmationBoundaryTests(unittest.TestCase):
    def test_material_loss_recheck_is_not_actual_warp(self):
        from tools import stoneage_quest_seventeen_gate_callback as g
        from tools import stoneage_quest_seventeen_predicate as p
        rows=[];selectors=[];confirm=[]
        for label,bag,want in p.cases():
            items=[[s,v] for s,v in sorted(bag.items())]
            rows.append(dict(case=label,result=want,items=items,slots=[5],item_reads=[5]))
            selectors.append(dict(case=label,passed=want,slots=[5],item_reads=[5],
                window=[0,12 if want else 1,271],minus_test=not want,
                fields=["free","freemsg"] if want else ["free","paymsg","money"],
                work=[[29,96,1],[29,89,-1],[29,87,2]] if want else [[29,96,0]]))
            confirm.append(dict(case=label,choice=4,checks=[[g.PASS,want]],items=items,
                slots=[5],item_reads=[5],actor_reads=[],work_writes=[[29,96,want],[29,96,0]],
                boundary="_MAP_IsValidCoordinate",requested=list(g.DEST),literal_point=list(g.DEST),
                events=1,point_checks=1,hits=["FREE","WARP"],delitem_queried=True))
        cancel=dict(choice=8,boundary="RETURN",events=0,point_checks=0,field_queries=0,
                    work_writes=[[29,87,-1]])
        pred=dict(summary=dict(conjunction_verified=True),source=list(g.SITE),target=list(g.DEST),rows=rows)
        result=g.summarize(selectors,cancel,confirm,pred)
        self.assertEqual(len(result["failed_predicate_coordinate_requests"]),10)
        self.assertFalse(result["actual_transfer_executed"])
        confirm[0]["checks"]=[[g.PASS,1]]
        with self.assertRaises(ValueError):
            g.summarize(selectors,cancel,confirm,pred)


class CarriedRequestFrontierTests(unittest.TestCase):
    def test_source_terms_keep_negative_flags_and_order(self):
        from tools import stoneage_quest_station_carried_frontier as f
        self.assertEqual(f.source_terms("LV>0&ENDEV=7&ITEM=1206*2,NOWEV!=8"),
                         [[1,2,"ENDEV","=",7,None],[1,3,"ITEM","=",1206,2],[2,1,"NOWEV","!=",8,None]])
        with self.assertRaises(ValueError):
            f.source_terms("ENDEV=unreviewed")

    def test_opening_does_not_establish_accepted_task(self):
        from tools import stoneage_quest_station_carried_frontier as f
        expected=f.carried.expected(5)
        block=dict(raw_type="REQUEST",event_number=17,source_End_found=True)
        row=dict(status="return",effects=[],post=expected,wallet_changed=False,header=[0,12,234])
        self.assertEqual(f.classify(row,block,expected),"new_request_window")
        self.assertEqual(f.classify(row,dict(block,event_number=8),expected),"existing_task")
        self.assertEqual(f.classify(dict(row,effects=[["take",17]]),block,expected),"effectful_opening_held")
        self.assertEqual(f.classify(dict(row,status="unmeasured_original_boundary"),block,expected),"unmeasured")


class SeventeenCarriedRouteTests(unittest.TestCase):
    def test_exact_post_and_route_stays_ordinary(self):
        from tools import stoneage_quest_station_seventeen_carried as c
        from types import SimpleNamespace
        self.assertEqual(c.AFTER,[[[5,2427],[6,2414],[7,2414],[8,1206],[9,2505]],[6,17],[1,7,8],1,20])
        a=SimpleNamespace(ref=1,source=(20401,29,49),destination=(200,98,425),condition=None)
        b=SimpleNamespace(ref=2,source=(200,120,420),destination=(20801,30,69),condition=None)
        self.assertEqual(c.legs({1:a,2:b},(1,2))[-1][1],c.seventeen.route.START)
        b.condition="clock"
        with self.assertRaises(ValueError):
            c.legs({1:a,2:b},(1,2))


class QuizEntryPrerequisiteTests(unittest.TestCase):
    def test_ordered_thresholds_and_entry_scope(self):
        from tools import stoneage_quest_quiz_entry_prerequisite as q
        pairs=q.pairs(b"10,809.18.15,0,801.27.21")
        self.assertEqual([q.expected(v,pairs) for v in (-1,0,9,10,11)],[-1,3,3,1,1])
        self.assertEqual(q.expected(15,q.pairs(b"0,first,10,second")),1)
        for bad in (b"10",b"x,test",b"0,"):
            with self.assertRaises(ValueError):
                q.pairs(bad)
        cases=q.inventory_controls(2752)
        self.assertEqual(len(cases),10)
        self.assertEqual([k for k,_,v in cases if v is None],["equipment_zero","equipment_four"])
        self.assertEqual(dict((k,v) for k,_,v in cases)["other_ticket"],0)


class QuizEntryThresholdEvidenceTests(unittest.TestCase):
    def test_bound_numeric_summary_distinguishes_unmeasured_from_pass(self):
        from tools import stoneage_quest_quiz_entry_threshold as q
        rows=[]
        for floor in q.FLOORS:
            entries={label:int(q.TICKET in bag.values()) for label,bag in q.ticket_cases()}
            rows.append(dict(floor=floor,warp=[dict(status="returned",result=n) for n in (3,3,3,1,1)],
                             border=[dict(status="returned",result=n) for n in (-1,-1,-1,1,1)],
                             entry=[dict(case=k,status="returned",result=v) for k,v in entries.items()]))
        result=q.summarize(rows)
        self.assertTrue(result["warp_threshold_indices_match"])
        self.assertTrue(result["carried_ticket_cases_verified"])
        self.assertFalse(result["actual_warp"])
        rows[0]["entry"][0]["status"]="unmeasured_external_boundary"
        self.assertFalse(q.summarize(rows)["all_helpers_returned"])
        self.assertFalse(q.summarize(rows)["carried_ticket_cases_verified"])


    def test_negative_score_is_marshaled_as_original_x86_word(self):
        from unittest.mock import Mock
        from tools import stoneage_quest_quiz_entry_threshold as q
        probe=object.__new__(q._Quiz)
        probe.reset=Mock()
        probe.write=Mock()
        probe.invoke=Mock()
        probe.cpu=Mock()
        probe.ax=1
        probe.cpu.reg_read.return_value=0xffffffff
        probe.boundary="return"
        probe.removed=probe.ended=probe.added=probe.requested=[]
        result=probe.measure(q.BORDER,-1,b"0,one",{})
        probe.invoke.assert_called_once_with(q.BORDER,0xffffffff,q.RAM+1024)
        self.assertEqual((result["status"],result["result"]),("returned",-1))


class QuizEntryDeletionBoundaryTests(unittest.TestCase):
    def test_direct_helper_success_never_counts_as_ticket_consumption(self):
        from tools import stoneage_quest_quiz_entry_deletion as q
        rows=[]
        for item in q.CONFIGS:
            for label,bag,fail in q.cases(item):
                slots=sorted(k for k,v in bag.items() if v==item)
                removed=slots[:1] if not fail else []
                rows.append(dict(item=item,case=label,bag=sorted(bag.items()),fault=fail,
                    predicate=dict(status="returned",result=int(bool(slots))),
                    deletion=dict(status="returned",result=1,deletion_requests=slots[:1],
                                  removed=removed,after=sorted((k,v) for k,v in bag.items() if k not in removed))))
        result=q.qualify(rows)
        self.assertTrue(result["exact_single_copy_delta"])
        self.assertEqual(len(result["success_without_removal_controls"]),6)
        self.assertFalse(result["actual_consumption"])
        rows[-2]["deletion"]["removed"]=[]
        self.assertFalse(q.qualify(rows)["exact_single_copy_delta"])


class QuizTicketOriginTests(unittest.TestCase):
    def test_join_does_not_treat_group_conditions_as_variant_ids(self):
        from tools import stoneage_quest_quiz_ticket_origin as q
        v=[dict(variant=10,template=2,companion_value=800),
           dict(variant=11,template=3,companion_value=80)]
        t=[dict(template=2),dict(template=3)]
        g=[dict(group=5,appear_item=10,notappear_item=-1,variants=[dict(variant=11,weight=1)])]
        e=[dict(encounter=6,floor=800,rectangle=[0,0,49,49],event_now=0,event_end=0,
                groups=[dict(group=5,weight=1)])]
        result=q.join(v,t,g,e)
        self.assertEqual(result["variants_with_no_group"],[10])
        self.assertEqual(result["source_floors"],[800])
        self.assertEqual(result["positive_weight_paths"][0]["variant"],11)
        self.assertFalse(result["actual_ticket_obtained"])
        e[0]["groups"][0]["weight"]=0
        self.assertEqual(q.join(v,t,g,e)["source_floors"],[])

    def test_numeric_positions_separate_variant_and_encounter_operands(self):
        from tools import stoneage_quest_quiz_ticket_origin as q
        group=[b"fixture",b"21",b"10",b"10"]+[b"11"]+[b""]*9+[b"2"]+[b""]*9
        raw=b",".join(group)+b"\n"
        self.assertEqual(q.groups(raw,{10}),[])
        r=q.groups(raw,{11})[0]
        self.assertEqual(r["variants"],[dict(variant=11,slot=1,column=5,weight_column=15,weight=2)])


class QuizConfirmationOrderTests(unittest.TestCase):
    def test_negative_and_false_success_controls_are_separate(self):
        from tools import stoneage_quest_quiz_confirmation as q
        rows=[]
        for path in q.PATHS:
            item=2753 if "812" in path else 2752
            for name,bag,alloc,delete,remove in q.cases(item):
                match=[k for k,v in bag.items() if v==item]
                valid=int(bool(match))
                sequence=[["predicate_entry",item],["predicate_return",valid]]
                status="before_window_send"
                if valid:
                    sequence.append(["allocation_stub",alloc])
                    if alloc:
                        sequence.append(["deletion_stub",delete])
                        status="before_question_branch" if delete else "return"
                if status!="return":
                    sequence.append([status,0])
                rows.append(dict(path=path,item=item,case=name,bag=sorted(bag.items()),
                                 status=status,sequence=sequence,predicate_returns=[valid],
                                 removed=[min(match)] if remove else []))
        result=q.summary(rows)
        self.assertTrue(result["full_sequence_verified"])
        self.assertTrue(result["false_success_reaches_question_branch"])
        self.assertFalse(result["actual_question_run"])
        rows[0]["sequence"].insert(2,["allocation_stub",1])
        self.assertFalse(q.summary(rows)["full_sequence_verified"])


class QuizQuestionPoolTests(unittest.TestCase):
    def test_source_short_row_and_mask_projection_are_not_native_acceptance(self):
        from tools import stoneage_quest_quiz_question_pool as q
        raw=b"1,1,4,1,1,question,a,b,\n2,1,8,2,3,other,a,b\n3,1,8,4,1,other,a,,\n"
        rows,short=q.projection(raw)
        self.assertEqual(short,[2])
        meta=[v for v,_ in rows]
        self.assertEqual(q.expected_pool(meta,(1,7,12)),[0,1])
        self.assertEqual(q.expected_pool(meta,(1,1,12)),[0])
        self.assertEqual(q.expected_pool(meta,(1,4,4)),[])
        self.assertEqual(q.expected_pool(meta,(0,0,0)),[0,1])


class QuizOriginalAnswerCallbackTests(unittest.TestCase):
    def test_exact_session_size_and_score_word(self):
        from tools import stoneage_quest_quiz_answer_callback as q
        import struct
        a=q.session(3,100,2)
        b=q.session(3,100,2,q.SCORE0+1)
        self.assertEqual(len(a),q.SIZE)
        self.assertEqual(a[:8]+a[12:],b[:8]+b[12:])
        self.assertEqual(struct.unpack_from("<i",a,16+99*4)[0],3)
        self.assertEqual(struct.unpack_from("<I",a,416)[0],q.SESSION)
        for bad in (0,101):
            with self.assertRaises(ValueError):
                q.session(3,bad,2)

    def test_controls_do_not_claim_actual_session_or_warp(self):
        from tools import stoneage_quest_quiz_answer_callback as q
        source=[((1,1,1,1,1),[b"a",b"b",b"c",b""]),
                ((2,1,2,2,2),[b"a",b"b",b"c",b"d"]),
                ((3,1,4,4,1),[b"a",b"answer",b"",b""])]
        rows=[]
        for label,index,pos,displayed,select,operand,advance,delta,cancel in q.cases(source):
            for slot in (0,3,7):
                rows.append(dict(case=label,session_slot=slot,expect=dict(advance=advance,delta=delta,cancel=cancel),
                    status="before_next_question" if advance else "return",entered=True,distance_calls=1,
                    only_score_changed=True,score_before=2,score_after=2+delta,
                    released=cancel,freed_stub=cancel,slot_field=87,npc_field=100+slot,history_field=89))
        result=q.qualify(rows)
        self.assertTrue(result["all_original_answers_verified"])
        self.assertFalse(result["actual_score_settlement"])
        rows[0]["score_after"]+=1
        self.assertFalse(q.qualify(rows)["all_original_answers_verified"])


class QuizOriginalChoicePermutationTests(unittest.TestCase):
    def test_reference_preserves_duplicate_order_and_correct_position(self):
        from tools import stoneage_quest_quiz_choice_permutation as q
        self.assertEqual(q.controls(2),[(0,),(1,)])
        self.assertEqual(len(q.controls(3)),6)
        for mode in (2,3):
            for correct in range(1,mode+1):
                for draws in q.controls(mode):
                    order=q.descendant_order(mode,correct,draws)
                    self.assertEqual(sorted(order),list(range(1,mode+1)))
                    self.assertEqual(order[draws[0]],correct)
        self.assertEqual(q.descendant_order(3,3,(0,0)),q.descendant_order(3,3,(0,1)))
        self.assertNotEqual(q.descendant_order(3,2,(0,0)),q.descendant_order(3,2,(0,1)))


class QuizOriginalSessionAllocatorTests(unittest.TestCase):
    def test_eight_first_free_and_failure_controls(self):
        from tools import stoneage_quest_quiz_session_allocator as q
        self.assertEqual(len(q.initial_words())*4,q.RECORD)
        self.assertEqual(q.initial_words()[4:104],(-1,)*100)
        rows=[]
        for name,occupied,fail in q.cases():
            n=len(occupied)
            success=n<8 and not fail
            rows.append(dict(case=name,status="return",entered=True,cleanup_stub_calls=1,
                scanned_slots=list(range(min(n+1,8))),npc_base_field=83,result=int(success),
                occupied=list(occupied),injected_allocation_failure=fail,record_size=420,
                work_writes=[["person",88,0],["person",87,0],["person",89,0],
                    ["person",87,n],["npc",83+n,"scratch_session"]] if success else [],
                allocations=[[1,420]] if n<8 else [],copy_requests=int(success),
                exact_initial_record=success,unchanged_unallocated=not success))
        result=q.qualify(rows)
        self.assertTrue(result["all_original_allocator_verified"])
        self.assertFalse(result["actual_session"])
        self.assertEqual(result["session_fields"],dict(npc_base=83,slot=87,history=88,third=89))
        for i,change in ((-1,dict(work_writes=[["npc",90,"scratch_session"]])),
                         (8,dict(npc_base_field=84)),(9,dict(allocations=[])),
                         (7,dict(record_size=416)),(2,dict(occupied=[1,2])),
                         (6,dict(work_writes=rows[6]["work_writes"][::-1])),
                         (0,dict(exact_initial_record=False))):
            changed=rows.copy()
            changed[i]=dict(rows[i],**change)
            self.assertFalse(q.qualify(changed)["all_original_allocator_verified"],change)


class QuizJoinedScoreTests(unittest.TestCase):
    def test_original_ordinal_and_score_are_independent(self):
        from tools import stoneage_quest_quiz_answer_callback as q
        from tools import stoneage_quest_quiz_choice_permutation as order
        import json

        # Source row 8 is absent. Repeated labels must not collapse ordinals.
        source = [((7, 1, 1, 1, 2), [b"q", b"x", b"x", b""]),
                  ((9, 1, 2, 2, 3), [b"q", b"x", b"y", b"z"]),
                  ((10, 1, 4, 4, 1), [b"q", b"private-value", b"", b""])]
        shuffles = []
        for row, mode, correct in ((7, 2, 2), (9, 3, 3)):
            for draws in order.controls(mode):
                shuffles.append(dict(source_row=row, mode=mode, correct_source_position=correct,
                                     draws=list(draws), returned=draws[0]+1, status="return",
                                     permutation=order.descendant_order(mode, correct, draws),
                                     private_output_bytes_match=True))

        def sample(index, position, displayed, select, operand, slot):
            self.assertEqual(index, {0: 0, 3: 1, 7: 2}[slot])
            self.assertEqual(select, q.OK if index == 2 else 0)
            match = b"private-value" in operand if index == 2 else int(operand) == displayed
            return dict(status="before_next_question", entered=True, distance_calls=1,
                        only_score_changed=True, score_before=q.SCORE0, score_after=q.SCORE0+match,
                        released=False, freed_stub=False, copies=["from_session", "to_session"],
                        work_writes=[], slot_field=87, history_field=88, npc_field=83+slot,
                        session_slot=slot, history_position=position)

        probe = SimpleNamespace(sample=sample)
        report = q.check_all_rows(probe, source, shuffles)
        self.assertEqual((report["numeric_controls"], report["numeric_scored"]), (22, 8))
        self.assertEqual((report["text_controls"], report["text_scored"]), (4, 2))
        self.assertEqual(report["next_question_boundaries"], 26)
        self.assertNotIn("private-value", json.dumps(report))
        self.assertFalse(report["actual_score_settlement"])
        for change in (dict(returned=2), dict(source_row=8), dict(permutation=[1, 2]),
                       dict(private_output_bytes_match=False), dict(draws=[1])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                q.check_all_rows(probe, source, [dict(shuffles[0], **change), *shuffles[1:]])
        for changed in (shuffles[:-1], shuffles + shuffles[:1]):
            with self.assertRaises(ValueError):
                q.check_all_rows(probe, source, changed)
        for damage in (dict(copies=["from_session"]), dict(history_field=87),
                       dict(released=True), dict(status="return"), dict(score_after=q.SCORE0)):
            def corrupt(*args):
                return dict(sample(*args), **damage)
            with self.subTest(damage=damage), self.assertRaises(ValueError):
                q.check_all_rows(SimpleNamespace(sample=corrupt), source, shuffles)

    def test_final_answer_uses_valid_history_and_distinguishes_absent_warp(self):
        from tools import stoneage_quest_quiz_answer_callback as q
        from tools.stoneage_quest_exchange_probe import digest
        import struct

        source = [((i+1, 1, 1, 1, 1), []) for i in range(100)]
        choices = [dict(source_row=1, permutation=[2, 1], returned=2)]
        pools, fields = [], []
        for i in range(22):
            path = "genout/quz_812_28_14" if i == 21 else str(i)
            n = 100 if i == 21 else (1, 2, 3, 5, 5, 7, 10)[i % 7]
            pools.append(dict(path=path, status="returned", required_questions=n,
                              masks=[1, 1, 1], eligible=100, indices_sha256=digest(list(range(100)))))
            for kind in ("border", "warp"):
                if i == 21 and kind == "warp":
                    continue
                single = kind == "warp" and n <= 2
                below = -1 if single else 3
                fields.append(dict(path=path, kind=kind, thresholds=[n] if single else [n, 0], rows=[
                    dict(score=n-1, result=below, expected=below, status="returned"),
                    dict(score=n, result=1, expected=1, status="returned")]))

        def sample(index, position, displayed, select, operand, slot, *, score, prior):
            self.assertEqual((index, position, displayed, slot, prior),
                             (0, score+1, 2, 7, tuple(range(1, position))))
            data = q.session(index, position, displayed, score, prior=prior)
            self.assertEqual(struct.unpack_from("<100i", data, 16),
                             prior + (index,) + (-1,)*(100-position))
            return dict(status="before_next_question", entered=True, distance_calls=1,
                        only_score_changed=True, score_before=score, score_after=score+(operand == b"2"),
                        released=False, freed_stub=False, copies=["from_session", "to_session"],
                        work_writes=[], slot_field=87, history_field=88, npc_field=90,
                        session_slot=slot, history_position=position)

        probe = SimpleNamespace(sample=sample)
        result = q.check_last_answers(probe, source, choices, pools, fields)
        self.assertEqual(result["controls"], 44)
        self.assertEqual(result["rows"][-1]["helper_indices"], {"border": 1})
        self.assertEqual(result["rows"][0]["helper_indices"], {"border": 3, "warp": -1})
        self.assertEqual(result["rows"][4]["helper_indices"], {"border": 3, "warp": 3})
        self.assertEqual(result["rows"][5]["helper_indices"], {"border": 1, "warp": 1})
        # An internally consistent but incorrect pair must not validate itself.
        damaged = dict(fields[1], rows=[dict(fields[1]["rows"][0], result=3, expected=3)])
        with self.assertRaises(ValueError):
            q.check_last_answers(probe, source, choices, pools, [fields[0], damaged, *fields[2:]])
        self.assertFalse(result["actual_settlement"])
        for prior in ((1,), (1, 0), (1, 1), (1, 149)):
            with self.assertRaises(ValueError):
                q.session(0, 3, 2, 2, prior=prior)
        for invalid in (fields[:-1], fields + fields[:1], [dict(fields[0], rows=[]), *fields[1:]]):
            with self.assertRaises(ValueError):
                q.check_last_answers(probe, source, choices, pools, invalid)
        with self.assertRaises(ValueError):
            q.check_last_answers(probe, source, choices, [dict(pools[0], indices_sha256=""), *pools[1:]], fields)


class QuizFinalResultTests(unittest.TestCase):
    def test_release_order_and_exact_requested_destination(self):
        from tools import stoneage_quest_quiz_result_observation as q
        rows = []
        for floor in (809, 829, 849):
            for score in (9, 10):
                point = [floor, 18, 15] if score == 10 else [floor-8, 27, 21]
                events = [["branch", 2], ["work63", 0], ["work91", 10], ["field", "Warp", True], ["clear_stub", 90],
                          ["free_stub"], ["before_warp", *point]]
                rows.append(dict(floor=floor, expected_score=score, score=score, status="before_warp",
                                 events=events, session_unchanged_except_score=True, distance_calls=1,
                                 score_before=9, selector_score=score, answer_fields=[87, 88, 90],
                                 callback_copies=["from_session", "to_session"], cleared=True, free_requested=True))
        result = q.qualify(rows)
        self.assertEqual(result["exact_requests"], 6)
        self.assertFalse(result["actual_warp"])
        self.assertFalse(result["actual_free"])
        base = rows[0]["events"]
        for change in (dict(status="return"), dict(score=10), dict(free_requested=False),
                       dict(events=base[:1]+base),
                       dict(events=base+[["unmeasured_field", "person", 89]]),
                       dict(events=base[:3]+base[4:]+base[3:4]),
                       dict(events=base[:1]+[["work63", 1]]+base[2:]),
                       dict(events=rows[1]["events"]), dict(events=rows[2]["events"]),
                       dict(score_before=8), dict(selector_score=10), dict(answer_fields=[87, 88, 89]),
                       dict(events=base[:4]+[base[5],base[4],base[-1]])):
            with self.subTest(change=change):
                self.assertFalse(q.qualify([dict(rows[0], **change), *rows[1:]])["all_requests_observed"])
        with self.assertRaises(ValueError):
            q.qualify(rows[:-1])

    def test_initialized_count_and_distinct_field63_contrast(self):
        from tools import stoneage_quest_quiz_result_observation as q
        writes = [[91, 10]] + [[k, -1] for k in range(83, 91)]
        fields = [[k, True] for k in ("StartMsg", "Quiznum", "Type", "Answer", "Level")]
        start = dict(status="return", returned=1, reads=[91], writes=writes, fields=fields)
        self.assertTrue(q.initialized(start, 10))
        for damage in (dict(returned=0), dict(fields=[]), dict(status="unmeasured"),
                       dict(reads=[]), dict(writes=writes[1:]+writes[:1]),
                       dict(writes=writes[:-1]), dict(writes=writes+[writes[0]])):
            self.assertFalse(q.initialized(dict(start, **damage), 10))
        self.assertFalse(q.initialized(start, 100))
        controls = [dict(work63=1, floor=f, expected_score=n, selector_score=n, score=n,
                         score_before=9, distance_calls=1, answer_fields=[87, 88, 90],
                         session_unchanged_except_score=True, callback_copies=["from_session", "to_session"],
                         cleared=False, free_requested=False, status="before_branch4",
                         events=[["branch", 2], ["work63", 1], ["before_branch", 4]])
                    for f in (809, 829, 849) for n in (9, 10)]
        self.assertTrue(q.contrast_verified(controls))
        for change in (dict(cleared=True), dict(status="return"), dict(work63=0), dict(score_before=3),
                       dict(distance_calls=0), dict(session_unchanged_except_score=False), dict(callback_copies=[]),
                       dict(score=10), dict(events=controls[0]["events"][:-1])):
            self.assertFalse(q.contrast_verified([dict(controls[0], **change), *controls[1:]]))

    def test_pinned_all_site_controls_and_false_positive_guards(self):
        from collections import Counter
        from tools import stoneage_quest_quiz_result_observation as q
        receipt, rows = q.archived_rows()
        configs = q._load(receipt["score_source"], receipt["score_source_git_blob"])["configurations"]
        self.assertEqual(Counter(r["status"] for r in rows), receipt["counts"])
        self.assertEqual(receipt["counts"], {"before_reward": 4, "before_warp": 33, "return": 7})
        self.assertEqual(q.digest([row for row in rows if row["floor"] in q.FLOORS]),
                         receipt["unchanged_sha256"]["rows"])
        self.assertEqual([(r["floor"], r["score"], r["events"][-1][1]) for r in rows
                          if r["status"] == "before_reward"], [(800, 1, 2754), (812, 100, 2759),
                                                              (820, 1, 2754), (840, 1, 2754)])
        self.assertEqual([(r["floor"], r["score"]) for r in rows if r["status"] == "return"],
                         [(800, 0), (801, 1), (812, 99), (820, 0), (821, 1), (840, 0), (841, 1)])
        self.assertTrue(q.verify_sites(rows, configs))
        for bad in (rows[:-1], rows*2, rows[2:]+rows[:2], rows[:2]*22):
            self.assertFalse(q.verify_sites(bad, configs))
        for j, row in enumerate(rows):
            events = row["events"]
            for damage in (dict(source_sha256="wrong"), dict(floor=999), dict(work63=1),
                           dict(selector_score=-1), dict(score_before=101), dict(distance_calls=2),
                           dict(session_unchanged_except_score=False), dict(cleared=not row["cleared"]),
                           dict(events=events[:4]+[["field", "GetItem", False]]+events[4:]),
                           dict(events=events[:-1]+[["before_reward", 0]]),
                           dict(events=events[:4]+[["reward_candidates", [1], [0]]]+events[5:]),
                           dict(events=events[:2]+[["work91", 999]]+events[3:]),
                           dict(events=events[:-2]+events[-2:][::-1]),
                           dict(events=events+[["unmeasured_field", "npc", 91]])):
                with self.subTest(index=j, change=damage):
                    self.assertFalse(q.terminal_match(dict(row, **damage), configs[j//2], row["score"]))


    def test_nonterminal_source_coverage_and_frontier_guards(self):
        from tools import stoneage_quest_quiz_next_question as q
        configs = q._load(q.SCORE_SOURCE, q.SCORE_BLOB)["configurations"]
        by_floor = {c["floor"]: c for c in configs}
        keys = q.cases(configs)
        self.assertEqual(len(keys), 70)
        self.assertEqual(len({k[0] for k in keys}), 19)
        import struct
        for position, prior in ((1, ()), (2, (2,))):
            before = q.answer.session(1, position, 1, 0, prior=prior)
            for correct in (False, True):
                after = q.answered_snapshot(1, position, 1, prior, correct)
                self.assertEqual(after[:8] + after[12:], before[:8] + before[12:])
                self.assertEqual(struct.unpack_from("<i", after, 8)[0], int(correct))
        self.assertEqual([k for k in keys if k[0] == 812],
                         [(812, 100, 1, False), (812, 100, 1, True),
                          (812, 100, 99, False), (812, 100, 99, True)])
        rows = []
        for floor, total, position, correct in keys:
            f = ["_rand"]
            c = by_floor[floor]
            rows.append(dict(floor=floor, questions=total, position=position, correct=correct,
                             source_sha256=c["source_sha256"], eligible=c["eligible"],
                             history_count=position, status="before_next_service", frontier=f,
                             events=[["branch", 2], ["work63", 0], ["work91", total],
                                     ["next_frontier", *f]],
                             score_before=0, score_after=int(correct), selector_score=int(correct),
                             selector_snapshot_exact=True, only_score_changed=True,
                             answer_fields=[87, 88, 90], copies=["from_session", "to_session"],
                             distance_calls=1, cleared=False, free_requested=False,
                             actual_question_generated=False))
        self.assertTrue(q.verify(rows, configs))
        self.assertFalse(q.verify(rows[:-1], configs))
        self.assertFalse(q.verify([rows[1], rows[0], *rows[2:]], configs))
        for change in (dict(source_sha256="wrong"), dict(selector_snapshot_exact=False),
                       dict(score_after=9), dict(history_count=99), dict(free_requested=True),
                       dict(actual_question_generated=True),
                       dict(frontier=["_NPC_QuizAddItem"]),
                       dict(frontier=["__CHAR_setWorkInt", "npc", 90, -1])):
            self.assertFalse(q.verify([dict(rows[0], **change), *rows[1:]], configs))
        self.assertTrue(q.frontier_valid(["__CHAR_getChar", "npc", 7]))
        self.assertFalse(q.frontier_valid(["__CHAR_getChar", "unknown", 7]))
        self.assertFalse(q.frontier_valid(["_NPC_QuizAddItem"]))


    def test_first_admission_observed_double_field_read_and_exact_scope(self):
        from tools import stoneage_quest_quiz_first_admission as q
        archive=q.diagnostic()
        observed=archive["observation"]
        configs=q.n._load(q.n.SCORE_SOURCE,q.n.SCORE_BLOB)["configurations"]
        rows,scope,pools=observed["rows"],observed["scope"],archive["independent_pools"]
        self.assertFalse(observed["verified"])
        self.assertTrue(q.verify_scope(rows,scope,configs,pools))
        self.assertEqual(len(rows),66)
        self.assertFalse(q.verify_scope(rows[:-1],scope[:-1],configs,pools))
        self.assertFalse(q.verify_scope([rows[1],rows[0],*rows[2:]],scope,configs,pools))
        for fields in ([["EntryItem",True],["EntryStone",False]],
                       rows[0]["admission_fields"]+[["EntryItem",True]],
                       [["EntryStone",False],["EntryItem",True]]*2):
            self.assertFalse(q.verify_scope([dict(rows[0],admission_fields=fields),*rows[1:]],scope,configs,pools))
        for changed in (dict(removed_slots=[]),dict(initial_exact=False),
                        dict(question_copy_verified=False),dict(actual_allocation=True)):
            self.assertFalse(q.verify_scope([dict(rows[0],**changed),*rows[1:]],scope,configs,pools))

    def test_quiz_visual_template_and_functionset_are_separate_identities(self):
        from tools import stoneage_quest_quiz_live_bindings as q
        source=dict(key=("genout/quizman.create",0),position=q.MapPosition(800,29,19),
                    graphic=100060)
        visual=dict(key=source["key"],role="npcgen_quiz",floor=800,x=29,y=19,graphic=100060)
        service=dict(visual,role="Quiz",template_readonly=True,argument_status="EXACT_FILE",
                     parse_status="CP950_STRICT",record_disposition="additive_readonly_held")
        self.assertTrue(q.visual_service_identity(visual,service,source))
        self.assertTrue(q.visual_service_identity(visual,dict(service,record_disposition="template_readonly_held"),source))
        for change in (dict(role="Quiz"),dict(role="npcgen_janken"),dict(graphic=60),
                       dict(x=30),dict(key=("genout/quizman.create",1)),dict(floor=800.0)):
            self.assertFalse(q.visual_service_identity(dict(visual,**change),service,source))
        for change in (dict(role="npcgen_quiz"),dict(template_readonly=False),
                       dict(argument_status="HELD"),dict(parse_status="ENCODING_HELD"),
                       dict(record_disposition="unqualified"),dict(graphic=60),dict(x=30)):
            self.assertFalse(q.visual_service_identity(visual,dict(service,**change),source))
        self.assertFalse(q.visual_service_identity(visual,None,source))

    def test_unbound_desktop_quiz_guard_never_imports_research_dependencies(self):
        import builtins
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.stoneage_map_world_desktop import MapWorldDesktop
        app=object.__new__(MapWorldDesktop)
        real_import=builtins.__import__
        def guarded(name,*args,**kwargs):
            if name.startswith("tools.stoneage_quest_quiz_"):
                raise AssertionError("unbound mode imported quiz research")
            return real_import(name,*args,**kwargs)
        with patch("builtins.__import__",side_effect=guarded):
            for pack in (None,SimpleNamespace(),SimpleNamespace(quest_quiz_desktop=None)):
                app.npc_visuals=pack
                self.assertFalse(app._quiz_guard())
                self.assertFalse(app._visit_quiz(("fixture",0)))

    def test_quiz_desktop_guard_does_not_enable_unbound_reference(self):
        from tools import stoneage_quest_quiz_desktop as q
        from types import SimpleNamespace
        from unittest.mock import Mock
        a=SimpleNamespace(npc_visuals=SimpleNamespace(),status=SimpleNamespace(set=Mock()))
        self.assertIsNone(q.binding(a))
        self.assertFalse(q.guard(a))
        self.assertFalse(q.visit(a,("fixture",0)))
        a.status.set.assert_not_called()

    def test_corridor_portal_arrival_only_exact_reciprocal_pairs(self):
        from types import SimpleNamespace
        from dataclasses import replace
        from tools import stoneage_quest_quiz_corridor_world as q
        from tools.stoneage_singleplayer_world import LegacyWarpEdge
        self.assertTrue(q.portal_source_pin())
        self.assertEqual(q.diagnostic()["temporary_save_readbacks"],18)
        c=next(q.free.config(s) for s in q.free.SPECS if s[0]==12)
        p=q.MapPosition(800,14,26);back=q.MapPosition(811,29,13)
        edges={p:LegacyWarpEdge(p,back),back:LegacyWarpEdge(back,p)}
        top=SimpleNamespace(active_warp_at=lambda x:edges.get(x),
                            is_valid_position=lambda x:True)
        reg=SimpleNamespace(query=lambda x:SimpleNamespace(objects=[]))
        self.assertEqual(q.portal_pair(c,top),(p,back))
        proof=q.portal_landing(c,top,reg,lambda a,b:True)
        self.assertEqual(proof["status"],"exact_portal_arrival_verified")
        self.assertEqual(proof["reciprocal"],[811,29,13])
        self.assertEqual(proof["source_placements"],[3099,3098])
        self.assertEqual(len(proof["bidirectional"]),4)
        self.assertEqual(q.portal_landing(c,top,reg,lambda a,b:False)["status"],
                         "no_bidirectional_edge")
        for bad in (dict(c,key=[q.free.CREATE,13]),dict(c,kind="exit"),dict(c,target=[800,15,26])):
            self.assertIsNone(q.portal_pair(bad,top))
        for occupied in (p,back):
            reg.query=lambda x:SimpleNamespace(objects=[1] if x==occupied else [])
            self.assertEqual(q.portal_landing(c,top,reg,lambda a,b:True)["status"],"occupied_held")
        reg.query=lambda x:SimpleNamespace(objects=[])
        for wrong in (replace(edges[p],destination=q.MapPosition(831,29,13)),
                      replace(edges[p],time_token="1"),replace(edges[p],active=False)):
            old=edges[p];edges[p]=wrong
            self.assertIsNone(q.portal_pair(c,top))
            edges[p]=old
        del edges[back]
        self.assertIsNone(q.portal_pair(c,top))

    def test_812_exit_isolated_from_ordinary_population_and_keeps_quest_proofs(self):
        from tools import stoneage_quest_quiz_corridor_gates as gates
        from tools import stoneage_quest_quiz_corridor_callbacks as callbacks
        from tools import stoneage_quest_quiz_corridor_world as world
        config = gates.config(gates.EXIT_812)
        self.assertEqual(config["position"], [812,29,28])
        self.assertEqual(config["target"], [811,32,26])
        self.assertEqual(len(gates.SPECS), 14)
        self.assertNotIn(0, {s[0] for s in gates.SPECS})
        self.assertEqual(callbacks.expected_deletion(config, {4:2752,5:2759,6:2753,12:2752}), [12])
        self.assertEqual(callbacks.expected_deletion(config, {5:2753,19:2759}), [])
        self.assertEqual([r[-1] for r in gates.cases(config)], [0,1,1])
        with self.assertRaises(ValueError):
            world.Controller(None, None, {(gates.CREATE,0):config}, {k:{} for k in world.ALL_IDS})

    def test_quest_terminal_owners_reject_wrong_floor_and_shifted_stand(self):
        from tools import stoneage_quest_quiz_ticket_budget as budget
        from tools.stoneage_quest_exchange_sites import _load
        walk = _load("STONEAGE-QUEST-REQUEST-QUIZ-WALK-20261226.json",
                     "5ec93a53188c218651e87b1ddcd57acd3e1310ec")
        for floor, numbers in ((810, [1, 2]), (850, [4, 5])):
            self.assertEqual([r["number"] for r in budget.owner_pair(walk, floor)], numbers)
        with self.assertRaises(ValueError):
            budget.owner_pair(walk, 830)
        bad = [dict(r, stand=[810, 30, 17]) if r["number"]==1 else r for r in walk["sites"]]
        with self.assertRaises(ValueError):
            budget.owner_pair({"sites": bad}, 810)

    def test_continuous_ticket_budget_exact_slots_and_first_refusal(self):
        from tools import stoneage_quest_quiz_ticket_budget as budget
        from copy import deepcopy
        ref = budget.accepted()
        original = deepcopy(ref)
        for row in ref["branches"]:
            branch = row["branch"]
            self.assertEqual(budget.projection(row, budget.initial_bag(8, 4)), (row["events"], None))
            for quiz, hands, blocked, left in (
                (7, 3, None, [[17, 2479]]),
                (6, 3, (branch+9, 2752), [[5, 2754], [17, 2479]]),
                (7, 2, (branch+7, 2751), [[5, 2754], [10, 2752], [11, 2752], [17, 2479]]),
                (0, 0, (branch, 2752), [[17, 2479]]),
            ):
                bag = budget.initial_bag(quiz, hands)
                events, stop = budget.projection(row, bag)
                self.assertEqual(bag, budget.initial_bag(quiz, hands))
                self.assertEqual(stop, blocked)
                self.assertEqual(next(e["after"] for e in reversed(events) if "after" in e), left)
                if stop is None:
                    self.assertEqual(events[-1]["removed"], [[5, 2754]])
                else:
                    self.assertEqual(events[-1]["kind"], "ordinary_approach")
                    self.assertEqual(events[-1]["destination"][0], blocked[0])
            with self.assertRaises(ValueError):
                budget.projection(dict(row, events=row["events"][:-1]), budget.initial_bag(7, 3))
        self.assertEqual(ref, original)

    def test_continuous_corridor_exact_branch_sources_and_no_approach_portal_shortcut(self):
        from tools import stoneage_quest_quiz_corridor_continuous as q
        from types import SimpleNamespace
        from tools.stoneage_singleplayer_world import LegacyWarpEdge
        by={c["key"][1]:c for c in (q.gates.free.config(s) for s in q.gates.free.SPECS)}
        self.assertEqual([r["first"] for r in q.BRANCHES],[800,820,840])
        self.assertEqual([r["hall"] for r in q.BRANCHES],[811,811,851])
        self.assertEqual([r["entry"] for r in q.BRANCHES],[12,13,134])
        self.assertEqual(len(q.accepted_internal_sources()["chains"]["2751"]["enemy.txt"]["positive_weight_paths"]),90)
        self.assertEqual([by[r["exit"]]["target"][0] for r in q.BRANCHES],[811,811,851])
        self.assertEqual([r["exit"] for r in q.BRANCHES],[17,17,138])
        for spec,last in zip(q.BRANCHES,(810,810,850)):
            first=spec["first"]
            self.assertEqual(q.corridor_floors(spec,by.values()),(*range(first,first+10),last))
        with self.assertRaises(ValueError):
            q.corridor_floors(dict(q.BRANCHES[1],exit=78),by.values())
        for wrong in ([*range(820,830),830],[*range(820,828),827,829,810]):
            with self.assertRaises(ValueError):
                q.corridor_floors(q.BRANCHES[1],
                                  [dict(v,floor_list=wrong) if k==13 else v for k,v in by.items()])
        for r in q.BRANCHES:
            self.assertEqual(by[r["entry"]]["target"][0],r["first"])
            self.assertEqual(by[r["entry"]]["delitem"],str(r["external"])+"*1")
            script=q.issuer.original.A if r["seller"]==7 else q.issuer.original.B
            self.assertEqual(q.issuer.original.branch(script,r["level"])[1],r["external"])
        self.assertEqual(q.Counter(q.FIXTURE_BAG.values()),{2752:8,2751:4,2479:1})
        p=q.MapPosition(800,0,1);goal=q.MapPosition(800,2,1)
        portal=q.MapPosition(800,1,1)
        edge=LegacyWarpEdge(portal,q.MapPosition(811,29,13))
        graph=SimpleNamespace(is_valid_position=lambda x:x.floor_id==800 and 0<=x.x<3 and 0<=x.y<3,
                    active_warp_at=lambda x:edge if x==portal else None)
        path,end,_=q.same_floor_path(graph,p,[goal],lambda a,b:True)
        self.assertEqual(end,goal)
        self.assertNotIn(portal,path)
        self.assertEqual(path[-1],goal)
        self.assertEqual(q.same_floor_path(graph,goal,[goal],lambda a,b:False),((),goal,1))
        with self.assertRaises(ValueError):q.same_floor_path(graph,p,[portal],lambda a,b:True)
        with self.assertRaises(ValueError):q.same_floor_path(graph,p,[goal],lambda a,b:False)

    def test_internal_ticket_random_literals_keep_empty_and_duplicate_positions(self):
        from tools import stoneage_quest_quiz_internal_ticket_sources as q
        from hashlib import sha256
        raw=b"GetRandItem:11807,,11817,11817\nMessage:2751\n  GetRandItem:2751,2752"
        rows=q.literal_random_rows(raw,"fixture")
        self.assertEqual(rows,[["fixture",1,[11807,None,11817,11817],
                                sha256(b"11807,,11817,11817").hexdigest()],
                               ["fixture",3,[2751,2752],sha256(b"2751,2752").hexdigest()]])
        for bad in (b"GetRandItem:",b"GetRandItem:,,",b"GetRandItem:1*2",
                    b"GetRandItem:-1",b"GetRandItem:1, 2"):
            with self.assertRaises(ValueError):q.literal_random_rows(bad,"fixture")
        self.assertEqual(len(q.EXTRA_RANDOM),5)

    def test_internal_ticket_source_distinguishes_drop_slots_and_other_numeric_cells(self):
        from tools import stoneage_quest_quiz_internal_ticket_sources as q
        from unittest.mock import patch
        for name,prefix in q.previous.SCHEMAS.items():
            f=[b""]*(prefix+31)
            f[0]=b"fixture 2751"
            f[prefix:prefix+6]=[b"100",b"2751",b"1",b"9",b"2",b"1"]
            f[prefix+11]=b"2751";f[prefix+12]=b"2752";f[prefix+13]=b"2751"
            f[prefix+21]=b"800";f[prefix+22]=b"200";f[prefix+23]=b"0"
            raw=b",".join(f)
            rows=q.variant_rows(raw,name,2751)
            self.assertEqual([(x["item_slot"],x["item_column"],x["companion_column"],
                              x["companion_value"]) for x in rows],
                             [(1,prefix+12,prefix+22,800),(3,prefix+14,prefix+24,0)])
            self.assertEqual([x["template"] for x in rows],[2751,2751])
            self.assertEqual(len(q.variant_rows(raw,name,2752)),1)
            hit=q.numeric_hits(raw)[0]
            self.assertEqual(hit["tokens"],[[2751,4],[2752,1]])
            self.assertEqual(hit["exact_cells"],[[2751,[prefix+2,prefix+12,prefix+14]],
                                                 [2752,[prefix+13]]])
            with self.assertRaises(ValueError):q.variant_rows(raw+b"\n"+raw,name,2751)
            with self.assertRaises(ValueError):q.variant_rows(raw,name,2753)
            with (patch.object(q.previous,"templates",return_value=[dict(template=2751)]),
                  patch.object(q.previous,"groups",return_value=[dict(group=10,appear_item=None,
                      notappear_item=None,variants=[dict(variant=100,weight=2)])]),
                  patch.object(q.previous,"encounters",return_value=[dict(encounter=20,floor=800,
                      rectangle=[0,0,1,1],event_now=None,event_end=None,groups=[dict(group=10,weight=1)])])):
                result=q.table_chain(raw,name,b"",b"",b"",2751)
                self.assertEqual([p["item_slot"] for p in result["paths"]],[1,3])
                self.assertEqual([p["item_slot"] for p in result["positive_weight_paths"]],[1])
                self.assertTrue(all(p["item_id"]==2751 for p in result["paths"]))
                self.assertFalse(result["actual_drop"])
        self.assertEqual(q.numeric_hits(b"12751,27511"),[])

    def test_corridor_modern_debit_plan_atomic_position_and_scope(self):
        from tools import stoneage_quest_quiz_corridor_world as q
        from dataclasses import replace
        configs=[q.free.config(s) for s in q.free.SPECS if q.free.config(s)["kind"]!="event_held"]
        self.assertEqual(len(configs),11)
        controls=[x for c in configs for x in q.controls(c)]
        self.assertEqual(len(controls),67)
        self.assertEqual(sum(x[3] for x in controls),48)
        views={n:dict(name="fixture",image_alias=24314,raw_type=16,raw_level=0,
                      source_row_sha256=str(n)) for n in q.ALL_IDS}
        c=next(c for c in configs if c["kind"]=="entrance")
        point=q.MapPosition(811,30,21)
        start=q.fixture(point,30,{5:2752,6:2755,19:2755},views)
        before=q.encode_local_runtime_session(start)
        self.assertEqual(q.debit_plan(c,start,views),((1,2755),))
        result=q.detached_move(start,c,((1,2755),),views)
        self.assertEqual(q.native_bag(result),{5:2752,19:2755})
        self.assertEqual(result.player_position,q.MapPosition(*c["target"]))
        self.assertEqual(result.player_state.character,start.player_state.character)
        self.assertEqual(q.encode_local_runtime_session(start),before)
        self.assertIsNone(q.debit_plan(c,q.fixture(point,29,{5:2755},views),views))
        self.assertIsNone(q.debit_plan(c,q.fixture(point,50,{5:2755},views),views))
        self.assertIsNone(q.debit_plan(c,q.fixture(point,30,{5:2756},views),views))
        with self.assertRaises(ValueError):q.detached_move(start,c,((14,2755),),views)
        p=q.exchange.clone_transaction_state(start.player_state)
        k=q.InventorySlot(1);old=p.inventory[k]
        p.inventory[k]=q.InventoryItem(k,old.template_id,dict(old.view,unqualified=True))
        self.assertIsNone(q.debit_plan(c,replace(start,player_state=p),views))
        cleanup=next(c for c in configs if c["kind"]=="cleanup")
        bag={5:2755,6:2751,7:2752,8:2752,13:2754,19:2754}
        initial=q.fixture(q.MapPosition(*cleanup["position"]),99,bag,views)
        plan=q.debit_plan(cleanup,initial,views)
        self.assertEqual(plan,((1,2751),(2,2752),(3,2752),(8,2754),(14,2754)))
        self.assertEqual(q.native_bag(q.detached_move(initial,cleanup,plan,views)),{5:2755})
        special=next(q.free.config(x) for x in q.free.SPECS if q.free.config(x)["kind"]=="event_held")
        self.assertIsNone(q.debit_plan(special,initial,views))

    def test_corridor_native_diagnostic_preserves_completed_and_partial_prefix(self):
        from copy import deepcopy
        from tools import stoneage_quest_quiz_corridor_callbacks as q
        old=q.diagnostic()["observations"][0]
        new=deepcopy(old)
        def decorate(row):
            refused=(row.get("case") in ("missing","wrong","equipment_only")
                     and row["checks"]==[[q.PASS,0],[q.DELETE,0]])
            row.update(log_actor_reads=[],actor_checks=[[5144275,q.PERSON]] if refused else [],
                       time_ticket_checks=[])
        decorate(new["cancel"])
        for k in ("confirmations","invalid_coordinates","extra_cleanup"):
            for row in new[k]:decorate(row)
        self.assertTrue(q.extends_diagnostic(old,new))
        new["confirmations"][0]["effects"]=[]
        self.assertFalse(q.extends_diagnostic(old,new))
        new=deepcopy(old)
        decorate(new["cancel"])
        for k in ("confirmations","invalid_coordinates","extra_cleanup"):
            for row in new[k]:decorate(row)
        new["selectors"][0]["passed"]=1
        self.assertFalse(q.extends_diagnostic(old,new))
        self.assertEqual(len(q.LOG_READ_RETURNS),6)
        observed=q.complete_diagnostic()
        self.assertEqual(sum(x["verified"] for x in observed["observations"]),6)
        first=observed["observations"][0]
        self.assertTrue(q.extends_diagnostic(old,first))
        bad=deepcopy(first)
        refusal=next(x for x in bad["confirmations"] if x["case"]=="missing")
        refusal["actor_checks"]=[]
        self.assertFalse(q.extends_diagnostic(old,bad))
        refusal["actor_checks"]=[[5144275,q.NPC]]
        self.assertFalse(q.extends_diagnostic(old,bad))
        refusal["actor_checks"]=[[5144275,q.PERSON],[5144275,q.PERSON]]
        self.assertFalse(q.extends_diagnostic(old,bad))

    def test_corridor_selector_count_format_exact_source_only(self):
        from tools import stoneage_quest_quiz_corridor_callbacks as q
        source=b"fixture %4d"
        self.assertEqual(q.format_count_message(source,0,{source}),b"fixture    0")
        self.assertEqual(q.format_count_message(source,0xffffffff,{source}),b"fixture   -1")
        self.assertEqual(q.format_count_message(source,12345,{source}),b"fixture 12345")
        for bad in (b"fixture %n",b"fixture %4d %4d",b"fixture %8d",b"fixture %4d\0"):
            with self.assertRaises(ValueError):q.format_count_message(bad,1,{bad})
        with self.assertRaises(ValueError):q.format_count_message(source,1,{b"another %4d"})
        with self.assertRaises(ValueError):q.format_count_message(source,-1,{source})

    def test_quiz_corridor_callback_scope_and_independent_deletion_rules(self):
        from tools import stoneage_quest_quiz_corridor_callbacks as q
        from tools import stoneage_quest_quiz_issuer_world as issuer
        old=q.accepted_issuer_world()
        self.assertEqual(old["controls"],102)
        self.assertEqual(old["protected_failed_issuance"],12)
        free=issuer.accepted_free()
        configs=[c for c in free["configurations"] if c["kind"]!="event_held"]
        self.assertEqual(len(configs),11)
        self.assertEqual(sum(len(q.free.cases(c)) for c in configs),73)
        self.assertEqual(sum(x[3] for c in configs for x in q.free.cases(c)),43)
        entry=next(c for c in configs if c["kind"]=="entrance")
        item=int(entry["delitem"].split("*")[0])
        self.assertEqual(q.expected_deletion(entry,{4:item,6:item,19:item}),[6])
        self.assertEqual(q.expected_deletion(entry,{4:item}),[])
        cleanup=next(c for c in configs if c["kind"]=="cleanup")
        self.assertEqual(q.expected_deletion(cleanup,{0:2751,4:2754,5:2755,6:2756,
                        7:2752,8:2752,12:2757,13:2754,19:2754}),[7,8,13,19])
        self.assertEqual(q.split_one(b"2755*1",b"*",2),b"1")
        self.assertIsNone(q.split_one(b"2751,2752,2754",b",",4))
        with self.assertRaises(ValueError):q.split_one(b"1;2",b";",1)
        with self.assertRaises(ValueError):q.allowed_items(next(c for c in free["configurations"]
                                                    if c["kind"]=="event_held"))
        self.assertFalse(q.verify_observation(entry,{},dict(key=[],source_sha256="")))

    def test_quiz_issuer_detached_purchase_and_one_use_confirmation(self):
        from tools import stoneage_quest_quiz_issuer_world as q
        from dataclasses import replace
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.stoneage_quest_exchange_audit import Site
        views={i:dict(name="fixture",image_alias=24314,raw_type=16,raw_level=0,
                    source_row_sha256=h) for i,h in q.original.ITEM_SHA.items()}
        site=Site(("fixture",0),"file","block",2020,18,13,16065)
        bindings={("fixture",i):(replace(site,key=("fixture",i)),q.original.A,())
                  for i in range(4)}
        a=q.Controller(SimpleNamespace(),SimpleNamespace(),bindings,views)
        point=q.MapPosition(2020,17,13)
        key=site.key
        state=q.fixture(point,30,601,(),views)
        prior=q.encode_local_runtime_session(state)
        with patch.object(a,"_contact",side_effect=lambda k,s,v:k in v and q.actor_ok(s)):
            self.assertIsNone(a.open(key,state,set()))
            token=a.open(key,state,{key})
            self.assertEqual((token.item,token.fee,token.phase),(2755,600,1))
            self.assertEqual(a.confirm(key,state,{key},token,False),(state,"cancelled"))
            token=a.open(key,state,{key})
            changed=q._wallet(state,599)
            self.assertEqual(a.confirm(key,changed,{key},token,True),(changed,"stale_or_held"))
            token=a.open(key,state,{key})
            same,final=a.confirm(key,state,{key},token,True)
            self.assertIs(same,state)
            self.assertEqual(final.phase,2)
            with patch.object(q.tx,"_changed_bag",side_effect=ValueError("fixture credit fault")):
                self.assertEqual(a.commit(key,state,{key},final),(state,"transaction_held"))
            token=a.open(key,state,{key})
            _,final=a.confirm(key,state,{key},token,True)
            with patch.object(q,"_wallet",side_effect=ValueError("fixture purse fault")):
                self.assertEqual(a.commit(key,state,{key},final),(state,"transaction_held"))
            token=a.open(key,state,{key})
            _,final=a.confirm(key,state,{key},token,True)
            updated,status=a.commit(key,state,{key},final)
            self.assertEqual(status,"purchased")
            self.assertEqual(updated.player_state.character.fields["gold"],1)
            self.assertEqual(q.numeric_bag(updated),[[5,2755]])
            self.assertEqual(a.commit(key,state,{key},final),(state,"stale_or_held"))
        self.assertEqual(q.encode_local_runtime_session(state),prior)
        self.assertIsNone(a.pending)
        with self.assertRaises(ValueError):
            q.purchase(state,2755,602,0,views[2755])
        with self.assertRaises(ValueError):
            q.purchase(state,2755,600,15,views[2755])

    def test_quiz_corridor_exact_source_coordinates_and_free_controls(self):
        from tools import stoneage_quest_quiz_corridor_gates as q
        configs=[q.config(s) for s in q.SPECS]
        self.assertEqual(len(configs),14)
        self.assertEqual(len({tuple(c["key"]) for c in configs}),14)
        self.assertEqual(sum(len(q.cases(c)) for c in configs if c["kind"]!="event_held"),73)
        by={tuple(c["position"]):c for c in configs}
        self.assertEqual(by[830,33,17]["target"],[811,32,26])
        self.assertEqual(by[831,32,15]["target"],[811,34,15])
        self.assertEqual(by[831,28,20]["floor_list"],[*range(820,830),810])
        self.assertEqual(by[851,29,20]["floor_list"],list(range(840,851)))
        c=by[811,30,20]
        self.assertEqual([q.expected(c,lv,{5:2755}) for lv in (29,30,49,50)],[0,1,1,0])
        self.assertEqual(q.expected(c,30,{4:2755}),0)
        self.assertEqual(q.expected(c,30,{19:2755}),1)
        self.assertEqual(q.expected(c,30,{5:2756}),0)
        raw=b"WARP:800,14,26\nFREE:LV>29&LV<50&ITEM=2755\nMONEY:-1\nDelItem:2755*1\nFloor:800,801,802,803,804,805,806,807,808,809,810"
        q.check_fields(raw,c)
        for bad in (raw.replace(b"2755*1",b"2755"),raw.replace(b"800,14,26",b"820,14,26"),
                    raw+b"\nMONEY:0",raw+b"\nGetItem:2751"):
            with self.assertRaises(ValueError):q.check_fields(bad,c)
        with self.assertRaises(ValueError):q.cases(by[810,28,13])
        self.assertFalse(q.verify_cases(c,[]))

    def test_external_ticket_exact_full_bag_refusal_and_failed_handle_retirement(self):
        from tools import stoneage_quest_quiz_admission_ticket as q
        from copy import deepcopy
        old=q.diagnostic()
        self.assertFalse(old["verified"])
        self.assertTrue(q.verify(old["rows"]))
        for i in (32,39,46):
            r=old["rows"][i]
            c=list(q.cases())[i]
            v=r["observation"]
            self.assertEqual(v["phases"][-1]["retired"],[2001])
            self.assertEqual(v["gold"],1)
            bad=deepcopy(v)
            bad["phases"][-1]["retired"]=[]
            self.assertFalse(q.verify_row(c,bad))
        for i in (33,40,47):
            r=old["rows"][i]
            c=list(q.cases())[i]
            v=r["observation"]
            self.assertEqual(v["gold"],c.gold)
            self.assertEqual(v["phases"][2]["returns"]["ItemFullCheck"],[0])
            bad=deepcopy(v)
            bad["phases"][2]["returns"]["ItemFullCheck"]=[1]
            self.assertFalse(q.verify_row(c,bad))
            bad=deepcopy(v)
            bad["phases"][2]["gold_after"]-=1
            self.assertFalse(q.verify_row(c,bad))
        self.assertFalse(q.verify(old["rows"][:-1]))

    def test_quiz_external_ticket_source_order_and_51_controls(self):
        from tools import stoneage_quest_quiz_admission_ticket as q
        self.assertEqual([q.branch(q.A,i) for i in (0,1,29,30,49,50,69,70,99)],
            [(-1,None,0),(3,None,0),(3,None,0),(2,2755,600),(2,2755,980),
             (1,2756,2000),(1,2756,2760),(0,None,0),(0,None,0)])
        self.assertEqual([q.branch(q.B,i) for i in (0,29,30,69,70,99)],
            [(-1,None,0),(2,None,0),(1,None,0),(1,None,0),(0,2757,2800),(0,2757,3960)])
        controls=list(q.cases())
        self.assertEqual(len(controls),51)
        self.assertEqual(len({(c.path,c.label) for c in controls}),51)
        self.assertEqual(sum(c.fault is not None for c in controls),6)
        self.assertEqual(sum(c.drift_at is not None for c in controls),6)
        self.assertEqual(sum(c.decline for c in controls),3)
        raw=(b"TYPE:MESSAGE\nEVENT:LV>69\nEventEnd\n"
             b"TYPE:ACCEPT\nEVENT:LV>49\nDelStone:LV*40\nGetItem:2756\nEventEnd\n"
             b"TYPE:ACCEPT\nEVENT:LV>29\nDelStone:LV*20\nGetItem:2755\nEventEnd\n"
             b"TYPE:MESSAGE\nEVENT:LV>0\nEventEnd\n")
        self.assertEqual([x["item"] for x in q.source_sections(raw,q.A)],[None,2756,2755,None])
        for bad in (raw.replace(b"LV*20",b"LV*40"),
                    raw.replace(b"GetItem:2755",b"GetItem:2752"),
                    raw.replace(b"GetItem:2755",b"GetItem:2755\nDelItem:2751")):
            with self.assertRaises(ValueError):q.source_sections(bad,q.A)
        self.assertFalse(q.verify([]))
        self.assertFalse(q.verify_row(controls[0],dict(phases=[],terminated=False,partial={})))

    def test_janken_modern_ticket_debit_and_one_use_hand_tokens(self):
        from tools import stoneage_quest_janken_world as j
        from dataclasses import replace
        from types import SimpleNamespace
        from unittest.mock import patch
        self.assertEqual(len(j.accepted()["rounds"]),81)
        p=j.MapPosition(802,29,19)
        source=dict(key=("fixture.create",0),position=p,source_sha256="fixture",
                    create_sha256="fixture",graphic=100120,warps=((802,29,15),(801,27,21)),
                    service_fields=[("EntryItem",None),("WinWarp","802,29,15")],opaque_tokens=0)
        sites={f:dict(source,position=j.MapPosition(f,29,19)) for f in j.native.FLOORS}
        row=dict(key=source["key"],role="Janken",floor=802,x=29,y=19,graphic=100120)
        service=dict(row,argument_status="EXACT_FILE",parse_status="CP950_STRICT",model=None,
                     fields=source["service_fields"],opaque_tokens=0)
        self.assertTrue(j.visual_service_identity(row,service,source))
        for changed in (dict(role="npcgen_janken"),dict(role="npcgen_quiz"),dict(x=30),dict(graphic=120)):
            self.assertFalse(j.visual_service_identity(dict(row,**changed),service,source))
        for changed in (dict(role="Quiz"),dict(template_readonly=True),
                        dict(record_disposition="additive_readonly_held"),dict(model="fixture"),
                        dict(fields=[]),dict(opaque_tokens=1),dict(argument_status="MISSING_FILE")):
            self.assertFalse(j.visual_service_identity(row,dict(service,**changed),source))
        self.assertEqual(len(j.fixed_roles()),9)
        self.assertEqual(j.diagnostic()["live"]["qualified_targets"],18)
        view=dict(name="fixture",image_alias=24314,raw_type=16,raw_level=0,source_row_sha256=j.ITEM_SHA)
        other=dict(view,source_row_sha256="fixture-other")
        a=j.Controller(SimpleNamespace(),SimpleNamespace(),sites,view)
        stand=j.MapPosition(802,29,20)
        start=j.fixture(stand,view,other)
        empty=j.fixture(stand,view,other,tickets=False)
        key=source["key"]
        original=j.encode_local_runtime_session(start)
        with patch.object(a,"_contact",return_value=True):
            self.assertIsNone(a.open(key,empty,{key}))
            q=a.open(key,start,{key})
            self.assertEqual(q.slot,1)
            self.assertEqual(a.confirm(key,start,{key},q,False),(start,"cancelled"))
            q=a.open(key,start,{key})
            self.assertEqual(a.confirm(key,replace(start),{key},q,True),(replace(start),"stale_or_held"))
            admitted,token=a.confirm(key,start,{key},a.open(key,start,{key}),True)
            self.assertIsInstance(token,j.Hand)
            self.assertFalse(a.save_allowed())
            self.assertNotIn(j.InventorySlot(1),admitted.player_state.inventory)
            self.assertIn(j.InventorySlot(13),admitted.player_state.inventory)
            with self.assertRaises(ValueError):
                a.play(key,admitted,{key},token,4,lambda:0)
            with self.assertRaises(ValueError):
                a.play(key,admitted,{key},token,3,lambda:-1)
            same,tie=a.play(key,admitted,{key},token,3,lambda:0)
            self.assertIs(same,admitted)
            self.assertEqual(tie.ties,1)
            self.assertEqual(a.play(key,admitted,{key},token,3,lambda:1),(admitted,"stale"))
            same,finish=a.play(key,admitted,{key},tie,3,lambda:1)
            self.assertIs(same,admitted)
            self.assertEqual((finish.verdict,finish.target,finish.action),("win",(802,29,15),13))
            self.assertEqual(a.cancel(key,admitted,finish),(admitted,"stale"))
            self.assertEqual(j.encode_local_runtime_session(start),original)
        self.assertFalse(a.save_allowed())

    def test_janken_public_callback_gates_and_tie_replay_controls(self):
        from tools import stoneage_quest_janken_callbacks as j
        accepted=j.accepted()
        self.assertEqual(len(j.admission_cases()),12)
        self.assertEqual([j.outcome(s,d) for s in j.HANDS for d in j.DRAWS],
                         ["tie","win","lose","lose","tie","win","win","lose","tie"])
        with self.assertRaises(ValueError):j.outcome(4,0)
        before=[[6,2751],[18,2751]]
        case=next(c for c in j.admission_cases() if c[0]=="duplicate")
        helper=next(c for c in accepted["inventory_controls"] if c["case"]=="duplicate")
        cfg=accepted["configurations"][0]
        row=dict(status="returned",distance_calls=1,draw_values=[],warps=[],watch=[],action_writes=[],
                 before=before,after=[[18,2751]],selectors=[1],fields=[["EntryItem",True]],source_reads=1,
                 windows=[j.SELECT_WINDOW],helper_returns=[[j.j.CHECK,1],[j.j.DELETE,1]],
                 slot_reads=helper["predicate"]["slot_reads"]+helper["deletion"]["slot_reads"],
                 item_reads=helper["predicate"]["item_reads"]+helper["deletion"]["item_reads"],
                 requests=[6],removed=[6],log_calls=1,events=[["selector",1],["field","EntryItem",True],
                 ["check_enter"],["check_return",1],["delete_enter"],["delete_return",1],["window",j.MAIN]])
        self.assertTrue(j.matches_admission(row,helper,case))
        self.assertFalse(j.matches_admission(dict(row,removed=[6,18]),helper,case))
        self.assertFalse(j.matches_admission(dict(row,windows=[]),helper,case))
        bag=row["after"]
        tie=dict(status="returned",distance_calls=1,before=bag,after=bag,slot_reads=[],item_reads=[],
                 requests=[],removed=[],log_calls=0,draw_values=[0],selectors=[2],fields=[],
                 windows=[j.SELECT_WINDOW],source_reads=1,helper_returns=[],warps=[],watch=[],
                 action_writes=[],events=[["judge",3],["draw",0],["selector",2],["window",j.MAIN]])
        self.assertTrue(j.matches_hand(tie,cfg,3,0,bag))
        self.assertFalse(j.matches_hand(dict(tie,removed=[18]),cfg,3,0,bag))
        self.assertFalse(j.matches_hand(dict(tie,warps=[cfg["win"]]),cfg,3,0,bag))
        self.assertFalse(j.matches_hand(tie,cfg,3,1,bag))

    def test_janken_source_fields_and_exact_original_helper_controls(self):
        from tools import stoneage_quest_janken_native as j
        self.assertEqual(j.accepted_pixel()["pixel_proof"]["positions"],61)
        raw=b"MainMsg:fixture\nEntryItem:2751*1\nNoItem:fixture\nWinWarp:802,29,15\nLoseWarp:801,27,21"
        self.assertEqual(j.warp(j.fields(raw)[b"WinWarp"]),[802,29,15])
        for bad in (raw+b"\nEntryItem:2751*1",raw+b"\nWinItem:2751",raw.replace(b"2751*1",b"2751*2")):
            with self.assertRaises(ValueError):j.fields(bad)
        for bad in (b"802,29",b"802.29.15",b"802,29,15junk"):
            with self.assertRaises(ValueError):j.warp(bad)
        configs=[dict(floor=f,source_sha256=str(f),win=[f,29,15],lose=[f-1,27,21]) for f in j.FLOORS]
        targets=[dict(floor=c["floor"],source_sha256=c["source_sha256"],judge=i,status="returned",
                      fields=[("WinWarp","LoseWarp")[i]],target=c[("win","lose")[i]])
                 for c in configs for i in (0,1)]
        rows=[]
        for case,bag,fault in j.cases():
            want=sorted(k for k,v in bag.items() if v==j.TICKET)[:1]
            before=[list(v) for v in sorted(bag.items())]
            removed=[] if fault else want
            pred=dict(status="returned",result=int(bool(want)),requests=[],removed=[],after=before)
            deletion=dict(status="returned",result=1,requests=want,removed=removed,
                          after=[v for v in before if v[0] not in removed])
            rows.append(dict(case=case,bag=before,fault=fault,predicate=pred,deletion=deletion))
        self.assertTrue(j.qualify(rows,targets,configs))
        self.assertFalse(j.qualify(rows[:-1],targets,configs))
        self.assertFalse(j.qualify(rows,[dict(targets[0],target=[800,0,0]),*targets[1:]],configs))
        self.assertFalse(j.qualify([dict(rows[0],predicate=dict(rows[0]["predicate"],result=1)),*rows[1:]],targets,configs))

    def test_quiz_owner_manifest_r2_corrects_only_pinned_carrier_typo(self):
        from tools import stoneage_quest_quiz_owner_inputs as q
        from tools.stoneage_private_scene_source_r2 import BUNDLE_SIZE,BUNDLE_SHA
        m=q.manifest()
        self.assertEqual(m["carrier"],dict(bytes=BUNDLE_SIZE,sha256=BUNDLE_SHA))
        self.assertEqual(len(m["carrier"]["sha256"]),64)
        old=q.n._load(q.R1_NAME,q.R1_BLOB)
        self.assertEqual(old["carrier"]["sha256"],BUNDLE_SHA+"f")
        self.assertEqual(m,dict(old,schema="stoneage.quest.quiz.owner_inputs.r2",
                                carrier=dict(bytes=BUNDLE_SIZE,sha256=BUNDLE_SHA)))
        observation=dict(verified=True,compact_blob=q.BLOB,manifest_bytes=22107)
        self.assertEqual(q.historical_projection(observation),
                         dict(verified=True,compact_blob=q.R1_BLOB,manifest_bytes=22108))
        with self.assertRaises(ValueError):
            q.historical_projection(dict(observation,compact_blob=q.R1_BLOB))

    def test_quiz_owner_local_question_install_is_exact_nonoverwriting(self):
        from tools import stoneage_quest_quiz_owner_inputs as q
        from tools import stoneage_map_world_portable_npc as extraction
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        from hashlib import sha256
        self.assertEqual(len(q.manifest()["sites"]),22)
        data=b"synthetic input fixture only"
        pin=(len(data),sha256(data).hexdigest())
        with TemporaryDirectory() as folder:
            root=Path(folder)
            old=root/"untouched.save"
            old.write_bytes(b"preserved")
            carrier=root/"fixture.rar";carrier.write_bytes(b"carrier fixture")
            seven=root/"extractor";seven.write_bytes(b"extractor fixture")
            def extract(seven_arg,carrier_arg,rows,suffix,expected,target):
                self.assertEqual((seven_arg,carrier_arg,suffix,expected),
                                 (seven,carrier,"/gmsv/data/question.txt",pin))
                target.write_bytes(data)
            with (patch.object(extraction,"archive_members",return_value=[("fixture",len(data))]) as members,
                  patch.object(extraction,"extract_exact",side_effect=extract) as stream):
                self.assertTrue(q._install_one(root,carrier,seven,pin,"gmsv/data/question.txt"))
                self.assertFalse(q._install_one(root,carrier,seven,pin,"gmsv/data/question.txt"))
                self.assertEqual(members.call_count,1)
                self.assertEqual(stream.call_count,1)
                target=q.validate_question_dir(root/q.DIRECTORY,pin)
                self.assertEqual(target.read_bytes(),data)
                target.write_bytes(b"tampered")
                with self.assertRaises(ValueError):
                    q._install_one(root,carrier,seven,pin,"gmsv/data/question.txt")
                self.assertEqual(target.read_bytes(),b"tampered")
                self.assertEqual(stream.call_count,1)
                self.assertEqual(old.read_bytes(),b"preserved")
                self.assertFalse((root/".quiz-install-lock").exists())
            target.unlink()
            (root/q.DIRECTORY).rmdir()
            with (patch.object(extraction,"archive_members",return_value=[]),
                  patch.object(extraction,"extract_exact",side_effect=ValueError("missing member"))):
                with self.assertRaises(ValueError):
                    q._install_one(root,carrier,seven,pin,"gmsv/data/question.txt")
            self.assertFalse((root/q.DIRECTORY).exists())
            self.assertFalse((root/".quiz-install-lock").exists())

    def test_quiz_world_settlement_holds_changed_landing_atomically(self):
        from tools import stoneage_quest_quiz_world_transaction as q
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
        from tools.stoneage_character_npc_live_visual import LiveVisualGate
        x=q.tx
        p=q.MapPosition(800,29,19)
        stand=q.MapPosition(800,29,20)
        target=q.MapPosition(800,29,15)
        key=("fixture.create",0)
        registry=RuntimeDynamicOccupancyRegistry()
        actor=registry.register_character(object_id="fixture-quiz",position=p,
                                           overable=False,provenance="fixture")
        gate=LiveVisualGate({},lambda:registry)
        gate.additions[key]=actor
        visual=dict(key=key,role="npcgen_quiz",floor=800,x=29,y=19,graphic=100)
        service=dict(visual,role="Quiz",template_readonly=True,argument_status="EXACT_FILE",
                     parse_status="CP950_STRICT",record_disposition="additive_readonly_held")
        pack=SimpleNamespace(live_gate=gate,source_present=gate.allows,
                             rows=[visual],services={key:service})
        top=SimpleNamespace(is_valid_position=lambda r:r.floor_id==800 and
                              0<=r.x<50 and 0<=r.y<50,active_warp_at=lambda r:None)
        facade=SimpleNamespace(coordinator=SimpleNamespace(topology=top,occupancy_registry=registry),
                              read_viewport=lambda s,**kw:SimpleNamespace(
                                  request=SimpleNamespace(floor_id=s.player_position.floor_id)))
        rule=q.model.Rule(800,"fixture",1,2752,(0,),((1,b"pass"),(0,b"fail")),
                           (1,2754),((1,800,29,15),))
        book=q.model.Book((((1,1,1,4,1),(b"text",b"yes",b"",b"")),),(rule,))
        views={i:dict(name=str(i),image_alias=i,raw_type=16,raw_level=0,
                      source_row_sha256="fixture-"+str(i)) for i in x.ITEM_IDS}
        sites={800:x.Site(800,29,19,"fixture")}
        sources={800:dict(key=key,position=p,graphic=100,source_sha256="fixture",
                          create_sha256="create",warps=((800,29,15),))}
        receipt=dict(contacts=[dict(floor=800,key=list(key),position=q.bindings.xyz(p),
                      source_sha256="fixture",create_sha256="create",contact_verified=True,
                      owner_status="exact_live_owner",qualified_stands=[q.bindings.xyz(stand)])],
                     landings=[dict(floor=800,position=q.bindings.xyz(target),
                                    status="local_cell_verified",bidirectional=[[800,29,16]])])
        a=q.WorldController(facade,pack,book,sites,views,sources,receipt)
        start=x._fixture(a._base,800,0)
        before=q.encode_local_runtime_session(start)
        with patch.object(q.bindings,"collision",return_value=SimpleNamespace(allowed=True)):
            self.assertIsNone(a.open(key,start,set()))
            quote=a.open(key,start,{key})
            self.assertIsNotNone(quote)
            occupied=registry.register_character(object_id="fixture-obstacle",position=target,
                                                  overable=False,provenance="fixture")
            self.assertEqual(a.confirm(key,start,{key},quote,True,lambda:1),(start,"contact_held"))
            self.assertTrue(a.save_allowed())
            registry.remove(occupied.object_id)
            quote=a.open(key,start,{key})
            admitted,token=a.confirm(key,start,{key},quote,True,lambda:1)
            self.assertIsInstance(token,x.Turn)
            self.assertFalse(a.save_allowed())
            _,finish=a.answer(key,admitted,{key},token,"yes",lambda:0)
            registry.upsert(occupied)
            self.assertEqual(a.settle(key,admitted,{key},finish),(admitted,"warp_held"))
            self.assertNotIn(x.InventorySlot(0),admitted.player_state.inventory)
            self.assertFalse(a.save_allowed())
            registry.remove(occupied.object_id)
            with patch.object(facade,"read_viewport",side_effect=ValueError("fixture viewport")):
                self.assertEqual(a.settle(key,admitted,{key},finish),(admitted,"viewport_held"))
            self.assertFalse(a.save_allowed())
            updated,status=a.settle(key,admitted,{key},finish)
            self.assertEqual(status,"settled")
            self.assertTrue(a.save_allowed())
            self.assertEqual(updated.player_position,target)
            self.assertEqual(updated.player_state.inventory[x.InventorySlot(0)].template_id.value,2754)
            self.assertEqual(a.settle(key,admitted,{key},finish),(admitted,"stale"))
            self.assertEqual(q.encode_local_runtime_session(start),before)
            self.assertEqual(tuple(registry.objects),(actor.object_id,))

    def test_quiz_landing_gate_requires_clear_bidirectional_cell(self):
        from tools import stoneage_quest_quiz_live_bindings as q
        from types import SimpleNamespace
        p=q.MapPosition(800,29,15)
        neighbor=q.MapPosition(800,29,16)
        points={p,neighbor}
        portals=set()
        occupied=set()
        topology=SimpleNamespace(is_valid_position=lambda v:v in points,
                                 active_warp_at=lambda v:object() if v in portals else None)
        registry=SimpleNamespace(query=lambda v:SimpleNamespace(objects=[object()] if v in occupied else []))
        self.assertEqual(q.cell(topology,registry,p,lambda a,b:True)["bidirectional"],[q.xyz(neighbor)])
        self.assertEqual(q.cell(topology,registry,p,lambda a,b:a==neighbor)["status"],"no_bidirectional_edge")
        occupied.add(neighbor)
        self.assertEqual(q.cell(topology,registry,p,lambda a,b:True)["status"],"no_bidirectional_edge")
        occupied.add(p)
        self.assertEqual(q.cell(topology,registry,p,lambda a,b:True)["status"],"occupied_held")
        portals.add(p)
        self.assertEqual(q.cell(topology,registry,p,lambda a,b:True)["status"],"active_portal_held")
        points.remove(p)
        self.assertEqual(q.cell(topology,registry,p,lambda a,b:True)["status"],"outside_topology")

    def test_quiz_transaction_receipt_is_json_native(self):
        import json
        from tools import stoneage_quest_quiz_local_transaction as q
        from tools import stoneage_quest_quiz_live_bindings as live
        receipt=live.accepted_transactions()
        for row in receipt["rows"]:
            token=q.Completion(0,False,row["reward_intent"],row["prospective_reward_slot"],
                               tuple(row["warp_intent"]) if row["warp_intent"] is not None else None,
                               row["reward_intent"] is not None,None)
            got=q.numeric_intent(token)
            self.assertEqual(got,{k:row[k] for k in got})
            self.assertEqual(got,json.loads(json.dumps(got)))
            if token.warp is not None:
                self.assertIsInstance(token.warp,tuple)
                self.assertIsInstance(got["warp_intent"],list)

    def test_quiz_transaction_stale_cancel_reward_and_held_warp(self):
        from tools import stoneage_quest_quiz_local_transaction as q
        from dataclasses import replace
        questions=(((1,1,1,4,1),(b"text",b"yes",b"",b"")),)
        views={i:dict(name=str(i),image_alias=i,raw_type=16,raw_level=0,
                      source_row_sha256="fixture-"+str(i)) for i in q.ITEM_IDS}
        def fixture(warp=()):
            rule=q.model.Rule(800,"fixture",1,2752,(0,),((1,b"pass"),(0,b"fail")),
                              (1,2754),warp)
            b=q.model.Book(questions,(rule,))
            a=q.Controller(b,{800:q.Site(800,29,19,"fixture")},views)
            return a,q._fixture(a,800,0)
        a,s=fixture()
        before=q.encode_local_runtime_session(s)
        self.assertIsNone(a.open(replace(s,player_position=q.MapPosition(800,29,19))))
        quote=a.open(s)
        self.assertEqual(a.confirm(s,quote,False,lambda:1),(s,"cancelled"))
        quote=a.open(s)
        with self.assertRaises(ValueError):
            a.confirm(s,quote,True,lambda:0)
        self.assertTrue(a.save_allowed())
        quote=a.open(s)
        admitted,token=a.confirm(s,quote,True,lambda:1)
        self.assertIsInstance(token,q.Turn)
        self.assertNotIn(q.InventorySlot(0),admitted.player_state.inventory)
        self.assertEqual(q.encode_local_runtime_session(s),before)
        self.assertFalse(a.save_allowed())
        self.assertEqual(a.answer(replace(admitted),token,"yes",lambda:1),(replace(admitted),"stale"))
        self.assertEqual(a.cancel(admitted,token),(admitted,"cancelled"))
        self.assertTrue(a.save_allowed())
        self.assertNotIn(q.InventorySlot(0),admitted.player_state.inventory)
        self.assertIsNone(a.open(admitted))
        quote=a.open(s)
        admitted,token=a.confirm(s,quote,True,lambda:1)
        same,finish=a.answer(admitted,token,"prefix yes suffix",lambda:0)
        self.assertIs(same,admitted)
        self.assertIsInstance(finish,q.Completion)
        self.assertEqual((finish.reward,finish.credit_slot),(2754,0))
        self.assertEqual(a.answer(admitted,token,"yes",lambda:0),(admitted,"stale"))
        self.assertEqual(a.cancel(admitted,finish),(admitted,"stale"))
        updated,status=a.settle(admitted,finish)
        self.assertEqual(status,"settled")
        self.assertTrue(a.save_allowed())
        self.assertEqual(updated.player_state.inventory[q.InventorySlot(0)].template_id.value,2754)
        self.assertEqual(a.settle(admitted,finish),(admitted,"stale"))
        self.assertEqual(q.encode_local_runtime_session(s),before)
        a,s=fixture(((1,800,29,15),))
        admitted,token=a.confirm(s,a.open(s),True,lambda:1)
        _,finish=a.answer(admitted,token,"yes",lambda:0)
        self.assertEqual(finish.warp,(800,29,15))
        self.assertEqual(a.settle(admitted,finish),(admitted,"warp_held"))
        self.assertFalse(a.save_allowed())
        self.assertNotIn(q.InventorySlot(0),admitted.player_state.inventory)
        self.assertEqual(a.settle(admitted,finish),(admitted,"warp_held"))
        self.assertIsNone(a.open(s))

    def test_modern_quiz_model_pure_transitions_and_settlement_intent(self):
        from tools import stoneage_quest_quiz_local_model as q
        questions=(((1,1,1,4,1),(b"text",b"yes",b"",b"")),
                   ((2,1,1,1,1),(b"two",b"right",b"wrong",b"")),
                   ((3,1,1,2,3),(b"three",b"A",b"B",b"C")))
        rule=q.Rule(800,"source",3,2752,(0,1,2),((2,b"passed"),(0,b"missed")),
                    (2,2754),((2,800,29,15),))
        book=q.Book(questions,(rule,))
        # Initial text, then zero and duplicate rejection, two choices,
        # finally a three-choice draw with the observed duplicate order.
        values=iter([1,0,1,2,1,3,0,0,1])
        start=book.begin(800,lambda:next(values))
        self.assertEqual(start.shown.displayed,0)
        self.assertEqual(book.present(start).options,())
        two=book.advance(start,"prefix yes suffix",lambda:next(values))
        self.assertEqual((two.history,two.score,two.shown.displayed),((0,1),1,2))
        self.assertEqual(book.present(two).options,("wrong","right"))
        three=book.advance(two,2,lambda:next(values))
        self.assertEqual(three.shown.permutation,(3,1,2))
        done=book.advance(three,2,lambda:next(values))
        self.assertEqual((done.done,done.score,done.history),(True,2,(0,1,2)))
        self.assertEqual(book.settlement(done),q.Settlement(2,True,2754,(800,29,15),True,"passed"))
        self.assertEqual((start.history,start.score),((0,),0))
        self.assertEqual((two.history,two.score),((0,1),1))
        self.assertIsNone(next(values,None))
        for bad in (True,0,3,"2"):
            with self.assertRaises(ValueError):
                book.advance(two,bad,lambda:1)
        with self.assertRaises(ValueError):
            book.advance(start,"yes",lambda:0)
        with self.assertRaises(ValueError):
            book.settlement(two)
        with self.assertRaises(ValueError):
            book.advance(done,1,lambda:0)
        with self.assertRaises(ValueError):
            book.begin(999,lambda:1)

    def test_full_round_threshold_and_same_session_record(self):
        from tools import stoneage_quest_quiz_full_round as q
        import struct
        c={"threshold":3,"questions":5}
        self.assertEqual(q.score_target(c,"threshold_met"),3)
        self.assertEqual(q.score_target(c,"threshold_missed"),2)
        with self.assertRaises(ValueError):
            q.score_target(c,"other")
        initial=struct.pack("<4i100iI",q.PERSON,0,0,0,*([-1]*100),q.answer.SESSION)
        one=q.window.snapshot(initial,0,9,0)
        self.assertTrue(q.check_record(one,[9],0,0))
        two=q.window.snapshot(one,1,8,0)
        self.assertTrue(q.check_record(two,[9,8],0,0))
        for pos in (0,4,8,12,16,20,416):
            changed=bytearray(two)
            changed[pos]^=1
            self.assertFalse(q.check_record(bytes(changed),[9,8],0,0))
        self.assertFalse(q.check_record(two,[9,9],0,0))
        self.assertFalse(q.check_record(two,[9,8],1,0))
        with self.assertRaises(ValueError):
            q.window.snapshot(one,0,8,0)
        numeric=q.window.snapshot(one,1,8,2)
        with self.assertRaises(ValueError):
            q.window.snapshot(numeric,2,7,0)

    def test_first_admission_initial_record_and_first_snapshot(self):
        from tools import stoneage_quest_quiz_first_admission as q
        before=q.struct.pack("<4i100iI",q.PERSON,0,0,0,*([-1]*100),q.answer.SESSION)
        self.assertTrue(q.initial_record(before))
        for off in (0,4,8,12,16,416):
            changed=bytearray(before)
            changed[off]^=1
            self.assertFalse(q.initial_record(bytes(changed)))
        for displayed in (0,2):
            after=q.window.snapshot(before,0,9,displayed)
            self.assertEqual(q.struct.unpack_from("<4i",after),(q.PERSON,1,0,displayed))
            self.assertEqual(q.struct.unpack_from("<i",after,16)[0],9)
            self.assertEqual(after[20:],before[20:])
        with self.assertRaises(ValueError):
            q.window.snapshot(before,1,9,0)
        self.assertEqual(q.first_control([3,8,9],9),
            dict(mode="fresh_first",expected_index=9,target_position=3,pool_header=4,history=[],draws=[3]))
        with self.assertRaises(ValueError):
            q.first_control([3,8],9)

    def test_continuous_answer_uses_generated_session_and_exact_terminal_branch(self):
        from tools import stoneage_quest_quiz_continuous_answer as q
        import struct
        baseline=q.archived()["rows"][0]
        h=baseline["control"]["history"]+[baseline["control"]["expected_index"]]
        c=baseline["synthetic_session_copy"]
        state=struct.pack("<4i100iI",q.PERSON,len(h),c["score"],c["displayed"],
                          *h,*([-1]*(100-len(h))),q.answer.SESSION)
        self.assertTrue(q.check_input(state,baseline))
        for off in (0,4,8,12,16,20,416):
            changed=bytearray(state)
            changed[off]^=1
            self.assertFalse(q.check_input(bytes(changed),baseline))
        config=q.n._load(q.n.SCORE_SOURCE,q.n.SCORE_BLOB)["configurations"]
        config=next(x for x in config if x["floor"]==baseline["floor"])
        row=dict(second_correct=False,session_reused=True,input_exact=True,
                 association_retained=True,question_index=h[-1],answer_type=baseline["answer_type"],
                 position=c["count"],status="return",score_before=c["score"],score_after=c["score"],
                 selector_score=c["score"],session_unchanged_except_score=True,
                 callback_copies=["from_session","to_session"],answer_fields=[87,88,90],
                 distance_calls=1,cleared=True,free_requested=True,actual_network_send=False,
                 question_text_exported=False,
                 events=[["branch",2],["work63",0],["work91",config["questions"]],
                         ["field","GetItem",False],["field","Border",True],["talk_stub"],
                         ["field","Warp",True],["work91",config["questions"]],
                         ["clear_stub",90],["free_stub"]])
        self.assertTrue(q.outcome(row,baseline,config,False))
        for change in (dict(session_reused=False),dict(input_exact=False),dict(association_retained=False),
                       dict(score_after=9),dict(actual_network_send=True),dict(question_text_exported=True),
                       dict(events=row["events"][:-1]),dict(free_requested=False)):
            self.assertFalse(q.outcome(dict(row,**change),baseline,config,False))
        longer=dict(config,questions=config["questions"]+1)
        advance=dict(row,status="before_pool",cleared=False,free_requested=False,
                     events=[["branch",2],["work63",0],["work91",longer["questions"]],
                             ["before_pool","npc"]])
        self.assertTrue(q.outcome(advance,baseline,longer,False))
        self.assertFalse(q.outcome(dict(advance,cleared=True),baseline,longer,False))

    def test_question_window_exact_draw_prefix_and_synthetic_commit(self):
        from tools import stoneage_quest_quiz_question_window as q
        baseline=q.archived()["rows"][0]
        pos=baseline["position"]+1
        idx=baseline["control"]["expected_index"]
        before=q.answer.session(1,1,2,0,prior=())
        after=q.snapshot(before,1,idx,3)
        self.assertEqual(q.struct.unpack_from("<4i",after), (q.draw.PERSON,2,0,3))
        self.assertEqual(q.struct.unpack_from("<i",after,20)[0],idx)
        window=[1,2,2,q.answer.MAIN,0]
        row=dict(baseline,status="before_window_send",frontier=[q.confirmation.SEND,*window],
                 only_score_changed=False,answer_type=2,
                 shuffle=dict(slot=7,mode=3,draws=[1,1],returned=2,permutation=[1,2,3],
                              private_output_bytes_match=True),
                 extra_selector_draws=[2],question_copy_verified=True,format_verified=True,
                 synthetic_history_write=True,
                 synthetic_session_copy=dict(exact=True,count=pos,index=idx,displayed=2,
                                             score=baseline["score_after"]),
                 window=window,actual_network_send=False,question_text_exported=False,
                 events=baseline["events"]+[["history_count_stub",88,pos],["question_copy",idx],
                    ["format_stub",2,pos],["session_copy_stub",pos,idx,2],["before_window_send",*window]])
        self.assertTrue(q.matches(row,baseline))
        for change in (dict(actual_network_send=True),dict(question_text_exported=True),
                       dict(synthetic_history_write=False),dict(format_verified=False),
                       dict(window=[1,0,1,284,0]),dict(synthetic_session_copy=None),
                       dict(only_score_changed=True),dict(events=row["events"][1:]),
                       dict(shuffle=dict(row["shuffle"],permutation=[1,1,3]))):
            self.assertFalse(q.matches(dict(row,**change),baseline))

    def test_controlled_draw_history_and_exact_precommit_boundary(self):
        from tools import stoneage_quest_quiz_draw_history as q
        baseline = q.archived()["next_pool"]["rows"][0]
        eligible, history = [5, 8, 11, 21], [8]
        self.assertEqual(q.plan(eligible, history, "fresh")["draws"], [1])
        self.assertEqual(q.plan(eligible, history, "zero_and_used")["draws"], [0, 2, 1])
        self.assertEqual(q.plan(eligible, history, "wrapped")["draws"], [6])
        self.assertEqual(q.plan(eligible, [8, 21], "zero_and_used")["draws"], [0, 2, 4, 1])
        with self.assertRaises(ValueError):
            q.plan(eligible, [8, 8], "fresh")
        baseline = dict(baseline, history_sha256=q.digest(history),
                        pool_read=dict(baseline["pool_read"], original_return_size=5))
        control = q.plan(eligible, history, "zero_and_used")
        pos = baseline["position"]+1
        write = dict(field=88, value=pos, local_count=pos, local_index=5,
                     local_snapshot_exact=True, original_session_unchanged=True)
        row = dict(baseline, status="before_history_write",
                   frontier=["__CHAR_setWorkInt", "person", 88, pos], control=control,
                   draw_values=control["draws"], history_write=write, history_committed=False,
                   events=baseline["events"][:-1]+[["draw_stub", x] for x in control["draws"]]
                          +[["before_history_write", 88, pos]])
        self.assertTrue(q.matches(row, baseline, control))
        for change in (dict(history_committed=True), dict(actual_question_generated=True),
                       dict(draw_values=[0, 1]), dict(history_write=dict(write, local_index=8)),
                       dict(history_write=dict(write, local_snapshot_exact=False)),
                       dict(history_write=dict(write, original_session_unchanged=False)),
                       dict(events=row["events"][:-1]+[["free_stub"], row["events"][-1]])):
            self.assertFalse(q.matches(dict(row, **change), baseline, control))

    def test_in_caller_pool_receipt_and_frontier_guard(self):
        from tools import stoneage_quest_quiz_next_pool as q
        baseline = q.n.accepted_observation()["rows"][0]
        independent = dict(status="returned", eligible=baseline["eligible"], indices_sha256="test-digest",
                           original_return_size=baseline["eligible"]+1, fields=[["Type", True]])
        read = {k: v for k, v in independent.items() if k != "status"}
        events = baseline["events"][:-1] + [["pool_enter", "npc"],
                   ["pool_return", read["eligible"], read["indices_sha256"]], ["next_frontier", "_rand"]]
        row = dict(baseline, events=events, frontier=["_rand"], pool_read=read, original_random_draw=False)
        self.assertTrue(q.matches(row, baseline, independent))
        for change in (dict(pool_read=None), dict(original_random_draw=True), dict(score_after=2),
                       dict(history_count=99), dict(frontier=["_NPC_GetQuestion", "npc"]),
                       dict(events=events[:-1]+[["clear_stub", 90], events[-1]]),
                       dict(events=events[1:])):
            self.assertFalse(q.matches(dict(row, **change), baseline, independent))
        self.assertFalse(q.matches(row, baseline, dict(independent, indices_sha256="changed")))

    def test_reward_followups_keep_native_and_synthetic_boundaries_separate(self):
        from tools import stoneage_quest_quiz_result_observation as q
        receipt, baseline = q.archived_rows()
        configs = q._load(receipt["score_source"], receipt["score_source_git_blob"])["configurations"]
        rows = []
        for config in configs:
            if config["reward_literal"] is None:
                continue
            row, = [r for r in baseline if r["floor"] == config["floor"] and r["status"] == "before_reward"]
            prefix = row["events"]
            # Illustrative external name only, not an original symbol claim.
            rows.append(dict(row, reward_mode="native_boundary", status="before_reward_external",
                             events=prefix+[["reward_atoi_stub", config["reward_literal"][1]],
                                            ["reward_external_boundary", "_synthetic_item_service"]]))
            want = q.expected_boundary(dict(config, reward_literal=None), config["threshold"])
            tail = [["field", "Border", True], ["talk_stub"],
                    ["field", "Warp", config["warp_indices"] is not None],
                    ["work91", config["questions"]], ["clear_stub", 90], ["free_stub"]]
            if want[0] == "before_warp":
                tail.append(want)
            for mode in (0, 1):
                rows.append(dict(row, reward_mode=mode, status=want[0], cleared=True, free_requested=True,
                                 events=prefix+[["reward_return_stub", mode]]+tail))
        self.assertTrue(q.verify_reward_followups(rows, baseline, configs))
        for change in (dict(cleared=True), dict(free_requested=True), dict(reward_mode=0),
                       dict(events=rows[0]["events"][:-1]+[["reward_external_boundary", "unknown"]]),
                       dict(events=rows[0]["events"][:-1]+[["reward_external_boundary", "_atoi"]]),
                       dict(events=rows[0]["events"]+[["clear_stub", 90]])):
            self.assertFalse(q.verify_reward_followups([dict(rows[0], **change), *rows[1:]], baseline, configs))
        self.assertFalse(q.verify_reward_followups(rows[:-1], baseline, configs))
        self.assertFalse(q.verify_reward_followups([rows[0], rows[2], rows[1], *rows[3:]], baseline, configs))


    def test_reward_success_preserves_allowed_slot_prefix(self):
        from tools import stoneage_quest_quiz_reward_success as s
        d = s.d
        prior, rows = [], []
        for item in d.ITEMS:
            base = dict(item=item, mode="insert5", status="before_external", returned=None,
                        events=s.prefix(item) + [["before_external", d.ITEM_READ]],
                        item_read=[d.HANDLE, 0], actual_factory=False, actual_insert=False,
                        actual_cleanup=False, original_inventory_modified=False)
            prior.append(base)
            rows.append(dict(base, status="return", returned=1,
                             events=s.prefix(item) + [["item_int_stub", 0, item],
                                                       ["log_stub"], ["notice_stub", 5]]))
        self.assertTrue(s.verify(rows, prior))
        self.assertFalse(s.verify(rows[:-1], prior))
        self.assertFalse(s.verify(rows[::-1], prior))
        for changes in (dict(returned=0), dict(actual_insert=True), dict(item_read=[d.HANDLE, 1]),
                        dict(events=rows[0]["events"][:-1]),
                        dict(events=rows[0]["events"]+[["cleanup_stub", d.HANDLE, 1]]),
                        dict(events=rows[0]["events"]+[["notice_stub", 5]]),
                        dict(events=rows[0]["events"]+[["before_external", "_rand"]])):
            self.assertFalse(s.verify([dict(rows[0], **changes), rows[1]], prior))
        self.assertFalse(s.verify(rows, prior[:-1]))

    def test_delivery_factory_and_insertion_synthetic_outcomes(self):
        from tools import stoneage_quest_quiz_reward_delivery as d
        rows = []
        for item in d.ITEMS:
            for mode in d.MODES:
                events = [["factory_stub", item, -1 if mode == "factory_minus1" else d.HANDLE]]
                status, returned, read = "return", 0, None
                if mode in d.CONTROLS:
                    slot, guard = d.CONTROLS[mode]
                    events.extend([["insert_stub", slot], ["slot_guard_stub", slot, guard]])
                    if guard == 0:
                        events.extend([["diagnostic_stub", "___getreent"],
                                       ["diagnostic_stub", "_fprintf"],
                                       ["cleanup_stub", d.HANDLE, 1], ["talk_stub"]])
                    else:
                        events.append(["before_external", d.ITEM_READ])
                        status, returned, read = "before_external", None, [d.HANDLE, 0]
                rows.append(dict(item=item, mode=mode, status=status, events=events, returned=returned,
                                 item_read=read, actual_factory=False, actual_insert=False,
                                 actual_cleanup=False, original_inventory_modified=False))
        self.assertTrue(d.verify(rows))
        self.assertTrue(d.matches_guard_receipt(rows))
        for i, row in enumerate(rows):
            for change in (dict(actual_factory=True), dict(actual_insert=True),
                           dict(actual_cleanup=True), dict(original_inventory_modified=True),
                           dict(item=1), dict(mode="unknown"), dict(events=[]),
                           dict(events=row["events"]+[["insert_stub", 20]])):
                self.assertFalse(d.verify([dict(r, **change) if j == i else r
                                           for j, r in enumerate(rows)]))
        self.assertFalse(d.verify(rows[:-1]))
        self.assertFalse(d.verify([rows[1], rows[0], *rows[2:]]))
        self.assertFalse(d.matches(dict(rows[0], returned=1), d.ITEMS[0], "factory_minus1"))
        self.assertFalse(d.matches(dict(rows[1], item_read=[d.HANDLE+1, 0]), d.ITEMS[0], "insert5"))
        self.assertFalse(d.matches(dict(rows[1], item_read=None), d.ITEMS[0], "insert5"))
        self.assertFalse(d.matches(dict(rows[1], item_read=[d.HANDLE, 1]), d.ITEMS[0], "insert5"))
        self.assertFalse(d.matches(dict(rows[3], events=rows[3]["events"][:-1]), d.ITEMS[0], "insert5_guard0"))
        self.assertFalse(d.matches(dict(rows[1], events=rows[1]["events"][:-1]+
                                       [["before_external", "_rand"]]), d.ITEMS[0], "insert5"))
        failed = rows[3]
        self.assertEqual(failed["events"][-2:], [["cleanup_stub", d.HANDLE, 1], ["talk_stub"]])
        self.assertFalse(d.matches(dict(failed, returned=1), failed["item"], failed["mode"]))
        self.assertFalse(d.matches(dict(failed, events=failed["events"][:3]+
                                       [["cleanup_stub", d.HANDLE, 1]]),
                                   failed["item"], failed["mode"]))


    def test_accepted_reward_followup_receipt(self):
        from tools import stoneage_quest_quiz_result_observation as q
        receipt, base = q.archived_rows()
        configs = q._load(receipt["score_source"], receipt["score_source_git_blob"])["configurations"]
        accepted = q._load("STONEAGE-QUEST-QUIZ-REWARD-FOLLOWUP-20261230.json",
                           "517208f4b459dfe0998f95da19de5a0b0ea69234")
        rows = accepted["rows"]
        self.assertTrue(q.verify_reward_followups(rows, base, configs))
        observation = dict(reward_followups=rows, all_sites=base, reward_followups_verified=True,
                           carrier_sha256=accepted["carrier_sha256"],
                           reward_helper_sha256=accepted["reward_helper_sha256"],
                           actual_reward_helper_external_executed=False, actual_inventory_changed=False)
        self.assertTrue(q.compare_reward_archive(observation))
        self.assertEqual([r["floor"] for r in rows if r["reward_mode"] == 0 and
                          r["status"] == "return" and not r["cleared"] and not r["free_requested"]],
                         [800, 812, 820, 840])
        self.assertEqual([r["events"][-1] for r in rows if r["reward_mode"] == 1 and
                          r["status"] == "before_warp"],
                         [["before_warp", 800, 29, 15], ["before_warp", 820, 29, 15],
                          ["before_warp", 840, 29, 15]])
        for damage in (dict(reward_followups=rows[:-1]), dict(reward_followups=rows[1:]+rows[:1]),
                       dict(all_sites=base[:-1]), dict(reward_helper_sha256="wrong"),
                       dict(actual_reward_helper_external_executed=True),
                       dict(actual_inventory_changed=True)):
            self.assertFalse(q.compare_reward_archive(dict(observation, **damage)))
