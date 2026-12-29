"""Two private, non-executable empty-bag messages from floor 1212.

This is source reading. It never calls a skill, grant, script, transaction,
wallet rule or save. Only the owner archive contains the display strings.
"""
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_quest_exchange_audit import NPC, Site, frozen_catalogue, indexed, read, require
from tools.stoneage_runtime_occupancy_registry import CHARACTER
from tools.stoneage_singleplayer_domain import MapPosition

CREATE = "sainasu/event/nevent03.create"
CREATE_PIN = (1033, "faa81a58c913121c4df9901383188f23aa189870761b8ce38e6319108e93c717")
DESK = (CREATE,4)
WORKER = (CREATE,5)


@dataclass(frozen=True)
class Source:
    key: tuple
    title: str
    site: tuple
    graphic: int
    ordinal: int
    line: int
    opening: int
    span: tuple
    raw_sha: str
    section_sha: str

    @property
    def script(self):
        return f"sainasu/event/nevent03_{self.key[1]+1}"


SOURCES = (
    Source(DESK,"管理处说明",(1212,17,15),16025,2,21,763,(737,951),
           "c23ca54ec1f2ab0199b88ceb9d5487ae9a66970361854b691c541934bbf6bfc7",
           "3778f44b7f64a442925891f7cb155bb15e565eba8abcee15863d88d8934542b6"),
    Source(WORKER,"采矿工作说明",(1212,11,4),16066,0,9,764,(194,458),
           "2237a030587d11673583b23c176c2ba698f8293bc34f7013da57a1c9f7ce3475",
           "0f1d3de2c434a23da8c4193ad33e99ed7a73e3cc218b0552393800076f3a2ddf"),
)


@dataclass(frozen=True, slots=True)
class Note:
    title: str
    site: tuple
    text: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class Bound:
    site: Site
    signature: tuple
    actor: object
    note: Note


def decode_note(raw, source):
    """Match the exact five physical lines, then decode before replacing escapes."""
    start, end = source.span
    part = raw[start:end]
    require(len(part)==end-start and sha256(part).hexdigest()==source.raw_sha
            and raw[:start].count(b"\n")==source.line-2, "unverified private message slice")
    try:
        decoded = part.decode("cp950","strict")
    except UnicodeError:
        raise ValueError("private message encoding") from None
    require(sha256(decoded.encode()).hexdigest()==source.section_sha, "unverified section identity")
    lines = decoded.splitlines()
    require(len(lines)==5 and lines[:3]==["EventNo:-1","TYPE:MESSAGE","EVENT:LV>0"]
            and lines[-1]=="EventEnd", "unexpected message controls")
    field_name, sep, value = lines[3].partition(":")
    require(sep and field_name=="NomalWindowMsg" and value and value.isprintable()
            and "\\" not in value.replace("\\n",""), "different private message field")
    return Note(source.title, source.site, value.replace("\\n","\n"))


def bind(pack, npc_dir):
    """Re-use the signed manifest and catalogue already shipped for exchanges."""
    live = pack.live_gate
    selected = [s for s in SOURCES if s.key in pack.exchanges and exchange._live_key(live,s.key)]
    if not selected:
        return MappingProxyType({})
    root = Path(npc_dir).resolve()
    raw_create = exchange._exact_file(exchange._child(root,CREATE),CREATE_PIN)
    actors = indexed(read(NPC)["create_rows"])
    catalogue = frozen_catalogue()
    scripts = {s["path"]:s for s in catalogue["source_scripts"]}
    notes = {}
    for src in selected:
        row = actors[src.key]
        f,x,y = src.site
        script = scripts[src.script]
        digest = script["original_sha256"]
        require(row[5:8]==[f,src.graphic,[x,y,x,y]] and row[9:12]==[1,6,"changeevent"]
                and row[15]==[[src.script,"EXACT_SAME_NPC_SUBTREE_PATH",digest]]
                and sha256(raw_create[row[2]:row[3]]).hexdigest()==row[4], "different note source")
        site = Site(src.key, CREATE_PIN[1], row[4], f,x,y,src.graphic)
        actor = exchange._live_object(live,site)
        if actor is None:
            continue
        signature = exchange._row_signature(pack.exchanges[src.key],site)
        blocks = [b for b in catalogue["source_event_blocks"] if b["script_path"]==src.script]
        require(len(blocks)==src.ordinal+1 and all(b["source_file_sha"]==digest and b["event_number"]==-1
                and b["raw_type"]=="MESSAGE" and b["source_operations"]=={"EventNo":1,"TYPE":1,"EVENT":1}
                for b in blocks) and signature[-1]==tuple((b["script_block_ordinal"]+1,"MESSAGE",
                        b["source_type_line"]) for b in blocks), "changed mine message branches")
        last = blocks[-1]
        require(last["script_block_ordinal"]==src.ordinal and last["source_type_line"]==src.line
                and last["condition_keywords"]=={"LV":1} and last[exchange.SECTION]==src.section_sha,
                "unexpected mine message condition")
        raw = exchange._exact_file(exchange._child(root,src.script),(script["original_size"],digest))
        notes[src.key] = Bound(site,signature,actor,decode_note(raw,src))
    return MappingProxyType(notes)


