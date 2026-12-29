"""Verify the event 1 F6 controls at both starts and every position-fixture readback."""
from unittest.mock import patch

from tools import stoneage_quest_journal_desktop as desktop
from tools import stoneage_quest_one_runtime as event
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_courier_approach import require
from tools.stoneage_quest_two_journal_live import _list_state


STAGES = {
    "ready": ("可接取", "空包前往地图 3110 接取", 1),
    "active": ("待取件", "读完六页后选择「领取」，获得物品 2401", 1),
    "carrying": ("待交付", "第 1 格的 2401 回到地图 3110", 2),
    "completed": ("已完成", "已交付 2401，收到回礼 2427", 1),
}


def _inspect(view, home, phase, position):
    row, button = view.one, view.one_button
    status, hint, _ = STAGES[phase]
    title = "1 号任务 · " + status
    require(len(view.rows) == len(view.exchanges) == 12 and row is not None and button is not None
            and view.two_button is None and (row.home, row.phase, row.position) == (home, phase, position)
            and row.status == status and button.cget("text") == title, "different event 1 journal button")
    view._buttons["当前相关"].invoke()
    choices = view.table.get_children()
    require(view.last_filter == "当前相关" and len(choices) == 4, "different filtered courier list")
    view.table.selection_set(choices[-1])
    view._show_selected()
    before = _list_state(view)
    button.invoke()
    require(view.in_one and not view.in_two and button.cget("text") == "返回委托"
            and view.one_detail is not None and str(view.one_detail.cget("state")) == "disabled"
            and status in view.summary_label.cget("text")
            and any("仅供查阅" in w.cget("text") for w in view.footer.winfo_children()),
            "missing read-only event 1 journal")
    text = view.one_detail.get("1.0", "end-1c")
    require(f"出生村 {home}    当前位置   {desktop.location(position)}" in text
            and hint in text and "同号物品不能替代" in text and "自行步行" in text and "1000 万" in text,
            "different event 1 journal position or guidance")
    offset = tuple(STAGES).index(phase)
    legs = row.route
    require(tuple(leg.title for leg in legs) == ("接取", "取件", "交付", "回家")[offset:]
            and tuple(len(leg.gates) for leg in legs) == (4, 7, 7, 4)[offset:],
            "different event 1 journal itinerary")
    # Compare every printed gate and landing in order, including the return to this birth.
    tail = text
    for leg in legs:
        _, found, tail = tail.partition(f"{leg.title}    从 {desktop.location(leg.start)} 出发")
        require(found, "missing event 1 journal departure")
        points = [*(p for pair in leg.gates for p in pair), leg.end]
        if leg.speaker is not None:
            points.append(leg.speaker)
        for point in points:
            _, found, tail = tail.partition(desktop.location(point))
            require(found, "missing event 1 journal stop")
    button.invoke()
    require(not view.in_one and not view.in_guide and button.cget("text") == title
            and _list_state(view) == before, "lost original journal selection")


def check(app, home, phase, *, workspace):
    """Run the F6 handler without keyboard focus or a modal wait on a hidden root."""
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only

    facade, state = app.facade, app.session
    _disposable_only(app, facade, workspace)
    rt = app.npc_visuals.quest_exchange_transactions
    binding = rt.one
    p = state.player_position
    position = p.floor_id, p.x, p.y
    require(home in (3, 4) and home == state.hometown_ordinal and phase in STAGES
            and event.stage(binding, state) == phase and position == event.STANDS[STAGES[phase][2]][0]
            and app.ready and not app.dirty and not app._journal_open
            and app.journal_button is not None and app.root.bind("<F6>"), "different event 1 F6 context")
    slots = tuple(f"one-position-{home}-{action}" for action in ("request", "receive", "deliver"))
    revisions = {k: facade.save_revision(k) for k in (SAVE_KEY, *slots)}
    written = tuple(k for k in slots if revisions[k] is not None)
    require(written == slots[:tuple(STAGES).index(phase)], "different event 1 journal readback sequence")
    original = encode(state)
    pending = rt._pending, rt._session, rt.one_token, rt.two_token
    visits = []

    def browse(view):
        try:
            require(app._journal_open, "detached journal inspection")
            _inspect(view, home, phase, position)
            visits.append((home, phase))
        finally:
            view.destroy()

    # Keep the actual JournalDialog construction and page callbacks. Replace the blocking show only.
    reject = AssertionError("unexpected action during journal inspection")
    with patch.object(desktop.JournalDialog, "show", browse), \
            patch.object(facade, "save_game", side_effect=reject) as save, \
            patch.object(type(facade.coordinator.persistence), "save", side_effect=reject) as write, \
            patch.object(rt, "open", side_effect=reject) as trade, \
            patch.object(event, "_successor", side_effect=reject) as change:
        require(app.show_journal() == "break" and visits == [(home, phase)]
                and not any(mock.called for mock in (save, write, trade, change)),
                "missing or repeated event 1 F6 inspection")
    after = rt._pending, rt._session, rt.one_token, rt.two_token
    require(app.session is state and app.ready and not app.dirty and not app._journal_open
            and encode(state) == original and rt.one is binding
            and all(a is b for a, b in zip(pending, after, strict=True))
            and all(facade.save_revision(k) == v for k, v in revisions.items()),
            "event 1 journal changed progress or save")
    return visits[0]


def summary(visits):
    require(visits == [(home, phase) for home in (3, 4) for phase in STAGES],
            "different event 1 F6 coverage")
    return dict(directions=2, views=len(visits), before_accept=2, after_accept_readbacks=2,
                after_receive_readbacks=2, after_delivery_readbacks=2, list_returns=len(visits),
                session_changes=0, save_writes=0)
