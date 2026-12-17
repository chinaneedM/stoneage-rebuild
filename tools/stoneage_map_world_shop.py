"""Source-qualified counter and bounded single-item purchase for recovered25.

Private inputs stay in memory. A verified four-member map bundle can show
numeric evidence without the item table. A present but invalid source is
never downgraded to that mode.
"""
from __future__ import annotations

from base64 import b64decode
from dataclasses import dataclass, field, replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from tools.stoneage_item_shop_model import buy_unit_price, ShopItem, sell_whitelisted, sell_unit_price, simulate_sale
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_preserved_item_shop_r44 import INDEX, arg_fields, inventory_tokens, parse_items
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject
from tools.stoneage_scene14_room_shop import IDS, MEMBERS, blocks
from tools.stoneage_singleplayer_domain import MapPosition, InventorySlot, PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state, decode_persistent_state
from tools.stoneage_rules01_shop_gate_reference import BoundedOrdinaryShopOffer

SHOP = MapPosition(1001, 17, 13)
SHOP_DIR = 6
DIRECTION = ((0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1))
# Existing baseline placement, not an additional occupant. 2614 is another counter.
COUNTER = LiveRuntimeObject("npc-placement:2613", CHARACTER, SHOP, True,
                            "recovered25:npc-placement:2613:overability:INHERITED_DEFAULT_OVERABLE")
ARG = "npc/genout/ss_1001_17_13"
CREATE = "npc/genout/shop_m.create"
TEMPLATE = "npc/genout/npcgen.template"
DAT = "client-map/1001.dat"
TABLE = "itemset.txt"
NUMERIC = (Path(__file__).resolve().parents[1] / "research/recovered" /
           "STONEAGE-INTEGRATION59-FOUR-VILLAGE-SHOP-120-ORIGINAL-NUMERIC-TW1-PIXEL-CROSSWALK-R1.json")
INDEX_PIN = (35056, "ea440c803b7f681847c16b56cf615571270f5f0b2f382b1e05d14b43d88b26d9")
PACK_PIN = (351231, "7684267ab528d13ceecb23a25632543ae839225607cbda702a32736e4c4d366a")
PNG_PIN = (3611, "b1ef1f5f0ba489197bc7c82518ff5e32cf8b5750207d283b3a7ecd618b6d3c0f")
RGBA_SHA = "8561be3f9b72366cf6a1f3219a8cf098b82c0ca427b1bef4697e16f0bd565112"
OFFSET = (-15, -70)
# Exact preserved allocator replay #920: physical 5..19 -> local carried 0..14.
CARRIED_SLOTS = 15
CAPACITY_RECEIPT = "recovered25:49717077491:153151318246:40-allocator-fixtures"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def wallet_cap(session):
    """Exact mixed25 formula; semantic correspondence from fixed descendant source.
    Bound the current reference model to explicitly recorded 0..5 trans counts.
    Unknown old character fields never receive an assumed zero.
    """
    character=session.player_state.character
    n=None if character is None else character.fields.get("transmigrations")
    if type(n) is not int or not 0<=n<=5:
        return None
    return 1_000_000+1_800_000*n


def distance(p, q):
    return max(abs(p.x - q.x), abs(p.y - q.y))


def shop_talk_position(p, npc=SHOP, npc_direction=SHOP_DIR):
    """Position only. Facing is checked separately when opening the counter."""
    if p.floor_id != npc.floor_id or type(npc_direction) is not int or not 0 <= npc_direction < 8:
        return None
    d = distance(p, npc)
    if d == 1:
        return "ADJACENT"
    dx, dy = DIRECTION[npc_direction]
    if d == 2 and (p.x, p.y) == (npc.x + 2*dx, npc.y + 2*dy):
        return "TWO_CELL_FACE_TO_FACE_POSITION"
    return None


@dataclass(frozen=True)
class SourceStockRow:
    item_id: int
    name: str | None = field(repr=False)
    raw_cost: int
    image_alias: int
    source_row_sha256: str
    raw_type: int | None = None
    raw_level: int | None = None
    raw_six: tuple[int, ...] = ()


