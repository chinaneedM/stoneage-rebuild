"""Opt-in modern exact-observation exchange transactions on the unified session.

The 14 archived ACCEPT sections remain limited to 55 nonempty site/input
receipts. Four separately verified empty-bag ticket issues use the same
prompts only at their facing counters. The six keyword receipts require
exact private original words.
Private source files and exact live NPC bindings
are mandatory in the desktop entry. No original callback or item effects
are executed. The module never opens or writes a save file.
"""
from dataclasses import dataclass, replace
from functools import cache
from itertools import groupby
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_exchange_remaining as remaining
from tools.stoneage_quest_exchange_reconcile import REPLAY, sample_index
from tools.stoneage_quest_exchange_initialization import BOUNDARIES, read as read_boundary
from tools.stoneage_quest_exchange_audit import NPC, Site, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import check_setup, EXPECTED
from tools.stoneage_preserved_item_shop_r44 import parse_items
from tools.stoneage_itemset_schema_probe import INDEX
from tools.stoneage_quest_courier_runtime import clone_transaction_state, revision
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState, encode_local_runtime_session, decode_local_runtime_session
from tools.stoneage_singleplayer_domain import InventorySlot, InventoryItem, ItemTemplateId, MapPosition
from tools.stoneage_character_npc_live_source_binding import expected_object
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject, CHARACTER
from tools.stoneage_quest_exchange_remaining_sources import SINK
from tools.stoneage_transport_usage_probe import merge_file

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
CONTRACT = "stoneage.recovered25.local-first-bootstrap.r1"
VIEW_KEYS = ("ordinary_reference_only", "courier_reference_only", "quest_exchange_reference_only")


@dataclass(frozen=True)
class Plan:
    site: Site
    script: str
    script_sha: str
    ordinal: int
    section: str
    branch: int
    keyword: int
    ids: tuple
    removed: tuple
    requested: tuple
    inserted: tuple


def _plan(sample, word, block):
    row = sample.outcome
    require(sample.decision == REPLAY and row.kind == "accepted" and row.grant == row.outer == 1
            and block["raw_type"] == "ACCEPT" and block["event_number"] == -1
            and not block["end_set_flags"] and block["source_End_found"]
            and row.ordinal == block["script_block_ordinal"] and row.branch > 0
            and type(word) is int and word >= 0, "unqualified exchange observation")
    ids = sample.ids
    require(type(ids) is tuple and 1 <= len(ids) <= 15 and all(type(n) is int and n > 0 for n in ids)
            and sorted(row.cleared) == list(range(5, 5+len(ids)))
            and len(row.requested) == len(row.inserted) > 0
            and row.inserted == tuple(range(5,5+len(row.requested))) and len(row.inserted) <= 15
            and set(row.requested) <= set(block["item_numeric_refs"]["GetItem"])
            and set(ids) <= set(block["item_numeric_refs"]["DelItem"]),
            "different ordered bag or operand")
    require(tuple(row.requested) != ids, "non-progressing exchange")
    return Plan(sample.site, sample.path, block["source_file_sha"], row.ordinal, block[SECTION], row.branch,
                word, ids, tuple(s-5 for s in row.cleared), row.requested, tuple(s-5 for s in row.inserted))


@cache
def catalogue():
    decisions = remaining.catalogue()
    admitted = {(r["path"],r["ordinal"]):r for r in decisions["rows"] if r["decision"] == REPLAY}
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    sources = [(s,0) for s in sample_index().values() if s.decision == REPLAY]
    sources += list(remaining.replay_candidates())
    plans = {}
    for sample, word in sources:
        key = sample.path,sample.outcome.ordinal
        row = admitted[key]
        plan = _plan(sample,word,blocks[key])
        require(plan.section == row["section_sha256"] and list(plan.site.key) in row["sites"],
                "different observation owner")
        lookup = plan.site.key,plan.ids,plan.keyword
        require(lookup not in plans,"ambiguous exact exchange input")
        plans[lookup] = plan
    require({(p.script,p.ordinal) for p in plans.values()} == admitted.keys()
            and len(plans) == decisions["site_replays"] == 55 and len(admitted) == 14
            and sum(p.keyword == 0 for p in plans.values()) == 49,
            "changed exchange replay population")
    return MappingProxyType(plans)


