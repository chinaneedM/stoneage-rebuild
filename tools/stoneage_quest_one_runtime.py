"""Two fixed stations, event 1 group 1 only, single-player empty-bag projection.

A local choice reads exact source pages. Only the recorded reply that changes
state can publish a successor. No cancellation of an existing task, event 87,
item function, generic group fallback, wallet mutation or original save access.
"""
from dataclasses import dataclass, field, replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_character_npc_exchange_reference as reference
from tools import stoneage_quest_exchange_runtime as exchange
from tools import stoneage_quest_two_runtime as shared
from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_character_npc_world_census import indexed, read
from tools.stoneage_map_world_desktop import DIRECTIONS
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_runtime import NPC, Site
from tools.stoneage_quest_one_items import ITEM, marked, views
from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot, ItemTemplateId, MapPosition


CREATE = "jaruga/event/event.create"
STANDS = {1: ((3110, 15, 15), "e"), 2: ((20105, 15, 20), "e")}
SPEAKERS = {1: (3110, 16, 15), 2: (20105, 16, 20)}
SECTIONS = {
    1: ((1, "ACCEPT", 4), (2, "REQUEST", 16), (3, "MESSAGE", 27)),
    2: ((1, "MESSAGE", 5), (2, "MESSAGE", 11), (3, "ACCEPT", 18), (4, "ACCEPT", 29)),
}