@dataclass(frozen=True)
class ShopReference:
    name: str = field(repr=False)
    greeting: str = field(repr=False)
    stock: tuple[SourceStockRow, ...]
    buy_rate: float
    source: str
    image: Image.Image | None = field(default=None, compare=False, repr=False)
    normal_sell_rate: float | None = None
    sell_type: str | None = None
    first_weapon_inputs: tuple = field(default=(), repr=False)

    def visible(self, facade, session, rectangle):
        x1, y1, x2, y2 = rectangle
        return (session.world_profile == "recovered25" and
                session.player_position.floor_id == SHOP.floor_id and
                x1 <= SHOP.x <= x2 and y1 <= SHOP.y <= y2 and
                facade.reference_present(COUNTER.object_id, SHOP, expected=COUNTER))

    def rows_at(self, facade, session, rectangle, facing):
        """No screen-space inference, inventory mutation or currency reservation."""
        if not self.visible(facade, session, rectangle):
            return ()
        rule = shop_talk_position(session.player_position)
        if rule is None or (rule != "ADJACENT" and facing != DIRECTION[(SHOP_DIR + 4) % 8]):
            return ()
        return tuple((r.item_id, r.name, buy_unit_price(r.raw_cost, self.buy_rate))
                     for r in self.stock)

    def detail_at(self, facade, session, rectangle, facing, item_id):
        """Only a currently reachable offer can be inspected; no mutation."""
        if type(item_id) is not int or not any(
                i == item_id for i, _, _ in self.rows_at(facade, session, rectangle, facing)):
            return None
        return next((r for r in self.stock if r.item_id == item_id), None)

    def purchase_at(self, facade, session, rectangle, facing, item_id):
        """Single complete normal purchase, using only a named verified source row."""
        row = self.detail_at(facade, session, rectangle, facing, item_id)
        require(row is not None, "商店或选中商品已不可用")
        require(self.source in ("ITEMSET", "SCENE14") and row.name, "需载入原物品表")
        require(self.buy_rate == 1.0 and row.item_id in IDS, "不支持的商店报价")
        expected = next(r for r in _numeric_rows() if r.item_id == row.item_id)
        require(replace(row, name=None) == expected, "商品来源不一致")
        offer = BoundedOrdinaryShopOffer(
            source_profile="recovered25", evidence_role="LATER_RECOVERED",
            source_receipt=CAPACITY_RECEIPT+":"+row.source_row_sha256,
            offered_item_id=row.item_id, selected_item_id=item_id,
            item_view={"name":row.name, "image_alias":row.image_alias,
                       "source_row_sha256":row.source_row_sha256,
                       "raw_type":row.raw_type,"raw_level":row.raw_level,
                       "raw_six":list(row.raw_six)},
            base_cost=row.raw_cost, buy_rate=self.buy_rate, usable_slot_count=CARRIED_SLOTS)
        return facade.purchase_reference_offer(session, offer)

    def sale_quotes_at(self, facade, session, rectangle, facing):
        """Read-only quotes for owned instances of the verified 17 stock rows.
        No arbitrary item metadata, no quantity/stack inference, no gold mutation.
        A quote alone is not approval to sell; current state must be rechecked.
        """
        if (not self.rows_at(facade,session,rectangle,facing)
                or self.source not in ("ITEMSET","SCENE14")
                or self.normal_sell_rate!=0.2 or self.sell_type!="OFFENCE"):
            return ()
        verified={r.item_id:r for r in _numeric_rows()}
        offered={r.item_id:r for r in self.stock}
        quotes=[]
        for slot,item in sorted(session.player_state.inventory.items()):
            if not isinstance(slot,InventorySlot) or slot!=item.slot or not 0<=slot.value<CARRIED_SLOTS:
                continue
            row=offered.get(item.template_id.value)
            if row is None or not row.name or replace(row,name=None)!=verified.get(row.item_id):
                continue
            expected={"name":row.name,"image_alias":row.image_alias,
                      "source_row_sha256":row.source_row_sha256,"raw_type":row.raw_type,
                      "raw_level":row.raw_level,"raw_six":list(row.raw_six)}
            if dict(item.view)!=expected:
                continue
            template=ShopItem(row.item_id,row.raw_type,row.raw_cost)
            if sell_whitelisted(template,limit_item_types=(self.sell_type,)):
                quotes.append((slot.value,row.item_id,row.name,sell_unit_price(
                    row.raw_cost,normal_sell_rate=self.normal_sell_rate)))
        return tuple(quotes)

    def sell_at(self,facade,session,rectangle,facing,slot_index):
        """Source-bound normal sale of exactly one owned first-counter item.
        Clone before mutation; use existing model, no bank overflow or special sale.
        """
        require(type(slot_index) is int and 0<=slot_index<CARRIED_SLOTS,"无效背包位置")
        quote=next((q for q in self.sale_quotes_at(facade,session,rectangle,facing)
                    if q[0]==slot_index),None)
        require(quote is not None,"商品或商店已不可用")
        cap=wallet_cap(session)
        require(cap is not None,"转生次数未记录或超出当前验证范围")
        state=session.player_state
        gold=state.character.fields.get("gold")
        require(type(gold) is int and gold>=0,"随身石币状态不可用")
        # A preserved setup or old save may already exceed the verified cap.
        # Do not clamp or rewrite its balance; an ordinary sale must reject it.
        if gold>=cap:
            return session,"gold_cap"
        require(all(isinstance(s,InventorySlot) and s==v.slot and
                    0<=s.value<CARRIED_SLOTS for s,v in state.inventory.items()),
                "背包状态超出验证范围")
        row=next(r for r in self.stock if r.item_id==quote[1])
        result=simulate_sale(item=ShopItem(row.item_id,row.raw_type,row.raw_cost),
            sell_quantity=1,current_gold=gold,max_gold=cap,whitelisted=True,
            normal_sell_rate=self.normal_sell_rate)
        if not result["success"]:
            return session,result["reason"]
        require(result["item_instance_deleted"] and result["proceeds"]==quote[3],
                "出售结果与原报价不一致")
        copy=decode_persistent_state(encode_persistent_state(state))
        del copy.inventory[InventorySlot(slot_index)]
        copy.character=PlayerState({**copy.character.fields,"gold":result["gold_after"]})
        return replace(session,player_state=copy),"sold"