@cache
def item_sources():
    inputs = json.loads(read_boundary(BOUNDARIES))["inputs"]
    require(inputs["itemset_sha256"] == EXPECTED["data/itemset.txt"][1]
            and inputs["setup_sha256"] == EXPECTED["setup.cf"][1],"different configured itemset")
    rows = {r["id"]:r for r in inputs["table"]["items"]}
    ids = {n for p in catalogue().values() for n in (*p.ids,*p.requested)}
    require(ids <= rows.keys() and all(not rows[n]["initfunc_present"] and rows[n]["upinums"] is None
            and rows[n]["campile"] is None for n in ids),"unsupported initialization or pile source")
    return MappingProxyType({n:MappingProxyType(rows[n]) for n in ids})


def _exact_file(path, pin):
    raw = Path(path).read_bytes()
    require((len(raw),sha256(raw).hexdigest()) == tuple(pin),"private original file identity")
    return raw


def _child(root, name):
    path = (root/name).resolve()
    require(path.is_relative_to(root),"private source outside root")
    return path


def _private_views(setup, itemset):
    check_setup(_exact_file(setup,EXPECTED["setup.cf"]))
    raw = _exact_file(itemset,EXPECTED["data/itemset.txt"])
    items,count = parse_items(raw)
    require(count == len(items) == 13252,"configured original item row count")
    out = {}
    for n,source in item_sources().items():
        line,_,body,cells = items[n]
        require(line == source["line"] and sha256(body).hexdigest() == source["sha256"]
                and not cells[INDEX["initfunc"]] and not cells[INDEX["upinums"]]
                and not cells[INDEX["campile"]],"different source item row")
        name = cells[INDEX["name"]].decode("cp950","strict").strip()
        require(name and all(cells[INDEX[k]].isdigit() and int(cells[INDEX[k]]) == source[k]
                for k in ("imagenumber","type","level")),"different item descriptors")
        out[n] = dict(name=name,image_alias=source["imagenumber"],raw_type=source["type"],
                      raw_level=source["level"],source_row_sha256=source["sha256"])
    return out


def _view_identity(n, view):
    source = item_sources().get(n)
    require(source is not None and set(view) == {"name","image_alias","raw_type","raw_level","source_row_sha256"}
            and type(view["name"]) is str and bool(view["name"].strip())
            and view["source_row_sha256"] == source["sha256"]
            and all(type(view[k]) is int and view[k] == source[v] for k,v in
                    (("image_alias","imagenumber"),("raw_type","type"),("raw_level","level"))),
            "unqualified item view")


def _row_signature(row, site):
    require(tuple(row["key"]) == site.key and type(row["key"][1]) is int
            and all(type(row[k]) is int for k in ("floor","x","y","graphic"))
            and row["role"] == "ExChangeMan"
            and row["indexed"] is True
            and (row["floor"],row["x"],row["y"],row["graphic"]) == (site.floor,site.x,site.y,site.graphic),
            "different exchange NPC reference")
    sections = row["sections"]
    require(type(sections) is list and all(type(r["number"]) is int and type(r["source_line"]) is int
                                          for r in sections)
            and len({r["number"] for r in sections}) == len(sections),
            "ambiguous indexed exchange sections")
    # Only canonical metadata participates; don't retain private text in receipts.
    return (tuple(row["key"]),row["role"],row["floor"],row["x"],row["y"],row["graphic"],
            tuple((r["number"],r["branch"],r["source_line"]) for r in sections))


def _live_key(gate,key):
    return (key not in gate.shared_appearances and
            (int(key in gate.seeds)+int(key in gate.additions)) == 1)


def _live_object(gate,site):
    key=site.key
    if not _live_key(gate,key):
        return None
    obj=gate.additions[key] if key in gate.additions else expected_object(gate.seeds[key])
    if not isinstance(obj,LiveRuntimeObject) or obj.kind!=CHARACTER or obj.position!=MapPosition(site.floor,site.x,site.y):
        return None
    return obj


