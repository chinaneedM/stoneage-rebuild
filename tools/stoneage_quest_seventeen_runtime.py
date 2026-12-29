"""Source-bound event17 request after the accepted live 6/7/8 chain.

Only the original REQUEST item grant is admitted. The material gate is an
explicit read-only held action, including when synthetic materials are
present. No native callback, battle, material grant, payment, or warp.
"""
from dataclasses import dataclass,field,replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_chain_runtime as chain
from tools import stoneage_quest_exchange_runtime as exchange
from tools import stoneage_quest_two_runtime as shared
from tools import stoneage_character_npc_warp_reference as warp
from tools.stoneage_character_npc_world_census import indexed,read
from tools.stoneage_quest_two_items import _file
from tools.stoneage_singleplayer_domain import InventoryItem,InventorySlot,ItemTemplateId,MapPosition
from tools.stoneage_runtime_occupancy_registry import CHARACTER

require=exchange.require
KEY=("jaruga/event/event17.create",3)
ARG="jaruga/event/event17_4"
SITE=(20801,13,63,16208)
STAND=(20801,12,63)
GATE=("genout/20800npc.create",0)
GATE_ARG="genout/wpm_20807_11_37"
GATE_POINT=(20807,11,37)
GATE_STAND=(20807,10,37)
TARGET=(20807,13,35)
ITEM=2505
MATERIALS=(2457,2458,2459)
ITEM_PIN=(2088,24205,9,40,"43a514386ffa7f3c7c7888c1049fcd82788f8247eab54b922d8d852b5f14520f")
REQUEST_PIN="21579a44070b3cd89f0296c92587c1a510e0344367bdcd9fcf37cf44db35ac09"
CONDITION_PIN="078257c03e45cc1f7c8fe8f8b90c37d1e207d7bb2ac5265f108dae402c5b3640"

@dataclass(frozen=True,slots=True)
class Contact:
    site:exchange.Site
    signature:tuple
    actor:object
    pages:tuple=field(repr=False)

@dataclass(frozen=True,slots=True)
class Binding:
    chain:chain.Binding
    people:MappingProxyType
    item:MappingProxyType=field(repr=False)
    gate_site:exchange.Site
    gate_actor:object
    gate_signature:tuple=field(repr=False)


def stations():
    npc=read(exchange.NPC)
    pins={p:tuple(row[:2]) for p,*row in npc["source_files"]}
    rows=indexed(npc["create_rows"])
    catalogue=exchange.frozen_catalogue()
    row=rows[KEY]
    gate=rows[GATE]
    link,=[r for r in catalogue["source_creation_references"]
           if (r["create_source_path"],r["create_brace_ordinal"])==KEY]
    blocks=[r for r in catalogue["source_event_blocks"] if r["script_path"]==ARG]
    require(row[5:8]==[SITE[0],SITE[3],[*SITE[1:3],*SITE[1:3]]]
            and row[9:12]==[1,6,"changeevent"]
            and row[15]==[[ARG,"EXACT_SAME_NPC_SUBTREE_PATH",pins[ARG][1]]]
            and link["original_script_path"]==ARG and link["original_script_sha"]==pins[ARG][1]
            and link["create_source_sha"]==pins[KEY[0]][1]
            and len(blocks)==4 and all(b["source_file_sha"]==pins[ARG][1] and b["source_End_found"] for b in blocks)
            and [(b["script_block_ordinal"],b["event_number"],b["raw_type"]) for b in blocks]==
                [(0,17,"ACCEPT"),(1,17,"REQUEST"),(2,17,"MESSAGE"),(3,-1,"MESSAGE")]
            and blocks[1][chain.SECTION_HASH]==REQUEST_PIN
            and gate[5]==GATE_POINT[0] and gate[7]==[*GATE_POINT[1:],*GATE_POINT[1:]]
            and gate[9]==1 and gate[11]=="npcgen_warpman"
            and gate[15]==[[GATE_ARG,"EXACT_SAME_NPC_SUBTREE_PATH",pins[GATE_ARG][1]]],
            "different event17 source actors")
    return (exchange.Site(KEY,pins[KEY[0]][1],row[4],*SITE),row,blocks,
            exchange.Site(GATE,pins[GATE[0]][1],gate[4],*GATE_POINT,gate[6]),gate,pins)