def stage_first_weapon_move(state, *, shop, bag_index, direction,
                            eligibility_check, recompute):
    """Detached transaction seam, deliberately NOT connected to the desktop.

    Only exact first-counter item 0 in the weapon place; no other equipped
    items, callbacks, or unsupported legacy slots. Eligibility and effective
    parameter calculation are separately supplied by a validated caller.
    Current callers are synthetic tests; no historical formula is inferred.
    """
    require(callable(recompute),"validated recompute required")
    return _stage_first_weapon_move(state,shop=shop,bag_index=bag_index,
                                    direction=direction,eligibility_check=eligibility_check,recompute=recompute)

def _stage_first_weapon_move(state, *, shop, bag_index, direction,
                             eligibility_check, recompute):
    from tools.stoneage_singleplayer_domain import EquippedItem, EquipmentSlot, InventoryItem
    require(type(bag_index) is int and 0<=bag_index<CARRIED_SLOTS,"invalid bag position")
    require(direction in ("equip","unequip"),"invalid weapon direction")
    require(state.character is not None,"missing character")
    require(shop.source in ("ITEMSET","SCENE14") and shop.first_weapon_inputs,
            "first weapon inputs unavailable")
    requirements,modifiers,callbacks=shop.first_weapon_inputs
    require(len(requirements)==5 and len(modifiers)==16 and len(callbacks)==4
            and all(type(v) is int for v in modifiers) and not any(callbacks),
            "first weapon effects outside staged scope")
    row=next((r for r in shop.stock if r.item_id==0),None)
    verified=next((r for r in _numeric_rows() if r.item_id==0),None)
    require(row is not None and row.name and replace(row,name=None)==verified
            and row.raw_type==1,"first weapon identity")
    expected={"name":row.name,"image_alias":row.image_alias,
              "source_row_sha256":row.source_row_sha256,"raw_type":row.raw_type,
              "raw_level":row.raw_level,"raw_six":list(row.raw_six)}
    def exact(item):
        return item.template_id.value==0 and dict(item.view)==expected
    require(all(isinstance(s,InventorySlot) and isinstance(v,InventoryItem)
                and s==v.slot and 0<=s.value<CARRIED_SLOTS
                for s,v in state.inventory.items()),"invalid carried state")
    weapon=EquipmentSlot(2)
    require(all(s==weapon and isinstance(v,EquippedItem) and s==v.slot and exact(v)
                for s,v in state.equipment.items()),"unsupported equipment state")
    slot=InventorySlot(bag_index)
    incoming=state.inventory.get(slot)
    outgoing=state.equipment.get(weapon)
    if direction=="equip":
        require(incoming is not None and exact(incoming),"unknown incoming weapon")
    else:
        require(outgoing is not None,"no equipped weapon")
        require(incoming is None or exact(incoming),"unsupported bag replacement")
    # Use a detached copy even for injected computations. A bad callback
    # cannot modify the original persistent state or silently rewrite the copy.
    staged=decode_persistent_state(encode_persistent_state(state))
    before=encode_persistent_state(staged)
    if incoming is not None:
        admitted=eligibility_check(staged,requirements)
        require(encode_persistent_state(staged)==before,"eligibility mutated state")
        if admitted is not True:
            return state,"ineligible"
    old=staged.equipment.pop(weapon,None)
    new=staged.inventory.pop(slot,None)
    if new is not None:
        staged.equipment[weapon]=EquippedItem(weapon,new.template_id,new.view)
    if old is not None:
        staged.inventory[slot]=InventoryItem(slot,old.template_id,old.view)
    if recompute is None:
        # Only the explicitly marked map reference wrapper may omit effects.
        return staged,"equipped" if new is not None else "unequipped"
    after_move=encode_persistent_state(staged)
    changes=recompute(staged,modifiers)
    require(encode_persistent_state(staged)==after_move,"recompute mutated state")
    require(type(changes) is dict and set(changes)=={"attack","defence","quick"}
            and all(type(v) is int for v in changes.values()),"invalid derived weapon fields")
    staged.character=PlayerState({**staged.character.fields,**changes})
    return staged,"equipped" if new is not None else "unequipped"


