"""Protect the exact handover while its one-use local task is in progress.

There is no inferred deletion, cancellation, charge or save migration here.
Unrelated saves, completed tasks, movement and free routes remain independent.
"""


def restriction(session):
    if (getattr(session,"contract_id",None)!="stoneage.recovered25.local-first-bootstrap.r1"
            or getattr(session,"world_profile",None)!="recovered25"):
        return None
    home=getattr(session,"hometown_ordinal",None)
    if type(home) is int and home in (1,2) and session.world_flags=={f"quest:2:{home}:active"}:
        destination="2000（55,93）" if home==1 else "1000（56,124）"
        return f"请先在地图 {destination} 交付 2 号信物。已保留物品、石币和任务进度。"
    if type(home) is int and home in (3,4) and session.world_flags=={f"quest:1:{home}:active"}:
        return "1 号任务进行中，请查看任务日志确认当前交接点。物品、石币和任务进度已保留。"
    if type(home) is int and home in (3,4) and f"quest:6:{home}:active" in session.world_flags:
        if f"quest:17:{home}:active" in session.world_flags:
            return "17 号任务进行中，6 号宠物奖励暂未开放。请保留任务物品和余额。"
        return "6 号任务进行中，宠物奖励暂未开放。请保留任务物品和余额。"
    return None


def _entry(pack,session,first):
    # Reuse the journal's live actor, route, inventory and save checks.
    if first:
        from tools import stoneage_quest_one_journal as journal
    else:
        from tools import stoneage_quest_chain_journal as journal
    return journal.entry(pack,session)


def _missing(session):
    from tools.stoneage_quest_seventeen_runtime import missing_materials
    return missing_materials(session)


def _next(leg):
    floor,x,y=leg.end
    if any(type(n) is not int or n<0 for n in (floor,x,y)):
        return None
    return f"请到地图 {floor}（{x},{y}）{leg.title}。"


def _guidance(pack,session):
    home=session.hometown_ordinal
    if home not in (3,4):
        return None
    first=session.world_flags=={f"quest:1:{home}:active"}
    row=_entry(pack,session,first)
    if row is None or row.home!=home:
        return None
    if first:
        if row.phase not in ("active","carrying"):
            return None
        action=_next(row.route[0])
        return f"1 号任务{row.status}。{action}" if action else None
    if type(row.phase) is not int or not 1<=row.phase<=7:
        return None
    active=f"quest:17:{home}:active" in session.world_flags
    if active:
        if row.phase!=7 or row.followup!="active":
            return None
        missing=_missing(session)
        material="还缺材料 " + "、".join(map(str,missing)) + "。" if missing else ""
        return f"17 号已接取。{material}材料门暂未开放，物品已保留。"
    if row.phase<7:
        action=_next(row.route[0])
        return f"{row.status}。{action}" if action else None
    if row.followup=="ready":
        action=_next(row.followup_route[0])
        if action:
            return "7、8 号已完成。"+action
    return None


def protect(app):
    """A missing or stale journal may suppress advice, never the protection."""
    session=getattr(app,"session",None)
    message=restriction(session)
    if message is None:
        return False
    pack=getattr(app,"npc_visuals",None)
    if pack is not None:
        try:
            detail=_guidance(pack,session)
        except (AttributeError,IndexError,KeyError,TypeError,ValueError,ImportError):
            detail=None
        if getattr(app,"session",None) is not session or getattr(app,"npc_visuals",None) is not pack:
            message="任务状态已更新，请重新打开任务日志。"
        elif detail:
            message=detail
    app.status.set(app._position_label()+" | "+message)
    return True
