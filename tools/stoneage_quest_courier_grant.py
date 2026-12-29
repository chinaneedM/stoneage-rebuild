"""Explicit source-bound first-stage courier item grant.

The source AddItem operand and FREE predicate are admitted from exact private
scripts and original predicate evidence. The local item template insertion is
a modern reference, not native factory execution. Unknown init callbacks hold.
No new NPC, combat, teleport, source EXP, or unverified second-stage grant.
"""
from collections.abc import Mapping
from dataclasses import dataclass,replace
from hashlib import sha1,sha256
import json
from pathlib import Path
from tools.stoneage_quest_courier_runtime import revision,clone_transaction_state,delivery_progress,COURIER_WALLET_CAP,_unit_item
from tools.stoneage_singleplayer_domain import InventorySlot,InventoryItem,ItemTemplateId
from tools.stoneage_local_runtime_core import encode_local_runtime_session

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
RECEIPT="STONEAGE-QUEST-COURIER-GRANT-CONDITIONS-CI-20261225.json"
PINS={RECEIPT:"35c8c076efae12a048a041c4b1178bd8aeb31eea",
      "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json":"a088b61a3212f7049e7793f587123ffb29bebad7"}
IDS=frozenset((2622,2623,2624,2625))
EXPR="LV<10&TRANS=0&ITEM!=2622&ITEM!=2623&ITEM!=2624&ITEM!=2625"

def require(ok,why):
    if not ok:raise ValueError(why)

def pinned(root,name):
    raw=(Path(root)/name).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==PINS[name],"grant evidence identity")
    return json.loads(raw)

def source_contract(root=ROOT):
    proof=pinned(root,RECEIPT)
    require(proof["schema"]=="stoneage.quest.courier.grant-conditions.r1" and proof["run_id"]==51765175763 and proof["job_id"]==160029314733,"grant receipt")
    source=pinned(root,"STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json")
    indexed={tuple(x[:2]):x for x in source["create_rows"]}
    files={x[0]:x for x in source["source_files"]}
    rows={};held={}
    for grant in proof["result"]:
        item=grant["item"];path=grant["path"]
        require(item in IDS and grant["source_expression"]==EXPR and grant["source_additem"]==str(item),"grant literal")
        require(len(grant["cases"])==20 and len({x["label"] for x in grant["cases"]})==20 and
                all(x["boundary"]=="PREDICATE_RETURN" and x["passed"]==int(x["label"] in ("L1:T0:EMPTY","L9:T0:EMPTY")) for x in grant["cases"]),"grant predicate evidence")
        require(len(grant["create"])==2,"grant placements")
        for v in grant["create"]:
            key=tuple(v["key"]);src=indexed[key];x,y,x2,y2=v["rect"]
            require(key[0]=="genout/unsoya_1.create" and key not in rows and key not in held and
                    (x,y)==(x2,y2) and src[4]==v["block_sha256"] and src[5]==v["floor"] and
                    src[6]==v["graphic"] and src[7]==v["rect"] and
                    src[11]=="npcgen_warpman" and src[15]==[[path,"EXACT_SAME_NPC_SUBTREE_PATH",files[path][2]]],"grant source crosswalk")
            row=dict(key=key,floor=v["floor"],x=x,y=y,graphic=v["graphic"],role="WarpMan",item=item,
                     script=path,script_sha256=files[path][2],create_sha256=files[key[0]][2],block_sha256=src[4],byte_range=src[2:4])
            # Only these four existing odd-floor placements enter first-stage
            # runtime; other appearances remain untouched.
            (rows if v["floor"]%10==1 else held)[key]=row
    require(len(rows)==len(held)==4 and {v["item"] for v in rows.values()}==IDS,"grant extent")
    return rows,held