def stations():
    """Match the exact CREATE and the original ordered script sections."""
    source = read(NPC)
    actors = indexed(source["create_rows"])
    create_sha, = [r[2] for r in source["source_files"] if r[0] == CREATE]
    catalogue = frozen_catalogue()
    sites = {}
    for number, graphic, events in ((1, 16065, [1, 1, -1]), (2, 16024, [-1]*4)):
        key = CREATE, number-1
        actor = actors[key]
        script = f"jaruga/event/event01_{number}"
        link, = [r for r in catalogue["source_creation_references"] if r["original_script_path"] == script]
        blocks = [b for b in catalogue["source_event_blocks"] if b["script_path"] == script]
        floor, x, y = SPEAKERS[number]
        (f, sx, sy), pose = STANDS[number]
        require((link["create_source_path"], link["create_brace_ordinal"]) == key
                and link["create_source_sha"] == create_sha and link["floorid"] == f == floor
                and link["graphic_alias_numeric"] == graphic and DIRECTIONS[pose] == (x-sx, y-sy)
                and actor[5:8] == [floor, graphic, [x, y, x, y]]
                and actor[9:12] == [1, 6, "changeevent"]
                and actor[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", link["original_script_sha"]]]
                and all(b["source_file_sha"] == link["original_script_sha"] for b in blocks)
                and [b["event_number"] for b in blocks] == events
                and tuple((b["script_block_ordinal"]+1, b["raw_type"], b["source_type_line"])
                          for b in blocks) == SECTIONS[number], "different event 1 source or station")
        sites[number] = Site(key, create_sha, actor[4], floor, x, y, graphic)
    return sites


@dataclass(frozen=True, slots=True)
class Contact:
    site: Site
    signature: tuple
    actor: object
    request: tuple = field(repr=False)
    issued: tuple = field(repr=False)
    receive: tuple = field(repr=False)
    deliver: tuple = field(repr=False)


@dataclass(frozen=True, slots=True)
class Binding:
    people: MappingProxyType
    items: MappingProxyType = field(repr=False)


def _pages(raw, number):
    try:
        lines = raw.decode("cp950", "strict").splitlines()
    except UnicodeError:
        raise ValueError("invalid event 1 encoding") from None
    def page(line, key):
        return shared._text(lines, line, key)
    if number == 1:
        require(lines[2:5] == ["EventNo:1", "TYPE:ACCEPT", "EVENT:NOWEV=1&ITEM=2401"]
                and lines[8:12] == ["GetItem:2427", "DelItem:2401", "EndSetFlg:1", "EventEnd"]
                and lines[14:17] == ["EventNo:1", "TYPE:REQUEST", "EVENT:LV>0"]
                and lines[22] == "EventEnd", "changed event 1 request or delivery")
        return ((page(18, "RequestMsg"),), (page(19, "ThanksMsg"),), (),
                (page(6, "AcceptMsg"), page(7, "ThanksMsg")))
    require(number == 2 and lines[27:30] == ["EventNo:-1", "TYPE:ACCEPT",
                "EVENT:NOWEV=1&ITEM!=2401,NOWEV=87&ITEM!=2401,ENDEV=87&ITEM!=2401"]
            and lines[36] == "GetItem:2401" and lines[38] == "EventEnd", "changed event 1 receive")
    return (), (), tuple(page(i+31, name) for i, name in enumerate((
        "AcceptMsg1", "AcceptMsg2", "ThanksMsg1", "ThanksMsg2", "ThanksMsg3", "ThanksMsg4"))), ()


def bind(pack, npc_dir, setup, itemset):
    sites = stations()
    if any(s.key not in pack.exchanges or exchange._live_object(pack.live_gate, s) is None
           for s in sites.values()):
        return None
    root = Path(npc_dir).resolve()
    source = read(NPC)
    pins = {r[0]: r[1:3] for r in source["source_files"]}
    actors = indexed(source["create_rows"])
    raw = exchange._exact_file(exchange._child(root, CREATE), pins[CREATE])
    people = {}
    for number, site in sites.items():
        row = actors[site.key]
        signature = exchange._row_signature(pack.exchanges[site.key], site)
        require(signature[-1] == SECTIONS[number] and sha256(raw[row[2]:row[3]]).hexdigest() == site.block_sha,
                "different event 1 source or role")
        name = row[15][0][0]
        script = exchange._exact_file(exchange._child(root, name), pins[name])
        people[number] = Contact(site, signature, exchange._live_object(pack.live_gate, site),
                                 *_pages(script, number))
    items = {n: MappingProxyType(v) for n, v in views(setup, itemset).items()}
    return Binding(MappingProxyType(people), MappingProxyType(items))


def _flag(home, phase):
    return frozenset({f"quest:1:{home}:{phase}"})


def stage(binding, session):
    if (type(binding) is not Binding or type(session) is not exchange.LocalRuntimeSessionState
            or session.world_profile != "recovered25" or session.contract_id != exchange.CONTRACT
            or type(session.hometown_ordinal) is not int or session.hometown_ordinal not in (3, 4)
            or not shared.eligible_actor(session, (10_000_000,))):
        return None
    home = session.hometown_ordinal
    flags = session.world_flags
    if not session.player_state.inventory:
        if not flags:
            return "ready"
        if flags == _flag(home, "active"):
            return "active"
        return None
    for phase, number, result in (("active", 2, "carrying"), ("completed", 1, "completed")):
        if flags == _flag(home, phase) and shared.only_item(
                session, ITEM[number], marked(binding.items, home, number)):
            return result
    return None


# Static choices only. No pages or state inferred from a user-provided callback.
_PLAN = {
    ("ready", 1): ("request", ("接取",), 0, "active"),
    ("active", 2): ("receive", ("下一页", "同意", "下一页", "下一页", "下一页", "领取"), 1, "carrying"),
    ("carrying", 1): ("deliver", ("同意", "交付"), 0, "completed"),
}
_RECEIVE = "到地图 20105（15,20）点击东侧人物，读完六页并领取物品。"
_RETURN = "带着第 1 格的物品回到地图 3110（15,15），点击东侧人物交付。"


def _page(binding, session, number, index):
    state = stage(binding, session)
    if state is None or type(number) is not int or number not in (1, 2):
        return None
    who = binding.people[number]
    title = "1 号任务 · "
    site = SPEAKERS[number]
    plan = _PLAN.get((state, number))
    if plan is None:
        if index:
            return None
        if (state, number) == ("active", 1):
            return shared.Prompt(title+"已接取", site, who.issued[0], _RECEIVE+"请先保存。")
        if (state, number) == ("carrying", 2):
            return shared.Prompt(title+"已领件", site, who.receive[-1], _RETURN+"不会重复发放。")
        if (state, number) == ("completed", 1):
            return shared.Prompt(title+"已完成", site, who.deliver[-1], "已收到回礼，重复交谈不会再发放。")
        return None
    name, actions, _, _ = plan
    pages = getattr(who, name)
    require(len(pages) == len(actions) and type(index) is int and 0 <= index < len(actions),
            "different event 1 page sequence")
    first, last = (binding.items[n]["name"] for n in (2401, 2427))
    subject, hint = {
        "request": ("接取", "接取后请保持空包和开局余额，保存进度。"+_RECEIVE),
        "receive": ("领件", f"最后一页点击「领取」后，第 1 格获得{first}。"+_RETURN),
        "deliver": ("交付", f"第二页点击「交付」后，第 1 格的{first}换成{last}。"),
    }[name]
    return shared.Prompt(f"{title}{subject}  {index+1}/{len(pages)}", site, pages[index], hint, actions[index])


def _successor(binding, session, number, index):
    if type(number) is not int or number not in (1, 2):
        return None
    before = stage(binding, session)
    plan = _PLAN.get((before, number))
    if plan is None or type(index) is not int or index != len(plan[1])-1:
        return None
    home = session.hometown_ordinal
    player = exchange.clone_transaction_state(session.player_state)
    if before != "ready":
        slot = InventorySlot(0)
        player.inventory[slot] = InventoryItem(slot, ItemTemplateId(ITEM[number]), marked(binding.items, home, number))
    flags = _flag(home, "completed" if before == "carrying" else "active")
    result = replace(session, player_state=player, world_flags=flags)
    encoded = exchange.encode_local_runtime_session(result)
    require(stage(binding, result) == plan[3] and exchange.decode_local_runtime_session(encoded) == result
            and replace(result, world_flags=session.world_flags,
                        player_state=replace(player, inventory=session.player_state.inventory)) == session,
            "incomplete event 1 successor")
    return result


def visit(app, key):
    """Bind each callback to this conversation, page, state, actor and facing."""
    from tools.stoneage_map_world_desktop import messagebox
    from tools.stoneage_quest_two_dialog import show_one
    pack, state = app.npc_visuals, app.session
    rt = getattr(pack, "quest_exchange_transactions", None)
    binding = getattr(rt, "one", None)
    if (type(rt) is not exchange.Runtime or type(binding) is not Binding
            or type(key) is not tuple or len(key) != 2 or key[0] != CREATE
            or type(key[1]) is not int or key[1] not in (0, 1)):
        return False
    number = key[1]+1
    if binding.people[number].site.key != key:
        return False
    first = _page(binding, state, number, 0)
    if first is None:
        return False
    position, pose = STANDS[number]
    if state.player_position != MapPosition(*position):
        app.status.set(app._position_label()+f" | 1 号任务请到地图 {position[0]}（{position[1]}, {position[2]}）点击东侧人物。")
        return False
    row = pack.exchanges.get(key)
    registry = app.facade.coordinator.occupancy_registry

    def current_actor(expected, turning=False):
        return shared.current_actor(app, pack, rt, binding, expected, number, row, registry,
                                    STANDS, rt.one, turning=turning)

    actor = current_actor(state, True)
    if actor is None:
        return False
    rt.clear()
    before = exchange.revision(state)
    if app.pose_key != pose and not app._face_exchange_desk(state, key, pose):
        return True
    plan = _PLAN.get((stage(binding, state), number))

    def stale():
        app.status.set(app._position_label()+" | 1 号任务条件已变化，请重新交谈。")

    def display(index, prompt):
        token = object()
        rt.one_token = token

        def valid():
            try:
                return (rt.one_token is token and app.session is state and exchange.revision(state) == before
                        and current_actor(state) is actor and _page(binding, state, number, index) == prompt)
            except (AttributeError, KeyError, IndexError, TypeError, ValueError):
                return False

        def inspect():
            if valid():
                reference.show_exchange(app.root, row)

        def choose():
            nonlocal used
            if used or not valid():
                stale()
                return
            used = True
            if index == plan[2]:
                ok = messagebox.askyesno(prompt.title, prompt.hint+f"\n\n确认{prompt.action}？",
                                         parent=app.root, default="no")
                if not ok:
                    if rt.one_token is token:
                        rt.one_token = None
                    return
            if not valid():
                stale()
                return
            if index+1 < len(plan[1]):
                display(index+1, _page(binding, state, number, index+1))
                return
            try:
                result = _successor(binding, state, number, index)
            except (AttributeError, KeyError, IndexError, TypeError, ValueError):
                result = None
            if result is None or not valid():
                stale()
                return
            rt.one_token = None
            app._show_quest_result(result)
            note = {"active": "已接取。"+_RECEIVE, "carrying": "已领件。"+_RETURN,
                    "completed": "已交付并收到回礼。"}[plan[3]]
            app.status.set(app._position_label()+" | 1 号任务"+note+"请保存进度。")
            if plan[0] == "request":
                def after_reference():
                    if current_actor(result) is actor:
                        reference.show_exchange(app.root, row)
                show_one(app.root, _page(binding, result, number, 0), reference=after_reference, confirm=None)

        used = False
        if not valid():
            stale()
            return
        show_one(app.root, prompt, reference=inspect, confirm=choose if prompt.action else None)

    display(0, first)
    return True