def _keywords(path,raw,blocks):
    """Use the same original byte extraction as the measured private probe.

    The whole file identity is checked by the caller. Never print or persist
    the keyword bytes. Confirm the three operands belong to sections 1..3.
    """
    lines=raw.splitlines()
    words=[line.split(b":",1)[1].strip() for line in lines if line.startswith(b"KeyWord:")]
    merged=merge_file(path)
    require(len(merged)<32768 and b"\0" not in merged
            and len(words)==len(set(words))==3 and all(0<len(w)<64 and b"\0" not in w
                    and merged.count(b"KeyWord:"+w+b"|")==1 for w in words),"private keyword shape")
    result={}
    for i,word in enumerate(words,1):
        b=blocks[SINK,i]
        start=b["source_type_line"]-1
        require(b["raw_type"]=="ACCEPT" and lines[start].strip()==b"TYPE:ACCEPT","keyword section anchor")
        end=next((j for j in range(start+1,len(lines)) if lines[j].strip()==b"EventEnd"),None)
        require(end is not None and [line.split(b":",1)[1].strip() for line in lines[start:end]
                    if line.startswith(b"KeyWord:")]==[word],"private keyword ordinal")
        try:
            value=word.decode("cp950","strict")
            require(value.encode("cp950","strict")==word,"keyword encoding")
        except UnicodeError:
            raise ValueError("private keyword encoding") from None
        result[i]=value
    return result


def _private_bindings(pack,npc_dir):
    root = Path(npc_dir).resolve()
    require(root.is_dir(),"private NPC root missing")
    gate = pack.live_gate
    npc = read(NPC)
    files = {r[0]:r[1:3] for r in npc["source_files"]}
    creates = indexed(npc["create_rows"])
    cat = frozen_catalogue()
    sections = {(b["script_path"],b["script_block_ordinal"]):b for b in cat["source_event_blocks"]}
    scripts = {r["path"]:r for r in cat["source_scripts"]}
    by_site = {}
    for p in catalogue().values():
        by_site.setdefault(p.site.key,[]).append(p)
    verified,held,cache_files,words = {},{},{},{}
    for key,plans in sorted(by_site.items()):
        site = plans[0].site
        row = pack.exchanges.get(key)
        if row is None or _live_object(gate,site) is None:
            held[key] = "missing_unique_live_reference"
            continue
        signature = _row_signature(row,site)
        src = creates[key]
        script = scripts[plans[0].script]
        require(all(p.site == site and p.script == script["path"] and p.script_sha == script["original_sha256"]
                    for p in plans)
                and src[4] == site.block_sha and files[key[0]][1] == site.file_sha
                and src[5:7] == [site.floor,site.graphic]
                and src[7] == [site.x,site.y,site.x,site.y] and src[9] == 1
                and src[11] == "changeevent" and src[15] == [[script["path"],"EXACT_SAME_NPC_SUBTREE_PATH",
                                                            script["original_sha256"]]],
                "different source CREATE or parameter")
        for name,pin in ((key[0],files[key[0]]),(script["path"],[script["original_size"],script["original_sha256"]])):
            if name not in cache_files:
                cache_files[name] = _exact_file(_child(root,name),pin)
        create = cache_files[key[0]]
        require(sha256(create[src[2]:src[3]]).hexdigest() == site.block_sha,"different original CREATE block")
        cache_files[script["path"]].decode("cp950","strict")
        indexed_sections = {(r[0],r[1],r[2]) for r in signature[-1]}
        require(all((p.ordinal+1,"ACCEPT",sections[p.script,p.ordinal]["source_type_line"]) in indexed_sections
                    for p in plans),"missing original ACCEPT anchor")
        if any(p.keyword for p in plans):
            require(script["path"]==SINK and all(p.keyword==p.ordinal and p.keyword in (1,2,3) for p in plans),
                    "unexpected keyword plan")
            words[key]=_keywords(_child(root,SINK),cache_files[SINK],sections)
        verified[key] = (site,signature)
    return verified,held,words


