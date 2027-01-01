"""Real station approaches with the isolated desktop and existing references.

Position and inventory evidence have separate scopes. Do not turn a failed
bounded search into a universal impossibility claim or an extra warp.
"""
from tools import stoneage_quest_exchange_joint_smoke as joint
from tools import stoneage_quest_station_access as access
from tools.stoneage_character_npc_exchange_reference import exchange_tag
from tools.stoneage_character_npc_warp_reference import warp_tag
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_quest_courier_approach import point, near, require
from tools.stoneage_quest_courier_cross_walk import leg
from tools.stoneage_quest_exchange_runtime import mine_counters
from tools.stoneage_quest_exchange_station_routes import CANDIDATE, plan_routes
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_station_directions import for_site
from tools.stoneage_singleplayer_domain import MapPosition


def _frame(app, pack, state, key, *, warp=False):
    p = state.player_position
    viewport = app.facade.read_viewport(state, radius=8).request
    rect = viewport.x1, viewport.y1, viewport.x2, viewport.y2
    app.session, app.ready, app.dirty = state, True, False
    app.pose_key = "e"
    app.frame_receipt = {"local_reference_rectangle": rect}
    app.canvas.delete("all")
    app.npc_visible_keys = set(pack.draw(app.canvas, p, rect, app.size))
    tag = warp_tag(key) if warp else exchange_tag(key)
    require(viewport.floor_id == p.floor_id and key in app.npc_visible_keys
            and app.canvas.find_withtag(tag) and app.canvas.tag_bind(tag, "<Button-1>"),
            "missing visible station or registered interaction")


def _stop(facade, state, station):
    goal = MapPosition(*station["site"])
    mine = mine_counters().get(tuple(station["key"]))
    if not mine and near(state.player_position, goal):
        # At 3305 the room landing is the return warp. Walking onto it
        # again would take the character back outside.
        return state, 0
    target = mine[0] if mine else MapPosition(goal.floor_id, goal.x-1, goal.y)
    require(target.floor_id == state.player_position.floor_id, "wrong station map")
    rect = target.x, target.y, target.x, target.y
    at, path, _, status, _ = planned_walk(facade, state, rect=rect)
    require(status == "REACHED_SOURCE_RECT" and at.player_position == target
            and walk(facade, state, path) == at, "station stand not reached")
    return at, len(path)


def _trial(app, pack, station, at, cases, slot):
    """An unchanged birth refusal, followed by explicit input fixtures."""
    key = tuple(station["key"])
    _frame(app, pack, at, key)
    before = encode(at)
    app.status.set("")
    require(not at.player_state.inventory and at.player_state.character.fields["gold"]==10_000_000
            and joint._click(app, key, None, []) == (0, 0, 0) and "测试余额" in app.status.get()
            and app.session is at and not app.dirty and encode(at)==before, "birth not held at counter")
    checked = []
    runtime = pack.quest_exchange_transactions
    for i in station["cases"]:
        p = cases[i]
        require(p.site.key == key and p.ids and not p.keyword, "unexpected station sample")
        fixture = joint._fixture(at, p, runtime, at.player_position)
        app.session, app.dirty = fixture, False
        saved = encode(fixture)
        require(joint._click(app, key, None, [True, True]) == (0,2,0)
                and app.session is not fixture and app.dirty and encode(fixture)==saved,
                "station replay failed")
        stored = readback(app.facade, f"{slot}-case-{i}", app.session)
        actual = tuple((k.value,x.template_id.value) for k,x in sorted(stored.player_state.inventory.items()))
        require(actual == tuple(zip(p.inserted,p.requested,strict=True))
                and stored.player_position==at.player_position and stored.world_flags==fixture.world_flags
                and stored.player_state.character==fixture.player_state.character and encode(at)==before,
                "desk changed actor or ordered outputs")
        checked.append(i)
    return checked


def _legs(facade, start, targets, physical, gates=None):
    # The independent 1212 message walk has no F6 exchange itinerary.
    require(gates is None or len(gates) == len(targets), "different station gate count")
    lengths, state = [], start
    for i, target in enumerate(targets):
        before = state
        state, path = leg(facade, state, target, physical)
        access.check_leg(before, state, path, target, gates[i] if gates is not None else None)
        lengths.append(len(path))
    return state, lengths


def _record(app, pack, arrived, station, cases, walks, checked):
    at, last = _stop(app.facade, arrived, station)
    path = for_site(tuple(station["site"]), arrived.hometown_ordinal)
    require(path and path.approach and at.player_position == MapPosition(*path.stand)
            and at.hometown_ordinal == arrived.hometown_ordinal and last == path.final_steps,
            "different station stand or final steps")
    key = f"quest-station-{at.hometown_ordinal}-{station['site'][0]}-{station['site'][2]}"
    stored = readback(app.facade, key, at)
    revision = app.facade.save_revision(key)
    seen = _trial(app, pack, station, stored, cases, key)
    require(revision is not None and app.facade.save_revision(key)==revision, "original station save changed")
    checked.extend(seen)
    walks.append(dict(birth=at.hometown_ordinal, site=station["site"], stop=point(at.player_position),
                      final_steps=last, confirmed_inputs=len(seen)))


