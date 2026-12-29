"""Playable modern event1→6 (held reward)→7→8 chain, exact source scope.

The existing isolated combined reference is the only entry. No original
callback, pet creation, item init function, money, battle, player file or
map change is performed here. Original text is read from pinned private
files at binding time; receipts and portable code contain no private text.
"""
from dataclasses import dataclass, field, replace
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_exchange_runtime as exchange
from tools import stoneage_quest_one_runtime as one
from tools import stoneage_quest_two_runtime as shared
from tools.stoneage_character_npc_world_census import indexed, read
from tools.stoneage_quest_two_items import _file
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,ItemTemplateId,MapPosition

require=exchange.require
SIX="jaruga/event/event06n.create"
SEVEN="jaruga/event/event07n.create"
# (CREATE, ordinal, argument, source floor/x/y/graphic, direction)
PEOPLE=(
    (SIX,0,"jaruga/event/event06_1",(20401,12,13,16203),4),
    (SIX,1,"jaruga/event/event06_2",(4000,71,97,16018),4),
    (SEVEN,0,"jaruga/event/event07_1",(20401,14,10,100252),4),
    (SEVEN,1,"jaruga/event/event07_3",(20404,44,13,100252),0),
    (SEVEN,2,"jaruga/event/event07_2",(20406,36,34,100250),6),
)
# Exact original row, image, type, level, SHA256. Each unit is display-only.
ITEM_ROWS=MappingProxyType({
    2414:(1997,24130,16,0,"4618977dbec344a77f7a307dc996d2f1774bef4967b0c345910d5f0fd498eb96"),
    2424:(2007,24173,16,0,"ab095d6e4f3835c3e91a7e5988b01f90aaa31bd76c56dfbc7e297da54830d1f9"),
    2425:(2008,24222,16,0,"614fbcc5c9013232acc91e0dc5bd355be281021a5b15d5adc41c19c7f96c3461"),
    2426:(2009,24222,16,0,"9d3c27556101f20777f3f91c33a0a71d64c470855f91a8d9d2206aa4ac9a41e1"),
    1206:(1207,22068,8,0,"3a9adcb491bc2b801dd005bee688f9bbe46cafcf3df14ff317bff0168912d595"),
})
# Exact sequence of seven source transactions. The last source phase has no
# pet reward or end6; event7 can use both carried 2414 without consuming them.
@dataclass(frozen=True, slots=True)
class Step:
    person: int
    ordinal: int
    event: int
    kind: str
    stand: tuple
    pose: str
    condition: str
    give: tuple=()
    take: tuple=()
    end: bool=False

STEPS=(
    Step(0,2,6,"REQUEST",(20401,12,14),"q","LV>0"),
    Step(1,0,6,"ACCEPT",(4000,71,98),"q","NOWEV=6&ITEM!=2414",(2414,2414)),
    Step(2,1,7,"REQUEST",(20401,13,11),"Up","LV>0&ITEM=2414",(2425,)),
    Step(3,0,7,"ACCEPT",(20404,43,14),"Up","NOWEV=7&ITEM=2414&ITEM=2425&ITEM!=2424",(2424,)),
    Step(4,0,7,"ACCEPT",(20406,35,33),"Right","NOWEV=7&ITEM=2414&ITEM=2424&ITEM=2425",(),(2424,2425),True),
    Step(4,1,8,"REQUEST",(20406,35,33),"Right","LV>0&ENDEV=7&ITEM=2414",(2426,)),
    Step(2,0,8,"ACCEPT",(20401,14,11),"q","NOWEV=8&ITEM=2414&ITEM=2426",(1206,),(2426,),True),
)
EXTRA_ITEMS=((),(),(2414,2414),(2414,2414,2425),(2414,2414,2425,2424),
             (2414,2414),(2414,2414,2426),(2414,2414,1206))
NOW=((),(6,),(6,),(6,7),(6,7),(6,),(6,8),(6,))
END=((),(),(),(),(),(7,),(7,),(7,8))
STATUS=("6号可接取","6号待领物","6号发宠暂缓，7号可接取","7号待中途领物",
        "7号待交付","7号已完成，8号可接取","8号待交付","7、8号已完成；6号发宠暂缓")
