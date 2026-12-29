"""Check the real event 2 F6 page at the configured balance in both desktop builds."""
from unittest.mock import patch

from tools import stoneage_quest_journal_desktop as desktop
from tools import stoneage_quest_two_runtime as event
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_courier_approach import require


STATUS = {"available": "可接取", "active": "进行中", "completed": "已完成"}


def _list_state(view):
    return (view.title(), view.heading_label.cget("text"), view.summary_label.cget("text"),
            view.last_filter, view.table.get_children(), view.table.selection(),
            view.detail.get("1.0", "end-1c"))


def _inspect(view, home, phase, position, binding):
    origin = 22 if home == 1 else 21
    target = 43-origin
    row = view.two
    button = view.two_button
    require(len(view.rows) == len(view.exchanges) == 12 and row is not None and button is not None
            and (row.home, row.phase, row.position) == (home, phase, position)
            and row.status == STATUS[phase] and button.cget("text") == "2 号任务 · " + row.status,
            "missing or different event 2 journal button")
    view._buttons["当前相关"].invoke()
    entries = view.table.get_children()
    require(view.last_filter == "当前相关" and len(entries) == 4, "missing filtered courier list")
    view.table.selection_set(entries[-1])
    view._show_selected()
    prior = _list_state(view)
    button.invoke()
    require(view.in_two and button.cget("text") == "返回委托" and view.two_detail is not None
            and str(view.two_detail.cget("state")) == "disabled"
            and STATUS[phase] in view.summary_label.cget("text")
            and any("仅供查阅" in w.cget("text") for w in view.footer.winfo_children()),
            "missing read-only event 2 journal")
    text = view.two_detail.get("1.0", "end-1c")
    first, last = event.ITEM[origin], event.ITEM[target]
    hint = {"available": f"请空包到地图 {row.origin.site[0]} 接取",
            "active": f"请保留背包第 1 格的信物 {first}",
            "completed": f"第 1 格已收到回礼 {last}"}[phase]
    require(f"出生村 {home}    当前位置   {desktop.location(position)}" in text
            and hint in text and f"信物 {first}" in text and "同号物品不能替代" in text
            and "请自行步行" in text and ("出生屋到接取点" in text) == (phase == "available"),
            "different event 2 journal position or guidance")
    for number in ((origin, target) if phase == "available" else (target,)):
        site = binding.people[number].site
        stand = event.STANDS[number][0]
        require(desktop.location((site.floor, site.x, site.y)) in text and desktop.location(stand) in text,
                "missing event 2 journal station")
    button.invoke()
    require(not view.in_two and not view.in_guide and button.cget("text") == "2 号任务 · " + row.status
            and _list_state(view) == prior, "lost original journal selection")


def check(app, home, phase, *, workspace):
    """Use the F6 handler without keyboard focus or a modal wait on the hidden joint root."""
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only

    facade = app.facade
    _disposable_only(app, facade, workspace)
    state = app.session
    rt = app.npc_visuals.quest_exchange_transactions
    binding = rt.two
    p = state.player_position
    position = p.floor_id, p.x, p.y
    first = 22 if home == 1 else 21
    number = 43-first if phase == "completed" else first
    require(home in (1, 2) and state.hometown_ordinal == home and phase in STATUS
            and state.player_state.character.fields["gold"] == 10_000_000
            and event.stage(binding, state) == phase and position == event.STANDS[number][0]
            and app.ready and not app.dirty and not app._journal_open
            and app.journal_button is not None and app.root.bind("<F6>"), "different event 2 F6 context")
    slots = (SAVE_KEY, *(f"two-position-{home}-10000000-{n}" for n in (21, 22)))
    revisions = {k: facade.save_revision(k) for k in slots}
    if phase != "available":
        require(revisions[f"two-position-{home}-10000000-{number}"] is not None, "missing journal readback")
    before = encode(state)
    pending = rt._pending, rt._session, rt.two_token
    visits = []

    def browse(view):
        try:
            require(app._journal_open, "detached journal inspection")
            _inspect(view, home, phase, position, binding)
            visits.append((home, phase))
        finally:
            view.destroy()

    # Construct the ordinary JournalDialog and invoke its real controls. Only replace
    # the blocking presentation step: the joint root remains withdrawn on both hosts.
    reject = AssertionError("unexpected action during journal inspection")
    with patch.object(desktop.JournalDialog, "show", browse), \
            patch.object(facade, "save_game", side_effect=reject) as save, \
            patch.object(type(facade.coordinator.persistence), "save", side_effect=reject) as write, \
            patch.object(rt, "open", side_effect=reject) as trade, \
            patch.object(event, "transition", side_effect=reject) as change:
        require(app.show_journal() == "break" and visits == [(home, phase)]
                and not any(mock.called for mock in (save, write, trade, change)),
                "missing or repeated event 2 F6 inspection")
    require(app.session is state and app.ready and not app.dirty and not app._journal_open
            and encode(state) == before and rt.two is binding
            and all(a is b for a, b in zip(pending, (rt._pending, rt._session, rt.two_token), strict=True))
            and all(facade.save_revision(k) == v for k, v in revisions.items()),
            "event 2 journal changed progress or save")
    return visits[0]


def summary(visits):
    require(visits == [(home, phase) for home in (1, 2) for phase in STATUS],
            "different event 2 F6 coverage")
    return dict(directions=2, views=len(visits), before_accept=2, after_accept_readbacks=2,
                after_delivery_readbacks=2, list_returns=len(visits), session_changes=0, save_writes=0)