WEAPON_REFERENCE_FLAG = "reference:weapon-effects-unverified"

def reference_first_weapon_move(session, *, shop, bag_index, direction):
    """Explicit map-only movement prototype, not historical eligibility.
    
    Preserve character attributes verbatim; never fill unknown requirement
    fields, never present fabricated effective stats. The persistent marker
    distinguishes provisional equipped state from any later gameplay contract.
    """
    require(session.world_profile=="recovered25","unsupported reference world")
    state=session.player_state
    require(state.character is not None,"missing character")
    fields=state.character.fields
    require(not any(k in fields for k in ("attack","defence","quick")),
            "effective stats already recorded; reference movement unavailable")
    require(bool(state.equipment)==(WEAPON_REFERENCE_FLAG in session.world_flags),
            "unqualified existing equipment state")
    def reference_admission(_state,requirements):
        # Modern restricted preview admission, not the original full gate.
        level=fields.get("level")
        trans=fields.get("transmigrations")
        required=requirements[0]
        return (type(level) is int and level>=1 and type(trans) is int and trans==0
                and type(required) is int and 0<=required<=level
                and all(v is None for v in requirements[1:]))
    staged,reason=_stage_first_weapon_move(state,shop=shop,bag_index=bag_index,
                 direction=direction,eligibility_check=reference_admission,recompute=None)
    if staged is state:
        return session,reason
    flags=set(session.world_flags)
    if staged.equipment:
        flags.add(WEAPON_REFERENCE_FLAG)
    else:
        flags.discard(WEAPON_REFERENCE_FLAG)
    return replace(session,player_state=staged,world_flags=frozenset(flags)),reason


def stock_detail_text(row, buy_rate):
    """Source fields only; not live stats, eligibility or purchase execution."""
    def value(n):
        return str(n) if type(n) is int else "未记录"
    pairs = row.raw_six
    def pair(i):
        return f"{pairs[i]} / {pairs[i+1]}" if len(pairs) == 6 else "未记录"
    return "\n".join((row.name or "名称未载入", f"编号 {row.item_id}",
        f"参考单价 {buy_unit_price(row.raw_cost, buy_rate)}", f"源表类型 {value(row.raw_type)}",
        f"源表等级字段 {value(row.raw_level)}", f"攻击字段原值 {pair(0)}",
        f"防御字段原值 {pair(2)}", f"敏捷字段原值 {pair(4)}", "",
        "保存版2.5源表参考；不代表实际装备后属性或穿戴条件。"))


