"""Non-ticket positions and settlement fixtures with no original assets."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_station_walk as trial
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import MapPosition


class NonTicketStands(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(TemporaryDirectory())
        self.facade = FixtureFacade(Path(self.folder))
        self.pack = combined_pack()
        self.app = object.__new__(MapWorldDesktop)
        self.app.root, self.app.canvas = object(), Mock()
        self.app.npc_visuals, self.app.facade, self.app.size = self.pack, self.facade, (960, 640)
        self.app.summary, self.app.status = Mock(), Mock()
        self.app.status.set.side_effect = lambda v: setattr(self.app.status.get, "return_value", v)
        self.app._position_label = lambda: "test"
        self.pack.draw = lambda *xs: tuple(self.pack.exchanges)
        self.cases = trial.joint.plans()
        self.stations = {tuple(s["site"]):s for s in trial.plan_routes()[1]["stations"]}

    def state(self, f, x, y):
        return replace(self.facade.new_game(1), player_position=MapPosition(f,x,y))

    def test_herb_arrival_on_return_tile_does_not_require_reentry(self):
        s = self.state(3305,11,15)
        with patch.object(trial,"planned_walk") as replay:
            self.assertEqual(trial._stop(self.facade,s,self.stations[3305,12,14]),(s,0))
            replay.assert_not_called()

    def test_every_displayed_ordinary_gate_is_checked_against_the_walk(self):
        for home, site in ((3, (3105, 14, 15)), (4, (3305, 12, 14)), (2, (10605, 42, 34))):
            route = trial.for_site(site, home)
            start = self.facade.new_game(home)
            gates = route.approach
            if route.level:
                start = replace(start, player_position=MapPosition(*route.level[1]))
                gates = route.interior
            targets = [destination[0] for _, destination in gates]
            for change in (None, "exit", "landing"):
                hops = iter(gates)

                def simulated(facade, state, target, physical):
                    source, landing = next(hops)
                    at, end = MapPosition(*source), MapPosition(*landing)
                    if target == targets[-1]:
                        if change == "exit":
                            at = replace(at, x=at.x+1)
                        elif change == "landing":
                            end = replace(end, x=end.x+1)
                    return replace(state, player_position=end), (at,)

                with patch.object(trial, "leg", side_effect=simulated):
                    if change:
                        with self.assertRaisesRegex(ValueError, "directed station gate"):
                            trial._legs(self.facade, start, targets, (), gates)
                    else:
                        after, sizes = trial._legs(self.facade, start, targets, (), gates)
                        self.assertEqual(after.player_position, MapPosition(*gates[-1][1]))
                        self.assertEqual(sizes, [1]*4)

    def test_record_rejects_other_counter_and_changed_final_distance_before_storage(self):
        station = self.stations[10605, 42, 32]
        landed = self.state(10605, 11, 4)
        for y, steps in ((34, 48), (32, 50)):
            at = self.state(10605, 40, y)
            with patch.object(trial, "_stop", return_value=(at, steps)), patch.object(trial, "readback") as save:
                with self.assertRaisesRegex(ValueError, "station stand"):
                    trial._record(self.app, self.pack, landed, station, self.cases, [], [])
                save.assert_not_called()

    def test_independent_message_walk_retains_four_argument_leg_interface(self):
        from tools.stoneage_quest_mine_message_walk import _legs
        start, arrived = self.state(1200, 87, 102), self.state(1212, 10, 15)
        with patch.object(trial, "leg", return_value=(arrived, (MapPosition(1200, 87, 103),))):
            self.assertEqual(_legs(self.facade, start, (1212,), ()), (arrived, [1]))

    def test_mine_desks_no_empty_award_or_adjacent_counter_mixup(self):
        for y in (32,34):
            key=tuple(self.stations[10605,42,y]["key"])
            state=self.state(10605,40,y)
            app=self.app
            trial._frame(app,self.pack,state,key)
            self.assertEqual(trial.joint._click(app,key,None,[]),(0,0,0))
            self.assertIn("测试余额",app.status.get())
            first=next(p for p in self.cases if p.site.key==key)
            fixture=trial.joint._fixture(state,first,self.pack.quest_exchange_transactions,state.player_position)
            app.session=replace(fixture,player_state=replace(fixture.player_state,inventory={}))
            self.assertEqual(trial.joint._click(app,key,None,[]),(0,0,0))
            self.assertIn("每格一件",app.status.get())
            app.session=replace(fixture,player_position=MapPosition(10605,40,66-y))
            self.assertEqual(trial.joint._click(app,key,None,[]),(0,0,0))
            self.assertIn("柜台前",app.status.get())
            self.assertFalse(app.dirty)

    def test_all_24_inputs_at_their_exact_stands_and_disk_readback(self):
        seen=set()
        for i,(site,target) in enumerate((((3305,12,14),(11,15)),((3105,14,15),(13,15)),
                                         ((10605,42,32),(40,32)),((10605,42,34),(40,34)))):
            station = self.stations[site]
            at=self.state(site[0],*target)
            actual=trial._trial(self.app,self.pack,station,at,self.cases,f"trial-{i}")
            self.assertEqual(actual,station["cases"])
            seen.update(actual)
            self.assertFalse(at.player_state.inventory)
        self.assertEqual(len(seen),24)

    def test_portable_position_checks_reuse_the_original_12_inputs(self):
        import json
        with TemporaryDirectory() as other:
            with self.assertRaises(ValueError):
                trial.joint.verify_mine_desks(self.app, self.facade, self.pack, other)
        manager = TemporaryDirectory()
        with manager as root, patch("builtins.print") as out:
            self.facade = self.app.facade = FixtureFacade(Path(root))
            trial.joint.verify_mine_desks(self.app, self.facade, self.pack, manager)
            self.assertEqual(json.loads(out.call_args.args[0]), {"mine_counter_fixtures":dict(
                desks=2, confirmed=12, save_reloads=12, walked_routes=0)})

    def test_missing_or_moved_desk_is_not_a_walk(self):
        start=self.state(10605,11,4)
        station=self.stations[10605,42,32]
        wrong=self.state(10605,40,34)
        with patch.object(trial,"planned_walk",return_value=(wrong,(),1,"REACHED_SOURCE_RECT",{})):
            with self.assertRaisesRegex(ValueError,"stand not reached"):
                trial._stop(self.facade,start,station)
        self.pack.draw=lambda *_: ()
        with self.assertRaisesRegex(ValueError,"missing visible"):
            trial._frame(self.app,self.pack,start,tuple(station["key"]))
