"""Isolated 812 exit checks from two previously witnessed post-quiz saves."""
from unittest.mock import patch

from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_quiz_corridor_callbacks as callbacks
from tools import stoneage_quest_quiz_corridor_continuous as travel
from tools import stoneage_quest_quiz_corridor_gates as free
from tools import stoneage_quest_quiz_corridor_world as world
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_first_counter_walk import readback

require = evidence.require
Point = travel.MapPosition
encode = travel.encode_local_runtime_session


def original(root):
    config, script = free.terminal_source(root)
    raw = free.checked(root, "gmsv.exe", (free.EXE_BYTES, free.EXE_EXPECTED_SHA))
    functions = free.symbols(raw)
    predicate = free.replay(raw, functions, script, config)
    result = callbacks.replay(raw, functions, script, config, predicate)
    ok = predicate["verified"] and callbacks.verify_observation(config, predicate, result)
    return dict(verified=ok, source_sha256=config["source_sha256"], predicate=predicate, callback=result)


def exit_case(app, facade, pack, controller, row):
    i = row["source_readback"]
    key = (free.CREATE, 0)
    save = f"quiz-812-owner-{i}-1"
    revision = facade.save_revision(save)
    initial = facade.continue_game(save)
    prior = encode(initial)
    require(revision is not None and initial.player_position == Point(812,29,27)
            and travel.numeric_bag(initial) == row["inventory"], "different 812 exit input")
    visible = travel.quiz._visible(facade, pack, initial, app.size)

    def quote():
        q = controller.open(key, initial, visible)
        require(type(q) is world.Quote and q.target == (811,32,26)
                and q.debits == ((7,2752),), "different 812 debit or target")
        return q

    def refused(q, approve, reason):
        same, status = controller.confirm(key, initial, visible, q, approve)
        require(same is initial and status == reason and controller.pending is None
                and encode(initial) == prior, "812 refusal changed predecessor")

    require(controller.open(key, initial, set()) is None, "invisible exit admitted")
    refused(quote(), False, "cancelled")
    q = quote()
    cell = controller._cell
    with patch.object(controller, "_cell", side_effect=lambda p:
                      dict(status="occupied_held") if p == Point(811,32,26) else cell(p)):
        refused(q, True, "warp_held")
    q = quote()
    with patch.object(facade, "read_viewport", side_effect=ValueError("isolated viewport fault")):
        refused(q, True, "transaction_held")
    q = quote()
    updated, status = controller.confirm(key, initial, visible, q, True)
    require(status == "transferred" and updated.player_position == Point(811,32,26)
            and travel.numeric_bag(updated) == ([[5,2759]] if row["mode"] == "threshold_met" else [])
            and updated.player_state.character == initial.player_state.character
            and updated.world_flags == initial.world_flags, "812 atomic exit result")
    refused(q, True, "stale_or_held")
    restored = readback(facade, f"quiz-812-exit-{i}", updated)
    require(restored == updated and facade.save_revision(save) == revision
            and encode(facade.continue_game(save)) == prior, "812 saved state drift")
    return dict(mode=row["mode"], source_readback=i, before=row["inventory"],
                after=travel.numeric_bag(restored), destination=travel.quiz.bindings.xyz(restored.player_position),
                hidden_refused=True, cancelled=True, occupied_held=True, viewport_held=True,
                replay_refused=True, prior_unchanged=True, readback=True)


def verify(app, facade, pack, workspace, root, visits):
    _disposable_only(app, facade, workspace)
    require(visits == evidence.receipt_812(), "812 witness changed")
    before = dict(facade.coordinator.occupancy_registry.objects)
    saved = facade.save_revision(SAVE_KEY)
    control = original(root)
    # Capture the isolated source observations even if the subsequent trial fails.
    import json
    print(json.dumps({"quiz_812_exit_original": control}, sort_keys=True), flush=True)
    require(control["verified"], "812 original exit controls disagree")
    controller = world.TerminalExit(facade, pack, root)
    rows = []
    for row in visits["rows"]:
        rows.append(exit_case(app, facade, pack, controller, row))
        require(dict(facade.coordinator.occupancy_registry.objects) == before
                and facade.save_revision(SAVE_KEY) == saved, "812 registry or existing save changed")
    return dict(original_verified=True, original_digest=travel.digest(control), outcomes=rows,
                temporary_exit_readbacks=sum(row["readback"] for row in rows), synthetic_inventory=True,
                actual_original_warp=False, event_triggered=False, pet_granted=False,
                production_handler_enabled=False, player_save_modified=False, private_text_exported=False)