# Same confirmed read-only source location as #1507.
HELD=(0,0,(20401,12,14),"q")
SECTION_HASH="source_section_decoded_cp950_normalized_UTF8_sha256"

@dataclass(frozen=True, slots=True)
class Contact:
    site: exchange.Site
    signature: tuple
    actor: object
    pages: MappingProxyType=field(repr=False)

@dataclass(frozen=True, slots=True)
class Binding:
    one: one.Binding
    people: MappingProxyType
    items: MappingProxyType=field(repr=False)


def stations():
    catalogue=exchange.frozen_catalogue()
    data=read(exchange.NPC)
    actors=indexed(data["create_rows"])
    pins={p:tuple(row[:2]) for p,*row in data["source_files"]}
    out={}
    for n,(create,ordinal,arg,point,direction) in enumerate(PEOPLE):
        key=(create,ordinal)
        row=actors[key]
        floor,x,y,graphic=point
        link,=[a for a in catalogue["source_creation_references"]
               if (a["create_source_path"],a["create_brace_ordinal"])==key]
        blocks=[a for a in catalogue["source_event_blocks"] if a["script_path"]==arg]
        require(row[5:8]==[floor,graphic,[x,y,x,y]] and row[9:12]==[1,direction,"changeevent"]
                and link["create_source_sha"]==pins[create][1]
                and link["floorid"]==floor and link["graphic_alias_numeric"]==graphic
                and link["original_script_path"]==arg and link["original_script_sha"]==pins[arg][1]
                and row[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",pins[arg][1]]]
                and blocks and all(a["source_file_sha"]==pins[arg][1] and a["source_End_found"] for a in blocks)
                and [a["script_block_ordinal"] for a in blocks]==list(range(len(blocks))),
                "different chain source actor")
        out[n]=(exchange.Site(key,pins[create][1],row[4],floor,x,y,graphic),row,blocks,pins)
    return out


def _numbers(value):
    if value is None:
        return ()
    out=[]
    for token in value.split(","):
        parts=token.split("*")
        require(len(parts) in (1,2) and all(s.isascii() and s.isdigit() for s in parts),
                "unsupported source item operand")
        n=int(parts[0])
        count=int(parts[1]) if len(parts)==2 else 1
        require(n in ITEM_ROWS and 1<=count<=2,"different source chain item operand")
        out.extend([n]*count)
    return tuple(out)


def _pages(raw,block,step=None):
    lines=raw.decode("cp950","strict").splitlines()
    start=block["source_eventno_line"]-1
    anchor=block["source_type_line"]-1
    end=next((i for i in range(anchor+1,len(lines)) if lines[i].strip()=="EventEnd"),None)
    require(end is not None and lines[start].strip()==f"EventNo:{block['event_number']}"
            and lines[anchor].strip()==f"TYPE:{block['raw_type']}"
            and sha256(("\n".join(lines[start:end+1])+"\n").encode()).hexdigest()==block[SECTION_HASH],
            "different original chain section")
    fields={}
    for i in range(start,end):
        key,sep,value=lines[i].partition(":")
        if not sep:
            continue
        require(key not in fields,"duplicate chain field")
        fields[key]=value
    if step is None:
        require(block["raw_type"]=="ACCEPT" and block["event_number"]==6
                and block["script_block_ordinal"]==0 and fields["EVENT"]=="NOWEV=6&ITEM=2414*2"
                and fields.get("GetPet")=="44","different held pet branch")
        # Only the offer page, no actionable control.
        keys=("AcceptMsg",)
    else:
        require(block["raw_type"]==step.kind and block["event_number"]==step.event
                and block["script_block_ordinal"]==step.ordinal
                and fields["EVENT"]==step.condition
                and _numbers(fields.get("GetItem"))==step.give
                and sorted(_numbers(fields.get("DelItem")))==sorted(step.take)
                and fields.get("EndSetFlg")== (str(step.event) if step.end else None)
                and "GetPet" not in fields and "DelStone" not in fields,
                "changed chain transaction operands")
        keys=("RequestMsg" if step.kind=="REQUEST" else "AcceptMsg","ThanksMsg")
    result=[]
    for key in keys:
        matches=[i+1 for i in range(start,end) if lines[i].startswith(key+":")]
        require(len(matches)==1,"different original chain message shape")
        result.append(shared._text(lines,matches[0],key))
    return tuple(result)


def views(setup,itemset):
    exchange.check_setup(_file(setup,"setup.cf"))
    items,count=exchange.parse_items(_file(itemset,"data/itemset.txt"))
    require(len(items)==count==13252,"different configured chain item count")
    out={}
    for n,(line,image,kind,level,pin) in ITEM_ROWS.items():
        actual,_,body,cells=items[n]
        ix=exchange.INDEX
        name=cells[ix["name"]].decode("cp950","strict").strip()
        nums={k:int(cells[ix[k]]) for k in ("id","imagenumber","type","level")
              if cells[ix[k]].isdigit()}
        require(actual==line and len(cells)==94 and sha256(body).hexdigest()==pin
                and nums==dict(id=n,imagenumber=image,type=kind,level=level)
                and not any(cells[ix[k]] for k in ("initfunc","upinums","campile"))
                and name and name.isprintable(),"different configured chain item")
        out[n]=MappingProxyType(dict(name=name,image_alias=image,raw_type=kind,raw_level=level,
                                    source_row_sha256=pin))
    return MappingProxyType(out)


def bind(pack,npc_dir,setup,itemset,one_binding):
    if type(one_binding) is not one.Binding:
        return None
    stations_map=stations()
    if any(s.key not in pack.exchanges or exchange._live_object(pack.live_gate,s) is None
           for s,*_ in stations_map.values()):
        return None
    root=Path(npc_dir).resolve()
    people={}
    for number,(site,row,blocks,pins) in stations_map.items():
        create=exchange._exact_file(exchange._child(root,site.key[0]),pins[site.key[0]])
        arg=PEOPLE[number][2]
        raw=exchange._exact_file(exchange._child(root,arg),pins[arg])
        signature=exchange._row_signature(pack.exchanges[site.key],site)
        expected=tuple((b["script_block_ordinal"]+1,b["raw_type"],b["source_type_line"]) for b in blocks)
        require(signature[-1]==expected and sha256(create[row[2]:row[3]]).hexdigest()==site.block_sha,
                "different exact chain binding")
        pages={s.ordinal:_pages(raw,blocks[s.ordinal],s) for s in STEPS if s.person==number}
        if number==0:
            pages[0]=_pages(raw,blocks[0])
        people[number]=Contact(site,signature,exchange._live_object(pack.live_gate,site),MappingProxyType(pages))
    return Binding(one_binding,MappingProxyType(people),views(setup,itemset))


def progress_flags(home,index):
    require(type(home) is int and home in (3,4) and type(index) is int and 0<=index<=len(STEPS),
            "invalid chain progress")
    return one._flag(home,"completed")|frozenset(
        f"quest:{n}:{home}:{kind}" for kind,ids in (("active",NOW[index]),("completed",END[index])) for n in ids)


def marked(binding,home,n):
    require(type(binding) is Binding and type(home) is int and home in (3,4) and type(n) is int
            and n in ITEM_ROWS,"invalid marked chain unit")
    v=binding.items[n]
    _,image,kind,level,pin=ITEM_ROWS[n]
    require(set(v)=={"name","image_alias","raw_type","raw_level","source_row_sha256"}
            and type(v["name"]) is str and v["name"] and v["name"].isprintable()
            and all(type(v[k]) is int and v[k]==expected for k,expected in
                    (("image_alias",image),("raw_type",kind),("raw_level",level)))
            and v["source_row_sha256"]==pin,"changed chain item descriptor")
    return dict(v,quest_chain_birth=home,quest_chain_item=n)


def _unit(unit,slot,n,view):
    return (type(unit) is InventoryItem and type(unit.slot) is InventorySlot
            and type(unit.slot.value) is int and unit.slot==slot and type(unit.template_id) is ItemTemplateId
            and type(unit.template_id.value) is int and unit.template_id.value==n
            and dict(unit.view)==view and all(type(unit.view[k]) is type(v) for k,v in view.items()))


def stage(binding,state):
    if type(binding) is not Binding or type(state) is not exchange.LocalRuntimeSessionState:
        return None
    home=state.hometown_ordinal
    if type(home) is not int or home not in (3,4):
        return None
    bag=state.player_state.inventory
    zero=InventorySlot(0)
    if zero not in bag or any(type(k) is not InventorySlot or type(k.value) is not int for k in bag):
        return None
    reduced=replace(state,world_flags=one._flag(home,"completed"),
                    player_state=replace(state.player_state,inventory={zero:bag[zero]}))
    if one.stage(binding.one,reduced)!="completed":
        return None
    for index,ids in enumerate(EXTRA_ITEMS):
        if state.world_flags!=progress_flags(home,index) or set(bag)!={InventorySlot(i) for i in range(1+len(ids))}:
            continue
        if all(_unit(bag[InventorySlot(i)],InventorySlot(i),n,marked(binding,home,n))
               for i,n in enumerate(ids,1)):
            return index
    return None


def transition(binding,state,index):
    if type(index) is not int or not 0<=index<len(STEPS) or stage(binding,state)!=index:
        return None
    step=STEPS[index]
    if state.player_position!=MapPosition(*step.stand):
        return None
    original=exchange.encode_local_runtime_session(state)
    player=exchange.clone_transaction_state(state.player_state)
    home=state.hometown_ordinal
    # These are measured exact slot deltas, not generic ID deletion.
    if index==4:
        del player.inventory[InventorySlot(3)]
        del player.inventory[InventorySlot(4)]
    elif index==6:
        del player.inventory[InventorySlot(3)]
    for n in step.give:
        slot=InventorySlot(len(player.inventory))
        require(slot not in player.inventory,"occupied chain credit slot")
        player.inventory[slot]=InventoryItem(slot,ItemTemplateId(n),marked(binding,home,n))
    result=replace(state,player_state=player,world_flags=progress_flags(home,index+1))
    require(stage(binding,result)==index+1
            and exchange.decode_local_runtime_session(exchange.encode_local_runtime_session(result))==result
            and exchange.encode_local_runtime_session(state)==original
            and replace(result,world_flags=state.world_flags,
                        player_state=replace(player,inventory=state.player_state.inventory))==state,
            "incomplete chain successor")
    return result


def _point(site):
    return site.floor,site.x,site.y


def hint(index):
    if index==len(STEPS):
        return "7、8号已完成，保留1206及两件2414。6号发宠尚未开放，不扣物、不置完成。"
    s=STEPS[index]
    f,x,y=s.stand
    return f"下一步：到地图 {f}（{x},{y}）点击相邻任务人物。"+(
        "6号发宠尚未开放，可保留两件2414继续7、8号。 " if index>=2 else "")+"保留本次物品和开局余额。"


def _current(app,pack,rt,binding,state,number,row,registry,stand,pose,*,turning=False):
    if rt.one is not binding.one:
        return None
    return shared.current_actor(app,pack,rt,binding,state,number,row,registry,
                                {number:(stand,pose)},rt.chain,turning=turning)


def visit(app,key):
    from tools.stoneage_map_world_desktop import messagebox
    from tools.stoneage_quest_two_dialog import show_chain
    pack,state=app.npc_visuals,app.session
    rt=getattr(pack,"quest_exchange_transactions",None)
    binding=getattr(rt,"chain",None)
    if type(rt) is not exchange.Runtime or type(binding) is not Binding or type(key) is not tuple:
        return False
    matches=[n for n,c in binding.people.items() if c.site.key==key]
    if not matches:
        return False
    require(len(matches)==1,"ambiguous chain actor")
    number=matches[0]
    index=stage(binding,state)
    if index is None:
        return False
    step=STEPS[index] if index<len(STEPS) else None
    held=number==0 and index>=2
    pending=step is not None and step.person==number
    if not pending and not held:
        # If this is the immediately preceding actor, show the exact last
        # receipt, never offer a duplicate or a cancellation.
        if index==0 or STEPS[index-1].person!=number:
            return False
        last=STEPS[index-1]
        stand,pose=last.stand,last.pose
        mode="receipt"
        pages=binding.people[number].pages[last.ordinal]
    elif held:
        _,ordinal,stand,pose=HELD
        pages=binding.people[number].pages[ordinal]
        mode="held"
    else:
        stand,pose=step.stand,step.pose
        pages=binding.people[number].pages[step.ordinal]
        mode="request" if step.kind=="REQUEST" else "accept"
    if state.player_position!=MapPosition(*stand):
        app.status.set(app._position_label()+f" | 请到地图 {stand[0]}（{stand[1]},{stand[2]}）交谈。")
        return False
    contact=binding.people[number]
    row=pack.exchanges.get(key)
    registry=app.facade.coordinator.occupancy_registry

    def actor_for(current,turning=False):
        return _current(app,pack,rt,binding,current,number,row,registry,stand,pose,turning=turning)

    actor=actor_for(state,True)
    if actor is None:
        return False
    rt.clear()
    before=exchange.revision(state)
    if app.pose_key!=pose and not app._face_exchange_desk(state,key,pose):
        return True

    def stale():
        app.status.set(app._position_label()+" | 任务条件已变化，请重新交谈。")

    def display(page):
        token=object()
        rt.chain_token=token
        final=(mode=="accept" and page==1)
        action=("接取" if mode=="request" else ("领取" if step.give and not step.end else "交付")
                if final else "同意" if mode=="accept" else None)
        body=pages[-1] if mode=="receipt" else pages[page]
        title=f"{step.event if pending else 6 if held else STEPS[index-1].event} 号任务"
        note=("宠物奖励尚未开放。保留两件2414及进行标记；此窗口不执行服务。"+hint(index)
              if mode=="held" else hint(index) if mode=="receipt" else
              "确认后只执行已核实的单机任务事务；关闭窗口不会提交尚未确认的交付。")
        prompt=shared.Prompt(title,_point(contact.site),body,note,action)

        def valid():
            try:
                return (rt.chain_token is token and app.session is state and exchange.revision(state)==before
                        and stage(binding,state)==index and actor_for(state) is actor)
            except (AttributeError,KeyError,IndexError,TypeError,ValueError):
                return False

        def inspect():
            if valid():
                one.reference.show_exchange(app.root,row)

        used=False
        def choose():
            nonlocal used
            if used or not valid():
                stale()
                return
            used=True
            if page==0:
                ok=messagebox.askyesno(prompt.title,prompt.hint+"\n\n确认"+prompt.action+"？",
                                       parent=app.root,default="no")
                if not ok:
                    if rt.chain_token is token:
                        rt.chain_token=None
                    return
            if not valid():
                stale()
                return
            if mode=="accept" and page==0:
                display(1)
                return
            try:
                successor=transition(binding,state,index)
            except (AttributeError,KeyError,IndexError,TypeError,ValueError):
                successor=None
            if successor is None or not valid():
                stale()
                return
            rt.chain_token=None
            app._show_quest_result(successor)
            app.status.set(app._position_label()+" | "+STATUS[index+1]+"。"+hint(index+1)+" 请保存进度。")
            if mode=="request":
                receipt=shared.Prompt(prompt.title+" · 已接取",prompt.site,pages[1],hint(index+1))
                def reference_after():
                    if app.session is successor and actor_for(successor) is actor:
                        one.reference.show_exchange(app.root,row)
                show_chain(app.root,receipt,reference=reference_after,confirm=None)
        if not valid():
            stale()
            return
        show_chain(app.root,prompt,reference=inspect,confirm=choose if action else None)
    display(0)
    return True