def pages(raw,block):
    lines=raw.decode("cp950","strict").splitlines()
    start,anchor=block["source_eventno_line"]-1,block["source_type_line"]-1
    end=next((i for i in range(anchor+1,len(lines)) if lines[i].strip()=="EventEnd"),None)
    require(end is not None and lines[start]=="EventNo:17" and lines[anchor]=="TYPE:REQUEST"
            and sha256(("\n".join(lines[start:end+1])+"\n").encode()).hexdigest()==REQUEST_PIN
            and block["condition_expression_decoded_cp950_UTF8_sha256"]==CONDITION_PIN,
            "changed event17 request")
    fields={}
    for line in lines[start:end]:
        key,sep,value=line.partition(":")
        if sep:
            require(key not in fields,"duplicate event17 field")
            fields[key]=value
    require(sha256(fields["EVENT"].encode()).hexdigest()==CONDITION_PIN
            and fields["GetItem"]=="2505" and set(block["source_operations"])=={"EventNo","TYPE","EVENT","GetItem"}
            and not any(k in fields for k in ("DelItem","GetPet","DelStone","EndSetFlg")),
            "unexpected event17 effect")
    return tuple(shared._text(lines,next(i+1 for i in range(start,end) if lines[i].startswith(key+":")),key)
                 for key in ("RequestMsg","ThanksMsg"))


