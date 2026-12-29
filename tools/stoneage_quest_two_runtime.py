"""Event 2, the two empty-bag directions only, inside the combined reference.

Use a saved hometown to project the relevant birth bit. Do not synthesize
native fields or change the wallet. These non-monetary station choices are
independent of the anonymous exchange replay, courier or CLEAN branches.
"""
from dataclasses import dataclass, field, replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_character_npc_exchange_reference as reference
from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_character_npc_world_census import indexed, read
from tools.stoneage_map_world_desktop import DIRECTIONS
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_two_items import views as item_views
from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot, ItemTemplateId, MapPosition
from tools.stoneage_runtime_occupancy_registry import CHARACTER


CREATE = "sainasu/event/event02.create"
STANDS = {21: ((2000, 55, 93), "q"), 22: ((1000, 56, 124), "e")}
SECTIONS = ((1, "CLEAN", 9), (2, "ACCEPT", 18), (3, "REQUEST", 30))


def stations():
    """Cross-check the two exact fixed positions and script anchors in public indexes."""
    source = read(exchange.NPC)
    actors = indexed(source["create_rows"])
    catalogue = reference.frozen_catalogue()
    create_sha, = [r[2] for r in source["source_files"] if r[0] == CREATE]
    sites = {}
    for number, x, y, graphic, direction in ((21, 55, 92, 16027, 4), (22, 57, 124, 16030, 6)):
        key = CREATE, number-21
        actor = actors[key]
        script = f"sainasu/event/event02_{number-20}"
        link, = [r for r in catalogue["source_creation_references"] if r["original_script_path"] == script]
        blocks = [b for b in catalogue["source_event_blocks"] if b["script_path"] == script]
        (floor, sx, sy), pose = STANDS[number]
        require((link["create_source_path"], link["create_brace_ordinal"]) == key
                and link["create_source_sha"] == create_sha and link["floorid"] == floor
                and link["graphic_alias_numeric"] == graphic and DIRECTIONS[pose] == (x-sx, y-sy)
                and actor[5:8] == [floor, graphic, [x, y, x, y]]
                and actor[9:12] == [1, direction, "changeevent"]
                and actor[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", link["original_script_sha"]]]
                and all(b["source_file_sha"] == link["original_script_sha"] for b in blocks)
                and [b["event_number"] for b in blocks] == [-1, 2, 2]
                and tuple((b["script_block_ordinal"]+1, b["raw_type"], b["source_type_line"])
                          for b in blocks) == SECTIONS, "different event 2 source or physical station")
        sites[number] = exchange.Site(key, create_sha, actor[4], floor, x, y, graphic)
    return sites


ITEM = MappingProxyType({21:2414,22:2415})
ORIGIN = MappingProxyType({1:22,2:21})
# SP here is the zero-based predicate in the REQUEST, not a saved field.
BITS = MappingProxyType({21:(1,2),22:(0,3)})


@dataclass(frozen=True, slots=True)
class Contact:
    site: exchange.Site
    signature: tuple
    actor: object
    request: str = field(repr=False)
    issued: str = field(repr=False)
    accept: str = field(repr=False)
    thanks: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Binding:
    people: MappingProxyType
    items: MappingProxyType = field(repr=False)


@dataclass(frozen=True, slots=True)
class Prompt:
    title: str
    site: tuple
    body: str = field(repr=False)
    hint: str = field(repr=False)
    action: str | None = None


def _text(lines, line, key):
    name,sep,value=lines[line-1].partition(":")
    require(name==key and sep and value and value.isprintable()
            and "\\" not in value.replace("\\n",""),"unexpected local quest text")
    return value.replace("\\n","\n")


def _messages(raw, number):
    try:
        lines=raw.decode("cp950","strict").splitlines()
    except UnicodeError:
        raise ValueError("invalid event 2 encoding") from None
    a,b=BITS[number]
    received, carried=ITEM[number],ITEM[43-number]
    require(lines[16:19]==["EventNo:2","TYPE:ACCEPT",f"EVENT:NOWEV=2&ITEM={carried}"]
            and lines[22:26]==[f"GetItem:{received}",f"DelItem:{carried}","EndSetFlg:2","EventEnd"]
            and lines[28:31]==["EventNo:2","TYPE:REQUEST",f"EVENT:LV>0&SP={a},LV>0&SP={b}"]
            and lines[37:39]==[f"GetItem:{received}","EventEnd"],"changed event 2 conditions or actions")
    return tuple(_text(lines,i,name) for i,name in
                 ((32,"RequestMsg"),(33,"ThanksMsg"),(20,"AcceptMsg"),(21,"ThanksMsg")))


def bind(pack,npc_dir,setup,itemset):
    """Both stations must have the exact CREATE and parameter file before use."""
    sites=stations()
    if any(site.key not in pack.exchanges or exchange._live_object(pack.live_gate,site) is None
           for site in sites.values()):
        return None
    root=Path(npc_dir).resolve()
    pins={row[0]:row[1:3] for row in read(exchange.NPC)["source_files"]}
    actors=indexed(read(exchange.NPC)["create_rows"])
    raw=exchange._exact_file(exchange._child(root,CREATE),pins[CREATE])
    people={}
    for number,site in sites.items():
        row=actors[site.key]
        signature=exchange._row_signature(pack.exchanges[site.key],site)
        require(signature[-1]==SECTIONS and sha256(raw[row[2]:row[3]]).hexdigest()==site.block_sha,
                "changed station CREATE")
        name=row[15][0][0]
        script=exchange._exact_file(exchange._child(root,name),pins[name])
        people[number]=Contact(site,signature,exchange._live_object(pack.live_gate,site),
                               *_messages(script,number))
    items=item_views(setup,itemset)
    return Binding(MappingProxyType(people),MappingProxyType({i:MappingProxyType(v) for i,v in items.items()}))


def _flag(home,phase):
    return frozenset({f"quest:2:{home}:{phase}"})


def _view(binding,home,number):
    return dict(binding.items[ITEM[number]],quest_two_station=number,quest_two_birth=home)


def _only_unit(binding,session,number):
    return only_item(session,ITEM[number],_view(binding,session.hometown_ordinal,number))


def only_item(session,template,expected):
    slot=InventorySlot(0)
    bag=session.player_state.inventory
    if len(bag)!=1 or slot not in bag:
        return False
    key=next(iter(bag))
    item=bag[slot]
    return (type(key) is InventorySlot and type(key.value) is int and type(item) is InventoryItem
            and type(item.slot) is InventorySlot and type(item.slot.value) is int and item.slot==slot
            and type(item.template_id) is ItemTemplateId and type(item.template_id.value) is int
            and item.template_id.value==template and dict(item.view)==expected
            and all(type(item.view[k]) is type(value) for k,value in expected.items()))


def eligible_actor(session,balances):
    player=session.player_state
    if (player.character is None or player.equipment or player.pets or player.default_pet_slot is not None
            or type(player.dead_pet_count) is not int or player.dead_pet_count):
        return False
    fields=player.character.fields
    if (type(fields.get("level")) is not int or fields["level"]!=1
            or type(fields.get("transmigrations")) is not int or fields["transmigrations"]!=0
            or type(fields.get("gold")) is not int or fields["gold"] not in balances
            or fields.get("dead",False) is not False or type(fields.get("battle_mode",0)) is not int
            or fields.get("battle_mode",0)!=0):
        return False
    return True


def stage(binding,session):
    """Strict modern projection of the two non-monetary branches.

    Neither observed field trace reads the wallet. The configured starting
    amount is checked separately as a local control, never reported as
    an observation of that amount in the original executable.
    """
    if (type(binding) is not Binding or type(session) is not exchange.LocalRuntimeSessionState
            or session.world_profile!="recovered25" or session.contract_id!=exchange.CONTRACT
            or type(session.hometown_ordinal) is not int or session.hometown_ordinal not in ORIGIN):
        return None
    home=session.hometown_ordinal
    if not eligible_actor(session,(1_000_000,10_000_000)):
        return None
    player=session.player_state
    origin=ORIGIN[home]
    if not session.world_flags and not player.inventory:
        return "available"
    if session.world_flags==_flag(home,"active") and _only_unit(binding,session,origin):
        return "active"
    if session.world_flags==_flag(home,"completed") and _only_unit(binding,session,43-origin):
        return "completed"
    return None


def _point(site):
    return f"地图 {site.floor}（{site.x}, {site.y}）"


def prompt(binding,session,number):
    state=stage(binding,session)
    if state is None or type(number) is not int or number not in ITEM:
        return None
    origin=ORIGIN[session.hometown_ordinal]
    target=43-origin
    if state=="available" and number!=origin:
        return None
    who=binding.people[number]
    site=(who.site.floor,who.site.x,who.site.y)
    first=binding.items[ITEM[origin]]["name"]
    last=binding.items[ITEM[target]]["name"]
    next_site=_point(binding.people[target].site)
    _,x,y=STANDS[target][0]
    next_step=f"前往{next_site}，站在（{x}, {y}）交谈。"
    if state=="available":
        return Prompt("2 号任务 · 两村信物",site,who.request,
                      f"接取后在背包第 1 格获得{first}。{next_step}交付前只携此物，保留开局余额，不要购物或接其他任务。","接取")
    if state=="active" and number==target:
        return Prompt("2 号任务 · 交付信物",site,who.accept,
                      f"交付第 1 格的{first}，原格换得{last}，完成本次任务。","交付")
    if state=="active":
        return Prompt("2 号任务 · 进行中",site,who.issued,next_step+"保留开局余额，只携信物。不能重复领取。")
    if number==target:
        return Prompt("2 号任务 · 已完成",site,who.thanks,"已收到回礼。本次查阅不会重复发放。")
    return None


def transition(binding,session,number,action):
    """Create an isolated successor. Never delete a separate item or write to disk."""
    q=prompt(binding,session,number)
    if q is None or action not in ("接取","交付") or action!=q.action:
        return None
    home=session.hometown_ordinal
    player=exchange.clone_transaction_state(session.player_state)
    slot=InventorySlot(0)
    player.inventory[slot]=InventoryItem(slot,ItemTemplateId(ITEM[number]),_view(binding,home,number))
    after="active" if action=="接取" else "completed"
    result=replace(session,world_flags=_flag(home,after),player_state=player)
    encoded=exchange.encode_local_runtime_session(result)
    require(stage(binding,result)==after and exchange.decode_local_runtime_session(encoded)==result
            and replace(result,world_flags=session.world_flags,
                        player_state=replace(player,inventory=session.player_state.inventory))==session,
            "incomplete event 2 successor")
    return result

def _current(app,pack,rt,binding,state,number,row,registry,*,turning=False):
    return current_actor(app,pack,rt,binding,state,number,row,registry,STANDS,rt.two,turning=turning)


def current_actor(app,pack,rt,binding,state,number,row,registry,stands,live_binding,*,turning=False):
    """Return the sole registered person, not a freshly constructed equal object."""
    contact=binding.people[number]
    site,key=contact.site,contact.site.key
    pos,pose=stands[number]
    p=state.player_position
    if (not app.ready or app.session is not state or app.npc_visuals is not pack
            or type(rt) is not exchange.Runtime or rt._pack is not pack or rt._gate is not pack.live_gate
            or pack.quest_exchange_transactions is not rt or live_binding is not binding
            or pack.quest_runtime_enabled is not True or key in rt._sites or row is None
            or pack.exchanges.get(key) is not row or exchange._row_signature(row,site)!=contact.signature
            or p!=MapPosition(*pos) or (not turning and app.pose_key!=pose) or key not in app.npc_visible_keys
            or any(type(n) is not int for n in (p.floor_id,p.x,p.y))
            or registry is None or registry is not app.facade.coordinator.occupancy_registry
            or registry is not rt._gate.registry_provider() or not pack.source_present(key)
            or exchange._live_object(rt._gate,site)!=contact.actor):
        return None
    actors=tuple(o for o in registry.query(contact.actor.position).objects if o.kind==CHARACTER)
    return actors[0] if actors==(contact.actor,) else None


def visit(app,key):
    """Display the selected original text. Revalidate before and after each choice."""
    from tools.stoneage_map_world_desktop import messagebox
    from tools.stoneage_quest_two_dialog import show_dialog
    pack,state=app.npc_visuals,app.session
    rt=getattr(pack,"quest_exchange_transactions",None)
    binding=getattr(rt,"two",None)
    if (type(rt) is not exchange.Runtime or type(binding) is not Binding
            or type(key) is not tuple or len(key)!=2 or key[0]!=CREATE
            or type(key[1]) is not int or key[1] not in (0,1)):
        return False
    number=key[1]+21
    contact=binding.people[number]
    if contact.site.key!=key:
        return False
    q=prompt(binding,state,number)
    if q is None:
        return False
    spot,pose=STANDS[number]
    p=state.player_position
    if p!=MapPosition(*spot):
        direction="东" if pose=="e" else "北"
        app.status.set(app._position_label()+f" | 2 号任务请到地图 {spot[0]}（{spot[1]}, {spot[2]}）面向{direction}侧人物。")
        return False
    registry=app.facade.coordinator.occupancy_registry
    row=pack.exchanges.get(key)
    actor=_current(app,pack,rt,binding,state,number,row,registry,turning=True)
    if actor is None:
        return False
    rt.clear()
    before=exchange.revision(state)
    if app.pose_key!=pose:
        if not app._face_exchange_desk(state,key,pose):
            return True
        if (_current(app,pack,rt,binding,state,number,row,registry) is not actor
                or exchange.revision(state)!=before or prompt(binding,state,number)!=q):
            return True
    token=object()
    rt.two_token=token
    def current():
        try:
            return (rt.two_token is token and app.session is state and exchange.revision(state)==before
                    and _current(app,pack,rt,binding,state,number,row,registry) is actor
                    and prompt(binding,state,number)==q)
        except (AttributeError,KeyError,IndexError,TypeError,ValueError):
            return False

    def inspect():
        if current():
            reference.show_exchange(app.root,row)

    def stale():
        app.status.set(app._position_label()+" | 2 号任务条件已变化，请重新交谈。")

    choosing=False
    def choose():
        nonlocal choosing
        if choosing or not current():
            stale()
            return
        choosing=True
        if not messagebox.askyesno(q.title,q.hint+f"\n\n确认{q.action}？",parent=app.root,default="no"):
            if rt.two_token is token:
                rt.two_token=None
            return
        if not current():
            stale()
            return
        try:
            result=transition(binding,state,number,q.action)
        except (AttributeError,KeyError,IndexError,TypeError,ValueError):
            result=None
        if result is None or not current():
            stale()
            return
        rt.two_token=None
        app._show_quest_result(result)
        message="已接取" if q.action=="接取" else "已交付并收到回礼"
        app.status.set(app._position_label()+f" | 2 号任务{message}，请保存进度。")
        # REQUEST issues on acceptance. Its second text is informational.
        # For ACCEPT, the local confirmation precedes the complete swap.
        follow=prompt(binding,result,number)
        if follow is not None and follow.action is None:
            def after_reference():
                if _current(app,pack,rt,binding,result,number,row,registry) is actor:
                    reference.show_exchange(app.root,row)
            show_dialog(app.root,follow,reference=after_reference,confirm=None)

    show_dialog(app.root,q,reference=inspect,confirm=choose if q.action else None)
    return True