def bind(pack,npc_dir,setup,itemset):
    """Called only by the explicitly isolated combined quest desktop entry."""
    require(getattr(pack,"quest_runtime_enabled",False) is True and pack.live_gate is not None,
            "explicit isolated quest runtime and live gate required")
    require(getattr(pack,"quest_exchange_transactions",None) is None,"exchange runtime already bound")
    views = _private_views(setup,itemset)
    verified,held,words = _private_bindings(pack,npc_dir)
    require(verified,"no eligible unique source exchange reference")
    runtime = Runtime(pack,verified,views,keywords=words)
    from tools.stoneage_quest_mine_messages import VILLAGES, bind as bind_notes
    runtime.mine_notes = bind_notes(pack,npc_dir)
    runtime.village_notes = bind_notes(pack,npc_dir,sources=VILLAGES)
    from tools.stoneage_quest_two_runtime import bind as bind_two
    runtime.two = bind_two(pack,npc_dir,setup,itemset)
    from tools.stoneage_quest_one_runtime import bind as bind_one
    runtime.one = bind_one(pack,npc_dir,setup,itemset)
    from tools.stoneage_quest_chain_runtime import bind as bind_chain
    runtime.chain = bind_chain(pack,npc_dir,setup,itemset,runtime.one)
    from tools.stoneage_quest_seventeen_runtime import bind as bind_seventeen
    runtime.seventeen = bind_seventeen(pack,npc_dir,setup,itemset,runtime.chain)
    pack.quest_exchange_transactions = runtime
    bound=sum(p.site.key in verified and (p.keyword==0 or p.keyword in words.get(p.site.key,{}))
              for p in catalogue().values())
    keyword_bound=sum(p.keyword!=0 and p.keyword in words.get(p.site.key,{}) for p in catalogue().values())
    return dict(bound_sites=len(verified),held_sites=len(held),bound_cases=bound,
                keyword_cases_bound=keyword_bound,keyword_cases_held=6-keyword_bound)


@cache
def mine_counters():
    """Western facing of the two fixed 10605 merchants in the original CREATE.

    Two cells facing each other is a single-player counter convention. It is
    never inferred for other rows, even if they share the same facing value.
    """
    actors = indexed(read(NPC)["create_rows"])
    plans = tuple(catalogue().values())
    records = {}
    for i, y in enumerate((32, 34)):
        key = ("sainasu/event/nevent03.create", i)
        cases = [p for p in plans if p.site.key == key]
        require(len(cases)==6, "incomplete mine station")
        site = cases[0].site
        row = actors[key]
        require((site.floor,site.x,site.y,site.graphic)==(10605,42,y,16017+i)
                and row[4:8]==[site.block_sha,10605,16017+i,[42,y,42,y]]
                and row[9:12]==[1,6,"changeevent"]
                and all(p.site==site and p.script==f"sainasu/event/nevent03_{i+1}"
                        and p.ids and not p.keyword for p in cases), "different mine station")
        records[key] = (MapPosition(10605,40,y),site)
    return MappingProxyType(records)


@cache
def ticket_issues():
    """Keep zero-debit observations separate from the 55 whole-bag trades."""
    from tools.stoneage_quest_exchange_empty_tickets import observations
    result = {}
    for row in observations():
        require(row.level == 1 and row.gold == 99 and row.post == ((5, row.item),)
                and row.reference_counter == (row.site.floor, 16, 16)
                and row.item_row_sha256 == item_sources()[row.item]["sha256"]
                and row.site.key not in result, "unexpected ticket issue")
        # Empty means exactly empty. No removal, no choice of free slot,
        # no implicit change to the player's world flags or wallet.
        plan = Plan(row.site, row.script, row.script_sha256, 0, row.section_sha256, 1, 0,
                    (), (), (row.item,), (0,))
        result[row.site.key] = (MapPosition(*row.reference_counter), plan)
    require(len(result) == 4, "missing ticket counter")
    return MappingProxyType(result)