def bind(pack,npc_dir,itemset,root=ROOT):
    from tools.stoneage_preserved_item_shop_r44 import parse_items,EXPECTED,INDEX
    require(getattr(pack,"quest_runtime_enabled",False) and getattr(pack,"live_gate",None) is not None,"explicit live quest mode")
    rows,held=source_contract(root);rootdir=Path(npc_dir).resolve()
    def exact(ref,expected):
        path=(rootdir/ref).resolve();require(path.is_relative_to(rootdir) and path.is_file(),"private grant source missing")
        raw=path.read_bytes();require(sha256(raw).hexdigest()==expected,"private grant source SHA")
        return raw
    raw=Path(itemset).read_bytes()
    require((len(raw),sha256(raw).hexdigest())==EXPECTED["data/itemset.txt"],"original configured item table")
    items,_=parse_items(raw)
    out={}
    for key,row in rows.items():
        create=exact(key[0],row["create_sha256"]);a,b=row["byte_range"]
        require(sha256(create[a:b]).hexdigest()==row["block_sha256"],"private grant CREATE block")
        exact(row["script"],row["script_sha256"]).decode("cp950","strict")
        existing=pack.warps.get(key)
        require(existing is not None and all(existing.get(f)==row[f] for f in ("floor","x","y","graphic","role")) and
                existing.get("indexed") is True and not any(k in existing for k in ("paid_return_site","level_route","multiplier_route","wallet117_reference","held_simple_literal")),"grant existing read-only warp identity")
        require(not any(key in getattr(pack,g,{}) for g in ("texts","shops","exchanges","services","enemies","quest_references")),"grant existing interaction collision")
        sections=existing["sections"]
        require([v["marker"] for v in sections]==["NOFREE"]+["TALKEVENT"+str(n) for n in range(1,8)] and
                all(not v["targets"] and not v["source_has_money"] for v in sections) and set(sections[1]["fields"])=={"FREE","AddItem"},"grant source segments")
        require(row["item"] in items,"grant item table identity")
        original=items[row["item"]];cols=original[3]
        # An unexecuted native initialization callback may not be omitted.
        if cols[INDEX["initfunc"]].strip():
            view=None
        else:
            name=cols[INDEX["name"]].decode("cp950","strict").strip()
            require(name and all(cols[INDEX[k]].isdigit() for k in ("imagenumber","type","level")),"grant item view")
            view=dict(name=name,image_alias=int(cols[INDEX["imagenumber"]]),raw_type=int(cols[INDEX["type"]]),
                      raw_level=int(cols[INDEX["level"]]),source_row_sha256=sha256(original[2]).hexdigest(),
                      courier_reference_only=True)
        out[key]=dict(row,item_view=view)
    pack.quest_grants=out
    return dict(bound=len(out),qualified=sum(v["item_view"] is not None for v in out.values()),held=len(held))

@dataclass(frozen=True)
class GrantQuote:
    key:tuple
    item:int
    slot:int|None
    status:str
    revision:str
    item_view_json:str|None
    recipient_flag:str
    wallet_shortfall:int|None
    destination:tuple
    held_item:int|None
    wallet_above_cap:bool


def _recipient(pack, item):
    matches=[(key,dest,stage) for key,dest in getattr(pack,"quest_references",{}).items()
             for stage in dest["stages"] if stage["talkevent"]==4
             and stage["source_level_literal_range"]==[1,9]
             and stage.get("source_required_ITEM")==item]
    if len(matches)!=1:return None
    key,dest,stage=matches[0]
    if dest.get("key")!=key or any(type(dest.get(k)) is not int for k in ("floor","x","y")):
        return None
    return dest,stage


def destination_label(q):
    floor,x,y=q.destination
    return f"收件人位于地图 {floor}（{x}, {y}）"