def item_view(setup,itemset):
    exchange.check_setup(_file(setup,"setup.cf"))
    rows,count=exchange.parse_items(_file(itemset,"data/itemset.txt"))
    line,_,body,cells=rows[ITEM]
    source,image,kind,level,pin=ITEM_PIN
    ix=exchange.INDEX
    nums={k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level") if cells[ix[k]].isdigit()}
    name=cells[ix["name"]].decode("cp950","strict").strip()
    require(len(rows)==count==13252 and line==source and len(cells)==94
            and sha256(body).hexdigest()==pin and nums==dict(id=ITEM,imagenumber=image,type=kind,level=level)
            and name and name.isprintable() and not any(cells[ix[k]] for k in ("initfunc","upinums","campile")),
            "different configured event17 item")
    return MappingProxyType(dict(name=name,image_alias=image,raw_type=kind,raw_level=level,source_row_sha256=pin))


def gate_signature(row,site):
    require(tuple(row["key"])==GATE and row["role"]=="WarpMan"
            and (row["floor"],row["x"],row["y"],row["graphic"])==(site.floor,site.x,site.y,site.graphic)
            and all(type(row[k]) is int for k in ("floor","x","y","graphic"))
            and all(row.get(k) is None for k in ("paid_return_site","level_route","multiplier_route"))
            and not row.get("wallet117_reference"),"unqualified material gate reference")
    return (GATE,*GATE_POINT,site.graphic,warp.warp_text(row))


def bind(pack,npc_dir,setup,itemset,chain_binding):
    if type(chain_binding) is not chain.Binding:
        return None
    site,row,blocks,gsite,grow,pins=stations()
    if KEY not in pack.exchanges or GATE not in pack.warps:
        return None
    actor,gactor=exchange._live_object(pack.live_gate,site),exchange._live_object(pack.live_gate,gsite)
    if actor is None or gactor is None:
        return None
    root=Path(npc_dir).resolve()
    for s,r,arg in ((site,row,ARG),(gsite,grow,GATE_ARG)):
        create=exchange._exact_file(exchange._child(root,s.key[0]),pins[s.key[0]])
        require(sha256(create[r[2]:r[3]]).hexdigest()==s.block_sha,"changed event17 CREATE")
    raw=exchange._exact_file(exchange._child(root,ARG),pins[ARG])
    gate=exchange._exact_file(exchange._child(root,GATE_ARG),pins[GATE_ARG])
    require(gate.splitlines()[:3]==[b"WARP:20807,13,35",b"FREE:ITEM=2457&ITEM=2458&ITEM=2459",b"MONEY:-1"],
            "changed material gate operands")
    sig=exchange._row_signature(pack.exchanges[KEY],site)
    require(sig[-1]==tuple((b["script_block_ordinal"]+1,b["raw_type"],b["source_type_line"]) for b in blocks),
            "changed event17 sections")
    contact=Contact(site,sig,actor,pages(raw,blocks[1]))
    return Binding(chain_binding,MappingProxyType({0:contact}),item_view(setup,itemset),
                   gsite,gactor,gate_signature(pack.warps[GATE],gsite))


def flag(home):
    return f"quest:17:{home}:active"


def marked(binding,home):
    v=binding.item
    _,image,kind,level,pin=ITEM_PIN
    require(type(home) is int and home in (3,4) and type(v["name"]) is str and v["name"] and v["name"].isprintable()
            and set(v)=={"name","image_alias","raw_type","raw_level","source_row_sha256"}
            and all(type(v[k]) is int and v[k]==n for k,n in (("image_alias",image),("raw_type",kind),("raw_level",level)))
            and v["source_row_sha256"]==pin,"invalid event17 descriptor")
    return dict(v,quest_seventeen_birth=home,quest_seventeen_item=ITEM)


def base_snapshot(binding,state):
    """Return only an exactly validated predecessor, never publish it."""
    if type(binding) is not Binding or type(state) is not exchange.LocalRuntimeSessionState:
        return None
    home=state.hometown_ordinal
    if type(home) is not int or home not in (3,4):
        return None
    if chain.stage(binding.chain,state)==7:
        return state
    if state.world_flags!=chain.progress_flags(home,7)|{flag(home)}:
        return None
    bag=state.player_state.inventory
    slot=InventorySlot(4)
    if (set(bag)!={InventorySlot(i) for i in range(5)} or slot not in bag
            or any(type(k) is not InventorySlot or type(k.value) is not int for k in bag)
            or not chain._unit(bag[slot],slot,ITEM,marked(binding,home))):
        return None
    reduced=replace(state,world_flags=state.world_flags-{flag(home)},
                    player_state=replace(state.player_state,inventory={k:v for k,v in bag.items() if k!=slot}))
    return reduced if chain.stage(binding.chain,reduced)==7 else None


def stage(binding,state):
    base=base_snapshot(binding,state)
    return None if base is None else "ready" if base is state else "active"


def request(binding,state):
    if stage(binding,state)!="ready" or state.player_position!=MapPosition(*STAND):
        return None
    before=exchange.encode_local_runtime_session(state)
    player=exchange.clone_transaction_state(state.player_state)
    slot=InventorySlot(4)
    require(slot not in player.inventory,"occupied event17 credit slot")
    player.inventory[slot]=InventoryItem(slot,ItemTemplateId(ITEM),marked(binding,state.hometown_ordinal))
    result=replace(state,player_state=player,world_flags=state.world_flags|{flag(state.hometown_ordinal)})
    require(stage(binding,result)=="active"
            and exchange.decode_local_runtime_session(exchange.encode_local_runtime_session(result))==result
            and exchange.encode_local_runtime_session(state)==before
            and base_snapshot(binding,result)==state,"event17 changed predecessor")
    return result


def missing_materials(state):
    # Report carried IDs only. No equipment, quantities, drops or pass authorization.
    ids={u.template_id.value for k,u in state.player_state.inventory.items()
         if type(k) is InventorySlot and type(k.value) is int and 0<=k.value<15
         and type(u) is InventoryItem and u.slot==k and type(u.template_id.value) is int}
    return tuple(n for n in MATERIALS if n not in ids)


def gate_status(state):
    missing=missing_materials(state)
    return ("缺少材料："+ "、".join(map(str,missing))+"。" if missing else "材料编号齐全，但取得方式和实际通行尚未验收。")+(
        "材料门尚未开放：不执行传送、费用、扣物或完成标记。")


def _binding(app):
    pack=app.npc_visuals
    rt=getattr(pack,"quest_exchange_transactions",None)
    b=getattr(rt,"seventeen",None)
    if (type(rt) is exchange.Runtime and type(b) is Binding and rt.chain is b.chain
            and rt.one is b.chain.one and rt._pack is pack and rt._gate is pack.live_gate
            and pack.quest_runtime_enabled is True):
        return pack,rt,b
    return pack,rt,None


def visit(app,key):
    if key!=KEY:
        return False
    from tools.stoneage_quest_two_dialog import show_seventeen
    from tools.stoneage_map_world_desktop import messagebox
    pack,rt,b=_binding(app)
    if b is None:
        return False
    state=app.session
    phase=stage(b,state)
    if phase is None:
        return False
    row=pack.exchanges.get(KEY)
    registry=app.facade.coordinator.occupancy_registry
    def current(s,turning=False):
        if rt.seventeen is not b or rt.chain is not b.chain:
            return None
        return shared.current_actor(app,pack,rt,b,s,0,row,registry,{0:(STAND,"e")},rt.seventeen,turning=turning)
    actor=current(state,True)
    if actor is None:
        return False
    rt.clear()
    if app.pose_key!="e" and not app._face_exchange_desk(state,key,"e"):
        return True
    before=exchange.revision(state)
    token=object()
    rt.seventeen_token=token
    def valid():
        try:
            return (rt.seventeen_token is token and app.session is state and exchange.revision(state)==before
                    and stage(b,state)==phase and current(state) is actor)
        except (AttributeError,KeyError,IndexError,TypeError,ValueError):
            return False
    def inspect():
        if valid():
            chain.one.reference.show_exchange(app.root,row)
    used=False
    def confirm():
        nonlocal used
        if used or not valid():
            return
        used=True
        if not messagebox.askyesno("17 号任务","确认接取并领取2505？",parent=app.root,default="no"):
            if rt.seventeen_token is token:
                rt.seventeen_token=None
            return
        if not valid():
            return
        try:
            result=request(b,state)
        except (AttributeError,KeyError,IndexError,TypeError,ValueError):
            result=None
        if result is None or not valid():
            return
        rt.seventeen_token=None
        app._show_quest_result(result)
        app.status.set(app._position_label()+" | 17号已接取，获得2505。请保存进度，继续至材料门。")
        def after():
            if app.session is result and current(result) is actor:
                chain.one.reference.show_exchange(app.root,row)
        show_seventeen(app.root,shared.Prompt("17 号任务 · 已接取",SITE[:3],b.people[0].pages[1],
                       "持有2505；前往20807（10,37）。缺料门不执行传送。"),reference=after,confirm=None)
    if not valid():
        return True
    prompt=shared.Prompt("17 号任务 · "+("可接取" if phase=="ready" else "进行中"),SITE[:3],
                         b.people[0].pages[0 if phase=="ready" else 1],
                         "保留原有物品及任务进度。接取后只领取2505；材料尚未取得。",
                         "接取" if phase=="ready" else None)
    show_seventeen(app.root,prompt,reference=inspect,confirm=confirm if phase=="ready" else None)
    return True


def gate_live(pack,rt,b,registry):
    row=pack.warps.get(GATE)
    if (row is None or registry is not rt._gate.registry_provider() or not pack.source_present(GATE)
            or exchange._live_object(rt._gate,b.gate_site)!=b.gate_actor
            or gate_signature(row,b.gate_site)!=b.gate_signature):
        return False
    return tuple(o for o in registry.query(b.gate_actor.position).objects if o.kind==CHARACTER)==(b.gate_actor,)


def visit_gate(app,key):
    if key!=GATE:
        return False
    from tools.stoneage_quest_two_dialog import show_seventeen
    pack,rt,b=_binding(app)
    state=app.session
    # No fallback to any effectful warp handler for the held event17 gate
    # while its task flag exists, even for a malformed or drifted bag.
    if type(state.hometown_ordinal) is not int or flag(state.hometown_ordinal) not in state.world_flags:
        return False
    if b is None:
        app.status.set(app._position_label()+" | 17号材料门资料未绑定，禁止执行。")
        return True
    rt.clear()
    registry=app.facade.coordinator.occupancy_registry
    def valid():
        try:
            return (app.ready and app.session is state and rt.seventeen is b and rt.chain is b.chain
                    and state.player_position==MapPosition(*GATE_STAND) and GATE in app.npc_visible_keys
                    and gate_live(pack,rt,b,registry) and
                    app.facade.coordinator.topology.active_warp_at(MapPosition(*GATE_POINT)) is None)
        except (AttributeError,KeyError,TypeError,ValueError):
            return False
    if not valid():
        app.status.set(app._position_label()+" | 17号材料门尚未开放，请到正确站位。")
        return True
    before=exchange.revision(state)
    def inspect():
        if valid() and exchange.revision(state)==before:
            warp.show_warp(app.root,pack.warps[GATE])
    show_seventeen(app.root,shared.Prompt("17 号任务 · 材料门",GATE_POINT,gate_status(state),
                  "仅供查阅。三种材料的真实取得及传送流程暂缓。"),reference=inspect,confirm=None)
    return True