def verify(app, facade, pack, workspace):
    joint._disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack, "different station pack")
    primary = facade.save_revision(SAVE_KEY)
    physical, plan = plan_routes(facade.coordinator.topology)
    cases = joint.plans()
    direct, gates, walks, checked = [], [], [], []
    for row in plan["non_ticket_starts"]:
        home = row["hometown"]
        station = plan["stations"][row["station"]]
        route = for_site(tuple(station["site"]), home)
        require(route and route.approach and route.level is None, "unverified herb departure")
        arrived, steps = _legs(facade, facade.new_game(home), row["leg_targets"], physical, route.approach)
        direct.append(dict(birth=home, floor=station["site"][0], steps=steps))
        _record(app, pack, arrived, station, cases, walks, checked)
    for gate in plan["excluded_gates"]:
        key = tuple(gate["key"])
        for home, route in enumerate(gate["approaches"], 1):
            if route["status"] != CANDIDATE:
                continue
            mine = None
            if gate["station_floor"] == 10605:
                mine = for_site((10605, 42, 32), home)
                require(mine and mine.level == (tuple(gate["source"]), tuple(gate["landing"]))
                        and mine.approach and mine.interior and gate["condition"] == "LV>0",
                        "different mine level reference")
            at, steps = access.approach_gate(facade, pack, physical, gate, home,
                                             expected_gates=mine.approach if mine else None)
            record = dict(birth=home, floor=gate["source"][0], steps=steps, dispatched=False)
            gates.append(record)
            _frame(app, pack, at, key, warp=True)
            if gate["condition"] != "LV>0":
                continue
            after = access.cross_level(facade, pack, gate, at, app.npc_visible_keys)
            record["dispatched"] = True
            if after.player_position.floor_id == 20711:
                record["exit_trials"] = access.screened_exit(facade, after)
                continue
            require(mine and after.player_position == MapPosition(*mine.level[1]), "unexpected level arrival")
            room, lengths = _legs(facade, after, gate["after_gate"]["leg_targets"], physical, mine.interior)
            record["after_gate"] = lengths
            for station in plan["stations"]:
                if station["site"][0]==10605:
                    _record(app, pack, room, station, cases, walks, checked)
    expected = {i for s in plan["stations"] if s["site"][0] in (10605,3105,3305) for i in s["cases"]}
    require(len(direct)==4 and len(gates)==8 and sum(r["dispatched"] for r in gates)==4
            and len(walks)==8 and len(expected)==24 and sorted(checked)==sorted([*expected]*2)
            and facade.save_revision(SAVE_KEY)==primary, "station coverage drift")
    return dict(direct=direct, gates=gates, walked_stands=walks, distinct_inputs=len(expected),
                fixture_reloads=len(checked), birth_refusals=len(walks), position_substitutions=0,
                natural_materials=False, source_wallet_changed=False, item_gate_dispatches=0)