def _actor_input(session, *, ticket_counter=False):
    """Ordered input or the first unsupported condition, never a native rule."""
    if session.world_flags:
        return None,"当前单机交换尚未验证带有其他进度标记的角色。已有进度会保留。"
    player = session.player_state
    if player.character is None:
        return None,"无法核对当前角色的交换条件。"
    if (player.pets or player.default_pet_slot is not None
            or type(player.dead_pet_count) is not int or player.dead_pet_count != 0):
        return None,"当前单机交换只验证了未携带宠物且没有宠物死亡记录的角色。"
    if player.equipment:
        return None,"当前单机交换只验证了装备栏为空的角色。"
    fields = player.character.fields
    if (fields.get("dead",False) is not False
            or type(fields.get("battle_mode",0)) is not int or fields.get("battle_mode",0) != 0):
        return None,"无法确认角色存活且处于非战斗状态，暂不交换。"
    if (type(fields.get("level")) is not int or fields["level"] != 1
            or type(fields.get("transmigrations")) is not int or fields["transmigrations"] != 0):
        return None,"当前单机交换只验证了 1 级、未转生的角色。"
    # Never suggest spending down to a test balance or altering a save.
    if type(fields.get("gold")) is not int or fields["gold"] != 99:
        return None,"当前单机交换只验证过 99 石币的测试余额。交换本身不收费。"
    inv = player.inventory
    if ticket_counter and not inv:
        return (),None
    if not 1 <= len(inv) <= 15 or set(inv) != {InventorySlot(i) for i in range(len(inv))}:
        return None,"当前单机交换只支持从第 1 格连续摆放的 1 至 15 件物品，每格一件。"
    ids = []
    for i in range(len(inv)):
        slot = InventorySlot(i)
        item = inv[slot]
        if (not isinstance(item,InventoryItem) or item.slot != slot or not isinstance(item.template_id,ItemTemplateId)
                or type(item.template_id.value) is not int):
            return None,f"无法核对背包第 {i+1} 格的物品编号，已保留物品。"
        ids.append(item.template_id.value)
    return tuple(ids),None


def _bag_mismatch(options):
    # Show one actual ordered input, never a minimum, range or recipe.
    sample=min((p.ids for p in options),key=lambda ids:(len(ids),ids))
    text="、".join(f"ID {n} × {len(tuple(group))}" for n,group in groupby(sample))
    return f"背包与此处已验证的单机交换不符。完整背包示例（从第 1 格起，每格一件）为 {text}。"


@dataclass(frozen=True)
class Quote:
    plan: Plan
    revision: str
    names: tuple
    output_views: tuple


@dataclass(frozen=True,eq=False)
class Prompt:
    quote: Quote
    phase: int


