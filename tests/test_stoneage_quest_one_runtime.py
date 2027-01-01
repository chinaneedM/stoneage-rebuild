"""Synthetic event 1 contacts through the desktop, with disposable save slots."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_first_counter import combined_pack
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_one_runtime as event
from tools import stoneage_quest_two_dialog as dialog
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import MapWorldDesktop, SAVE_KEY
from tools.stoneage_quest_one_items import marked
from tools.stoneage_singleplayer_domain import InventorySlot, ItemTemplateId, MapPosition, PlayerState


REQUEST = ("fixture-request",)
ISSUED = ("fixture-issued",)
RECEIVE = tuple(f"fixture-pickup-{i}" for i in range(6))
DELIVER = ("fixture-deliver-1", "fixture-deliver-2")
ORDER = (1, 2, 1)
ACTIONS = (("接取",), ("下一页", "同意", "下一页", "下一页", "下一页", "领取"), ("同意", "交付"))
TEXTS = (REQUEST, RECEIVE, DELIVER)
PHASES = ("ready", "active", "carrying", "completed")


def setup_pack():
    pack = combined_pack()
    gate = pack.live_gate
    registry = gate.registry_provider()
    people = {}
    for number, site in event.stations().items():
        key = site.key
        actor = registry.register_character(object_id=f"one-{number}", position=MapPosition(site.floor, site.x, site.y),
                                            overable=False, provenance="synthetic")
        gate.additions[key] = actor
        row = pack.exchanges[key] = dict(key=key, role="ExChangeMan", indexed=True, graphic=site.graphic,
            floor=site.floor, x=site.x, y=site.y,
            sections=[dict(number=n, branch=b, source_line=i) for n, b, i in event.SECTIONS[number]])
        pages = (REQUEST, ISSUED, (), DELIVER) if number == 1 else ((), (), RECEIVE, ())
        people[number] = event.Contact(site, event.exchange._row_signature(row, site), actor, *pages)
    items = {n: MappingProxyType(dict(name=f"box-{n}", image_alias=image, raw_type=kind, raw_level=level,
                                     source_row_sha256=token*64))
             for n, image, kind, level, token in ((2401, 23030, 16, 0, "a"), (2427, 22002, 15, 10, "b"))}
    pack.quest_exchange_transactions.one = event.Binding(MappingProxyType(people), MappingProxyType(items))
    return pack


class OneChoices(unittest.TestCase):
    def setUp(self):
        pack = self.pack = setup_pack()
        self.rt = pack.quest_exchange_transactions
        self.binding = self.rt.one
        self.reg = pack.live_gate.registry_provider()
        self.facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        self.facade.coordinator.occupancy_registry = self.reg
        app = self.app = object.__new__(MapWorldDesktop)
        app.npc_visuals, app.facade, app.root = pack, self.facade, object()
        app.status, app.canvas, app.summary, app.details = Mock(), Mock(), Mock(), None
        app.pose_index, app.viewport = 0, None
        app.render = Mock(return_value=True)
        app._position_label = lambda: "test"
        self.views = self.enterContext(patch.object(dialog, "show_one"))
        self.ask = self.enterContext(patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=True))
        self.old = self.enterContext(patch.object(event.reference, "show_exchange"))
        self.at(self.facade.new_game(3), 1)

    def at(self, state, number):
        app = self.app
        stand, pose = event.STANDS[number]
        self.key = self.binding.people[number].site.key
        app.session = replace(state, player_position=MapPosition(*stand))
        app.ready, app.dirty, app.pose_key = True, False, pose
        app.npc_visible_keys = {self.key}
        return app.session

    def open_page(self):
        self.views.reset_mock()
        self.app._open_original_exchange(self.key)
        self.assertEqual(self.views.call_count, 1)
        return self.views.call_args

    def pending(self, step, page):
        """Reach an offered button. No intermediate reply may alter the snapshot."""
        state = self.app.session
        raw = encode(state)
        call = self.open_page()
        for i in range(page+1):
            prompt = call.args[1]
            self.assertEqual((prompt.action, prompt.body), (ACTIONS[step][i], TEXTS[step][i]))
            self.assertNotIn("fixture-", repr(prompt))
            self.assertIs(call.args[0], self.app.root)
            self.assertTrue(callable(call.kwargs["confirm"]))
            if i == page:
                return call.kwargs["confirm"]
            self.views.reset_mock()
            self.ask.reset_mock()
            call.kwargs["confirm"]()
            self.assertEqual(self.ask.call_count, int(prompt.action == "同意"))
            if self.ask.called:
                self.assertEqual(self.ask.call_args.kwargs["default"], "no")
            self.assertIs(self.app.session, state)
            self.assertFalse(self.app.dirty)
            self.assertEqual(encode(state), raw)
            self.assertEqual(self.views.call_count, 1)
            call = self.views.call_args

    def complete(self, step):
        state = self.app.session
        raw = encode(state)
        choose = self.pending(step, len(ACTIONS[step])-1)
        self.ask.reset_mock()
        self.views.reset_mock()
        choose()
        self.assertEqual(self.ask.call_count, int(step == 0))
        if not step:
            self.assertEqual(self.ask.call_args.kwargs["default"], "no")
            self.assertEqual(self.views.call_count, 1)
            self.assertEqual(self.views.call_args.args[1].body, ISSUED[0])
            self.assertIsNone(self.views.call_args.kwargs["confirm"])
        result = self.app.session
        self.assertTrue(self.app.dirty)
        self.assertEqual(event.stage(self.binding, result), PHASES[step+1])
        self.assertEqual(encode(state), raw)
        self.assertEqual(result.player_state.character, state.player_state.character)
        self.assertEqual(result.player_state.character.fields["gold"], 10_000_000)
        flag = "completed" if step == 2 else "active"
        self.assertEqual(result.world_flags, {f"quest:1:{state.hometown_ordinal}:{flag}"})
        if step == 0:
            self.assertFalse(result.player_state.inventory)
        else:
            slot = InventorySlot(0)
            self.assertEqual(set(result.player_state.inventory), {slot})
            unit = result.player_state.inventory[slot]
            self.assertEqual((unit.slot, unit.template_id.value), (slot, 2401 if step == 1 else 2427))
            self.assertEqual(dict(unit.view), marked(self.binding.items, state.hometown_ordinal, ORDER[step]))
        choose()
        self.assertIs(self.app.session, result)
        return result

    def test_both_births_exact_pages_decline_repeat_and_disk_successors(self):
        for home in (3, 4):
            state = self.facade.new_game(home)
            for step, number in enumerate(ORDER):
                before = self.at(state, number)
                self.assertEqual(event.stage(self.binding, before), PHASES[step])
                raw = encode(before)
                # Close each distinct page, including those after agreeing.
                for page in range(len(ACTIONS[step])):
                    choose = self.pending(step, page)
                    win = Mock()
                    close, inspect, invoke = dialog._commands(win, self.views.call_args.kwargs["reference"], choose)
                    self.old.reset_mock()
                    self.ask.reset_mock()
                    inspect()
                    self.old.assert_called_once_with(self.app.root, self.pack.exchanges[self.key])
                    close()
                    inspect()
                    invoke()
                    self.assertEqual(self.old.call_count, 1)
                    self.ask.assert_not_called()
                    self.assertIs(self.app.session, before)
                    self.assertEqual(encode(before), raw)
                    self.assertFalse(self.app.dirty)

                decline = self.pending(step, (0, 1, 0)[step])
                self.ask.reset_mock()
                self.ask.return_value = False
                decline()
                self.assertEqual(self.ask.call_args.kwargs["default"], "no")
                self.ask.return_value = True
                decline()
                self.assertEqual(self.ask.call_count, 1)
                self.assertIs(self.app.session, before)
                self.assertEqual(encode(before), raw)
                self.assertFalse(self.app.dirty)

                result = self.complete(step)
                self.facade.save_game("event-one", result)
                state = self.facade.continue_game("event-one")
                self.assertEqual(encode(state), encode(result))
                self.assertEqual(event.stage(self.binding, state), PHASES[step+1])
                self.app.session, self.app.dirty = state, False
                revisit = self.open_page()
                self.assertIsNone(revisit.args[1].action)
                self.assertIsNone(revisit.kwargs["confirm"])
                self.assertIs(self.app.session, state)
                self.assertFalse(self.app.dirty)
        self.assertEqual(self.facade.store.load(SAVE_KEY), "preserved")

    def test_obsolete_choice_and_reference_cannot_follow_a_session_switch(self):
        state = self.app.session
        first = self.pending(0, 0)
        inspect = self.views.call_args.kwargs["reference"]
        inspect()
        self.assertEqual(self.old.call_count, 1)
        self.app.session = replace(state)
        inspect()
        first()
        self.assertEqual(self.old.call_count, 1)
        self.ask.assert_not_called()
        self.assertFalse(self.app.dirty)
        self.at(self.complete(0), 2)
        old = self.pending(1, 5)
        self.at(self.facade.new_game(4), 1)
        fresh = self.app.session
        old()
        self.assertIs(self.app.session, fresh)
        self.assertFalse(self.app.dirty)

    def test_late_reply_invalidated_by_new_window_visibility_or_record_change(self):
        state = self.at(self.complete(0), 2)
        raw = encode(state)
        old = self.pending(1, 5)
        self.open_page()
        old()
        self.assertIs(self.app.session, state)
        self.assertFalse(self.app.dirty)
        choose = self.pending(1, 1)
        self.ask.side_effect = lambda *a, **kw: self.app.npc_visible_keys.clear() or True
        self.views.reset_mock()
        choose()
        self.views.assert_not_called()
        self.ask.side_effect = None
        self.app.npc_visible_keys.add(self.key)
        choose = self.pending(1, 5)
        self.pack.exchanges[self.key] = dict(self.pack.exchanges[self.key])
        choose()
        self.assertIs(self.app.session, state)
        self.assertFalse(self.app.dirty)
        self.assertEqual(encode(state), raw)

    def test_actor_replaced_during_modal_or_duplicate_occupant(self):
        who = self.binding.people[1].actor
        def swap(*a, **kw):
            self.reg.remove(who.object_id)
            self.reg.upsert(replace(who))
            return True
        self.ask.side_effect = swap
        self.pending(0, 0)()
        self.assertFalse(self.app.dirty)
        self.reg.upsert(replace(who, object_id="second"))
        self.views.reset_mock()
        self.app._open_original_exchange(self.key)
        self.views.assert_not_called()

    def test_turn_requires_a_live_frame_and_correct_adjacent_position(self):
        self.app.pose_key = "z"
        self.app.render.return_value = False
        self.app._open_original_exchange(self.key)
        self.assertEqual(self.app.pose_key, "z")
        self.views.assert_not_called()
        self.app.render.return_value = True
        self.pending(0, 0)
        self.assertEqual(self.app.pose_key, "e")
        self.app.session = replace(self.app.session, player_position=MapPosition(3110, 14, 15))
        self.views.reset_mock()
        self.app._open_original_exchange(self.key)
        self.views.assert_not_called()
        self.assertFalse(self.app.dirty)

    def test_field_types_other_origins_wallet_and_foreign_progress_are_ineligible(self):
        state = self.app.session
        for home in (1, 2):
            self.assertIsNone(event.stage(self.binding, replace(state, hometown_ordinal=home)))
        for alias in (False, 0.0):
            self.assertFalse(event.visit(self.app, (event.CREATE, alias)))
        self.views.assert_not_called()
        for key, value in (("level", True), ("level", 2), ("dead", True), ("battle_mode", 1),
                           ("transmigrations", 1), ("gold", 99), ("gold", 1_000_000),
                           ("gold", 10_000_000.0), ("gold", 9_999_000)):
            who = PlayerState({**state.player_state.character.fields, key: value})
            bad = replace(state, player_state=replace(state.player_state, character=who))
            self.assertIsNone(event.stage(self.binding, bad))
        self.assertIsNone(event.stage(self.binding, replace(state, world_flags={"foreign"})))
        self.assertIsNone(event.stage(self.binding, replace(state, player_state=replace(state.player_state,
                                                                                       dead_pet_count=1))))

    def test_tampered_items_extra_slots_and_wrong_origin_never_qualify(self):
        self.at(self.complete(0), 2)
        for step in (1, 2):
            state = self.complete(step)
            player = state.player_state
            key, other = InventorySlot(0), InventorySlot(1)
            item = player.inventory[key]
            changes = (dict(quantity=2), dict(quest_one_station=3-ORDER[step]), dict(quest_one_birth=4),
                       dict(quest_one_birth=3.0), dict(quest_one_station=float(ORDER[step])),
                       dict(source_row_sha256="c"*64), dict(courier_reference_only=True), dict(raw_level=False))
            for change in changes:
                modified = replace(item, view={**item.view, **change})
                bad = replace(state, player_state=replace(player, inventory={key: modified}))
                self.assertIsNone(event.stage(self.binding, bad))
            empty = replace(state, player_state=replace(player, inventory={}))
            self.assertEqual(event.stage(self.binding, empty), "active" if step == 1 else None)
            for inventory in ({key: item, other: replace(item, slot=other)}, {other: replace(item, slot=other)},
                              {key: replace(item, template_id=ItemTemplateId(2401 if step == 2 else 2427))}):
                self.assertIsNone(event.stage(self.binding, replace(state, player_state=replace(player, inventory=inventory))))
            self.assertIsNone(event.stage(self.binding, replace(state, hometown_ordinal=4)))
            self.assertIsNone(event.stage(self.binding, replace(state, world_flags=state.world_flags | {"other"})))
            self.at(state, 1)

    def test_delivery_rechecks_carried_item_and_rejects_failed_roundtrip(self):
        self.at(self.complete(0), 2)
        carried = self.at(self.complete(1), 1)
        before = encode(carried)
        deliver = self.pending(2, 1)
        unit = carried.player_state.inventory[InventorySlot(0)]
        with patch.dict(unit.view, quest_one_birth=4):
            deliver()
        self.assertIs(self.app.session, carried)
        self.assertFalse(self.app.dirty)
        deliver = self.pending(2, 1)
        with patch.object(event.exchange, "decode_local_runtime_session", side_effect=ValueError):
            deliver()
        self.assertIs(self.app.session, carried)
        self.assertFalse(self.app.dirty)
        self.assertEqual(encode(carried), before)

    def test_empty_active_and_carrying_readbacks_block_competing_parcels_and_purchases(self):
        from tools import stoneage_quest_request_courier_roundtrip as courier
        from tools.stoneage_quest_in_progress import restriction
        references = courier.bind_fixture()
        for home in (3, 4):
            issuer, _ = courier.routes(references)[home-1]
            self.at(self.facade.new_game(home), 1)
            self.assertIsNone(restriction(self.app.session))
            for step in (0, 1):
                self.facade.save_game("one-active", self.complete(step))
                active = self.facade.continue_game("one-active")
                at = self.app.session = courier.near(active, issuer)
                before = encode(at)
                self.assertIsNotNone(restriction(at))
                offer = courier.offer(references, issuer, at)
                self.assertEqual(offer.status, "pending_handover")
                result, status = courier.grant.receive(references, issuer["key"], at, {issuer["key"]},
                                                       confirmed=True, expected=offer)
                self.assertIs(result, at)
                self.assertEqual(status, "pending_handover")
                self.app.shop = Mock()
                self.app._buy_shop_item()
                self.app._buy_original_item(("other", 0))
                self.app.shop.purchase_at.assert_not_called()
                self.assertEqual(encode(at), before)
                self.at(active, ORDER[step+1])
            self.assertIsNone(restriction(self.complete(2)))

    def test_old_page_cannot_reopen_the_next_page_or_inspect_after_advancing(self):
        self.at(self.complete(0), 2)
        old = self.pending(1, 0)
        inspect = self.views.call_args.kwargs["reference"]
        self.views.reset_mock()
        self.ask.reset_mock()
        old()
        self.assertEqual(self.views.call_args.args[1].action, "同意")
        inspect()
        old()
        self.assertEqual(self.views.call_count, 1)
        self.old.assert_not_called()
        self.ask.assert_not_called()
        self.assertFalse(self.app.dirty)


class ThreeFiveTrialProjection(unittest.TestCase):
    def test_four_exact_successors_and_terminal_replay_refusal(self):
        from tools import stoneage_quest_three_five_trial as trial
        from tools.stoneage_singleplayer_domain import InventoryItem
        items = {n: dict(name=f"synthetic-{n}", image_alias=a, raw_type=t, raw_level=l,
                         source_row_sha256=str(i)*64)
                 for i, (n,a,t,l) in enumerate(((2416,20041,1,20),(2423,24222,16,0),(2448,20041,1,25)),1)}
        facade = FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        state = facade.new_game(1)
        for i, step in enumerate(trial.chain._chain()):
            state = replace(state, player_position=MapPosition(step.site.floor,step.site.x+1,step.site.y))
            original = encode(state)
            self.assertEqual(trial.stage(items,state),i)
            for index,replies in ((True,(4,1)),(i,(4,)),(i,(4,True)),(i,(1,4)),(i,())):
                self.assertIsNone(trial.transition(items,state,index,replies))
            wrong = replace(state,player_position=MapPosition(step.site.floor,step.site.x,step.site.y))
            self.assertIsNone(trial.transition(items,wrong,i,(4,1)))
            result = trial.transition(items,state,i,(4,1))
            self.assertIsNotNone(result)
            self.assertEqual(encode(state),original)
            self.assertEqual(trial.stage(items,result),i+1)
            self.assertIsNone(trial.transition(items,result,i,(4,1)))
            state = result
        self.assertEqual(trial.stage(items,state),4)
        for i in range(4):
            self.assertIsNone(trial.transition(items,state,i,(4,1)))
        item = state.player_state.inventory[InventorySlot(0)]
        self.assertEqual(item.template_id.value,2448)
        bad_player = replace(state.player_state,inventory={
            InventorySlot(0):InventoryItem(InventorySlot(0),ItemTemplateId(2416),dict(item.view))})
        self.assertIsNone(trial.stage(items,replace(state,player_state=bad_player)))
        self.assertIsNone(trial.stage(items,replace(state,world_flags=state.world_flags|{"unrelated"})))


class ThreeFiveEncounterEvidenceTests(unittest.TestCase):
    def test_prompt_removal_only_changes_the_explicit_operand(self):
        from tools import stoneage_quest_three_five_encounter as encounter
        source=b"entype:2|askbattlemsg1:test|askbattlemsg2:next|dieact:0"
        self.assertEqual(encounter.without_prompt(source), b"entype:2|askbattlemsg2:next|dieact:0")
        for arg in (b"entype:2",b"askbattlemsg1:",source+b"|askbattlemsg1:again"):
            with self.assertRaises(ValueError):
                encounter.without_prompt(arg)

    def test_entrance_and_confirmation_distinct_from_live_battle(self):
        from tools import stoneage_quest_three_five_encounter as encounter
        cases=("visible_walk","visible_talk","hidden_walk","hidden_talk",
               "talk_only_walk","talk_only_talk","walk_only_walk","walk_only_talk","no_prompt_walk")
        rows=[]
        for label in cases:
            if label in ("visible_walk","visible_talk","talk_only_talk","walk_only_walk"):
                rows.append(dict(case=label,status="before_window_send",window_args=[1,0,12,123,0],
                                 parser_reads=[["askbattlemsg1",True]],battle_entry_boundary=False,result=None))
            elif label=="no_prompt_walk":
                rows.append(dict(case=label,status="before_battle_entry",window_args=None,
                                 parser_reads=[],battle_entry_boundary=True,result=None))
            else:
                rows.append(dict(case=label,status="return",result=0,window_args=None,
                                 parser_reads=[],battle_entry_boundary=False))
        replies=[dict(matching_sequence=m,select=s,status="before_battle_entry" if m and s==4 else "return",
                      battle_entry_boundary=m and s==4) for m in (True,False) for s in encounter.SELECTS]
        result=encounter.summarize(rows,replies)
        self.assertTrue(result["original_visible_both_prompt_boundaries"])
        self.assertTrue(result["hidden_both_return_zero"])
        self.assertTrue(result["trigger_controls_verified"])
        self.assertTrue(result["no_prompt_direct_entry_boundary"])
        self.assertEqual(result["battle_entry_selection"],4)
        self.assertFalse(result["actual_battle_run"])
        self.assertFalse(result["actual_network_send"])
        replies.pop()
        self.assertIsNone(encounter.summarize(rows,replies)["battle_entry_selection"])


class SixRewardSourceTests(unittest.TestCase):
    def test_reward_operands_bind_variant_not_template_id(self):
        from tools import stoneage_quest_six_reward as reward
        arg,ids=reward.operand(b"TYPE:ACCEPT|GetPet:90,91|EventEnd|GetPet:99")
        self.assertEqual((arg,ids),(b"90,91",(90,91)))
        active=b"a,b,c,90,17,0\na,b,c,91,18,0"
        template=lambda n:b",".join([b"x"]*6+[str(n).encode()]+[b"0"]*49)
        data=template(17)+b"\n"+template(18)
        rows=reward.source_rows(active,data,ids)
        self.assertEqual([(x["enemy_id"],x["template_id"]) for x in rows],[(90,17),(91,18)])
        with self.assertRaises(ValueError):
            reward.source_rows(active+b"\na,b,c,90,19,0",data,ids)
        with self.assertRaises(ValueError):
            reward.operand(b"GetPet:90|GetPet:91|EventEnd")

    def test_incomplete_service_cannot_claim_real_pet(self):
        from tools import stoneage_quest_six_reward as reward
        rows={label:dict(status="unmeasured_external_boundary",result=None,roster=[],
                         factory_requests=[]) for label,*_ in reward.case_matrix((90,),0)}
        result=reward.summarize(rows)
        self.assertFalse(result["all_cases_returned"])
        self.assertFalse(result["synthetic_empty_success"])
        self.assertFalse(result["actual_quest_completed"])
        self.assertFalse(result["real_pet_created"])

    def test_service_return_alone_does_not_establish_new_pet(self):
        from tools import stoneage_quest_six_reward as reward
        existing=[601,602,-1,-1,-1]
        row=dict(status="returned",result=1,roster=existing,factory_requests=[44],
                 experience_requests=[[700,1]],status_notifications=["K0","W0"],character_writes=[])
        self.assertFalse(reward.qualified_grant(row,reward.OCCUPIED,1))
        row.update(roster=[601,602,700,-1,-1],status_notifications=["K2","W2"])
        self.assertTrue(reward.qualified_grant(row,reward.OCCUPIED,1))
        row["result"]=True
        self.assertFalse(reward.qualified_grant(row,reward.OCCUPIED,1))

    def test_injected_caller_requires_both_exact_effect_sequences(self):
        from tools import stoneage_quest_six_reward as reward
        full=reward.prior.FULL
        rows={}
        for value in (0,1):
            for mode in ("fresh","carried"):
                rows[f"{value}_{mode}"]=dict(status="return",before=full,
                    injected_service_return=value,
                    post=full if value==0 else [full[0],[],[1,6],1,20],
                    effects=[] if value==0 else [["clear",6],["finish",6]],removed=[],
                    returns={"AcceptDel":[value]},service_calls=[[[44],1]])
        self.assertTrue(reward.compare_caller(rows)["all_returns_and_effects_measured"])
        self.assertFalse(reward.compare_caller(rows)["actual_quest_completed"])
        rows["1_fresh"]["removed"]=[6,7]
        self.assertFalse(reward.compare_caller(rows)["all_returns_and_effects_measured"])



class CarriedChainRuntimeTests(unittest.TestCase):
    def setUp(self):
        from tools import stoneage_quest_chain_runtime as chain
        from tools.stoneage_singleplayer_domain import InventoryItem
        self.chain=chain
        pack=self.pack=setup_pack()
        self.rt=pack.quest_exchange_transactions
        self.reg=pack.live_gate.registry_provider()
        people={}
        for n,(site,row,blocks,pins) in chain.stations().items():
            key=site.key
            actor=self.reg.register_character(object_id=f"chain-{n}",position=MapPosition(site.floor,site.x,site.y),
                                             overable=False,provenance="synthetic")
            pack.live_gate.additions[key]=actor
            ref=pack.exchanges[key]=dict(key=key,role="ExChangeMan",indexed=True,graphic=site.graphic,
                floor=site.floor,x=site.x,y=site.y,
                sections=[dict(number=b["script_block_ordinal"]+1,branch=b["raw_type"],
                               source_line=b["source_type_line"]) for b in blocks])
            pages={s.ordinal:(f"opening-{n}-{s.ordinal}",f"thanks-{n}-{s.ordinal}")
                   for s in chain.STEPS if s.person==n}
            if n==0:
                pages[0]=("held-source-pet",)
            people[n]=chain.Contact(site,chain.exchange._row_signature(ref,site),actor,MappingProxyType(pages))
        items={n:MappingProxyType(dict(name=f"fixture-{n}",image_alias=v[1],raw_type=v[2],raw_level=v[3],
                                       source_row_sha256=v[4])) for n,v in chain.ITEM_ROWS.items()}
        self.rt.chain=self.binding=chain.Binding(self.rt.one,MappingProxyType(people),MappingProxyType(items))
        self.facade=FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        self.facade.coordinator.occupancy_registry=self.reg
        app=self.app=object.__new__(MapWorldDesktop)
        app.npc_visuals,app.facade,app.root=pack,self.facade,object()
        app.status,app.canvas,app.summary,app.details=Mock(),Mock(),Mock(),None
        app.pose_index,app.viewport=0,None
        app.render=Mock(return_value=True)
        app._position_label=lambda:"test"
        self.show=self.enterContext(patch.object(dialog,"show_chain"))
        self.ask=self.enterContext(patch("tools.stoneage_map_world_desktop.messagebox.askyesno",return_value=True))
        self.old=self.enterContext(patch.object(event.reference,"show_exchange"))

    def origin(self,home):
        from tools.stoneage_singleplayer_domain import InventoryItem
        state=self.facade.new_game(home)
        slot=InventorySlot(0)
        reward=InventoryItem(slot,ItemTemplateId(2427),marked(self.rt.one.items,home,1))
        return replace(state,world_flags=event._flag(home,"completed"),
                       player_state=replace(state.player_state,inventory={slot:reward}))

    def at(self,state,index):
        step=self.chain.STEPS[index]
        self.key=self.binding.people[step.person].site.key
        self.app.session=replace(state,player_position=MapPosition(*step.stand))
        self.app.ready,self.app.dirty,self.app.pose_key=True,False,step.pose
        self.app.npc_visible_keys={self.key}
        return self.app.session

    def test_two_births_all_exact_states_and_atomic_declines(self):
        from tools.stoneage_quest_in_progress import restriction
        for home in (3,4):
            state=self.origin(home)
            for index,step in enumerate(self.chain.STEPS):
                before=self.at(state,index)
                raw=encode(before)
                self.assertEqual(self.chain.stage(self.binding,before),index)
                self.show.reset_mock()
                self.app._open_original_exchange(self.key)
                self.assertEqual(self.show.call_count,1)
                decline=self.show.call_args.kwargs["confirm"]
                self.ask.return_value=False
                decline()
                self.assertIs(self.app.session,before)
                self.assertFalse(self.app.dirty)
                self.ask.return_value=True
                self.app._open_original_exchange(self.key)
                first=self.show.call_args.kwargs["confirm"]
                first()
                if step.kind=="ACCEPT":
                    self.assertIs(self.app.session,before)
                    self.assertFalse(self.app.dirty)
                    second=self.show.call_args.kwargs["confirm"]
                    self.assertIsNot(second,first)
                    first()
                    self.assertIs(self.app.session,before)
                    second()
                result=self.app.session
                self.assertTrue(self.app.dirty)
                self.assertEqual(self.chain.stage(self.binding,result),index+1)
                self.assertEqual(encode(before),raw)
                self.assertIsNotNone(restriction(result))
                self.assertEqual(result.player_state.character,before.player_state.character)
                first()
                self.assertIs(self.app.session,result)
                self.facade.save_game(f"chain-{home}-{index}",result)
                state=self.facade.continue_game(f"chain-{home}-{index}")
                self.assertEqual(encode(state),encode(result))
            self.assertEqual(self.chain.stage(self.binding,state),7)
            self.assertEqual([state.player_state.inventory[InventorySlot(i)].template_id.value for i in range(4)],
                             [2427,2414,2414,1206])
            self.assertFalse(state.player_state.pets)

    def test_wrong_position_actor_replaced_wallet_drift_and_old_token(self):
        before=self.at(self.origin(3),0)
        self.app._open_original_exchange(self.key)
        callback=self.show.call_args.kwargs["confirm"]
        self.rt.clear()
        callback()
        self.assertIs(self.app.session,before)
        self.app._open_original_exchange(self.key)
        callback=self.show.call_args.kwargs["confirm"]
        self.app.pose_key="e"
        callback()
        self.assertIs(self.app.session,before)
        self.app.pose_key=self.chain.STEPS[0].pose
        self.app._open_original_exchange(self.key)
        callback=self.show.call_args.kwargs["confirm"]
        self.binding.people[0].actor
        self.pack.live_gate.additions.pop(self.key)
        callback()
        self.assertIs(self.app.session,before)
        self.assertFalse(self.app.dirty)

    def test_holds_pet_without_reward_and_rejects_unqualified_item_shape(self):
        state=self.origin(3)
        for index in (0,1):
            state=self.at(state,index)
            state=self.chain.transition(self.binding,state,index)
        _,_,stand,pose=self.chain.HELD
        self.app.session=replace(state,player_position=MapPosition(*stand))
        self.key=self.binding.people[0].site.key
        self.app.ready,self.app.dirty,self.app.pose_key=True,False,pose
        self.app.npc_visible_keys={self.key}
        before=self.app.session
        self.app._open_original_exchange(self.key)
        self.assertEqual(self.show.call_args.args[1].body,"held-source-pet")
        self.assertIsNone(self.show.call_args.kwargs["confirm"])
        self.assertIs(self.app.session,before)
        self.assertFalse(self.ask.called)
        self.assertFalse(before.player_state.pets)
        bag=dict(before.player_state.inventory)
        slot=InventorySlot(1)
        unit=bag[slot]
        bag[slot]=replace(unit,view=dict(unit.view,quest_chain_birth=4))
        broken=replace(before,player_state=replace(before.player_state,inventory=bag))
        self.assertIsNone(self.chain.stage(self.binding,broken))
        self.assertIsNone(self.chain.transition(self.binding,broken,2))

    def test_fixed_directed_route_and_readonly_progress(self):
        from tools import stoneage_quest_chain_journal as journal
        from tools.stoneage_quest_journal_desktop import chain_lines
        from tools import stoneage_quest_two_station_walk as route
        physical={r["placement"]:(tuple(r["source"]),tuple(r["target"])) for r in route.geometry_rows(route.geometry())}
        self.assertEqual(journal.GATES,{n:physical[n] for n in journal.GATES})
        state=self.origin(3)
        for phase in range(8):
            row=journal.entry(self.pack,state)
            self.assertIsNotNone(row)
            self.assertEqual(row.phase,phase)
            self.assertEqual(len(row.route),7-phase)
            if 1<=phase<=6:
                from tools.stoneage_quest_in_progress import _guidance
                self.assertIn(row.route[0].title,_guidance(self.pack,state))
            self.assertIn("6号发宠尚未开放","\n".join(line for line,_ in chain_lines(row)))
            before=encode(state)
            with patch.object(self.chain,"transition",side_effect=AssertionError), \
                    patch.object(self.facade,"save_game",side_effect=AssertionError):
                self.assertEqual(journal.entry(self.pack,state),row)
            self.assertEqual(encode(state),before)
            if phase<7:
                state=self.chain.transition(self.binding,self.at(state,phase),phase)
        self.assertIsNone(journal.entry(self.pack,replace(state,world_flags=state.world_flags|{"foreign"})))


    def _seventeen_fixture(self):
        from tools import stoneage_quest_seventeen_runtime as e
        site,row,blocks,gate,_,_=e.stations()
        person=self.reg.register_character(object_id="seventeen-person",position=MapPosition(*e.SITE[:3]),
                                           overable=False,provenance="synthetic")
        gate_actor=self.reg.register_character(object_id="seventeen-gate",position=MapPosition(*e.GATE_POINT),
                                               overable=False,provenance="synthetic")
        self.pack.live_gate.additions[e.KEY]=person
        self.pack.live_gate.additions[e.GATE]=gate_actor
        ref=self.pack.exchanges[e.KEY]=dict(key=e.KEY,role="ExChangeMan",indexed=True,graphic=site.graphic,
                floor=site.floor,x=site.x,y=site.y,
                sections=[dict(number=b["script_block_ordinal"]+1,branch=b["raw_type"],
                               source_line=b["source_type_line"]) for b in blocks])
        if not hasattr(self.pack,"warps"):
            self.pack.warps={}
        w=self.pack.warps[e.GATE]=dict(key=e.GATE,role="WarpMan",indexed=False,graphic=gate.graphic,
                floor=gate.floor,x=gate.x,y=gate.y,sections=[],name="fixture")
        self.facade.coordinator.topology.active_warp_at=lambda _:None
        _,image,kind,level,pin=e.ITEM_PIN
        view=MappingProxyType(dict(name="fixture2505",image_alias=image,raw_type=kind,raw_level=level,source_row_sha256=pin))
        contact=e.Contact(site,e.exchange._row_signature(ref,site),person,("fixture-request17","fixture-thanks17"))
        self.rt.seventeen=e.Binding(self.binding,MappingProxyType({0:contact}),view,gate,gate_actor,e.gate_signature(w,gate))
        self.show17=self.enterContext(patch.object(dialog,"show_seventeen"))
        return e

    def test_seventeen_exact_live_predecessor_decline_and_held_gate(self):
        from tools import stoneage_quest_chain_journal as journal
        from tools.stoneage_quest_journal_desktop import chain_lines
        from tools.stoneage_singleplayer_domain import InventoryItem
        e=self._seventeen_fixture()
        for home in (3,4):
            state=self.origin(home)
            for index in range(7):
                state=self.chain.transition(self.binding,self.at(state,index),index)
            state=replace(state,player_position=MapPosition(*e.STAND))
            self.app.session=state
            self.app.ready,self.app.dirty,self.app.pose_key=True,False,"e"
            self.app.npc_visible_keys={e.KEY}
            self.assertEqual(e.stage(self.rt.seventeen,state),"ready")
            before=encode(state)
            self.app._open_original_exchange(e.KEY)
            cb=self.show17.call_args.kwargs["confirm"]
            self.ask.return_value=False
            cb()
            self.assertIs(self.app.session,state)
            self.ask.return_value=True
            self.app._open_original_exchange(e.KEY)
            cb=self.show17.call_args.kwargs["confirm"]
            self.rt.clear()
            cb()
            self.assertIs(self.app.session,state)
            self.app._open_original_exchange(e.KEY)
            cb=self.show17.call_args.kwargs["confirm"]
            cb()
            result=self.app.session
            self.assertEqual(e.stage(self.rt.seventeen,result),"active")
            self.assertEqual(e.base_snapshot(self.rt.seventeen,result),state)
            self.assertEqual(encode(state),before)
            cb()
            self.assertIs(self.app.session,result)
            self.facade.save_game(f"event17-{home}",result)
            loaded=self.facade.continue_game(f"event17-{home}")
            self.assertEqual(encode(loaded),encode(result))
            self.app.session=loaded
            self.app.dirty=False
            self.app._open_original_exchange(e.KEY)
            self.assertIsNone(self.show17.call_args.kwargs["confirm"])
            self.assertIsNone(e.request(self.rt.seventeen,loaded))
            row=journal.entry(self.pack,loaded)
            self.assertEqual((row.phase,row.followup),(7,"active"))
            from tools.stoneage_quest_in_progress import protect
            old_revision=self.facade.save_revision(f"event17-{home}")
            with patch.object(self.app,"status",Mock()) as status, patch.object(
                    self.facade,"save_game",side_effect=AssertionError):
                self.assertTrue(protect(self.app))
                status.set.assert_called_once()
                note=status.set.call_args.args[0]
                self.assertIn("17 号已接取",note)
                self.assertIn("、".join(map(str,e.missing_materials(loaded))),note)
                self.assertNotIn("接取17号",note)
            self.assertIs(self.app.session,loaded)
            self.assertFalse(self.app.dirty)
            self.assertEqual(encode(loaded),encode(result))
            self.assertEqual(self.facade.save_revision(f"event17-{home}"),old_revision)
            self.assertIn("缺少2457、2458、2459","\n".join(line for line,_ in chain_lines(row)))
            self.app.session=replace(loaded,player_position=MapPosition(*e.GATE_STAND))
            self.app.npc_visible_keys={e.GATE}
            held=self.app.session
            self.app._open_original_warp(e.GATE)
            self.assertIsNone(self.show17.call_args.kwargs["confirm"])
            self.assertIs(self.app.session,held)
            self.assertFalse(self.app.dirty)
            # Supplied fixture IDs cannot create a pass.
            bag=dict(held.player_state.inventory)
            for i,n in enumerate(e.MATERIALS,5):
                key=InventorySlot(i)
                bag[key]=InventoryItem(key,ItemTemplateId(n),{"fixture":True})
            malformed=replace(held,player_state=replace(held.player_state,inventory=bag))
            self.assertIsNone(e.stage(self.rt.seventeen,malformed))
            self.app.session=malformed
            self.app._open_original_warp(e.GATE)
            self.assertIsNone(self.show17.call_args.kwargs["confirm"])
            self.assertIn("尚未验收",self.show17.call_args.args[1].body)
            self.assertIs(self.app.session,malformed)
            self.pack.warps[e.GATE]["level_route"]={"unexpected":True}
            self.show17.reset_mock()
            self.app._open_original_warp(e.GATE)
            self.show17.assert_not_called()
            self.assertIs(self.app.session,malformed)
            del self.pack.warps[e.GATE]["level_route"]

    def test_seventeen_journal_exact_directed_gates(self):
        from tools import stoneage_quest_chain_journal as journal
        from tools import stoneage_quest_two_station_walk as route
        physical={r["placement"]:(tuple(r["source"]),tuple(r["target"])) for r in route.geometry_rows(route.geometry())}
        self.assertEqual(journal.FOLLOWUP_GATES,{n:physical[n] for n in journal.FOLLOWUP_GATES})
        self.assertNotIn(((20807,11,37),(20807,13,35)),journal.FOLLOWUP_GATES.values())
