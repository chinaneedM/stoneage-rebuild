"""Read-only summaries of the twelve bound courier stages.

Coordinates are source placements, never a route, a live NPC lookup or
permission to interact. Reading the journal does not create a transaction.
"""
from collections.abc import Mapping
from dataclasses import dataclass

from tools import stoneage_quest_courier_runtime as runtime
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_quest_courier_grant import _recipient


@dataclass(frozen=True)
class JournalEntry:
    stage: int
    bounds: tuple[int, int]
    sender: tuple[int, int, int] | None
    recipient: tuple[int, int, int]
    requirement: str
    reward: int
    status: str
    guidance: str
    accepted: bool
    completed: bool
    focus: bool
    carried: bool
    position: tuple[int, int, int]


def _same(actual, source):
    """Type-sensitive comparison of the small source contracts, including keys."""
    if type(actual) is not type(source):
        return False
    if isinstance(source, dict):
        return (actual.keys() == source.keys()
                and all(any(_same(k, original) for original in source)
                        and _same(v, source[k]) for k, v in actual.items()))
    if isinstance(source, (tuple, list)):
        return len(actual) == len(source) and all(_same(a, b) for a, b in zip(actual, source))
    return actual == source


def _routes(pack):
    binding = getattr(pack, "_courier_binding", None)
    if (getattr(pack, "quest_runtime_enabled", False) is not True
            or not isinstance(binding, tuple) or len(binding) != 3
            or binding[0] != id(pack) or binding[1] is None or not isinstance(binding[2], dict)
            or binding[1] is not getattr(pack, "live_gate", None)
            or not callable(getattr(pack, "source_present", None))
            or not _same(getattr(pack, "quest_references", None), binding[2])):
        return ()
    grants = getattr(pack, "quest_grants", None)
    sources = runtime._issuers()
    if (not isinstance(grants, Mapping) or grants.keys() != sources.keys()
            or any(not _same(key, sources[key]["key"]) for key in grants)):
        return ()
    result = []
    for key, source in sorted(sources.items(), key=lambda pair: pair[1]["floor"]):
        live = grants[key]
        if (not isinstance(live, Mapping)
                or not _same({k: v for k, v in live.items() if k != "item_view"}, source)
                or not runtime.parcel_view_matches(pack, source["item"], live.get("item_view"))):
            return ()
        match = _recipient(pack, source["item"])
        if match is None:
            return ()
        receiver, _ = match
        if [s["talkevent"] for s in receiver["stages"]] != [4, 5, 6]:
            return ()
        result.append((source, receiver))
    if len(result) != 4 or len({row["script_sha256"] for _, row in result}) != 4:
        return ()
    return result


def _location(row):
    return row["floor"], row["x"], row["y"]


def _missing(stage, player):
    if stage == 6:
        return "缺少宠物", "请按栏位顺序核对第一只同编号宠物。须为 1 级且未绑定，交付时不会扣除宠物。"
    if stage == 5:
        return "缺少物品", "请核对背包中的物品编号。该物品的获取途径尚未验证。"
    if any(i.template_id.value in runtime.PARCEL_ROWS for i in player.inventory.values()):
        return "缺少物品", "背包中已有其他委托物品。请先核对相应记录，暂时无法再领取。"
    if len(player.inventory) == 15:
        return "缺少物品", "背包已满。请先腾出一格，再到发件人身旁领取。"
    return "缺少物品", "请在发件人相邻一格交谈领取物品。通行路线尚未验证。"


def _summary(session, progress, bounds, stage, need, reward):
    if progress == "invalid_flags":
        return "记录异常", "有完成记录，但缺失接取记录。请核对存档，暂缓办理。"
    if progress == "completed":
        return "已完成", "本阶段已结算，无需再次交付。"

    player = session.player_state
    fields = player.character.fields if player.character is not None else {}
    level = fields.get("level")
    if type(level) is int and not bounds[0] <= level <= bounds[1]:
        prefix = "已保留接取记录。" if progress == "accepted" else ""
        return "等级不符", prefix + f"本阶段限 {bounds[0]}–{bounds[1]} 级，请核对角色等级。"
    issue = runtime.actor_issue(session)
    if issue:
        return issue

    wallet = fields["gold"]
    condition = need.condition(wallet, reward)
    if condition == "invalid_item":
        return "物品异常", "请核对首个同编号物品。暂时无法确认其为单件，不能交付。"
    if condition == "missing_requirement":
        status, hint = _missing(stage, player)
        if progress == "available":
            return "未接取", "可在收件人相邻一格交谈接取。" + hint
        return status, hint
    if condition == "wallet_cap":
        amount = wallet + reward - runtime.COURIER_WALLET_CAP
        hint = f"交付前还需腾出 {amount} 石币的空间。"
        if progress == "available":
            return "未接取", "可先与收件人交谈接取。" + hint
        return "石币空间不足", hint
    if progress == "available":
        return "未接取", "所需条件已满足。请在收件人相邻一格交谈接取，再确认交付。"
    return "待交付", "请在收件人相邻一格交谈，核对物品或宠物及奖励后确认交付。"


def entries(pack, session) -> tuple[JournalEntry, ...]:
    """Return a detached snapshot, or no entries for an unbound or invalid context."""
    if not isinstance(session, LocalRuntimeSessionState) or session.world_profile != "recovered25":
        return ()
    player = session.player_state
    if not runtime.valid_slots(player):
        return ()
    level = player.character.fields.get("level") if player.character is not None else None
    pos = session.player_position
    position = (pos.floor_id, pos.x, pos.y)
    result = []
    for sender, receiver in _routes(pack):
        for stage in receiver["stages"]:
            n = stage["talkevent"]
            bounds = tuple(stage["source_level_literal_range"])
            reward = stage["AddGold_literal"]
            _, progress = runtime.delivery_progress(receiver, n, session.world_flags)
            need = runtime.inspect_requirement(pack, player, stage)
            requirement = (f"物品 {need.item} × 1" if need.item is not None
                           else f"1 级宠物 {need.pet}（不消耗）")
            status, guidance = _summary(session, progress, bounds, n, need, reward)
            focus = ((type(level) is int and bounds[0] <= level <= bounds[1])
                     or progress == "accepted" or need.carried_slot is not None
                     or need.pet_slot is not None or need.invalid_item)
            result.append(JournalEntry(
                n, bounds, _location(sender) if n == 4 else None, _location(receiver),
                requirement, reward, status, guidance,
                progress in ("accepted", "completed"), progress == "completed", focus, need.carried_slot is not None, position,
            ))
    return tuple(result)


def entrance_notice(pack, session):
    """A location hint for an admitted quest character, without a time decision."""
    from tools.stoneage_quest_courier_doors import door_at, door_for
    if not isinstance(session, LocalRuntimeSessionState) or session.world_profile != "recovered25":
        return ""
    p = session.player_position
    match = door_at((p.floor_id, p.x, p.y))
    if not match:
        return ""
    door, kind = match
    # Do not use unverified or stale references to supply directions.
    if not any(door_for(row.recipient) == door for row in entries(pack, session)):
        return ""
    if kind == "M":
        return f"委托房间 {door.target[0]} 的入口尚未开放。按 F6 查看详情。"
    _, x, y = door.source
    return f"这里是另一间房的门。委托入口在（{x}, {y}），目前尚未开放。"