def _empty_reader(session):
    """The viewer has no price and never requests a quote or edits the actor."""
    player = session.player_state
    if (session.world_flags or player.inventory or player.equipment or player.pets
            or player.default_pet_slot is not None or type(player.dead_pet_count) is not int
            or player.dead_pet_count or player.character is None):
        return False
    fields = player.character.fields
    return (type(fields.get("level")) is int and fields["level"]==1
            and type(fields.get("transmigrations")) is int and fields["transmigrations"]==0
            and fields.get("dead",False) is False
            and type(fields.get("battle_mode",0)) is int and fields.get("battle_mode",0)==0)


def lookup(pack, key, session, visible, registry, facing):
    rt = getattr(pack,"quest_exchange_transactions",None)
    if (type(rt) is not exchange.Runtime or rt._pack is not pack or rt._gate is not pack.live_gate
            or getattr(pack,"quest_runtime_enabled",False) is not True or key not in (DESK,WORKER)
            or type(key[1]) is not int or key not in visible or not isinstance(session,LocalRuntimeSessionState)
            or session.world_profile!="recovered25" or session.contract_id!=exchange.CONTRACT
            or not _empty_reader(session)):
        return None
    table = getattr(rt,"mine_notes",None)
    bound = table.get(key) if isinstance(table,MappingProxyType) else None
    if bound is None or registry is None or rt._gate.registry_provider() is not registry:
        return None
    try:
        src = next(s for s in SOURCES if s.key==key)
        row = pack.exchanges.get(key)
        site = bound.site
        if (site.key!=key or (site.floor,site.x,site.y)!=src.site or bound.note.site!=src.site
                or row is None or exchange._row_signature(row,site)!=bound.signature
                or not pack.source_present(key) or exchange._live_object(rt._gate,site)!=bound.actor
                or tuple(o for o in registry.query(bound.actor.position).objects
                         if o.kind==CHARACTER)!=(bound.actor,)):
            return None
        pos = session.player_position
        if pos.floor_id!=1212 or any(type(n) is not int for n in (pos.floor_id,pos.x,pos.y)):
            return None
        if key==DESK:
            if (pos.x,pos.y)!=(15,15) or facing!="e":
                return None
        elif max(abs(pos.x-site.x),abs(pos.y-site.y))!=1:
            return None
        return bound.note
    except (AttributeError,TypeError,KeyError,IndexError,ValueError):
        return None


def visit(app, key):
    """Handle a read-only source visit. Keep the old adjacent inspector accessible."""
    from tools.stoneage_character_npc_text_reference import can_read
    from tools.stoneage_quest_mine_message_desktop import show_note

    pack, original = app.npc_visuals, app.session
    rt = getattr(pack,"quest_exchange_transactions",None)
    if (not app.ready or original is None or type(rt) is not exchange.Runtime
            or key not in getattr(rt,"mine_notes",{}) or key not in (DESK,WORKER)):
        return False
    row = pack.exchanges.get(key)
    if row is None or key not in app.npc_visible_keys or not pack.source_present(key):
        return True
    adjacent = can_read(row,original.player_position,app.npc_visible_keys)
    if key==WORKER and not adjacent:
        return False
    if key==DESK:
        if adjacent:
            return False
        if original.player_position!=MapPosition(1212,15,15):
            app.status.set(app._position_label()+" | 查阅管理处说明请到柜台前 (15,15)")
            return True
    registry = app.facade.coordinator.occupancy_registry
    bound = rt.mine_notes[key]
    def current_actor():
        if registry is None:
            return None
        return next((o for o in registry.query(bound.actor.position).objects if o.kind==CHARACTER),None)
    actor = current_actor()
    def read_current(facing):
        if (not app.ready or app.session is not original or app.npc_visuals is not pack
                or pack.exchanges.get(key) is not row or pack.quest_exchange_transactions is not rt
                or registry is not app.facade.coordinator.occupancy_registry or rt.mine_notes.get(key) is not bound
                or actor is None or current_actor() is not actor):
            return None
        return lookup(pack,key,original,app.npc_visible_keys,registry,facing)

    # No turn before both the actor and the document are eligible.
    note = read_current("e")
    if note is None:
        if adjacent:
            return False
        app.status.set(app._position_label()+" | 仅可查阅已核实的一级空包说明，保留当前物品与进度")
        return True
    if key==DESK and app.pose_key!="e":
        if not app._face_exchange_desk(original,key):
            return True
        if read_current(app.pose_key) is not note:
            app.status.set(app._position_label()+" | 查阅条件已变化")
            return True

    def reference():
        if (read_current(app.pose_key) is note
                and can_read(row,original.player_position,app.npc_visible_keys)):
            from tools.stoneage_character_npc_exchange_reference import show_exchange
            show_exchange(app.root,row)
    if read_current(app.pose_key) is note:
        show_note(app.root,note,reference=reference if adjacent else None)
    return True
