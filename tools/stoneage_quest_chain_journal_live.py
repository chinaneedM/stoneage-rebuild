"""F6 verification for all real chain save checkpoints."""
from unittest.mock import patch
from tools import stoneage_quest_chain_runtime as chain
from tools import stoneage_quest_chain_journal as journal
from tools import stoneage_quest_journal_desktop as desktop
from tools import stoneage_quest_two_station_walk as shared
from tools.stoneage_quest_two_journal_live import _list_state


def verify(app,workspace,phase,*,followup=None):
    facade,state=app.facade,app.session
    shared._disposable_only(app,facade,workspace)
    rt=app.npc_visuals.quest_exchange_transactions
    before=shared.encode(state)
    saved=facade.save_revision(shared.SAVE_KEY)
    pending=rt._pending,rt._session,rt.one_token,rt.two_token,rt.chain_token,rt.seventeen_token
    seen=[]
    def inspect(view):
        try:
            row=view.chain
            shared.require(app._journal_open and row is not None and row.phase==phase
                           and view.chain_button is not None and row.status==chain.STATUS[phase],
                           "different chain journal phase")
            view._buttons["当前相关"].invoke()
            choices=view.table.get_children()
            if choices:
                view.table.selection_set(choices[-1])
                view._show_selected()
            snapshot=_list_state(view)
            view.chain_button.invoke()
            shared.require(view.in_chain and not view.in_one and not view.in_two
                           and str(view.chain_detail.cget("state"))=="disabled",
                           "missing read-only chain page")
            text=view.chain_detail.get("1.0","end-1c")
            shared.require(chain.STATUS[phase] in text and "6号发宠尚未开放" in text
                           and desktop.location(row.position) in text,
                           "different chain journal guidance")
            if followup is not None:
                shared.require(row.followup==followup and "缺少2457、2458、2459" in text,
                               "missing event17 F6 progress")
            tail=text
            for leg in (*row.route,*row.followup_route):
                _,found,tail=tail.partition(f"{leg.title}    从 {desktop.location(leg.start)} 出发")
                shared.require(found,"missing chain departure")
                for point in (*[p for pair in leg.gates for p in pair],leg.end,leg.speaker):
                    _,found,tail=tail.partition(desktop.location(point))
                    shared.require(found,"missing chain route point")
            view.chain_button.invoke()
            shared.require(not view.in_chain and _list_state(view)==snapshot
                           and view.chain_button.cget("text")==row.label,"lost original journal")
            seen.append(phase)
        finally:
            view.destroy()
    reject=AssertionError("journal tried to modify task state")
    with patch.object(desktop.JournalDialog,"show",inspect),patch.object(chain,"transition",side_effect=reject), \
            patch.object(facade,"save_game",side_effect=reject),patch.object(rt,"open",side_effect=reject):
        shared.require(app.show_journal()=="break" and seen==[phase],"missing chain journal")
    after=rt._pending,rt._session,rt.one_token,rt.two_token,rt.chain_token,rt.seventeen_token
    shared.require(app.session is state and shared.encode(state)==before and not app._journal_open
                   and all(a is b for a,b in zip(pending,after,strict=True))
                   and facade.save_revision(shared.SAVE_KEY)==saved,"chain journal changed state")
    return True
