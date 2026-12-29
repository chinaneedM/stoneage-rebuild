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
        return ("请先完成 1 号任务。在 20105（15,20）领件，再回 3110（15,15）交付。"
                "已保留物品、石币和任务进度。")
    if type(home) is int and home in (3,4) and f"quest:6:{home}:active" in session.world_flags:
        return "6、7、8 号任务处于受保护阶段。请保留本次物品及余额；6号发宠尚未开放。"
    return None


def protect(app):
    """Called only at the interactive boundary of a conflicting operation."""
    message=restriction(getattr(app,"session",None))
    if message is None:
        return False
    app.status.set(app._position_label()+" | "+message)
    return True