def _station_check(app, facade, pack, workspace, npc):
    """Linux acceptance only. Do not add unneeded archive reports to the executable."""
    import json
    from hashlib import sha256
    from tools import stoneage_quest_exchange_supply_check as supply
    from tools import stoneage_quest_ticket_handoff_walk, stoneage_quest_regional_shop_walk
    from tools.stoneage_character_npc_purchase_runtime import qualify_buy
    from tools.stoneage_character_npc_text_reference import owner_path

    shops = supply.verify_shops(pack.shops)
    row = supply.indexed(supply.read(supply.NPC)["create_rows"])[supply.SHOP]
    raw = owner_path(npc, supply.ARG).read_bytes()
    require(row[15] == [[supply.ARG,"EXACT_SAME_NPC_SUBTREE_PATH",sha256(raw).hexdigest()]]
            and any(line.lstrip().startswith(b"EVENT") for line in raw.splitlines())
            and qualify_buy(raw,pack.shops[supply.SHOP]["items"]) == (None, "control_marker"),
            "different ordinary purchase exclusion")
    print(json.dumps({"station_supply":dict(shops, source_event_control=True)}, sort_keys=True), flush=True)
    print(json.dumps({"station_approaches":verify(app,facade,pack,workspace)}, sort_keys=True), flush=True)
    pairs = stoneage_quest_ticket_handoff_walk.verify(app,facade,pack,workspace)
    print(json.dumps({"walked_ticket_pairs":pairs}, sort_keys=True), flush=True)
    shops = stoneage_quest_regional_shop_walk.verify(app,facade,pack,workspace,npc)
    print(json.dumps({"regional_listing":shops}, sort_keys=True), flush=True)
    from tools import stoneage_quest_mine_message_walk
    views = stoneage_quest_mine_message_walk.verify(app,facade,pack,workspace)
    print(json.dumps({"mine_messages":views}, sort_keys=True), flush=True)
    from tools import stoneage_quest_village_message_walk
    village = stoneage_quest_village_message_walk.verify(app,facade,pack,workspace)
    print(json.dumps({"village_messages":village}, sort_keys=True), flush=True)
    from tools import stoneage_quest_two_station_walk
    visits = stoneage_quest_two_station_walk.verify(app,facade,pack,workspace)
    print(json.dumps({"two_station_visits":visits}, sort_keys=True), flush=True)
    from tools import stoneage_quest_one_station_walk, stoneage_quest_two_journey
    path = stoneage_quest_one_station_walk.verify(app,facade,pack,workspace)
    print(json.dumps({"one_station_visits":path}, sort_keys=True), flush=True)
    journey = stoneage_quest_two_journey.verify(app,facade,pack,workspace)
    print(json.dumps({"two_journey":journey}, sort_keys=True), flush=True)
    from tools import stoneage_quest_one_journey
    trip = stoneage_quest_one_journey.verify(app,facade,pack,workspace)
    print(json.dumps({"one_journey":trip}, sort_keys=True), flush=True)
    from unittest.mock import patch
    # Keep the earlier detached trial independent from the new live dispatcher.
    with patch.object(pack.quest_exchange_transactions, "chain", None):
        from tools import stoneage_quest_station_six_trial
        six = stoneage_quest_station_six_trial.verify(app,facade,pack,workspace,npc)
        print(json.dumps({"six_journey_trial":six}, sort_keys=True), flush=True)
        from tools import stoneage_quest_station_seven_eight_trial
        seven_eight = stoneage_quest_station_seven_eight_trial.verify(app,facade,pack,workspace,npc)
        print(json.dumps({"seven_eight_carried_trial":seven_eight}, sort_keys=True), flush=True)
    from tools import stoneage_quest_chain_joint
    live_chain = stoneage_quest_chain_joint.verify(app,facade,pack,workspace)
    print(json.dumps({"chain_live_journey":live_chain}, sort_keys=True), flush=True)
    from pathlib import Path
    from tools import stoneage_quest_station_carried_frontier
    frontier = stoneage_quest_station_carried_frontier.private_check(Path(npc).resolve().parent.parent,seven_eight["source_callback"])
    print(json.dumps({"carried_request_frontier":frontier}, sort_keys=True), flush=True)
    from tools import stoneage_quest_station_seventeen_trial
    seventeen = stoneage_quest_station_seventeen_trial.verify(app,facade,pack,workspace,npc)
    print(json.dumps({"seventeen_journey_trial":seventeen}, sort_keys=True), flush=True)
    from tools import stoneage_quest_station_seventeen_carried
    carried17 = stoneage_quest_station_seventeen_carried.verify(app,facade,pack,workspace,npc,seven_eight["source_callback"])
    print(json.dumps({"seventeen_carried_trial":carried17}, sort_keys=True), flush=True)
    from tools import stoneage_quest_seventeen_joint
    live17 = stoneage_quest_seventeen_joint.verify(app,facade,pack,workspace)
    print(json.dumps({"seventeen_live_journey":live17}, sort_keys=True), flush=True)
    from tools import stoneage_quest_quiz_entry_prerequisite
    quiz_entry = stoneage_quest_quiz_entry_prerequisite.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"quiz_entry_prerequisite":quiz_entry}, sort_keys=True), flush=True)
    require(quiz_entry["summary"]["entry_all_returned"]
            and quiz_entry["summary"]["threshold_all_returned"]
            and not quiz_entry["summary"]["actual_admission"]
            and not quiz_entry["summary"]["actual_warp"],
            "original quiz entry/threshold evidence incomplete")
    from tools import stoneage_quest_quiz_ticket_origin
    ticket_origin=stoneage_quest_quiz_ticket_origin.private_check(Path(npc).resolve().parent.parent,quiz_entry)
    print(json.dumps({"quiz_ticket_origin":ticket_origin}, sort_keys=True), flush=True)
    from tools import stoneage_quest_quiz_question_pool
    question_pool=stoneage_quest_quiz_question_pool.private_check(Path(npc).resolve().parent.parent,quiz_entry)
    print(json.dumps({"quiz_question_pool":question_pool}, sort_keys=True), flush=True)
    require(question_pool["summary"]["original_loader_verified"]
            and question_pool["summary"]["original_pool_verified"]
            and question_pool["loader"]["exact_text_field_matches"]==question_pool["loader"]["total_text_fields"]==596
            and not question_pool["summary"]["original_question_sessions"],
            "original quiz question pool evidence incomplete")
    from tools import stoneage_quest_quiz_choice_permutation
    choice_permutation,shuffles=stoneage_quest_quiz_choice_permutation.measure(Path(npc).resolve().parent.parent,question_pool)
    print(json.dumps({"quiz_choice_permutation":choice_permutation}, sort_keys=True), flush=True)
    choices=choice_permutation["summary"]
    require(choices["all_original_choices_verified"] and choices["exact_permutation_controls"]==548
            and len(choices["comparison_classes"])==22 and choices["all_descendant_order_classes_match"]
            and choices["original_correct_position3_draw0_duplicate_order"]
            and choice_permutation["observation_sha256"]==
                "487e7a8a7936f80d53e2f3dfe87ccfdc0e57184537e9030222391cf762ace121"
            and not choices["real_random_distribution_verified"] and not choices["actual_question_generated"],
            "original quiz choice permutation evidence incomplete")
    from tools import stoneage_quest_quiz_answer_callback
    answers=stoneage_quest_quiz_answer_callback.private_check(Path(npc).resolve().parent.parent,question_pool,shuffles=shuffles,entry=quiz_entry)
    print(json.dumps({"quiz_answer_callback":answers}, sort_keys=True), flush=True)
    require(answers["summary"]["all_original_answers_verified"]
            and answers["summary"]["session_fields"]=={"slot":87,"history":88,"npc_base":83}
            and answers["summary"]["exact_controls"]==57
            and not answers["summary"]["actual_score_settlement"],
            "original quiz answer callback evidence incomplete")
    coverage=answers["coverage"]
    require(coverage["loaded_rows"]==149 and coverage["next_question_boundaries"]==1772
            and (coverage["numeric_controls"],coverage["numeric_scored"])==(1600,548)
            and (coverage["text_controls"],coverage["text_scored"])==(172,86)
            and not coverage["original_question_generated"] and not coverage["actual_score_settlement"],
            "original quiz cross-check incomplete")
    last=answers["last_answers"]
    require(last["controls"]==44 and last["configurations"]==22 and last["thresholds_measured_separately"]
            and not any(last[k] for k in ("actual_settlement","actual_reward","actual_warp")),
            "original last-answer evidence incomplete")
    from tools import stoneage_quest_quiz_result_observation
    quiz_result=stoneage_quest_quiz_result_observation.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,answers)
    print(json.dumps({"quiz_result_observation":quiz_result}, sort_keys=True), flush=True)
    require(quiz_result["all_initialized"] and quiz_result["work63_one_verified"]
            and quiz_result["summary"]["all_requests_observed"] and not quiz_result["summary"]["actual_warp"],
            "ten-question original result boundary not established")
    require(quiz_result["all_sites_verified"], "original all-site result boundaries not established")
    require(stoneage_quest_quiz_result_observation.compare_archive(quiz_result),
            "quiz result observations differ from the accepted 22-site record")
    require(quiz_result["reward_followups_verified"]
            and stoneage_quest_quiz_result_observation.compare_reward_archive(quiz_result)
            and not quiz_result["actual_reward_helper_external_executed"]
            and not quiz_result["actual_inventory_changed"],
            "reward helper frontier or synthetic return not qualified")
    from tools import stoneage_quest_quiz_reward_delivery
    quiz_delivery=stoneage_quest_quiz_reward_delivery.private_check(
        Path(npc).resolve().parent.parent,quiz_result)
    print(json.dumps({"quiz_reward_delivery":quiz_delivery}, sort_keys=True), flush=True)
    require(quiz_delivery["verified"] and not quiz_delivery["original_item_services_executed"]
            and not quiz_delivery["actual_reward"] and not quiz_delivery["save_modified"],
            "original quiz reward service frontier incomplete")
    from tools import stoneage_quest_quiz_reward_success
    quiz_success=stoneage_quest_quiz_reward_success.private_check(
        Path(npc).resolve().parent.parent,quiz_delivery)
    print(json.dumps({"quiz_reward_success":quiz_success}, sort_keys=True), flush=True)
    require(quiz_success["verified"] and not quiz_success["actual_reward"]
            and not quiz_success["original_item_services_executed"]
            and not quiz_success["actual_notification"] and not quiz_success["save_modified"],
            "original allowed-slot reward continuation incomplete")
    from tools import stoneage_quest_quiz_entry_deletion
    quiz_del=stoneage_quest_quiz_entry_deletion.private_check(Path(npc).resolve().parent.parent,quiz_entry)
    print(json.dumps({"quiz_entry_deletion":quiz_del}, sort_keys=True), flush=True)
    require(quiz_del["summary"]["all_helpers_returned"]
            and quiz_del["summary"]["exact_single_copy_delta"]
            and quiz_del["summary"]["exact_false_success_controls"]
            and not quiz_del["summary"]["actual_consumption"],
            "original quiz deletion evidence incomplete")
    from tools import stoneage_quest_quiz_confirmation
    quiz_confirm=stoneage_quest_quiz_confirmation.private_check(Path(npc).resolve().parent.parent,quiz_entry)
    print(json.dumps({"quiz_confirmation":quiz_confirm}, sort_keys=True), flush=True)
    require(quiz_confirm["summary"]["full_sequence_verified"]
            and quiz_confirm["original_window_to_selector_verified"]
            and not quiz_confirm["summary"]["actual_question_run"],
            "original quiz confirmation selector evidence incomplete")
    from tools import stoneage_quest_quiz_session_allocator
    session_allocator=stoneage_quest_quiz_session_allocator.private_check(Path(npc).resolve().parent.parent,quiz_confirm)
    print(json.dumps({"quiz_session_allocator":session_allocator}, sort_keys=True), flush=True)
    require(session_allocator["summary"]["all_original_allocator_verified"]
            and session_allocator["summary"]["session_fields"]=={**answers["summary"]["session_fields"],"third":89}
            and session_allocator["summary"]["exact_controls"]==11
            and not session_allocator["summary"]["actual_session"],
            "original quiz session allocator evidence incomplete")
    from tools import stoneage_quest_quiz_next_question
    next_question=stoneage_quest_quiz_next_question.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,quiz_result)
    print(json.dumps({"quiz_next_question":next_question}, sort_keys=True), flush=True)
    require(next_question["verified"] and not next_question["original_question_generated"]
            and not next_question["actual_random_draw"] and not next_question["save_modified"],
            "original nonterminal continuation service boundary incomplete")
    require(next_question==stoneage_quest_quiz_next_question.accepted_observation(),
            "nonterminal receipt changed")
    from tools import stoneage_quest_quiz_next_pool
    next_pool=stoneage_quest_quiz_next_pool.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,next_question)
    print(json.dumps({"quiz_next_pool":next_pool}, sort_keys=True), flush=True)
    require(next_pool["verified"] and not next_pool["actual_random_draw"]
            and not next_pool["actual_question_generated"] and not next_pool["save_modified"],
            "original in-caller question pool continuation incomplete")
    from tools import stoneage_quest_quiz_draw_history
    accepted_pool_reward=stoneage_quest_quiz_draw_history.archived()
    require(quiz_success==accepted_pool_reward["reward_success"]
            and next_pool==accepted_pool_reward["next_pool"],
            "accepted reward or pool receipt changed")
    draw_history=stoneage_quest_quiz_draw_history.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,next_pool)
    print(json.dumps({"quiz_draw_history":draw_history}, sort_keys=True), flush=True)
    require(draw_history["verified"] and draw_history["original_draw_selection_verified"]
            and not draw_history["actual_random_draw"]
            and not draw_history["actual_question_generated"]
            and not draw_history["actual_history_committed"] and not draw_history["save_modified"],
            "original controlled draw and pre-commit history incomplete")
    from tools import stoneage_quest_quiz_question_window
    require(draw_history==stoneage_quest_quiz_question_window.archived(),
            "accepted draw receipt changed")
    quiz_window=stoneage_quest_quiz_question_window.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,draw_history)
    print(json.dumps({"quiz_question_window":quiz_window}, sort_keys=True), flush=True)
    require(quiz_window["verified"] and not quiz_window["actual_random_draw"]
            and not quiz_window["actual_network_send"] and not quiz_window["actual_session_committed"]
            and not quiz_window["actual_question_generated"] and not quiz_window["question_text_exported"]
            and not quiz_window["save_modified"],
            "original question window and synthetic session continuation incomplete")
    from tools import stoneage_quest_quiz_continuous_answer
    require(quiz_window==stoneage_quest_quiz_continuous_answer.archived(),
            "accepted window receipt changed")
    quiz_continuous=stoneage_quest_quiz_continuous_answer.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,quiz_window)
    print(json.dumps({"quiz_continuous_answer":quiz_continuous}, sort_keys=True), flush=True)
    require(quiz_continuous["verified"] and not quiz_continuous["actual_random_draw"]
            and not quiz_continuous["actual_session_committed"] and not quiz_continuous["actual_network_send"]
            and not quiz_continuous["actual_reward"] and not quiz_continuous["actual_warp"]
            and not quiz_continuous["actual_free"] and not quiz_continuous["question_text_exported"]
            and not quiz_continuous["save_modified"],
            "original consecutive answer continuation incomplete")
    from tools import stoneage_quest_quiz_first_admission
    first_admission=stoneage_quest_quiz_first_admission.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,quiz_continuous)
    print(json.dumps({"quiz_first_admission":first_admission}, sort_keys=True), flush=True)
    require(first_admission["verified"] and not first_admission["actual_random_draw"]
            and not first_admission["actual_network_send"] and not first_admission["actual_ticket_consumed"]
            and not first_admission["actual_allocation"] and not first_admission["actual_session_committed"]
            and not first_admission["question_text_exported"] and not first_admission["save_modified"],
            "original confirmation to first question continuation incomplete")
    from tools import stoneage_quest_quiz_full_round
    full_round=stoneage_quest_quiz_full_round.private_check(
        Path(npc).resolve().parent.parent,question_pool,shuffles,first_admission)
    print(json.dumps({"quiz_full_round":full_round}, sort_keys=True), flush=True)
    require(full_round["verified"] and full_round["answers"]==398
            and not any(full_round[k] for k in ("actual_random_draw","actual_allocation",
                "actual_session_committed","actual_network_send","actual_ticket_consumed",
                "actual_reward","actual_warp","actual_free","question_text_exported","save_modified")),
            "original admission to full quiz settlement continuation incomplete")
    from tools import stoneage_quest_quiz_local_model
    modern_quiz=stoneage_quest_quiz_local_model.private_check(Path(npc).resolve().parent.parent,full_round)
    print(json.dumps({"quiz_local_model":modern_quiz}, sort_keys=True), flush=True)
    require(modern_quiz["verified"] and modern_quiz["answers"]==398
            and not any(modern_quiz[k] for k in ("production_handler_enabled","question_text_exported",
                "save_modified","actual_ticket_consumed","actual_reward","actual_warp")),
            "modern private quiz model differs from original full rounds")
    from tools import stoneage_quest_quiz_local_transaction
    quiz_transactions=stoneage_quest_quiz_local_transaction.private_check(
        Path(npc).resolve().parent.parent,modern_quiz)
    print(json.dumps({"quiz_local_transactions":quiz_transactions}, sort_keys=True), flush=True)
    require(quiz_transactions["verified"] and quiz_transactions["answers"]==398
            and not any(quiz_transactions[k] for k in ("production_handler_enabled","live_npc_bound",
                "actual_ticket_consumed","actual_reward","actual_warp","player_save_modified",
                "question_text_exported")),
            "isolated quiz transaction acceptance incomplete")
    from tools import stoneage_quest_quiz_live_bindings
    quiz_live=stoneage_quest_quiz_live_bindings.inspect(
        facade,pack,Path(npc).resolve().parent.parent,quiz_transactions)
    print(json.dumps({"quiz_live_bindings":quiz_live},sort_keys=True),flush=True)
    require(quiz_live["verified"] and quiz_live["configurations"]==22
            and not any(quiz_live[k] for k in ("production_handler_enabled","registry_modified","map_modified",
                "actual_warp","natural_route_verified","player_save_modified")),
            "quiz owner and destination qualification incomplete")
    from tools import stoneage_quest_quiz_owner_inputs
    quiz_owner_inputs=stoneage_quest_quiz_owner_inputs.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"quiz_owner_inputs":quiz_owner_inputs},sort_keys=True),flush=True)
    require(quiz_owner_inputs["verified"] and quiz_owner_inputs["configurations"]==22
            and quiz_owner_inputs["loaded_rows"]==149 and quiz_owner_inputs["items"]==4
            and not any(quiz_owner_inputs[k] for k in
                ("production_handler_enabled","actual_install","raw_published","save_modified")),
            "compact owner-local quiz source binding incomplete")
    from tools import stoneage_quest_quiz_world_transaction
    quiz_world=stoneage_quest_quiz_world_transaction.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,quiz_live)
    print(json.dumps({"quiz_world_transactions":quiz_world},sort_keys=True),flush=True)
    require(quiz_world["verified"] and not any(quiz_world[k] for k in
        ("production_handler_enabled","natural_route_verified","natural_ticket_obtained",
         "player_save_modified","registry_modified","map_modified","question_text_exported")),
        "source-bound quiz world transaction incomplete")
    from tools import stoneage_quest_quiz_desktop_joint
    require(stoneage_quest_quiz_owner_inputs.historical_projection(quiz_owner_inputs)
            ==stoneage_quest_quiz_desktop_joint.accepted_world()["compact_owner_inputs"],
            "different compact owner input replay")
    quiz_desktop=stoneage_quest_quiz_desktop_joint.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,quiz_live,quiz_world)
    print(json.dumps({"quiz_desktop_dialogs":quiz_desktop},sort_keys=True),flush=True)
    require(quiz_desktop["verified"] and quiz_desktop["actual_tk_widgets"]
            and quiz_desktop["answers"]==6 and quiz_desktop["temporary_save_readbacks"]==5
            and not any(quiz_desktop[k] for k in ("pixel_viewport_rendered","production_handler_enabled",
                "natural_route_verified","natural_ticket_obtained","player_save_modified","question_text_exported")),
            "quiz Tk dialog acceptance incomplete")
    from tools import stoneage_quest_janken_native
    janken=stoneage_quest_janken_native.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"janken_original_helpers":janken},sort_keys=True),flush=True)
    require(janken["verified"] and len(janken["configurations"])==9
            and len(janken["inventory_controls"])==10 and len(janken["destination_controls"])==18
            and not any(janken[k] for k in ("original_callback_executed","actual_ticket_consumed",
                 "actual_warp","actual_random_draw","actual_network","production_handler_enabled",
                 "save_modified","private_text_exported")),
            "original Janken helper acceptance incomplete")
    from tools import stoneage_quest_janken_callbacks
    janken_callbacks=stoneage_quest_janken_callbacks.private_check(Path(npc).resolve().parent.parent,janken)
    print(json.dumps({"janken_original_callbacks":janken_callbacks},sort_keys=True),flush=True)
    require(janken_callbacks["verified"] and janken_callbacks["original_public_callbacks_executed"]
            and len(janken_callbacks["admissions"])==108 and len(janken_callbacks["rounds"])==81
            and not any(janken_callbacks[k] for k in ("actual_ticket_consumed","actual_random_draw",
                  "actual_network","actual_warp","production_handler_enabled","save_modified","private_text_exported")),
            "original Janken admission and continued hand callbacks incomplete")
    from tools import stoneage_quest_janken_world
    janken_world=stoneage_quest_janken_world.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,janken_callbacks)
    print(json.dumps({"janken_world_transactions":janken_world},sort_keys=True),flush=True)
    require(janken_world["verified"] and janken_world["qualified_sites"]==9
            and janken_world["modern_admissions"]==81 and janken_world["controlled_hands"]==162
            and janken_world["temporary_save_readbacks"]==54
            and not any(janken_world[k] for k in ("modern_missing_ticket_bypass","actual_ticket_consumed",
                "actual_random_draw","actual_action","natural_ticket_obtained","natural_route_verified",
                "production_handler_enabled","map_modified","registry_modified","player_save_modified",
                "private_text_exported")),"modern Janken world transaction incomplete")
    from tools import stoneage_quest_quiz_admission_ticket
    outside_tickets=stoneage_quest_quiz_admission_ticket.private_check(Path(npc).resolve().parent.parent,janken_world)
    print(json.dumps({"quiz_external_ticket_callbacks":outside_tickets},sort_keys=True),flush=True)
    require(outside_tickets["verified"] and len(outside_tickets["rows"])==51
            and not outside_tickets["mismatches"]
            and len(outside_tickets["scope"]["owners"])==4
            and len(outside_tickets["scope"]["sections"])==7
            and len(outside_tickets["scope"]["items"])==3
            and not any(outside_tickets[k] for k in ("actual_ticket_issued","actual_currency_debited",
                 "actual_network","actual_warp","production_handler_enabled","player_save_modified",
                 "private_text_exported")),"original outside ticket callback acceptance incomplete")
    from tools import stoneage_quest_quiz_corridor_gates
    corridor_gates=stoneage_quest_quiz_corridor_gates.private_check(Path(npc).resolve().parent.parent,outside_tickets)
    print(json.dumps({"quiz_corridor_free_selectors":corridor_gates},sort_keys=True),flush=True)
    require(corridor_gates["verified"] and len(corridor_gates["configurations"])==14
            and len(corridor_gates["observations"])==11 and corridor_gates["controls"]==73
            and not any(corridor_gates[k] for k in ("confirmation_callback_executed",
                "actual_ticket_consumed","actual_transfer_executed","actual_currency_debited",
                "event_gate_executed","production_handler_enabled","player_save_modified",
                "private_text_exported")),"original corridor FREE selector acceptance incomplete")
    from tools import stoneage_quest_quiz_issuer_world
    issuer_world=stoneage_quest_quiz_issuer_world.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,outside_tickets,corridor_gates)
    print(json.dumps({"quiz_issuer_world_transactions":issuer_world},sort_keys=True),flush=True)
    require(issuer_world["verified"] and issuer_world["controls"]==102
            and issuer_world["temporary_save_readbacks"]==30
            and issuer_world["protected_failed_issuance"]==12
            and not any(issuer_world[k] for k in ("production_handler_enabled","natural_ticket_obtained",
                "natural_route_verified","actual_wallet_debited","actual_ticket_issued","player_save_modified",
                "registry_modified","private_text_exported")),"modern atomic issuer transaction acceptance incomplete")
    from tools import stoneage_quest_quiz_corridor_callbacks
    gate_callbacks=stoneage_quest_quiz_corridor_callbacks.private_check(
        Path(npc).resolve().parent.parent,corridor_gates,issuer_world)
    print(json.dumps({"quiz_corridor_callbacks":gate_callbacks},sort_keys=True),flush=True)
    require(gate_callbacks["verified"] and gate_callbacks["selector_controls"]==73
            and gate_callbacks["confirm_controls"]==73 and gate_callbacks["cancel_controls"]==11
            and gate_callbacks["invalid_coordinate_controls"]==43
            and gate_callbacks["additional_cleanup_controls"]==12
            and not any(gate_callbacks[k] for k in ("actual_ticket_consumed","actual_transfer_executed",
                "actual_currency_debited","event_gate_executed","production_handler_enabled",
                "player_save_modified","private_text_exported")),"original corridor callback acceptance incomplete")
    from tools import stoneage_quest_quiz_corridor_world
    corridor_world=stoneage_quest_quiz_corridor_world.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,corridor_gates,gate_callbacks)
    print(json.dumps({"quiz_corridor_world_transactions":corridor_world},sort_keys=True),flush=True)
    require(corridor_world["verified"] and len(corridor_world["contacts"])==11
            and corridor_world["controls"]==67 and corridor_world["condition_refusals"]==19
            and corridor_world["temporary_save_readbacks"]==48
            and corridor_world["blocked_landing_protections"]==48
            and corridor_world["failed_viewport_protections"]==48
            and not any(corridor_world[k] for k in ("original_unsafe_condition_bypass_copied",
                "production_handler_enabled","natural_ticket_obtained","natural_route_verified",
                "event_gate_executed","actual_ticket_consumed","actual_transfer_executed",
                "player_save_modified","registry_modified","private_text_exported")),
            "modern corridor world transaction acceptance incomplete")
    from tools import stoneage_quest_quiz_internal_ticket_sources
    internal_tickets=stoneage_quest_quiz_internal_ticket_sources.private_check(
        Path(npc).resolve().parent.parent,quiz_entry,ticket_origin,corridor_world)
    print(json.dumps({"quiz_internal_ticket_sources":internal_tickets},sort_keys=True),flush=True)
    require(internal_tickets["verified"] and internal_tickets["positive_control_2752_exact"]
            and len(internal_tickets["definitions"])==4
            and internal_tickets["scope"]["npc_files"]==2205
            and internal_tickets["scope"]["shop_occurrences"]==2385
            and internal_tickets["scope"]["random_literals"]["physical_declarations"]==55
            and internal_tickets["scope"]["random_literals"]["literal_positions"]==1041
            and not internal_tickets["scope"]["random_literals"]["ticket_literal_hits"]
            and set(internal_tickets["chains"])=={"2751","2752"}
            and not any(internal_tickets[k] for k in ("actual_battle","actual_drop","actual_ticket_obtained",
                "natural_route_verified","production_handler_enabled","player_save_modified","private_text_exported")),
            "original internal ticket source acceptance incomplete")
    from tools import stoneage_quest_quiz_corridor_continuous
    continuous=stoneage_quest_quiz_corridor_continuous.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,
        corridor_gates,outside_tickets,corridor_world,internal_tickets)
    print(json.dumps({"quiz_continuous_corridors":continuous},sort_keys=True),flush=True)
    require(continuous["verified"] and len(continuous["branches"])==3
            and continuous["successful_purchases"]==continuous["successful_ingress"]==continuous["successful_exits"]==3
            and continuous["quiz_rounds"]==21 and continuous["answers"]==99
            and continuous["janken_rounds"]==9 and continuous["controlled_hands"]==18
            and continuous["temporary_save_readbacks"]==69 and continuous["walk_commands"]>0
            and not any(continuous[k] for k in ("position_replacement_between_rounds","actual_random_draw",
                "actual_battle","actual_drop","natural_ticket_obtained","natural_route_verified",
                "event_gate_executed","production_handler_enabled","player_save_modified",
                "registry_modified","private_text_exported")),"continuous three-corridor acceptance incomplete")
    from pathlib import Path
    from tools import stoneage_quest_quiz_ticket_budget
    budget=stoneage_quest_quiz_ticket_budget.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,
        corridor_gates,outside_tickets,continuous)
    print(json.dumps({"quiz_ticket_budget":budget},sort_keys=True),flush=True)
    require(budget["verified"] and len(budget["rows"])==12 and budget["successful_exits"]==3
            and budget["refusals"]==18 and budget["readbacks"]==192 and budget["owner_readbacks"]==6
            and not any(budget[k] for k in ("natural_ticket_obtained","actual_battle","actual_drop",
                "production_handler_enabled","registry_modified","player_save_modified","private_text_exported")),
            "ticket shortage and exact-budget acceptance incomplete")
    previous_budget=stoneage_quest_quiz_ticket_budget.accepted_budget()
    require(budget==previous_budget, "different accepted ticket or owner walk")
    from tools import stoneage_quest_quiz_812_walk
    terminal=stoneage_quest_quiz_812_walk.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,quiz_world)
    print(json.dumps({"quiz_812_contacts":terminal},sort_keys=True),flush=True)
    require(terminal["verified"] and terminal["approach_readbacks"]==4 and len(terminal["rows"])==2
            and not any(terminal[k] for k in ("event_triggered","gate_executed","player_save_modified",
                "private_text_exported","pet_granted")), "812 post-settlement contacts incomplete")
    from tools import stoneage_quest_quiz_812_exit
    exit812=stoneage_quest_quiz_812_exit.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,terminal)
    print(json.dumps({"quiz_812_exit":exit812},sort_keys=True),flush=True)
    require(exit812["original_verified"] and len(exit812["outcomes"])==2
            and exit812["temporary_exit_readbacks"]==2
            and not any(exit812[k] for k in ("event_triggered","pet_granted","player_save_modified",
                "production_handler_enabled","private_text_exported")), "812 isolated exit incomplete")
    from tools import stoneage_quest_quiz_reissue
    reissue=stoneage_quest_quiz_reissue.verify(Path(npc).resolve().parent.parent)
    print(json.dumps({"quiz_47_reissue":reissue},sort_keys=True),flush=True)
    require(reissue["verified"] and len(reissue["rows"])==14
            and len({r["case"] for r in reissue["rows"]})==14
            and not any(reissue[k] for k in ("reply_sent","battle_executed","player_save_modified",
                "natural_acquisition","pet_granted","special_gate_executed","production_handler_enabled",
                "private_text_exported")), "event 47 opening controls incomplete")
    from tools import stoneage_quest_quiz_return_access
    returning=stoneage_quest_quiz_return_access.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,
        corridor_gates,outside_tickets,continuous,exit812)
    print(json.dumps({"quiz_return_access":returning},sort_keys=True),flush=True)
    require(returning["verified"] and returning["temporary_readbacks"]==11
            and not any(returning[k] for k in ("position_replaced","resupply","event_triggered","battle_executed",
                "natural_route_verified","player_save_modified","production_handler_enabled")),
            "quiz return access incomplete")
    from tools import stoneage_quest_quiz_special_access
    special=stoneage_quest_quiz_special_access.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,
        corridor_gates,outside_tickets,budget,terminal)
    print(json.dumps({"quiz_special_access":special},sort_keys=True),flush=True)
    require(special["verified"] and special["temporary_readbacks"]==7
            and not any(special[k] for k in ("special_selector_executed","special_warp_executed",
                "event_triggered","natural_route_verified","production_handler_enabled",
                "player_save_modified","registry_modified","private_text_exported")),
            "special approach and 812 internal checks incomplete")
    from tools import stoneage_quest_event47_evidence as special_evidence
    require(special==special_evidence.special_receipt(), "different five-save special access results")
    from tools import stoneage_quest_quiz_return_lanes, stoneage_quest_quiz_voucher_contact
    lanes=stoneage_quest_quiz_return_lanes.verify(app,facade,pack,workspace,budget)
    print(json.dumps({"quiz_return_lanes":lanes},sort_keys=True),flush=True)
    require(lanes["verified"] and lanes["readbacks"]==12 and len(lanes["rows"])==6
            and not any(lanes[k] for k in ("natural_route_verified","modified_topology","player_save_modified",
                "event_triggered","production_handler_enabled","private_text_exported")),
            "terminal lane checks incomplete")
    voucher=stoneage_quest_quiz_voucher_contact.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,budget)
    print(json.dumps({"quiz_voucher_contact":voucher},sort_keys=True),flush=True)
    require(voucher["verified"] and voucher["temporary_readbacks"]==3 and len(voucher["rows"])==3
            and not any(voucher[k] for k in ("voucher_debited","reward_granted","random_service_called",
                "player_save_modified","private_text_exported","production_handler_enabled","natural_route_verified")),
            "carried voucher coverage incomplete")
    require(lanes==special_evidence.lane_receipt(), "different terminal lane observations")
    from tools import stoneage_quest_quiz_voucher_prefix
    prefix=stoneage_quest_quiz_voucher_prefix.verify(
        app,facade,pack,workspace,Path(npc).resolve().parent.parent,voucher)
    print(json.dumps({"quiz_voucher_prefix":prefix},sort_keys=True),flush=True)
    require(prefix["verified"] and prefix["reference_trials"]==3 and prefix["interrupted_trials"]==6
            and not any(prefix[k] for k in ("reward_service_executed","voucher_committed","reward_granted",
                "natural_route_verified","player_save_modified","private_text_exported","production_handler_enabled")),
            "carried voucher interrupted prefix incomplete")
    from tools import stoneage_quest_relay_renewal
    renewal=stoneage_quest_relay_renewal.verify(Path(npc).resolve().parent.parent)
    print(json.dumps({"relay_renewal":renewal},sort_keys=True),flush=True)
    require(renewal["verified"] and len(renewal["rows"])==5 and renewal["repeat_count"]==2
            and not any(renewal[k] for k in ("sentinel_semantics_proven","travel_verified",
                "random_service_executed","reward_granted","player_save_modified",
                "production_handler_enabled","private_text_exported")), "relay observations incomplete")
    from tools import stoneage_quest_seventeen_predicate
    material = stoneage_quest_seventeen_predicate.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"seventeen_material_predicate":material}, sort_keys=True), flush=True)
    from tools import stoneage_quest_seventeen_gate_callback
    confirmation = stoneage_quest_seventeen_gate_callback.private_check(Path(npc).resolve().parent.parent,material)
    print(json.dumps({"seventeen_gate_confirmation":confirmation}, sort_keys=True), flush=True)
    require(len(confirmation["summary"]["failed_predicate_coordinate_requests"])==10
            and len(confirmation["summary"]["passed_coordinate_requests"])==3
            and confirmation["summary"]["refused_before_coordinate"]==[]
            and not confirmation["summary"]["actual_transfer_executed"],
            "original material confirmation anomaly changed")
    require(material["summary"]["conjunction_verified"] and material["summary"]["carried_slot_scope_verified"]
            and not material["summary"]["warp_executed"], "material gate predicate evidence incomplete")
    from tools import stoneage_quest_station_three_five_north
    north = stoneage_quest_station_three_five_north.verify(app,facade,pack,workspace,npc)
    print(json.dumps({"three_five_north_route":north}, sort_keys=True), flush=True)
    from tools import stoneage_quest_station_three_five
    observed = stoneage_quest_station_three_five.verify(app,facade,pack,workspace,npc)
    print(json.dumps({"three_five_guard":observed}, sort_keys=True), flush=True)
    from pathlib import Path
    from tools import stoneage_quest_station_three_five_native
    native = stoneage_quest_station_three_five_native.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"three_five_guard_native":native}, sort_keys=True), flush=True)
    from tools import stoneage_quest_three_five_walk_branch
    branch = stoneage_quest_three_five_walk_branch.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"three_five_walk_branch":branch}, sort_keys=True), flush=True)
    require(branch["local_execution"]["local_coordinate_notification_verified"]
                and branch["local_execution"]["other_cases_rejected"]
                and not branch["local_execution"]["actual_clearance_verified"]
                and not branch["local_execution"]["full_walk_executed"],
            "original guard local walk evidence incomplete")
    from tools import stoneage_quest_three_five_init
    init = stoneage_quest_three_five_init.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"three_five_guard_init":init}, sort_keys=True), flush=True)
    from tools import stoneage_quest_three_five_lifecycle
    life = stoneage_quest_three_five_lifecycle.private_check(Path(npc).resolve().parent.parent)
    print(json.dumps({"three_five_guard_lifecycle":life}, sort_keys=True), flush=True)
    require(all(v["comparison"]["strict_revival_boundary_observed"]
                and v["death"]["event"] == 5
                and [56,5000] in v["death"]["character_writes"]
                and v["death"]["table_reconstructions"] == 1
                and v["revival"][-1]["table_reconstructions"] == 1
                and v["revival"][-1]["notifications"] == ["object","map"]
                for v in life["observations"].values()),
            "original guard callback acceptance incomplete")


if __name__ == "__main__":
    joint.main(extra_check=_station_check)