class Runtime:
    """Two one-use prompts. Returns a new domain session, never saves itself."""
    def __init__(self,pack,sites,views,*,keywords=None):
        self._pack = pack
        self._gate = pack.live_gate
        require(set(views) == set(item_sources()),"incomplete original item descriptors")
        for n,v in views.items():
            _view_identity(n,v)
        self._views = MappingProxyType({n:MappingProxyType(dict(v)) for n,v in views.items()})
        self._sites = MappingProxyType(dict(sites))
        self._objects=MappingProxyType({key:_live_object(self._gate,site) for key,(site,_) in sites.items()})
        require(all(self._objects.values()),"invalid expected live identity")
        keywords={} if keywords is None else keywords
        require(set(keywords)<=set(sites),"keyword outside bound sites")
        for key,words in keywords.items():
            require(set(words)=={1,2,3} and all(type(k) is int and type(v) is str and v
                    and len(v.encode("cp950","strict"))<64 and "\0" not in v for k,v in words.items())
                    and len(set(words.values()))==3
                    and {p.script for p in catalogue().values() if p.site.key==key and p.keyword}=={SINK},
                    "invalid private keyword mapping")
        self._words=MappingProxyType({key:MappingProxyType(dict(words)) for key,words in keywords.items()})
        self._pending = None
        self._session = None
        self.one = self.one_token = self.two = self.two_token = None
        self.chain = self.chain_token = None
        self.seventeen = self.seventeen_token = None

    def clear(self):
        self._pending = self._session = self.one_token = self.two_token = self.chain_token = self.seventeen_token = None

    def _bound_site(self,pack,key):
        """Unique source and live occupant only. No visibility or range claim."""
        if (pack is not self._pack or pack.live_gate is not self._gate
                or getattr(pack,"quest_runtime_enabled",False) is not True
                or getattr(pack,"quest_exchange_transactions",None) is not self
                or key not in self._sites or not _live_key(self._gate,key)
                or not pack.source_present(key)):
            return None
        site,signature = self._sites[key]
        expected=self._objects[key]
        if _live_object(self._gate,site)!=expected:
            return None
        # A new/rebound actor or a second character on the same tile is
        # not the uniquely bound source participant.
        chars=tuple(o for o in self._gate.registry_provider().query(expected.position).objects
                    if o.kind==CHARACTER)
        if chars!=(expected,):
            return None
        row = pack.exchanges.get(key)
        try:
            if row is None or _row_signature(row,site) != signature:
                return None
        except (KeyError,TypeError,ValueError):
            return None
        return site

    def _live_site(self,pack,key,session,visible):
        if key not in visible:
            return None
        site=self._bound_site(pack,key)
        if site is None:
            return None
        if (not isinstance(session,LocalRuntimeSessionState) or session.contract_id != CONTRACT
                or session.world_profile != "recovered25"):
            return None
        pos = session.player_position
        if any(type(v) is not int for v in (pos.floor_id,pos.x,pos.y)) or pos.floor_id != site.floor:
            return None
        return site

    def _confirmed_site(self,pack,key,session,visible):
        site=self._live_site(pack,key,session,visible)
        pos=session.player_position if site is not None else None
        if site is None or max(abs(pos.x-site.x),abs(pos.y-site.y)) != 1:
            return None
        return site

    def ticket_position(self,pack,key,session,visible):
        """A directional exception for exactly four bound desks, never a radius."""
        site=self._live_site(pack,key,session,visible)
        if site is None or site.floor not in (1012,2012,3012,4012):
            return None
        record=ticket_issues().get(key)
        if record is None or record[1].site!=site:
            return None
        return record[0]

    def counter_position(self,pack,key,session,visible):
        if key not in mine_counters():
            return self.ticket_position(pack,key,session,visible)
        point,expected = mine_counters()[key]
        return point if self._live_site(pack,key,session,visible)==expected else None

    def _eligible(self,pack,key,session,visible,*,counter_facing=None):
        """Share the exact same checks with quotes, without touching a prompt."""
        desk = counter_facing is not None
        if desk:
            position=self.counter_position(pack,key,session,visible)
            if (position is None or position!=session.player_position
                    or type(counter_facing) is not tuple or counter_facing!=(1,0)
                    or any(type(k) is not int for k in counter_facing)):
                return (),None
            site=self._sites[key][0]
        else:
            site=self._confirmed_site(pack,key,session,visible)
        if site is None:
            return (),None
        return self._matching_inputs(key,site,session,desk=desk and key in ticket_issues())

    def _options(self,key,site):
        words=self._words.get(key,{})
        return tuple(p for p in catalogue().values()
                     if p.site.key==key and p.site==site and (not p.keyword or p.keyword in words))

    def _matching_inputs(self,key,site,session,*,desk=False):
        """Actor and ordered bag comparison only. This cannot issue a quote."""
        options=self._options(key,site)
        if not options:
            return (),None
        ids,reason=_actor_input(session,ticket_counter=desk)
        if ids is None:
            return (),reason
        if desk:
            issue=ticket_issues()[key][1]
            if ids==():
                return (issue,),None
            if issue.requested[0] in ids:
                return (),"已持有本村票，保留原票，不重复发放。"
        matches=tuple(p for p in options if p.ids==ids)
        if not matches:
            return (),_bag_mismatch(options)
        for i,n in enumerate(ids):
            want = self._views[n]
            actual = dict(session.player_state.inventory[InventorySlot(i)].view)
            # Accept the existing shop/courier unit-reference shapes or our
            # own identical shape only. Do not strip unknown stack/stat fields.
            # Python equality considers 1, 1.0 and True interchangeable.
            # Only an exact single-unit representation may authorize a debit.
            if (not all(type(actual.get(k)) is type(value) for k,value in want.items())
                    or not any(actual == dict(want,**{tag:True}) and actual.get(tag) is True
                               for tag in VIEW_KEYS)):
                return (),f"背包第 {i+1} 格未通过单件物品核对，已保留物品。"
        return matches,None

    def unavailable_reason(self,pack,key,session,visible,*,counter_facing=None) -> str | None:
        """Return a player-facing reason only at a verified interaction position.

        No reason means either a candidate exists (possibly requiring a
        keyword) or no supported site is available. Only open() may issue
        a quote. No original words, names or save contents enter this text.
        """
        return self._eligible(pack,key,session,visible,counter_facing=counter_facing)[1]

    def _quote(self,pack,key,session,visible,word,*,counter_facing=None):
        if type(word) is not int or word<0:
            return None
        options,_=self._eligible(pack,key,session,visible,counter_facing=counter_facing)
        p=next((candidate for candidate in options if candidate.keyword==word),None)
        if p is None:
            return None
        ids=p.ids
        names = tuple(self._views[n]["name"] for n in (*ids,*p.requested))
        outputs = tuple(json.dumps(dict(self._views[n],quest_exchange_reference_only=True),
                                   ensure_ascii=False,sort_keys=True,allow_nan=False) for n in p.requested)
        return Quote(p,revision(session),names,outputs)

    def needs_keyword(self,pack,key,session,visible):
        return any(self._quote(pack,key,session,visible,i) is not None for i in self._words.get(key,{}))

    def open(self,pack,key,session,visible,*,keyword=None,counter_facing=None):
        self.clear()
        word=0
        if keyword is not None:
            if type(keyword) is not str:
                return None
            word=next((i for i,v in self._words.get(key,{}).items() if v==keyword),None)
            if word is None:
                return None
        quote = self._quote(pack,key,session,visible,word,counter_facing=counter_facing)
        if quote is None:
            return None
        self._session = session
        self._pending = Prompt(quote,0)
        return self._pending

    def respond(self,pack,key,session,visible,prompt,reply,*,counter_facing=None):
        current,previous = self._pending,self._session
        self.clear()
        if current is None or prompt is not current or session is not previous or type(reply) is not int:
            return session,"stale"
        if self._quote(pack,key,session,visible,current.quote.plan.keyword,counter_facing=counter_facing) != current.quote:
            return session,"stale"
        if reply == 8:
            return session,"cancelled"
        if current.phase == 0:
            if reply != 4:
                return session,"invalid_reply"
            self._session = session
            self._pending = Prompt(current.quote,1)
            return session,self._pending
        if current.phase != 1 or reply != 1:
            return session,"invalid_reply"
        before = encode_local_runtime_session(session)
        quote = current.quote
        p = quote.plan
        state = clone_transaction_state(session.player_state)
        for i in p.removed:
            slot = InventorySlot(i)
            require(state.inventory[slot].template_id.value == p.ids[i],"changed debit slot")
            del state.inventory[slot]
        for i,n,view in zip(p.inserted,p.requested,quote.output_views,strict=True):
            slot = InventorySlot(i)
            require(slot not in state.inventory,"occupied credit slot")
            state.inventory[slot] = InventoryItem(slot,ItemTemplateId(n),json.loads(view))
        updated = replace(session,player_state=state)
        payload = encode_local_runtime_session(updated)
        restored = decode_local_runtime_session(payload,expected_contract_id=session.contract_id,
                                                expected_world_profile=session.world_profile)
        require(restored == updated and encode_local_runtime_session(session) == before
                and updated.world_flags == session.world_flags
                and updated.player_position == session.player_position
                and replace(state,inventory=session.player_state.inventory) == session.player_state,
                "unexpected transaction or codec effect")
        return updated,"settled"


def describe(prompt):
    """Keep the same ordered item identity in both confirmations and F6."""
    quote = prompt.quote
    plan = quote.plan
    count = len(plan.ids)
    if len(quote.names) != count + len(plan.requested):
        raise ValueError("incomplete item labels")

    def fmt(ids, names):
        # Only consecutive identical items with identical names may share
        # a count. Two different IDs can have the same display label.
        return "、".join(f"{name}（{n}）×{sum(1 for _ in entries)}"
                       for (n,name),entries in groupby(zip(ids,names,strict=True)))

    output = fmt(plan.requested,quote.names[count:])
    if not count:
        return (f"单机参考领票\n领取 {output}，放入背包第 1 格。\n"
                "无需交出物品，不收取石币。领票后不会自动传送。")
    inputs = fmt(plan.ids,quote.names[:count])
    return (f"本次会交出背包中全部 {count} 件物品。\n"
            f"按格位顺序交出  {inputs}\n获得  {output}\n"
            "单机参考交换不执行物品效果，石币、经验和任务进度保持不变。")
