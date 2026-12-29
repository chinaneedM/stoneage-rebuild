"""Event 1 UI acceptance in the joint disposable workspace, keeping only counts."""
from dataclasses import replace
import json
from unittest.mock import patch

from tools import stoneage_quest_one_runtime as event
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_courier_approach import require
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_two_joint import _buttons
from tools.stoneage_singleplayer_domain import MapPosition


ROUTE = {
    "request": (1, "ready", "active", ("接取",), 0),
    "receive": (2, "active", "carrying", ("下一页", "同意", "下一页", "下一页", "下一页", "领取"), 1),
    "deliver": (1, "carrying", "completed", ("同意", "交付"), 0),
}


def act(app, home, phase, *, prefix="quest-one"):
    """Decline at the original choice. Reopen, press every reply and read back once."""
    from tools.stoneage_quest_two_dialog import show_one
    rt = app.npc_visuals.quest_exchange_transactions
    binding, state = rt.one, app.session
    number, before, after, actions, decision = ROUTE[phase]
    contact = binding.people[number]
    key = contact.site.key
    original = encode(state)
    pages = getattr(contact, phase)
    require(state.hometown_ordinal == home and home in (3, 4) and event.stage(binding, state) == before
            and state.player_position == MapPosition(*event.STANDS[number][0])
            and state.player_state.character.fields["gold"] == 10_000_000
            and app.ready and not app.dirty and key in app.npc_visible_keys
            and len(actions) == len(pages), "different event 1 initial conditions")
    for accept in (False, True):
        seen = []

        def inspect(root, prompt, *, reference, confirm):
            index = len(seen)
            follow = phase == "request" and index == 1 and accept
            action = None if follow else actions[index]
            expected = contact.issued[0] if follow else pages[index]
            require(root is app.root and prompt.body == expected and prompt.action == action
                    and callable(reference) and (confirm is None) == follow
                    and (event.stage(binding, app.session) == after if follow else
                         app.session is state and encode(state) == original and not app.dirty),
                    "different event 1 page or premature write")
            win, text = show_one(root, prompt, reference=reference, confirm=confirm)
            buttons = {w.cget("text"): w for w in _buttons(win)}
            require(str(text.cget("state")) == "disabled" and text.get("1.0", "end-1c") == expected
                    and set(buttons) == ({"关闭", "查看原参数"} if follow else {"关闭", "查看原参数", action}),
                    "different event 1 text or controls")
            seen.append(action)
            buttons[action or "关闭"].invoke()
            require(not win.winfo_exists(), "event 1 page not closed")

        with patch("tools.stoneage_quest_two_dialog.show_one", side_effect=inspect), \
                patch("tools.stoneage_map_world_desktop.messagebox.askyesno", return_value=accept) as ask, \
                patch.object(rt, "open", side_effect=AssertionError("unexpected anonymous exchange")), \
                patch.object(app.facade, "save_game", side_effect=AssertionError("unexpected direct save")):
            app._open_original_exchange(key)
        expected = actions + ((None,) if phase == "request" else ()) if accept else actions[:decision+1]
        require(ask.call_count == 1 and ask.call_args.kwargs["default"] == "no"
                and tuple(seen) == expected and encode(state) == original, "event 1 confirmation drift")
        if not accept:
            require(app.session is state and not app.dirty, "decline changed event 1")

    result = app.session
    require(result is not state and app.dirty and event.stage(binding, result) == after
            and result.player_position == state.player_position and result.player_state.character == state.player_state.character,
            "missing or incorrect event 1 commit")
    loaded = readback(app.facade, f"{prefix}-{home}-{phase}", result)
    require(loaded is not result and event.stage(binding, loaded) == after, "event 1 independent load failed")
    app.session, app.dirty = loaded, False
    with patch("tools.stoneage_quest_two_dialog.show_one") as review, \
            patch("tools.stoneage_map_world_desktop.messagebox.askyesno") as ask:
        app._open_original_exchange(key)
    require(review.call_count == 1 and review.call_args.args[1].action is None
            and review.call_args.kwargs["confirm"] is None and not ask.called and not app.dirty
            and app.session is loaded and encode(loaded) == encode(result), "repeat event 1 action")
    return loaded


def verify(app, facade, pack, workspace):
    from tools import stoneage_quest_exchange_joint_smoke as joint
    from tools import stoneage_quest_one_journal_live as journal
    joint._disposable_only(app, facade, workspace)
    revision = facade.save_revision(SAVE_KEY)
    binding = pack.quest_exchange_transactions.one
    require(binding and set(binding.people) == {1, 2}, "both event 1 stations required")
    count = 0
    visits = []
    for home in (3, 4):
        birth = state = facade.new_game(home)
        original = encode(birth)
        for phase, (number, before, after, *_) in ROUTE.items():
            contact = binding.people[number]
            pos, pose = event.STANDS[number]
            app.session = replace(state, player_position=MapPosition(*pos))
            app.ready, app.dirty, app.pose_key = True, False, pose
            joint._show_site(app, pack, contact.site.key, contact.actor.position)
            if phase == "request":
                visits.append(journal.check(app, home, before, workspace=workspace))
            state = act(app, home, phase, prefix="one-position")
            visits.append(journal.check(app, home, after, workspace=workspace))
            require(encode(birth) == original and state.player_state.character == birth.player_state.character,
                    "event 1 birth drift")
            count += 1
    require(count == 6 and facade.save_revision(SAVE_KEY) == revision, "event 1 fixture coverage")
    print(json.dumps({"one_journal_views": journal.summary(visits)}, sort_keys=True))
    return dict(contacts=count, declines=count, save_reloads=count, repeat_refusals=count,
                walked_routes=0, births=2, configured_balance_trials=2, wallet_changes=0,
                requests=2, receipts=2, deliveries=2)