def _checked(raw, pin, label):
    require((len(raw), sha256(raw).hexdigest()) == pin, "shop source identity: " + label)
    return raw


def _read(path, pin, label, *, root=None):
    path = Path(path)
    if root is not None:
        require(path.resolve(strict=True).is_relative_to(root), "shop source outside local root")
    require(path.is_file(), "shop source must be a file")
    with path.open("rb") as stream:
        return _checked(stream.read(pin[0] + 1), pin, label)


def _private_pack(path):
    # Parse only data in the exact owner-local SCENE14 archive. Never run HTML.
    raw = _read(path, PACK_PIN, "SCENE14")
    with ZipFile(BytesIO(raw)) as z:
        table = _checked(z.read("originals/itemset.txt"), MEMBERS[TABLE], TABLE)
        page = z.read("stoneage-room-r14-shop-observer.html")
    data = page.split(b'<script id="evidence" type="application/json">', 1)[1].split(b"<", 1)[0]
    png = _checked(b64decode(json.loads(data)["npc_image"], validate=True), PNG_PIN, "counter image")
    with Image.open(BytesIO(png)) as im:
        require((im.format, im.mode, im.size) == ("PNG", "RGBA", (36, 79))
                and sha256(im.tobytes()).hexdigest() == RGBA_SHA, "shop image identity")
        return table, im.copy()


def _numeric_rows():
    report = json.loads(_read(NUMERIC, INDEX_PIN, "INTEGRATION59"))
    shops = [s for s in report["original_shop_records"]
             if s["floor_id"] == SHOP.floor_id and s["source_coordinate_raw"] == "17,13,17,13"]
    require(len(shops) == 1 and shops[0]["source_create_full_sha256"] == MEMBERS[CREATE][1]
            and shops[0]["original_argument_sha256"] == MEMBERS[ARG][1]
            and shops[0]["source_item_ids_in_order"] == IDS, "shop index binding")
    rows = report["original_item_numeric_row_records"]
    by_id = {r["id"]: r for r in rows}
    require(len(rows) == len(by_id) and set(IDS) <= by_id.keys(), "shop index missing or duplicate")
    return tuple(SourceStockRow(i, None, int(by_id[i]["raw_cost"]), by_id[i]["original_image_alias"],
                                by_id[i]["original_itemset_A_and_B_row_sha256"],
                                int(by_id[i]["raw_type"]), int(by_id[i]["raw_level"]),
                                tuple(by_id[i]["original_six_fields_col37_to42"])) for i in IDS)


def _text(raw):
    value = raw.decode("cp950", errors="strict")
    require(value.strip() and value == raw.decode("big5", errors="strict")
            and value.isprintable(), "unsupported shop display field")
    return value


def _with_names(stock, table):
    rows, total = parse_items(table)
    require(total == 13252, "original item table extent")
    result = []
    for row in stock:
        _, _, body, fields = rows[row.item_id]
        require(sha256(body).hexdigest() == row.source_row_sha256 and
                int(fields[INDEX["cost"]]) == row.raw_cost and
                int(fields[INDEX["imagenumber"]]) == row.image_alias, "shop row identity")
        if row.raw_type is not None or row.raw_level is not None or row.raw_six:
            require(int(fields[INDEX["type"]]) == row.raw_type and
                    int(fields[INDEX["level"]]) == row.raw_level and
                    tuple(int(v) for v in fields[37:43]) == row.raw_six,
                    "shop detail row identity")
        result.append(replace(row, name=_text(fields[INDEX["name"]])))
    return tuple(result)


def first_weapon_source_inputs(stock, table):
    """Private row projection only; blanks stay unknown, callbacks not executed."""
    row=next((r for r in stock if r.item_id==0),None)
    require(row is not None and row.raw_type==1,"first weapon type identity")
    rows,total=parse_items(table)
    require(total==13252,"first weapon table extent")
    _,_,body,fields=rows[0]
    require(sha256(body).hexdigest()==row.source_row_sha256,
            "first weapon row identity")
    return project_weapon_inputs(fields)