def quote(pack,key,session,visible):
    key=tuple(key);row=getattr(pack,"quest_grants",{}).get(key)
    if not getattr(pack,"quest_runtime_enabled",False) or row is None or session.world_profile!="recovered25":return None
    p=session.player_position
    if key not in visible or not pack.source_present(key) or p.floor_id!=row["floor"] or max(abs(p.x-row["x"]),abs(p.y-row["y"]))!=1:return None
    s=session.player_state
    if s.character is None:return None
    f=s.character.fields;lv=f.get("level");trans=f.get("transmigrations")
    if type(lv) is not int or type(trans) is not int or f.get("dead",False) or f.get("battle_mode",0)!=0:return None
    if any(not isinstance(k,InventorySlot) or not isinstance(v,InventoryItem) or v.slot!=k or not 0<=k.value<15 for k,v in s.inventory.items()):return None
    slot=next((i for i in range(15) if InventorySlot(i) not in s.inventory),None)
    # Bind the displayed and granted fields to one immutable snapshot.
    view=row["item_view"]
    if view is not None and not isinstance(view,Mapping):return None
    try:
        snapshot=None if view is None else json.dumps(dict(view),sort_keys=True,ensure_ascii=False,allow_nan=False)
        # Reject lossy conversions such as non-string JSON object keys.
        if snapshot is not None and json.loads(snapshot)!=view:return None
    except (TypeError,ValueError,RecursionError):
        return None
    # The local receiver pays once per script/stage. An already settled
    # parcel would occupy the exclusive courier slot with no way to submit.
    # Join only the bound first stage by item, never by placement order.
    match=_recipient(pack,row["item"])
    if match is None:return None
    dest,stage=match
    held=[v for v in s.inventory.values() if v.template_id.value in IDS]
    held_item=None
    if len(held)==1 and _unit_item(pack,4,held[0].template_id.value,held[0]):
        held_item=held[0].template_id.value
    # A different issuer must never direct a player to the wrong recipient.
    # With ambiguous legacy inventory, show no destination.
    if held_item is not None and held_item!=row["item"]:
        match=_recipient(pack,held_item)
        if match is not None:
            dest,stage=match
        else:
            held_item=None
    destination=(dest["floor"],dest["x"],dest["y"])
    flag,progress=delivery_progress(dest,stage["talkevent"],session.world_flags)
    if progress in ("completed","invalid_flags"):held_item=None
    wallet=f.get("gold")
    shortfall=(max(0,wallet+stage["AddGold_literal"]-COURIER_WALLET_CAP)
               if type(wallet) is int and 0<=wallet<=COURIER_WALLET_CAP else None)
    from tools.stoneage_quest_in_progress import restriction
    if restriction(session):status="pending_handover"
    elif view is None:status="held_init"
    elif not 1<=lv<=9 or trans!=0:status="level_or_trans"
    elif held:status="already_holds_item"
    elif progress in ("completed","invalid_flags"):status=progress
    elif slot is None:status="full"
    else:status="available"
    return GrantQuote(key,row["item"],slot,status,revision(session),snapshot,flag,shortfall,
                      destination,held_item,type(wallet) is int and wallet>COURIER_WALLET_CAP)

def receive(pack,key,session,visible,*,confirmed,expected):
    q=quote(pack,key,session,visible)
    if not confirmed:return session,"cancelled"
    if q is None or q!=expected:return session,"stale_or_unavailable"
    if q.status!="available":return session,q.status
    state=clone_transaction_state(session.player_state)
    k=InventorySlot(q.slot)
    require(k not in state.inventory,"grant slot already occupied")
    view=json.loads(q.item_view_json)
    state.inventory[k]=InventoryItem(k,ItemTemplateId(q.item),view)
    updated=replace(session,player_state=state)
    encode_local_runtime_session(updated)
    return updated,"received"

def describe(pack,q):
    view={} if q.item_view_json is None else json.loads(q.item_view_json)
    name=view.get("name","物品 ID "+str(q.item))
    if q.status=="pending_handover":
        return "请先完成当前任务的信物交接。已保留原背包，不领取新人包裹。"
    statuses={"held_init":"原始物品初始化未验证","level_or_trans":"只允许1–9级、未转生",
              "already_holds_item":"已持有四种交接物品之一","full":"背包已满","available":"可以领取",
              "completed":"本线路已交付，单机模式不再发放","invalid_flags":"收件记录异常，暂停发放"}
    text=f"{name} · {statuses[q.status]}"
    if q.status=="available":
        text+="\n每条线路只交付一次。领取一件，不扣石币。"
    if q.status=="already_holds_item":
        if q.held_item is None:
            return "背包已有委托物品，无法确认唯一且未完成的收件地点。已保留物品，请核对背包及交付记录。"
        text=f"已持有委托物品 {q.held_item}，无需再次领取。"
    if q.status=="available" or (q.status=="already_holds_item" and q.held_item is not None):
        text+="\n"+destination_label(q)+"，请在相邻一格交谈。\n这里只标明收件位置，通行路线尚未验证。"
        if q.wallet_above_cap:
            text+="\n石币余额已超过委托上限，暂时无法交付。"
        elif q.wallet_shortfall is None:
            text+="\n无法核实石币余额，暂时无法交付。"
        elif q.wallet_shortfall:
            text+=f"\n交付前还需腾出 {q.wallet_shortfall} 石币的空间。"
    return text