def project_weapon_inputs(fields):
    """Return raw numeric inputs and callback presence, not effective stats."""
    def number(name):
        raw=fields[INDEX[name]].strip()
        if not raw:
            return None
        try:
            return int(raw)
        except ValueError:
            return None
    requirements=tuple(number(k) for k in ("level","nestr","nedex","netra","neprof"))
    modifiers=tuple(number(k+"_raw_"+suffix)
                    for k in ("attack","defence","quick","hp","mp","luck","charm","avoid")
                    for suffix in ("a","b"))
    callbacks=tuple(bool(fields[INDEX[k]].strip())
                    for k in ("initfunc","attachfunc","detachfunc","usefunc"))
    return requirements,modifiers,callbacks

def first_weapon_input_receipt(shop):
    """No source values or original callback strings leave the private reader."""
    if not shop.first_weapon_inputs:
        return {"first_weapon_input_row_verified":False,
                "first_weapon_full_eligibility_verified":False}
    requirements,modifiers,callbacks=shop.first_weapon_inputs
    return {"first_weapon_input_row_verified":True,
            "first_weapon_requirement_fields_present":sum(v is not None for v in requirements),
            "first_weapon_modifier_fields_present":sum(v is not None for v in modifiers),
            "first_weapon_callback_presence":list(callbacks),
            "first_weapon_full_eligibility_verified":False,
            "first_weapon_effective_stats_verified":False}

def load_first_shop(npc_dir, client_dat_dir, *, private_pack=None):
    root = Path(npc_dir).resolve(strict=True)
    dat = Path(client_dat_dir).resolve(strict=True)
    matches = [p for p in dat.rglob("*") if p.is_file() and p.name.lower() == "1001.dat"]
    require(len(matches) == 1, "shop client DAT not unique")
    _read(matches[0], MEMBERS[DAT], DAT, root=dat)

    def member(key):
        return _read(root / key.removeprefix("npc/"), MEMBERS[key], key, root=root)

    creates = blocks(member(CREATE), b"NPCCREATE")
    expected = {"floorid": b"1001", "borncorner": b"17,13,17,13", "dir": b"6",
                "graphicname": b"16017", "createnum": b"1", "time": b"0",
                "enemy": b"npcgen_shop|file:genout/ss_1001_17_13"}
    selected = [b["fields"] for b in creates if expected.items() <= b["fields"].items()]
    templates = blocks(member(TEMPLATE), b"NPCTEMPLATE")
    functions = [b["fields"]["functionset"] for b in templates
                 if b["fields"].get("templatename") == b"npcgen_shop"]
    require(len(selected) == 1 and functions == [b"ItemShop"], "shop placement/template")
    fields = arg_fields(member(ARG))
    require(inventory_tokens(fields["itemlist"]) == [[i, i] for i in IDS] and len(IDS) == 17,
            "original stock order")
    require(fields["buy_rate"] == b"1.0" and fields["special_item"] == b"", "shop rate profile")
    stock = _numeric_rows()
    table_path = root.parent / TABLE
    table = image = None
    source = "INDEX_ONLY"
    if table_path.exists() or table_path.is_symlink():
        table = _read(table_path, MEMBERS[TABLE], TABLE, root=root.parent)
        source = "ITEMSET"
    if private_pack is not None:
        table, image = _private_pack(private_pack)
        source = "SCENE14"
    if table is not None:
        stock = _with_names(stock, table)
    return ShopReference(_text(selected[0]["name"]), _text(fields["main_msg"]),
                         stock, float(fields["buy_rate"]), source, image,
                         normal_sell_rate=(0.2 if fields.get("sell_rate")==b"0.2" and
                            fields.get("special_item")==b"" and fields.get("limititemno")==b"" else None),
                         sell_type=("OFFENCE" if fields.get("limititemtype")==b"OFFENCE" else None),
                         first_weapon_inputs=first_weapon_source_inputs(stock,table) if table is not None else ())
