"""Tk input/presentation adapter over one canonical local game session."""
from __future__ import annotations
from dataclasses import dataclass
from time import monotonic
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from PIL import ImageTk
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_classic_ui import load_classic_ui
from tools.stoneage_map_world_shop import (
    SHOP, OFFSET, SHOP_DIR, DIRECTION, shop_talk_position, stock_detail_text, wallet_cap,
    reference_first_weapon_move, WEAPON_REFERENCE_FLAG,
)
from tools.stoneage_village_npc_reference import load_npc_preview, NPC_PREVIEW_GRAPHIC, NPC_PREVIEW_OFFSET
from tools.stoneage_player_creation_model import INTERNAL_PER_DISPLAY_STAT, INTERNAL_PER_ELEMENT_POINT

from tools.stoneage_quest_in_progress import protect as protect_handover

# Screen directions for the existing (x+y)*32, (y-x)*24 projection.
DIRECTIONS = {
    "Up": (1,-1), "Down": (-1,1), "Left": (-1,-1), "Right": (1,1),
    "q": (0,-1), "e": (1,0), "z": (-1,0), "c": (0,1),
}
# Same canonical save codec and directory. R1 remains a read-only source.
LEGACY_SAVE_KEY = "map-world-reference-r1"
SAVE_KEY = "world-reference-r2"

# CN 2.0 official operation guide, archived 2001-12-04. The guide
# establishes menu names in prose, not TW1.0 pixel geometry.
CLASSIC_MENU_LABELS = ("地图", "状况", "宠物", "道具", "邮件", "相簿", "系统")


def _name(fields):
    value = fields.get("name")
    if not isinstance(value, str):
        return "未命名"
    return " ".join(value.split())[:18] or "未命名"


def session_summary(session):
    """Only the current world snapshot supplies roster and inventory counts."""
    state = session.player_state
    fields = state.character.fields if state.character is not None else {}
    name = _name(fields)[:14]
    slot = state.default_pet_slot
    selected = "" if slot is None else f"（默认第 {slot.value + 1} 栏）"
    return f"{name}  |  持有宠物 {len(state.pets)}{selected}  |  物品 {len(state.inventory)} 格"


def session_details(session):
    """Read a single accepted world snapshot without looking up external IDs."""
    def number(fields, key):
        value = fields.get(key)
        return str(value) if type(value) is int else "未记录"

    player = session.player_state
    fields = player.character.fields if player.character is not None else {}
    pos = session.player_position
    lines = [
        f"{_name(fields)}    等级 {number(fields, 'level')}    经验 {number(fields, 'exp')}",
        f"MP {number(fields, 'mp')} / {number(fields, 'max_mp')}",
        f"出生地 {session.hometown_ordinal}    地图 {pos.floor_id}    ({pos.x}, {pos.y})",
        f"随身物品占用 {len(player.inventory)} 格",
        "",
        "本局持有宠物",
    ]
    if not player.pets:
        lines.append("当前角色尚未持有宠物")
    for slot, pet in sorted(player.pets.items()):
        selected = "（默认）" if slot == player.default_pet_slot else ""
        lines.append(f"第 {slot.value + 1} 栏{selected}    {_name(pet.state)}")
        lines.append(f"    等级 {number(pet.state, 'level')}    已记录技能 {len(pet.skills)} 项")
    return "\n".join(lines)


def stone_amount(session):
    character = session.player_state.character
    gold = character.fields.get("gold") if character is not None else None
    return str(gold) if type(gold) is int and gold >= 0 else "未记录"


def inventory_reference_text(session):
    """Read only the accepted live snapshot, never assume missing fields or capacity."""
    state=session.player_state
    amount=stone_amount(session)
    lines=[f"石币 {amount}",f"已占用物品栏 {len(state.inventory)} 格",""]
    for slot,item in sorted(state.inventory.items(),key=lambda pair:pair[0].value):
        name=item.view.get("name")
        label=" ".join(name.split()) if isinstance(name,str) else ""
        identity=f"ID {item.template_id.value}"
        lines.append(f"第 {slot.value+1} 格  {label+'  ' if label else ''}{identity}")
    if not state.inventory:
        lines.append("当前角色尚未持有道具")
    lines.append("")
    lines.append("装备栏 · 五位置参考")
    from tools.stoneage_singleplayer_domain import EquipmentSlot
    labels=("头部","身体","武器","饰品一","饰品二")
    for i,label in enumerate(labels):
        item=state.equipment.get(EquipmentSlot(i))
        if item is None:
            lines.append(label+"  空")
        else:
            name=item.view.get("name")
            display=" ".join(name.split()) if isinstance(name,str) else ""
            lines.append(f"{label}  {display+'  ' if display else ''}ID {item.template_id.value}")
    lines.append("")
    if WEAPON_REFERENCE_FLAG in session.world_flags:
        lines.append("武器为参考穿戴；原始穿戴条件与属性重算未验证，不用于战斗。")
    else:
        lines.append("原始穿戴、卸下及属性重算尚未开放；仅支持限定武器位置参考操作。")
    return "\n".join(lines)


def status_reference_fields(session):
    """Read-only values from the existing character state; never derive missing stats.

    Scale known creation-model fields only. Fractional or absent values stay
    blank rather than guessing the original client's rounding/display policy.
    """
    character=session.player_state.character
    fields=character.fields if character is not None else {}
    def known(key,scale=1):
        value=fields.get(key)
        return str(value//scale) if type(value) is int and value>=0 and value%scale==0 else ""
    mp,max_mp=known("mp"),known("max_mp")
    values={"name":_name(fields)[:9] if isinstance(fields.get("name"),str) else "",
            "level":known("level"),"exp":known("exp"),
            "mp":mp+"/"+max_mp if mp and max_mp else mp,
            "charm":known("charm")}
    for key in ("vital","strength","toughness","dexterity"):
        values[key]=known(key,INTERNAL_PER_DISPLAY_STAT)
    for key in ("earth","water","fire","wind"):
        values[key]=known(key,INTERNAL_PER_ELEMENT_POINT)
    return values


@dataclass(frozen=True)
class _PendingMove:
    """One position-only walk whose destination has not yet been displayed."""
    previous: LocalRuntimeSessionState
    previous_pose: tuple[str, int]
    was_dirty: bool
    destination_pose: tuple[str, int]


class MapWorldDesktop:
    def __init__(self, root, facade, viewport, *, radius=8, size=(960,640), classic_ui=None, npc_references=(), npc_preview=None, shop=None, paid_return=None, allow_legacy=True, npc_visuals=None):
        if not isinstance(facade,LocalApplicationFacade):
            raise TypeError("canonical application facade required")
        self.root=root
        self.facade=facade
        self.viewport=viewport
        self.npc_visuals=npc_visuals
        self.npc_visible_keys=set()
        self._npc_animation_timer=None
        self._npc_animation_started=0.0
        self.npc_references=tuple(npc_references)
        if getattr(npc_visuals,"reused_village_references",()):
            from tools.stoneage_character_npc_position_gap import suppress_reused_village_references
            self.npc_references=suppress_reused_village_references(self.npc_references,npc_visuals)
        self.npc_photo=(ImageTk.PhotoImage(load_npc_preview(npc_preview),master=root)
                        if npc_preview is not None else None)
        self.shop = shop
        self.paid_return=paid_return
        self.allow_legacy=bool(allow_legacy)
        self.shop_photo = (ImageTk.PhotoImage(shop.image, master=root)
                           if shop is not None and shop.image is not None else None)
        self.shop_panel = self.shop_table = self.shop_detail_button = self.shop_buy_button = self.shop_balance = self.shop_sale_quote_button = None
        self.radius=radius
        self.size=size
        self.session=None
        self.pose_key="Down"
        self.pose_index=0
        self.photo=None
        self.frame_receipt=None
        self.dirty=False
        self.ready=False
        self.revision=None
        self._pending_move=None
        self._switching=False
        self.summary=tk.StringVar(value="")
        self.root.title("石器时代 · 原版参考世界 R2")
        toolbar=ttk.Frame(root)
        toolbar.pack(fill="x",padx=8,pady=6)
        ttk.Label(toolbar,text="单机参考控制 · 出生地编号").pack(side="left")
        self.hometown=ttk.Combobox(toolbar,values=("1","2","3","4"),width=4,state="readonly")
        self.hometown.set("1")
        self.hometown.pack(side="left",padx=4)
        ttk.Button(toolbar,text="新游戏",command=self.new).pack(side="left",padx=3)
        ttk.Button(toolbar,text="继续游戏",command=self.resume).pack(side="left",padx=3)
        self.legacy_button=ttk.Button(toolbar,text="读取旧地图档",command=self.load_legacy)
        self.journal_button = None
        self._journal_open = False
        if not self.allow_legacy:
            self.legacy_button.configure(state="disabled")
        if not self.allow_legacy and getattr(npc_visuals, "quest_runtime_enabled", False):
            # Use the vacant legacy slot only for an isolated quest session.
            self.journal_button = ttk.Button(toolbar, text="任务记录  F6", state="disabled",
                                             command=self.show_journal)
            self.journal_button.pack(side="left", padx=3)
            root.bind("<F6>", self.show_journal)
        else:
            self.legacy_button.pack(side="left",padx=3)
        self.save_button=ttk.Button(toolbar,text="存档",command=self.save,state="disabled")
        self.save_button.pack(side="left",padx=3)
        ttk.Label(toolbar,textvariable=self.summary).pack(side="right",padx=6)
        ttk.Label(root,text="方向键按画面方向移动；Q E Z C 斜向移动｜人物为原图候选预览（未认证原生动作）；未载入素材则显示位置标记").pack(fill="x",padx=8)
        self.canvas=tk.Canvas(root,width=size[0],height=size[1],bg="#11232a",highlightthickness=0)
        self.canvas.pack(padx=8,pady=4)
        # A tag binding belongs to the canvas, not a frame. Rebinding on each
        # step leaks a Tcl command for every visible reference on every move.
        self.canvas.tag_bind("shop_counter", "<Button-1>", self._open_shop)
        for i, npc in enumerate(self.npc_references):
            self.canvas.tag_bind(f"npc_reference_{i}", "<Button-1>",
                                 lambda _event, n=npc: self._talk_npc(n))
        if self.npc_visuals is not None:
            from tools.stoneage_character_npc_text_reference import reference_tag
            for key in self.npc_visuals.texts:
                self.canvas.tag_bind(reference_tag(key),"<Button-1>",
                                     lambda _event,k=key:self._talk_original_visual(k))
            if getattr(self.npc_visuals,"shops",{}):
                from tools.stoneage_character_npc_shop_reference import shop_tag
                for key in self.npc_visuals.shops:
                    self.canvas.tag_bind(shop_tag(key),"<Button-1>",
                                         lambda _event,k=key:self._open_original_shop(k))
            if getattr(self.npc_visuals,"exchanges",{}):
                from tools.stoneage_character_npc_exchange_reference import exchange_tag
                for key in self.npc_visuals.exchanges:
                    self.canvas.tag_bind(exchange_tag(key),"<Button-1>",
                                         lambda _event,k=key:self._open_original_exchange(k))
            if getattr(self.npc_visuals,"warps",{}):
                from tools.stoneage_character_npc_warp_reference import warp_tag
                for key in self.npc_visuals.warps:
                    self.canvas.tag_bind(warp_tag(key),"<Button-1>",
                                         lambda _event,k=key:self._open_original_warp(k))
            if getattr(self.npc_visuals,"services",{}):
                from tools.stoneage_character_npc_service_reference import service_tag
                for key in self.npc_visuals.services:
                    self.canvas.tag_bind(service_tag(key),"<Button-1>",
                                         lambda _event,k=key:self._open_original_service(k))
            if getattr(self.npc_visuals,"enemies",{}):
                from tools.stoneage_character_npc_unified_reference import enemy_tag
                for key in self.npc_visuals.enemies:
                    self.canvas.tag_bind(enemy_tag(key),"<Button-1>",
                                         lambda _event,k=key:self._open_original_enemy(k))
            if getattr(self.npc_visuals,"quest_references",{}):
                from tools.stoneage_quest_courier_reference import tag
                for key in self.npc_visuals.quest_references:
                    self.canvas.tag_bind(tag(key),"<Button-1>",lambda _event,k=key:self._open_quest_courier_reference(k))
        self.recovery=ttk.Frame(self.canvas)
        self.retry_button=ttk.Button(self.recovery,text="重试画面",command=self._recover)
        self.back_button=ttk.Button(self.recovery,text="退回上一步",
                                    command=lambda: self._recover(back=True))
        self.retry_button.pack(side="left",padx=3)
        self.back_button.pack(side="left",padx=3)
        self.status=tk.StringVar(value="请选择新游戏或继续游戏")
        ttk.Label(root,textvariable=self.status,wraplength=size[0]).pack(fill="x",padx=8,pady=4)
        self.controls=ttk.Frame(root)
        self.controls.pack(pady=4)
        self.priority_button=ttk.Button(self.controls,text="传送对话 · 参考",command=self._priority_dialogue,state="disabled")
        self.paid_return_button=ttk.Button(self.controls,text="返回 · 300石币（参考）",command=self._paid_return_dialogue,state="disabled")
        self.move_buttons=[]
        for key,label in (("Left","←"),("Up","↑"),("Down","↓"),("Right","→"),("q","↖"),("e","↗"),("z","↙"),("c","↘")):
            button=ttk.Button(self.controls,text=label,width=4,command=lambda k=key:self.move(k),state="disabled")
            button.pack(side="left",padx=2)
            self.move_buttons.append(button)
            root.bind("<KeyPress-"+key+">",lambda event,k=key:self.keypress(k))
        # A source-bounded classic menu scaffold. Native skins/geometry and
        # module actions other than the current status and map views remain unresolved.
        self.details=tk.StringVar(value="")
        self.menu_area=ttk.Frame(root)
        self.menu_area.pack(fill="x",padx=8,pady=(0,4))
        self.classic_menu=ttk.Frame(self.menu_area)
        self.classic_buttons={}
        # Hold PhotoImage references for the entire desktop lifetime.
        self.classic_art={}
        if classic_ui is not None:
            self.classic_art={n:ImageTk.PhotoImage(image,master=root)
                              for n,image in load_classic_ui(classic_ui).items()}
        for i,label in enumerate(CLASSIC_MENU_LABELS):
            options={"text":label,"state":"disabled","width":7}
            if label=="状况":
                options["command"]=self.toggle_details
            elif label=="地图":
                options["command"]=self.toggle_map
            elif label=="道具":
                options["command"]=self.show_inventory
            if self.classic_art:
                # Native-size contiguous strip: six 92px buttons plus one 88px.
                # Only the current reference callbacks and gates are used.
                options.pop("width")
                button=tk.Button(self.classic_menu,**options,
                    image=self.classic_art[9250+2*i],borderwidth=0,
                    highlightthickness=0,padx=0,pady=0,relief="flat")
                button.pack(side="left")
            else:
                button=ttk.Button(self.classic_menu,**options)
                button.pack(side="left",padx=2)
            self.classic_buttons[label]=button
        self.details_button=self.classic_buttons["状况"]
        self.map_button=self.classic_buttons["地图"]
        self.inventory_button=self.classic_buttons["道具"]
        self.menu_reveal=ttk.Button(self.menu_area,text="底部菜单 · 原版操作参考",command=self._show_classic_menu)
        self.menu_reveal.bind("<Enter>",lambda _event:self._show_classic_menu())
        # Reserve the same height when collapsed to avoid shifting the world.
        self.classic_menu.pack(anchor="center")
        self.menu_area.update_idletasks()
        self.menu_area.configure(height=max(self.classic_menu.winfo_reqheight(),self.menu_reveal.winfo_reqheight()))
        self.menu_area.pack_propagate(False)
        self._hide_classic_menu()
        self.status_art=9192 in self.classic_art and size[0]>=700 and size[1]>=390
        self.panel=ttk.Frame(self.canvas,padding=4 if self.status_art else 12,
                             relief="solid",borderwidth=1)
        self.details_grid=None
        if self.status_art:
            self.details_grid=tk.Canvas(self.panel,width=272,height=360,
                                        highlightthickness=0,borderwidth=0)
            self.details_grid.pack(side="left")
            side=ttk.Frame(self.panel,padding=8)
            side.pack(side="left",anchor="n")
            ttk.Label(side,text="单机会话参考 · 未知属性留空").pack(anchor="w")
            ttk.Label(side,textvariable=self.details,justify="left",wraplength=360).pack(anchor="w")
        else:
            ttk.Label(self.panel,textvariable=self.details,justify="left",wraplength=360).pack(anchor="w")
        self.map_open=False
        self.map_info=tk.StringVar(value="")
        # 9200 is an actual Taiwan 1.0 MAP bitmap. Its inner drawing region
        # and dynamic overlay are a bounded reference, not a recovered native
        # minimap algorithm. Small canvases and old packages retain the fallback.
        self.map_art=9200 in self.classic_art and size[0]>=260 and size[1]>=252
        if self.map_art:
            self.map_panel=ttk.Frame(self.canvas,padding=0,borderwidth=0)
            self.map_grid=tk.Canvas(self.map_panel,width=248,height=240,
                                    highlightthickness=0,borderwidth=0)
            self.map_grid.pack()
        else:
            self.map_panel=ttk.Frame(self.canvas,padding=4,relief="solid",borderwidth=1)
            ttk.Label(self.map_panel,text="局部地图 · 坐标参考").pack()
            self.map_grid=tk.Canvas(self.map_panel,width=100,height=76,bg="#27382e",highlightthickness=0)
            self.map_grid.pack()
            ttk.Label(self.map_panel,textvariable=self.map_info,justify="left").pack()
        root.bind("<Escape>",lambda _event:self._close_classic_menu())
        root.protocol("WM_DELETE_WINDOW",self.close)

    def show_journal(self, _event=None):
        if (self.journal_button is None or self._journal_open or not self.ready
                or self.session is None or self.root.grab_current() is not None):
            return "break"
        from tools.stoneage_quest_courier_journal import entries
        from tools.stoneage_quest_journal_desktop import JournalDialog
        rows = entries(self.npc_visuals, self.session)
        if not rows:
            self.status.set("暂时无法核对委托资料，进度没有改变。")
            return "break"
        self._journal_open = True
        try:
            from tools.stoneage_quest_exchange_guide import entries as exchange_entries
            guide = exchange_entries(self.npc_visuals, self.session)
            from tools.stoneage_quest_one_journal import entry as one_entry
            from tools.stoneage_quest_two_journal import entry as two_entry
            one = one_entry(self.npc_visuals, self.session)
            two = two_entry(self.npc_visuals, self.session)
            from tools.stoneage_quest_chain_journal import entry as chain_entry
            chain = chain_entry(self.npc_visuals,self.session)
            options = {} if chain is None else {"chain":chain}
            if chain is not None and chain.phase>0:
                one=None  # event1 is known completed and summarized in the chain.
            JournalDialog(self.root, rows, dirty=self.dirty, exchanges=guide, one=one, two=two, **options).show()
        finally:
            self._journal_open = False
            self.canvas.focus_set()
        return "break"

    def show_inventory(self):
        self._hide_shop()
        if not self.ready or self.session is None:
            return
        previous=self.session
        text=inventory_reference_text(previous)
        if self.shop is None or not self.shop.first_weapon_inputs or not (
                any(i.template_id.value==0 for i in previous.player_state.inventory.values())
                or WEAPON_REFERENCE_FLAG in previous.world_flags):
            messagebox.showinfo("道具 · 随身物品参考",text,parent=self.root)
            self.canvas.focus_set()
            return
        decision=messagebox.askyesnocancel("道具 · 武器位置参考",
            text+"\n\n仅测试第一件武器的位置移动，未验证完整穿戴条件，不改变人物属性。"
            "\n是：穿戴／替换；否：卸下；取消：退出。",parent=self.root,default="cancel")
        if decision is None or self.session is not previous or not self.ready:
            return
        slot=simpledialog.askinteger("背包格号","输入背包格号（1–15）。",
                                     minvalue=1,maxvalue=15,parent=self.root)
        if slot is None or self.session is not previous or not self.ready:
            return
        try:
            updated,reason=reference_first_weapon_move(previous,shop=self.shop,bag_index=slot-1,
                                     direction="equip" if decision else "unequip")
        except (ValueError,TypeError) as exc:
            self.status.set(self._position_label()+" | 武器参考操作未完成："+str(exc))
            return
        if updated is previous:
            self.status.set(self._position_label()+" | 武器参考操作未通过条件")
            return
        self.session=updated
        self.dirty=True
        self.summary.set(session_summary(updated))
        if self.details.get():
            self.details.set(session_details(updated))
            self._refresh_details_art()
        self.status.set(self._position_label()+" | 武器位置参考已更新（属性未变，尚未存档）")
        self.canvas.focus_set()

    def _show_classic_menu(self):
        self.menu_reveal.pack_forget()
        self.classic_menu.pack(anchor="center")

    def _hide_classic_menu(self):
        self.classic_menu.pack_forget()
        self.menu_reveal.pack(fill="x")

    def _close_classic_menu(self):
        self._hide_shop()
        self._hide_map()
        self._hide_details()
        self._hide_classic_menu()
        self.canvas.focus_set()

    def _hide_details(self):
        self.panel.place_forget()
        self.details.set("")
        if self.details_grid is not None:
            self.details_grid.delete("all")
        self.details_button.configure(text="状况")

    def _refresh_details_art(self):
        if self.details_grid is None or not self.details.get() or self.session is None:
            return
        grid=self.details_grid
        grid.delete("all")
        grid.create_image(0,0,anchor="nw",image=self.classic_art[9192],
                          tags=("source_status_frame",))
        # Coordinates follow visible blank fields in the source bitmap;
        # exact native text renderer, placement, and rounding remain open.
        positions={"name":(70,56),"level":(82,79),"exp":(105,101),
                   "mp":(105,163),"charm":(80,247),
                   "vital":(99,297),"strength":(220,297),
                   "toughness":(99,318),"dexterity":(220,318),
                   "earth":(217,184),"water":(217,205),
                   "fire":(217,225),"wind":(217,246)}
        for key,value in status_reference_fields(self.session).items():
            if value:
                x,y=positions[key]
                # Native field widths are narrow. Keep exact long values in
                # the existing session text for level/experience/MP; do not
                # write outside source fields or silently round.
                if len(value)>12:
                    continue
                grid.create_text(x,y,text=value,fill="#fff6c9",
                                 font=("TkDefaultFont",-11),
                                 tags=("reference_value","status_"+key))

    def toggle_details(self):
        self._hide_shop()
        if not self.ready or self.session is None:
            return
        if self.details.get():
            self._hide_details()
        else:
            self._hide_map()
            self.details.set(session_details(self.session))
            self._refresh_details_art()
            self.panel.place(relx=1, x=-12, y=12, anchor="ne")
            self.details_button.configure(text="收起状况")
        self.canvas.focus_set()

    def _hide_map(self):
        self.map_panel.place_forget()
        self.map_open=False
        self.map_info.set("")
        self.map_grid.delete("all")
        self.map_button.configure(text="地图")

    def toggle_map(self):
        self._hide_shop()
        if not self.ready or self.session is None:
            return
        if self.map_open:
            self._hide_map()
        else:
            self._hide_details()
            self.map_open=True
            self._refresh_map()
            self.map_panel.place(relx=1,x=-6,y=6,anchor="ne")
            self.map_button.configure(text="收起地图")
        self.canvas.focus_set()

    def _refresh_map(self):
        if not self.map_open:
            return
        # Draw only the already admitted request rectangle. No second map
        # read, full-floor coverage, passability, or original minimap claim.
        p=self.session.player_position
        x1,y1,x2,y2=self.frame_receipt["local_reference_rectangle"]
        w,h=x2-x1+1,y2-y1+1
        self.map_grid.delete("all")
        heading=f"地图 {p.floor_id}  ({p.x}, {p.y})"
        extent=f"局部 {w} × {h} 格"
        self.map_info.set(heading+"\n"+extent)
        if self.map_art:
            self.map_grid.create_image(0,0,anchor="nw",image=self.classic_art[9200],
                                       tags=("source_map_frame",))
            # Fit the accepted rectangular region into the visible stone
            # diamond. Use the world's screen orientation, but do not claim
            # historical scale, collision, unexplored cells or whole-floor art.
            def project(u,v):
                return 124+90*(u+v-1),117+42*(v-u)
            for i in range(w+1):
                self.map_grid.create_line(*project(i/w,0),*project(i/w,1),
                                          fill="#40463f",tags=("reference_grid",))
            for j in range(h+1):
                self.map_grid.create_line(*project(0,j/h),*project(1,j/h),
                                          fill="#40463f",tags=("reference_grid",))
            u,v=(p.x-x1)/w,(p.y-y1)/h
            corners=(project(u,v),project(u+1/w,v),project(u+1/w,v+1/h),project(u,v+1/h))
            self.map_grid.create_polygon(*(value for point in corners for value in point),
                                         fill="#f3d477",outline="#342716",tags=("player",))
            self.map_grid.create_text(124,35,text=heading,fill="white",tags=("map_caption",))
            self.map_grid.create_text(124,221,text=extent+" · 坐标参考",fill="white",
                                      tags=("map_caption",))
        else:
            scale=min(94/w,70/h)
            ox,oy=(100-w*scale)/2,(76-h*scale)/2
            for i in range(w+1):
                x=ox+i*scale
                self.map_grid.create_line(x,oy,x,oy+h*scale,fill="#637868")
            for j in range(h+1):
                y=oy+j*scale
                self.map_grid.create_line(ox,y,ox+w*scale,y,fill="#637868")
            x=ox+(p.x-x1)*scale
            y=oy+(p.y-y1)*scale
            self.map_grid.create_rectangle(x,y,x+scale,y+scale,fill="#f3d477",outline="",tags=("player",))

    def keypress(self,key):
        # Never let typing in a control trigger game movement.
        if self.root.focus_get() is self.hometown:
            return None
        self.move(key)
        return "break"

    def _stop_npc_animation(self):
        timer=getattr(self,"_npc_animation_timer",None)
        if timer is not None:
            self.root.after_cancel(timer)
            self._npc_animation_timer=None

    def _start_npc_animation(self):
        self._stop_npc_animation()
        pack=getattr(self,"npc_visuals",None)
        if pack is not None and getattr(pack,"animation_items",None):
            self._npc_animation_started=monotonic()
            self._npc_animation_timer=self.root.after(40,self._tick_npc_animation)

    def _tick_npc_animation(self):
        self._npc_animation_timer=None
        if not self.ready:return
        pack=self.npc_visuals
        try:
            removed=pack.advance_animation(self.canvas,int((monotonic()-self._npc_animation_started)*1000))
            self.npc_visible_keys.difference_update(removed)
            if pack.animation_items:self._npc_animation_timer=self.root.after(40,self._tick_npc_animation)
        except Exception:
            # The current accepted world remains intact; stop only the preview.
            self.status.set(self._position_label()+" | NPC动画预览已停止")

    def _controls(self,enabled):
        self.ready=bool(enabled)
        if not enabled:self._stop_npc_animation()
        self._refresh_priority(enabled)
        self._refresh_paid_return(enabled)
        if getattr(self, "journal_button", None) is not None:
            self.journal_button.configure(state="normal" if enabled else "disabled")
        for b in (self.save_button,self.details_button,self.map_button,self.inventory_button,*self.move_buttons):
            b.configure(state="normal" if enabled else "disabled")
        if self.classic_art:
            for i,label in enumerate(CLASSIC_MENU_LABELS):
                available=enabled and label in ("地图","状况","道具")
                self.classic_buttons[label].configure(
                    image=self.classic_art[9249+2*i+(0 if available else 1)])

    def _paid_return_sites(self):
        if self.paid_return is None or self.session is None:
            return ()
        p=self.session.player_position
        if p.floor_id!=40:return ()
        sites=tuple(xy for xy in self.paid_return.qualified
                    if abs(p.x-xy[0])+abs(p.y-xy[1])==1)
        # The old map-only mode retains its existing admission. Once the
        # unified NPC references are installed, require the live source.
        if self.npc_visuals is not None and getattr(self.npc_visuals,"warps",{}):
            sites=tuple(xy for xy in sites if any(self._bound_paid_return_site(k)==xy
                        for k in self.npc_visible_keys if k in self.npc_visuals.warps))
        return sites

    def _bound_paid_return_site(self,key):
        from tools.stoneage_character_npc_text_reference import can_read
        if not self.ready or self.session is None or self.npc_visuals is None or self.paid_return is None:return None
        row=self.npc_visuals.warps.get(key)
        if row is None or not self.npc_visuals.source_present(key):return None
        xy=row.get("paid_return_site")
        p=self.session.player_position
        if xy not in self.paid_return.qualified or p.floor_id!=40:return None
        if abs(p.x-xy[0])+abs(p.y-xy[1])!=1:return None
        return xy if can_read(row,p,self.npc_visible_keys) else None

    def _refresh_paid_return(self,enabled):
        rows=self._paid_return_sites() if enabled else ()
        if len(rows)==1:
            self.paid_return_button.configure(state="normal")
            if not self.paid_return_button.winfo_manager():
                self.paid_return_button.pack(side="left",padx=4)
        else:
            self.paid_return_button.configure(state="disabled")
            self.paid_return_button.pack_forget()

    def _paid_return_dialogue(self,*,npc_key=None):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or self.frame_receipt is None:return
        rows=self._paid_return_sites()
        if len(rows)!=1:return
        xy=rows[0]
        if npc_key is not None and self._bound_paid_return_site(npc_key)!=xy:return
        previous=self.session
        from tools.stoneage_map_world_floor40_paid_return import RETURN_SITES, DESTINATIONS, FEE
        target=DESTINATIONS[RETURN_SITES.index(xy)]
        if protect_handover(self):return
        if not messagebox.askyesno("返回传送 · 原始费用参考",f"支付{FEE}石币，返回{target[0]}号地图？",
                                    default="no",parent=self.root):return
        if not self.ready or self.session is not previous or self._paid_return_sites()!=(xy,):return
        if npc_key is not None and self._bound_paid_return_site(npc_key)!=xy:return
        p=previous.player_position
        # Explicit dialogue selects the adjacent original NPC and faces it.
        facing=(xy[0]-p.x,xy[1]-p.y)
        try:
            result,status,fee=self.paid_return.dispatch(self.facade,previous,xy,facing=facing,confirmed=True)
            if status!="REFERENCE_COMPLETE":
                if result!=previous or fee!=0:raise ValueError("拒绝传送改变了状态")
                self.status.set(self._position_label()+" | "+("石币不足" if status=="INSUFFICIENT_STONE" else "返回未完成："+status))
                return
            if fee!=FEE or result.player_position!=MapPosition(*target):
                raise ValueError("付费传送结果与原始目标不一致")
            self._pending_move=_PendingMove(previous,(self.pose_key,self.pose_index),self.dirty,(self.pose_key,0))
            self.session=result
            self.dirty=True
            self.render("付费返回 · 300石币（参考）")
        except Exception as exc:
            self.status.set(self._position_label()+" | 返回未完成："+str(exc))

    def _priority_interactions(self):
        from tools.stoneage_map_world_priority_gate import IDS
        if self.session is None or not set(IDS.values())&set(self.facade.coordinator.profile.transitions):
            return ()
        return tuple(i for i in self.facade.discover_interactions(self.session)
                     if i.transition_id in IDS.values())

    def _refresh_priority(self,enabled):
        rows=self._priority_interactions() if enabled else ()
        if len(rows)==1:
            self.priority_button.configure(state="normal")
            if not self.priority_button.winfo_manager():
                self.priority_button.pack(side="left",padx=4)
        else:
            self.priority_button.configure(state="disabled")
            self.priority_button.pack_forget()

    def _priority_dialogue(self):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or self.frame_receipt is None:return
        rows=self._priority_interactions()
        if len(rows)!=1:return
        row=rows[0]
        if not row.allowed or not row.execution_supported:
            self.status.set(self._position_label()+" | 传送条件未满足")
            return
        previous=self.session
        if not messagebox.askyesno("传送对话 · 原始条件参考","确认执行此处传送？",
                                    default="no",parent=self.root):
            return
        # Recheck current session and eligibility after modal interaction.
        if not self.ready or self.session is not previous:return
        current=self._priority_interactions()
        if len(current)!=1 or current[0].transition_id!=row.transition_id or not (
                current[0].allowed and current[0].execution_supported):return
        try:
            result=self.facade.dispatch_interaction(previous,row.transition_id)
            if not result.decision.allowed:
                self.status.set(self._position_label()+" | 传送未完成")
                return
            if result.decision.consumed_state or result.session.player_state!=previous.player_state or (
                    result.session.world_flags!=previous.world_flags):
                raise ValueError("priority transition unexpected side effect")
            self._pending_move=_PendingMove(previous,(self.pose_key,self.pose_index),self.dirty,(self.pose_key,0))
            self.session=result.session
            self.dirty=True
            self.render("条件传送 · 参考")
        except Exception as exc:
            self.status.set(self._position_label()+" | 传送未完成："+str(exc))

    def _confirm_discard(self):
        return not self.dirty or messagebox.askyesno("未保存的进度","放弃未保存的进度？",default="no",parent=self.root)

    def _clear(self):
        self._hide_shop()
        self.canvas.delete("all")
        self.npc_visible_keys=set()
        self._hide_map()
        self._hide_details()
        self.summary.set("")
        self.photo=None
        self.frame_receipt=None
        self._controls(False)

    def _position_label(self):
        p=self.session.player_position
        return f"地图 {p.floor_id} | 坐标 ({p.x}, {p.y})"

    def _pose(self,key,index):
        setter=getattr(self.viewport,"set_actor_pose",None)
        if setter is not None:setter(key,index)
        self.pose_key,self.pose_index=key,index

    def _draw_npc_references(self):
        # Use the accepted frame rectangle and the current authoritative
        # player position. No separate world, collision or save state.
        p=self.session.player_position
        rectangle=self.frame_receipt["local_reference_rectangle"]
        for i,npc in enumerate(self.npc_references):
            if not npc.visible(p,rectangle) or not self.facade.reference_present(npc.object_id,npc.position):
                continue
            dx,dy=npc.position.x-p.x,npc.position.y-p.y
            x=self.size[0]//2+(dx+dy)*32
            y=self.size[1]//2+(dy-dx)*24
            if not (24<=x<=self.size[0]-24 and 24<=y<=self.size[1]-24):
                continue
            tag=f"npc_reference_{i}"
            if self.npc_photo is not None and npc.graphic_id==NPC_PREVIEW_GRAPHIC:
                ox,oy=NPC_PREVIEW_OFFSET
                self.canvas.create_image(x+ox,y+oy,anchor="nw",image=self.npc_photo,
                                         tags=("npc_reference",tag,"npc_source_art"))
                label_y=y+oy-10
            else:
                self.canvas.create_oval(x-9,y-18,x+9,y,fill="#e6ca85",
                                        outline="#392918",tags=("npc_reference",tag))
                label_y=y-28
            self.canvas.create_text(x,label_y,text="NPC "+npc.name,fill="white",
                                    tags=("npc_reference",tag))

    def _draw_shop(self):
        if self.shop is None:
            return
        rectangle = self.frame_receipt["local_reference_rectangle"]
        if not self.shop.visible(self.facade, self.session, rectangle):
            return
        p = self.session.player_position
        dx, dy = SHOP.x - p.x, SHOP.y - p.y
        x = self.size[0] // 2 + (dx + dy) * 32
        y = self.size[1] // 2 + (dy - dx) * 24
        if not (24 <= x <= self.size[0] - 24 and 24 <= y <= self.size[1] - 24):
            return
        if self.shop_photo is not None:
            self.canvas.create_image(x + OFFSET[0], y + OFFSET[1], anchor="nw",
                                     image=self.shop_photo, tags=("shop_counter", "shop_source_art"))
            y += OFFSET[1]
        else:
            self.canvas.create_oval(x-10, y-20, x+10, y, fill="#e6ca85",
                                    outline="#392918", tags="shop_counter")
            y -= 20
        self.canvas.create_text(x, max(12, y-11), text="商店 · " + self.shop.name,
                                fill="white", tags=("shop_counter", "shop_label"))

    def _hide_shop(self):
        if self.shop_panel is not None:
            self.shop_panel.destroy()
            self.shop_panel = self.shop_table = self.shop_detail_button = self.shop_buy_button = self.shop_balance = self.shop_sale_quote_button = None

    def _open_shop(self, _event=None):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        self._hide_shop()
        if (not self.ready or self.shop is None or self.session is None
                or self.frame_receipt is None or not self.canvas.find_withtag("shop_counter")):
            return
        rectangle = self.frame_receipt["local_reference_rectangle"]
        if not self.shop.visible(self.facade, self.session, rectangle):
            return
        rule = shop_talk_position(self.session.player_position)
        if rule is None:
            self.status.set(self._position_label() + " | 请走到店员身旁或柜台正前方")
            return
        if rule == "TWO_CELL_FACE_TO_FACE_POSITION":
            # Turn in place. The server grid vector and the actor preview's
            # sprite index use different coordinate systems.
            facing = DIRECTION[(SHOP_DIR + 4) % 8]
            key = next(k for k, delta in DIRECTIONS.items() if delta == facing)
            if self.pose_key != key:
                previous = self.pose_key, self.pose_index
                try:
                    self._pose(key, 0)
                    frame = self._prepare_frame(self.session)
                except Exception:
                    self._pose(*previous)
                    self.status.set(self._position_label() + " | 转向画面未通过校验，商店未打开")
                    return
                self._display(self.session, frame, "已面向店员")
                rectangle = self.frame_receipt["local_reference_rectangle"]
        rows = self.shop.rows_at(self.facade, self.session, rectangle, DIRECTIONS[self.pose_key])
        if not rows:
            return
        self._hide_details()
        self._hide_map()
        panel = self.shop_panel = ttk.Frame(self.canvas, padding=10, relief="solid", borderwidth=1)
        heading = ttk.Frame(panel)
        heading.pack(fill="x")
        ttk.Label(heading, text=self.shop.name + " · " + self.shop.greeting).pack(side="left")
        ttk.Button(heading, text="关闭", width=6, command=self._hide_shop).pack(side="right")
        body = ttk.Frame(panel)
        body.pack(fill="both", expand=True, pady=6)
        table = self.shop_table = ttk.Treeview(body, columns=("id","name","price"),
                                              show="headings", selectmode="browse",
                                              height=min(len(rows), max(2, (self.size[1]-166)//24)))
        for column, title, width, anchor in (("id","编号",58,"center"), ("name","道具",154,"w"),
                                             ("price","参考单价",92,"e")):
            table.column(column, width=width, anchor=anchor, stretch=column=="name")
            table.heading(column, text=title, anchor=anchor)
        scroll = ttk.Scrollbar(body, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        table.pack(fill="both", expand=True)
        for item_id, name, price in rows:
            table.insert("", "end", iid=str(item_id), values=(item_id, name or "名称未载入", price))
        actions = ttk.Frame(panel)
        actions.pack(fill="x")
        self.shop_detail_button = ttk.Button(actions, text="道具资料", command=self._show_shop_item_details)
        self.shop_detail_button.pack(side="left")
        self.shop_buy_button = ttk.Button(actions, text="购买一件", command=self._buy_shop_item,
            state="normal" if self.shop.source in ("ITEMSET","SCENE14") and stone_amount(self.session)!="未记录" else "disabled")
        self.shop_buy_button.pack(side="left",padx=6)
        self.shop_sale_quote_button = ttk.Button(actions,text="出售估价",command=self._show_sale_quotes,
            state="normal" if self.shop.source!="INDEX_ONLY" and self.shop.normal_sell_rate==0.2 and self.shop.sell_type=="OFFENCE" else "disabled")
        self.shop_sale_quote_button.pack(side="left")
        self.shop_balance = tk.StringVar(value=self._shop_balance_text())
        ttk.Label(panel,textvariable=self.shop_balance).pack(anchor="w")
        if self.shop.source == "INDEX_ONLY":
            ttk.Label(panel, text="本地未载入物品表，按已核编号显示参考价").pack(anchor="w")
        panel.place(x=10, y=10, width=min(366, self.size[0]-20),
                    height=min(self.size[1]-20, 174+len(rows)*24))
        self.canvas.focus_set()

    def _shop_balance_text(self):
        return f"石币 {stone_amount(self.session)}    背包 {len(self.session.player_state.inventory)}/15 格"

    def _buy_shop_item(self):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if protect_handover(self):return
        if (not self.ready or self.shop is None or self.session is None
                or self.shop_table is None or self.frame_receipt is None):
            return
        selected = self.shop_table.selection()
        if len(selected) != 1:
            return
        try:
            out = self.shop.purchase_at(self.facade,self.session,
                self.frame_receipt["local_reference_rectangle"],DIRECTIONS[self.pose_key],
                int(selected[0]))
        except (ValueError,TypeError) as exc:
            self.status.set(self._position_label()+" | 购买未完成："+str(exc))
            return
        if not out.purchased:
            label={"not_enough_gold":"石币不足","no_capacity_or_invalid_quantity":"背包已满"}.get(out.reason,out.reason)
            self.status.set(self._position_label()+" | "+label)
            return
        # Only the detached, complete result becomes the current game state.
        # Use the existing R2 save action; no legacy overwrite or implicit disk write.
        self.session=out.session
        self.dirty=True
        self.summary.set(session_summary(self.session))
        self.shop_balance.set(self._shop_balance_text())
        self.status.set(self._position_label()+f" | 已购买一件，背包第 {out.inventory_slot+1} 格（尚未存档）")
        self.canvas.focus_set()

    def _show_sale_quotes(self):
        if not self.ready or self.shop is None or self.session is None or self.frame_receipt is None or self.shop_table is None:
            return
        rows=self.shop.sale_quotes_at(self.facade,self.session,
            self.frame_receipt["local_reference_rectangle"],DIRECTIONS[self.pose_key])
        if not rows:
            text="当前没有可核对收购价格的持有道具。"
        else:
            text="\n".join(f"第 {slot+1} 格  {name}  {price} 石币" for slot,_,name,price in rows)
        if not rows or wallet_cap(self.session) is None:
            messagebox.showinfo("出售估价 · 只读",text+"\n\n转生次数未记录或无可出售商品，暂不执行出售。",parent=self.root)
            self.canvas.focus_set()
            return
        previous=self.session
        slot=simpledialog.askinteger("出售一件",text+"\n\n输入背包格号（1–15），确认后出售一件。",
                                      minvalue=1,maxvalue=15,parent=self.root)
        if slot is None or self.session is not previous or self.shop_table is None or not self.ready:
            return
        try:
            updated,reason=self.shop.sell_at(self.facade,self.session,
                self.frame_receipt["local_reference_rectangle"],DIRECTIONS[self.pose_key],slot-1)
        except (ValueError,TypeError) as exc:
            self.status.set(self._position_label()+" | 出售未完成："+str(exc))
            return
        if reason!="sold":
            self.status.set(self._position_label()+" | 出售未完成："+("达到石币上限" if reason=="gold_cap" else reason))
            return
        self.session=updated
        self.dirty=True
        self.summary.set(session_summary(self.session))
        self.shop_balance.set(self._shop_balance_text())
        self.status.set(self._position_label()+" | 已出售一件（尚未存档）")
        self.canvas.focus_set()

    def _show_shop_item_details(self):
        if (not self.ready or self.shop is None or self.session is None
                or self.shop_table is None or self.frame_receipt is None):
            return
        selected = self.shop_table.selection()
        if len(selected) != 1:
            return
        row = self.shop.detail_at(self.facade, self.session,
            self.frame_receipt["local_reference_rectangle"], DIRECTIONS[self.pose_key],
            int(selected[0]))
        if row is not None:
            messagebox.showinfo("道具 · 源表参考", stock_detail_text(row, self.shop.buy_rate), parent=self.root)
            self.canvas.focus_set()

    def _open_original_enemy(self,key):
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_character_npc_text_reference import can_read
        from tools.stoneage_character_npc_enemy_reference import show_enemy
        row=self.npc_visuals.enemies.get(key)
        if row is None or key not in self.npc_visible_keys or not self.npc_visuals.source_present(key):return
        if not can_read(row,self.session.player_position,self.npc_visible_keys):
            self.status.set(self._position_label()+" | 请走到固定战斗人物参考邻格")
            return
        show_enemy(self.root,row)

    def _open_original_service(self,key):
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_quest_quiz_desktop import visit as visit_quiz, guard as quiz_guard
        if visit_quiz(self,key) or quiz_guard(self):return
        from tools.stoneage_character_npc_text_reference import can_read
        from tools.stoneage_character_npc_service_reference import show_service
        row=self.npc_visuals.services.get(key)
        if row is None or key not in self.npc_visible_keys or not self.npc_visuals.source_present(key):return
        if not can_read(row,self.session.player_position,self.npc_visible_keys):
            self.status.set(self._position_label()+" | 请走到功能人物参考邻格")
            return
        show_service(self.root,row,recover_mp=lambda:self._recover_original_mp(key),register_point=lambda:self._register_original_point(key),learn_skill=lambda:self._learn_original_skill(key),sell_pet=lambda:self._sell_original_pet(key),board_pet=lambda:self._board_original_pet(key))

    def _board_original_pet(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        from tools.stoneage_character_npc_pet_boarding import (
            policy_options,boarding_choices,deposit,retrieve,CONFIG_LITERAL,fee,
        )
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.services.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None:return
        if protect_handover(self):return
        previous=self.session;options=policy_options(previous,row)
        if not options:
            self.status.set(self._position_label()+" | 寄存来源或既有仓库状态未确认");return
        if len(options)==1:policy=options[0]
        else:
            lines=[]
            level=previous.player_state.character.fields.get("level")
            for n,p in enumerate(options):
                label="原始配置费用" if p.fee_source==CONFIG_LITERAL else "后裔等级公式费用"
                lines.append(f"{n+1}. {label} {fee(row['petshop_config'],level,p)} 石币 / 容量 {p.capacity}")
            number=simpledialog.askinteger("选择寄存参考规则",
                "原始部署尚未证实；必须显式选择参考规则，非空仓库不能更换。\n"+"\n".join(lines),
                minvalue=1,maxvalue=len(options),parent=self.root)
            if number is None or self.session is not previous or live() is not row:return
            policy=options[number-1]
        choices=boarding_choices(previous,row,policy)
        if not choices:
            self.status.set(self._position_label()+" | 无可执行寄存或领回选项（检查宠物来源、容量及余额）");return
        number=simpledialog.askinteger("宠物寄存／领回 · 版本参考",
            "\n".join(f"{n+1}. {c[3]}" for n,c in enumerate(choices)),
            minvalue=1,maxvalue=len(choices),parent=self.root)
        if number is None or self.session is not previous or live() is not row:return
        op,index,value,label=choices[number-1]
        ok=messagebox.askyesno("宠物寄存／领回确认",label+f"\n参考规则：{policy.fee_source} / {policy.capacity} 只。\n确认操作？",
                               parent=self.root,default="no")
        if not ok or self.session is not previous or live() is not row:return
        if op=="deposit":
            updated,reason=deposit(previous,row,index,policy=policy,confirmed=True,expected_fee=value)
        else:
            updated,reason=retrieve(previous,row,index,policy=policy,confirmed=True,expected_slot=value)
        if updated is previous:return
        self.session=updated;self.dirty=True;self.summary.set(session_summary(updated))
        self.status.set(self._position_label()+" | 宠物寄存／领回完成（尚未存档）");self.canvas.focus_set()

    def _sell_original_pet(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        from tools.stoneage_character_npc_pet_sale import quote,sell
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.services.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None:return
        previous=self.session
        choices=[]
        for slot in range(5):
            reason,amount=quote(previous,row,slot)
            if reason=="available":choices.append((slot,amount))
        if not choices:
            self.status.set(self._position_label()+" | 无满足原始估价及保护条件的宠物");return
        lines=[f"{n+1}. 宠物第 {slot+1} 格 / {amount} 石币" for n,(slot,amount) in enumerate(choices)]
        number=simpledialog.askinteger("出售宠物 · 单机参考","\n".join(lines)+"\n选择编号：",minvalue=1,maxvalue=len(choices),parent=self.root)
        if number is None or self.session is not previous or live() is not row:return
        slot,amount=choices[number-1]
        ok=messagebox.askyesno("出售宠物确认",f"永久移除宠物第 {slot+1} 格，获得 {amount} 石币？\n按后裔源码参考估价，不代表原版实服成交价。",parent=self.root,default="no")
        if not ok or self.session is not previous or live() is not row:return
        updated,reason=sell(previous,row,slot,confirmed=True,expected_price=amount)
        if updated is previous:return
        self.session=updated;self.dirty=True;self.summary.set(session_summary(updated))
        self.status.set(self._position_label()+" | 已出售宠物（尚未存档）");self.canvas.focus_set()

    def _learn_original_skill(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        from tools.stoneage_character_npc_petskill_learning import quote,learn
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.services.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None or not row.get("skillshop_offers"):return
        previous=self.session
        lines=[];choices=[]
        for slot in range(5):
            for i in row["skillshop_offers"]:
                reason,price=quote(previous,row,slot,i)
                if reason=="available":
                    choices.append((slot,i,price));lines.append(f"{len(choices)}. 宠物第 {slot+1} 格 / 技能 #{i} / {price} 石币")
        if not choices:
            self.status.set(self._position_label()+" | 没有满足技能来源、空位及费用条件的宠物");return
        number=simpledialog.askinteger("技能学习 · 单机参考","\n".join(lines)+"\n选择编号：",minvalue=1,maxvalue=len(choices),parent=self.root)
        if number is None or self.session is not previous or live() is not row:return
        slot,i,price=choices[number-1]
        ok=messagebox.askyesno("技能学习确认",f"宠物第 {slot+1} 格学习技能 #{i}，花费 {price} 石币？\n仅增加技能持有记录，不执行技能效果。",parent=self.root,default="no")
        if not ok or self.session is not previous or live() is not row:return
        updated,reason=learn(previous,row,slot,i,confirmed=True,expected_price=price)
        if updated is previous:
            self.status.set(self._position_label()+" | 技能学习未完成："+reason);return
        self.session=updated;self.dirty=True;self.summary.set(session_summary(updated))
        self.status.set(self._position_label()+" | 技能学习完成（尚未存档）");self.canvas.focus_set()

    def _register_original_point(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        from tools.stoneage_character_npc_recordpoint_runtime import record_quote,register
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.services.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None:return
        previous=self.session;reason,slots=record_quote(previous,row)
        if reason not in ("available","revisit"):
            self.status.set(self._position_label()+" | "+{"requirements_missing":"未持有符合原始记录条件的道具","unqualified":"记录点条件尚未确认"}.get(reason,reason));return
        if protect_handover(self):return
        cfg=row["record_config"]
        charge="无需再交道具" if not slots else "将扣除背包："+ "、".join(str(x+1) for x in slots)+" 格的指定道具"
        ok=messagebox.askyesno("登记记录点 · 单机参考",
            f'记录点编号 {cfg["elder"]}，原始目标 {cfg["target"]}。\n{charge}。\n不移动角色、不触发任务；确认登记？',
            parent=self.root,default="no")
        if not ok or self.session is not previous or live() is not row:return
        updated,reason=register(previous,row,confirmed=True,expected_slots=slots)
        if updated is previous:
            self.status.set(self._position_label()+" | "+("当前记录点已登记" if reason=="already_registered" else reason));return
        self.session=updated;self.dirty=True
        self.summary.set(session_summary(updated))
        self.status.set(self._position_label()+" | 记录点已登记（尚未存档）")
        self.canvas.focus_set()

    def _recover_original_mp(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        from tools.stoneage_character_npc_recovery_runtime import quote_mp,recover_mp
        from tools.stoneage_character_npc_text_reference import can_read
        def current_row():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.services.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=current_row()
        if row is None:return
        previous=self.session
        reason,charge=quote_mp(previous,row)
        if reason!="available":
            labels={"already_full":"气力已满，无需恢复","not_enough_gold":"石币不足",
                    "unsupported_roster":"携带宠物的联合治疗尚未接入","unknown_state":"气力或石币状态未完整确认",
                    "unsupported_state":"当前状态不支持此参考服务","unqualified":"该原始人物没有已验气力恢复参数"}
            self.status.set(self._position_label()+" | "+labels.get(reason,reason))
            return
        if charge and protect_handover(self):return
        confirmed=messagebox.askyesno("气力恢复 · 单机参考",
            f"恢复当前角色气力至已记录上限，费用 {charge} 石币。\n不改变耐久、宠物或任务状态。确认恢复？",
            parent=self.root,default="no")
        if not confirmed or self.session is not previous or current_row() is not row:return
        updated,reason=recover_mp(previous,row,confirmed=True,expected_charge=charge)
        if updated is previous:return
        self.session=updated
        self.dirty=True
        self.summary.set(session_summary(updated))
        if self.details.get():
            self.details.set(session_details(updated))
            self._refresh_details_art()
        self.status.set(self._position_label()+f" | 气力恢复完成，费用 {charge} 石币（尚未存档）")
        self.canvas.focus_set()

    def _show_quest_result(self, updated):
        """Keep the visible character panel on the same accepted snapshot."""
        self.session = updated
        self.dirty = True
        self.summary.set(session_summary(updated))
        details = getattr(self, "details", None)
        if details is not None and details.get():
            details.set(session_details(updated))
            self._refresh_details_art()

    def _open_original_warp(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_quest_seventeen_runtime import visit_gate
        try:
            if visit_gate(self,key):
                return
        except (AttributeError,KeyError,IndexError,TypeError,ValueError):
            self.status.set(self._position_label()+" | 17 号材料门资料未通过核验。")
            return
        if getattr(self.npc_visuals,"quest_runtime_enabled",False) and key in getattr(self.npc_visuals,"quest_grants",{}):
            from tools.stoneage_quest_courier_grant import quote,receive,describe,destination_label
            previous=self.session;q=quote(self.npc_visuals,key,previous,self.npc_visible_keys)
            if q is None:return
            if q.status!="available":
                messagebox.showinfo("新人委托 · 物品发放",describe(self.npc_visuals,q),parent=self.root);return
            yes=messagebox.askyesno("领取新人委托物品",describe(self.npc_visuals,q)+"\n确认领取？",parent=self.root,default="no")
            if self.session is not previous or not self.ready:return
            try:updated,reason=receive(self.npc_visuals,key,previous,self.npc_visible_keys,confirmed=yes,expected=q)
            except (ValueError,TypeError,KeyError) as exc:
                self.status.set(self._position_label()+" | 领取未完成："+str(exc));return
            if updated is not previous:
                self._show_quest_result(updated)
                self.status.set(self._position_label()+" | 已领取，"+destination_label(q)+"（尚未存档）")
            self.canvas.focus_set();return
        from tools.stoneage_character_npc_text_reference import can_read
        from tools.stoneage_character_npc_warp_reference import show_warp
        row=self.npc_visuals.warps.get(key)
        if row is None or key not in self.npc_visible_keys or not self.npc_visuals.source_present(key):return
        if not can_read(row,self.session.player_position,self.npc_visible_keys):
            self.status.set(self._position_label()+" | 请走到传送人物参考邻格")
            return
        show_warp(self.root,row,paid_return=lambda:self._paid_return_dialogue(npc_key=key),
                  level_warp=lambda:self._level_original_warp(key),
                  multiplier_warp=lambda:self._multiplier_original_warp(key),
                  wallet117_warp=lambda:self._wallet117_original_warp(key))

    def _wallet117_original_warp(self,key):
        from tools.stoneage_character_npc_wallet117_reference import wallet117_quote,dispatch_wallet117
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None or self.frame_receipt is None:return None
            row=self.npc_visuals.warps.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None:return
        previous=self.session;why,terms=wallet117_quote(previous,row)
        if why!="AVAILABLE":
            self.status.set(self._position_label()+" | 钱包条件未确认");return
        fee,target=terms
        if fee and protect_handover(self):return
        if not messagebox.askyesno("原始特殊钱包参考",f"支付{fee}石币，传送至{target[0]}号地图({target[1]},{target[2]})？",
                                   default="no",parent=self.root):return
        if self.session is not previous or live() is not row:return
        try:
            updated,why,charged=dispatch_wallet117(self.facade,previous,row,confirmed=True,expected_terms=terms)
            if why!="REFERENCE_COMPLETE":return
            if charged!=fee or updated.world_flags!=previous.world_flags:raise ValueError("钱包传送状态异常")
            self._pending_move=_PendingMove(previous,(self.pose_key,self.pose_index),self.dirty,(self.pose_key,0))
            self.session=updated;self.dirty=True
            self.render("特殊钱包传送 · 参考")
        except Exception as exc:
            self.status.set(self._position_label()+" | 传送未完成："+str(exc))

    def _multiplier_original_warp(self,key):
        from tools.stoneage_character_npc_warp_reference import multiplier_quote,dispatch_multiplier
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None or self.frame_receipt is None:return None
            row=self.npc_visuals.warps.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None:return
        previous=self.session;why,fee=multiplier_quote(previous,row)
        if why!="AVAILABLE":
            self.status.set(self._position_label()+" | "+("石币不足" if why=="INSUFFICIENT_STONE" else "费用条件未确认"));return
        target=row["multiplier_route"]["target"]
        if fee and protect_handover(self):return
        if not messagebox.askyesno("原始等级费用参考",f"支付{fee}石币，传送至{target[0]}号地图？",
                                   default="no",parent=self.root):return
        if self.session is not previous or live() is not row:return
        try:
            updated,why,charged=dispatch_multiplier(self.facade,previous,row,confirmed=True,expected_fee=fee)
            if why!="REFERENCE_COMPLETE":return
            if charged!=fee or updated.world_flags!=previous.world_flags:raise ValueError("等级收费状态异常")
            self._pending_move=_PendingMove(previous,(self.pose_key,self.pose_index),self.dirty,(self.pose_key,0))
            self.session=updated;self.dirty=True
            self.render("等级收费传送 · 参考")
        except Exception as exc:
            self.status.set(self._position_label()+" | 传送未完成："+str(exc))

    def _level_original_warp(self,key):
        from tools.stoneage_character_npc_warp_reference import level_quote,dispatch_level
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None or self.frame_receipt is None:return None
            row=self.npc_visuals.warps.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None:return
        previous=self.session
        why=level_quote(previous,row)
        if why!="AVAILABLE":
            self.status.set(self._position_label()+" | 等级条件未满足或来源未确认");return
        target=row["level_route"]["target"]
        if target[0]==40 and protect_handover(self):return
        if not messagebox.askyesno("原始等级传送参考",f"确认传送至 {target[0]} 号地图？不扣除石币。",
                                   parent=self.root,default="no"):return
        if self.session is not previous or live() is not row:return
        try:
            updated,why=dispatch_level(self.facade,previous,row,confirmed=True)
            if why!="REFERENCE_COMPLETE":return
            if updated.player_state!=previous.player_state or updated.world_flags!=previous.world_flags:
                raise ValueError("等级传送改变了其他状态")
            self._pending_move=_PendingMove(previous,(self.pose_key,self.pose_index),self.dirty,(self.pose_key,0))
            self.session=updated;self.dirty=True
            self.render("等级条件传送 · 参考")
        except Exception as exc:
            self.status.set(self._position_label()+" | 传送未完成："+str(exc))

    def _face_exchange_desk(self,prior,key,pose="e"):
        if self.pose_key!=pose:
            # The intervening cell is a counter. Click to turn in place,
            # then require a fresh, fully displayed frame and live NPC.
            old_pose=self.pose_key,self.pose_index
            try:
                self._pose(pose,0)
            except (ValueError,TypeError,RuntimeError,tk.TclError):
                self.status.set(self._position_label()+" | 暂时无法转向")
                return False
            if not self.render("已转向人物"):
                self._pose(*old_pose)
                return False
            if not self.ready or self.session is not prior or key not in self.npc_visible_keys:
                return False
        return True

    def _open_original_exchange(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_character_npc_text_reference import can_read
        from tools.stoneage_character_npc_exchange_reference import show_exchange
        row=self.npc_visuals.exchanges.get(key)
        if row is None or key not in self.npc_visible_keys or not self.npc_visuals.source_present(key):return
        runtime=getattr(self.npc_visuals,"quest_exchange_transactions",None)
        if getattr(runtime,"one",None) is not None:
            from tools.stoneage_quest_one_runtime import visit as visit_one
            try:
                if visit_one(self,key):
                    return
            except (AttributeError,KeyError,IndexError,TypeError,ValueError):
                self.status.set(self._position_label()+" | 1 号任务资料未通过核验。")
                return
        if getattr(runtime,"seventeen",None) is not None:
            from tools.stoneage_quest_seventeen_runtime import visit as visit_seventeen
            try:
                if visit_seventeen(self,key):
                    return
            except (AttributeError,KeyError,IndexError,TypeError,ValueError):
                self.status.set(self._position_label()+" | 17 号任务资料未通过核验。")
                return
        if getattr(runtime,"chain",None) is not None:
            from tools.stoneage_quest_chain_runtime import visit as visit_chain
            try:
                if visit_chain(self,key):
                    return
            except (AttributeError,KeyError,IndexError,TypeError,ValueError):
                self.status.set(self._position_label()+" | 6、7、8 号任务资料未通过核验。")
                return
        if getattr(runtime,"two",None) is not None:
            from tools.stoneage_quest_two_runtime import visit as visit_two
            try:
                if visit_two(self,key):
                    return
            except (AttributeError,KeyError,IndexError,TypeError,ValueError):
                self.status.set(self._position_label()+" | 2 号任务资料未通过核验。")
                return
        if runtime is not None and (key in getattr(runtime,"mine_notes",{})
                                    or key in getattr(runtime,"village_notes",{})):
            from tools.stoneage_quest_mine_messages import visit
            if visit(self,key):
                return
        desk=False
        if not can_read(row,self.session.player_position,self.npc_visible_keys):
            position=None
            if runtime is not None:
                runtime.clear()
                try:
                    position=runtime.counter_position(self.npc_visuals,key,self.session,self.npc_visible_keys)
                except (OSError,ValueError,KeyError,TypeError):
                    self.status.set(self._position_label()+" | 柜台资料校验未通过")
                    return
            if position is None:
                self.status.set(self._position_label()+" | 请走到交换人物参考邻格")
                return
            if self.session.player_position!=position:
                self.status.set(self._position_label()+f" | 请走到柜台前 ({position.x},{position.y}) 再点店员")
                return
            desk=True
            if not self._face_exchange_desk(self.session,key):
                return
        if runtime is not None:
            previous=self.session
            def facing():
                # Read again after each modal. A turn invalidates the quote.
                return {"counter_facing":DIRECTIONS.get(self.pose_key,())} if desk else {}
            try:
                runtime.clear()
                keyword=None
                if runtime.needs_keyword(self.npc_visuals,key,previous,self.npc_visible_keys):
                    keyword=simpledialog.askstring("交换关键词","请输入原任务关键词。",parent=self.root)
                    if keyword is None or self.session is not previous or not self.ready:
                        runtime.clear();return
                prompt=runtime.open(self.npc_visuals,key,previous,self.npc_visible_keys,keyword=keyword,**facing())
                if prompt is not None:
                    from tools.stoneage_quest_exchange_runtime import Prompt,describe
                    issue=not prompt.quote.plan.ids
                    yes=messagebox.askyesno("领票 · 单机参考" if issue else "交换 · 单机参考",describe(prompt)+"\n\n继续确认？",
                                            parent=self.root,default="no")
                    if self.session is not previous or not self.ready:
                        runtime.clear();return
                    _,step=runtime.respond(self.npc_visuals,key,previous,self.npc_visible_keys,prompt,4 if yes else 8,**facing())
                    if not isinstance(step,Prompt):
                        self.canvas.focus_set();return
                    question="确认领取一张票？" if issue else "确认扣除并发放？"
                    yes=messagebox.askyesno("领票最终确认" if issue else "交换最终确认",describe(step)+"\n\n"+question,
                                            parent=self.root,default="no")
                    if self.session is not previous or not self.ready:
                        runtime.clear();return
                    updated,status=runtime.respond(self.npc_visuals,key,previous,self.npc_visible_keys,step,1 if yes else 8,**facing())
                    if status=="settled":
                        self._show_quest_result(updated)
                        self.status.set(self._position_label()+(" | 已领票（尚未存档）" if issue else " | 交换完成（尚未存档）"))
                    self.canvas.focus_set();return
                if keyword is not None:
                    self.status.set(self._position_label()+" | 当前关键词或角色条件不满足")
                    self.canvas.focus_set();return
                reason=runtime.unavailable_reason(self.npc_visuals,key,previous,self.npc_visible_keys,**facing())
                if reason:
                    self.status.set(self._position_label()+" | "+reason)
                    self.canvas.focus_set();return
                if desk:
                    self.status.set(self._position_label()+" | 柜台状态已变化，请重新核对位置和朝向")
                    return
            except (OSError,ValueError,TypeError,KeyError):
                runtime.clear()
                self.status.set(self._position_label()+" | 交换条件或原始资料校验未通过");return
        show_exchange(self.root,row)

    def _open_original_shop(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_character_npc_text_reference import can_read
        from tools.stoneage_character_npc_shop_reference import show_stock
        row=self.npc_visuals.shops.get(key)
        if row is None or key not in self.npc_visible_keys or not self.npc_visuals.source_present(key):return
        if not can_read(row,self.session.player_position,self.npc_visible_keys):
            self.status.set(self._position_label()+" | 请走到商店参考邻格")
            return
        show_stock(self.root,row,buy=lambda:self._buy_original_item(key),sell=lambda:self._sell_original_item(key))

    def _sell_original_item(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        from tools.stoneage_character_npc_sale_runtime import sale_quotes,sale_quote,sell
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.shops.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None or not row.get("ordinary_sale_candidates"):return
        previous=self.session
        quotes=sale_quotes(previous,row)
        if not quotes:
            self.status.set(self._position_label()+" | 当前没有符合原始收购条件的道具");return
        lines=[f"第 {slot+1} 格 · {name} · {price} 石币" for slot,i,name,price in quotes]
        slot=simpledialog.askinteger("出售一件 · 单机参考",
            "\n".join(lines)+"\n\n请输入背包格号（1–15）：",minvalue=1,maxvalue=15,parent=self.root)
        if slot is None or self.session is not previous or live() is not row:return
        q=sale_quote(previous,row,slot-1)
        if q is None:
            self.status.set(self._position_label()+" | 道具未获得出售资格");return
        confirmed=messagebox.askyesno("出售确认",f"出售背包中一件 {q[1]}，获得 {q[2]} 石币？",
                                    parent=self.root,default="no")
        if not confirmed or self.session is not previous or live() is not row:return
        updated,reason=sell(previous,row,slot-1,confirmed=True,expected_quote=q)
        if updated is previous:
            self.status.set(self._position_label()+" | "+{"gold_cap":"达到石币上限","unknown_wallet":"石币上限状态未确认"}.get(reason,reason))
            return
        self.session=updated;self.dirty=True
        self.summary.set(session_summary(updated))
        self.status.set(self._position_label()+f" | 已出售一件，获得 {q[2]} 石币（尚未存档）")
        self.canvas.focus_set()

    def _buy_original_item(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if protect_handover(self):return
        from tools.stoneage_character_npc_purchase_runtime import quote,purchase
        from tools.stoneage_character_npc_text_reference import can_read
        def live():
            if not self.ready or self.session is None or self.npc_visuals is None:return None
            row=self.npc_visuals.shops.get(key)
            if row is None or not self.npc_visuals.source_present(key):return None
            return row if can_read(row,self.session.player_position,self.npc_visible_keys) else None
        row=live()
        if row is None or not row.get("ordinary_offers"):return
        previous=self.session
        lines=[f'{i} · {o.item_view["name"]} · {quote(row,i)} 石币' for i,o in row["ordinary_offers"].items()]
        item=simpledialog.askinteger("购买一件 · 单机参考",
            "\n".join(lines)+"\n\n请输入商品编号：",minvalue=1,parent=self.root)
        if item is None or self.session is not previous or live() is not row:return
        price=quote(row,item)
        if price is None:
            self.status.set(self._position_label()+" | 商品未获得购买资格");return
        confirmed=messagebox.askyesno("购买确认",f"购买一件商品，花费 {price} 石币？\n仅原始道具持有参考，不执行装备/使用效果。",
                                    parent=self.root,default="no")
        if not confirmed or self.session is not previous or live() is not row:return
        try:out=purchase(self.facade,previous,row,item,confirmed=True,expected_price=price)
        except (ValueError,TypeError) as exc:
            self.status.set(self._position_label()+" | 购买未完成："+str(exc));return
        if out is None:return
        if not out.purchased:
            self.status.set(self._position_label()+" | "+{"not_enough_gold":"石币不足","no_capacity_or_invalid_quantity":"背包已满"}.get(out.reason,out.reason))
            return
        self.session=out.session;self.dirty=True
        self.summary.set(session_summary(self.session))
        self.status.set(self._position_label()+f" | 已购买一件，背包第 {out.inventory_slot+1} 格（尚未存档）")
        self.canvas.focus_set()

    def _open_quest_courier_reference(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_quest_courier_reference import eligible,reference_text
        row=eligible(self.npc_visuals,key,self.session.player_position,self.npc_visible_keys)
        if row is None:return
        if not getattr(self.npc_visuals,"quest_runtime_enabled",False):
            messagebox.showinfo("新人委托 · 原始条件参考",reference_text(row),parent=self.root)
            self.canvas.focus_set()
            return
        from tools.stoneage_quest_courier_runtime import quote,accept,submit,describe,actor_refusal
        previous=self.session
        q=quote(self.npc_visuals,key,previous,self.npc_visible_keys)
        if q is None:
            messagebox.showinfo("新人委托 · 单机参考",actor_refusal(previous) or "委托或背包资料未能核实，进度没有改变。",parent=self.root)
            self.canvas.focus_set()
            return
        if q.status not in ("available","ready"):
            messagebox.showinfo("新人委托 · 单机参考",describe(q),parent=self.root)
            self.canvas.focus_set()
            return
        action=accept if q.status=="available" else submit
        title="接取新人委托" if q.status=="available" else "交付新人委托"
        confirmed=messagebox.askyesno(title,describe(q)+"\n\n是否确认？",parent=self.root,default="no")
        if self.session is not previous or not self.ready:return
        try:
            updated,reason=action(self.npc_visuals,key,previous,self.npc_visible_keys,confirmed=confirmed,expected=q)
        except (ValueError,TypeError,KeyError) as exc:
            self.status.set(self._position_label()+" | 任务未改变："+str(exc));return
        if updated is not previous:
            self._show_quest_result(updated)
            message="已接取" if reason=="accepted" else f"已完成，获得 {q.gold} 石币"
            self.status.set(self._position_label()+" | "+message+"（尚未存档）")
        self.canvas.focus_set()

    def _talk_original_visual(self,key):
        if not self.ready or self.session is None or self.npc_visuals is None:return
        from tools.stoneage_character_npc_text_reference import can_read,choose_text
        row=self.npc_visuals.texts.get(key)
        if row is None or key not in self.npc_visible_keys or not self.npc_visuals.source_present(key):return
        if not can_read(row,self.session.player_position,self.npc_visible_keys):
            self.status.set(self._position_label()+" | 请走到原文参考邻格")
            return
        messagebox.showinfo(row["name"]+" · 原文本参考",choose_text(row),parent=self.root)
        self.canvas.focus_set()

    def _talk_npc(self,npc):
        if not self.ready or self.session is None or self.frame_receipt is None:
            return
        p=self.session.player_position
        if (not npc.visible(p,self.frame_receipt["local_reference_rectangle"]) or
                not self.facade.reference_present(npc.object_id,npc.position)):
            return
        if not npc.near(p):
            self.status.set(self._position_label()+" | 请走到 NPC 邻格（参考交互距离）")
            return
        messagebox.showinfo(npc.name+" · 原文本参考",npc.dialogue,parent=self.root)
        self.canvas.focus_set()

    def _prepare_frame(self, session):
        region = self.facade.read_viewport(session, radius=self.radius)
        image, receipt = self.viewport.frame(region, session.player_position, size=self.size)
        if image.size != self.size:
            raise ValueError("viewport canvas mismatch")
        request=region.request
        p=session.player_position
        if request.floor_id!=p.floor_id or not (request.x1<=p.x<=request.x2 and request.y1<=p.y<=request.y2):
            raise ValueError("reference map rectangle does not contain current position")
        receipt={**receipt,"local_reference_rectangle":(request.x1,request.y1,request.x2,request.y2)}
        photo = ImageTk.PhotoImage(image, master=self.root)
        suffix = " | 服务器布局参考画面（非原客户端同一性认证）" if receipt.get("server_layout_reference") else ""
        if receipt.get("later_PC_visual_fallback_aliases"):
            suffix+=" | 后期端游补图（原地图数据不变）"
        return photo, receipt, session_summary(session), suffix

    def _display(self, session, frame, notice):
        photo, receipt, summary, suffix = frame
        details = session_details(session) if self.details.get() else ""
        # Create first. A rejected image must not clear the current canvas.
        self._stop_npc_animation()
        previous = self.canvas.find_all()
        self.canvas.create_image(0, 0, anchor="nw", image=photo)
        for item in previous:
            self.canvas.delete(item)
        self.session = session
        self.photo, self.frame_receipt = photo, receipt
        self._hide_shop()
        self.npc_visible_keys=set()
        if getattr(self,"npc_visuals",None) is not None:
            excluded={(n.position.floor_id,n.position.x,n.position.y) for n in self.npc_references}
            if self.shop is not None:excluded.add((SHOP.floor_id,SHOP.x,SHOP.y))
            keys=self.npc_visuals.draw(self.canvas,session.player_position,receipt["local_reference_rectangle"],self.size,excluded)
            self.npc_visible_keys=set(keys)
            receipt["npc_original_visual_reference_count"]=len(keys)
            receipt["npc_original_text_reference_count"]=len(self.npc_visible_keys & self.npc_visuals.texts.keys())
            live=getattr(self.npc_visuals,"live_gate",None) is not None
            receipt["npc_original_visual_reference_only"]=not live
            receipt["npc_existing_live_source_bound"]=live
            suffix+=(" | NPC既有实体原图／原文（未激活其他功能）" if live else " | NPC原图／原文参考（未激活实体功能）")
        self._draw_npc_references()
        self._draw_shop()
        self.summary.set(summary)
        self.details.set(details)
        self._refresh_details_art()
        self._refresh_map()
        self._controls(True)
        self._pending_move = None
        if getattr(self, "journal_button", None) is not None:
            from tools.stoneage_quest_courier_journal import entrance_notice
            hint = entrance_notice(self.npc_visuals, session)
            if hint:
                notice += " | " + hint
        self.status.set(self._position_label()+" | "+notice+suffix)
        self._start_npc_animation()

    def render(self, notice="", *, back=False):
        if self.session is None:
            return False
        original, original_dirty = self.session, self.dirty
        session, dirty = original, original_dirty
        pending = self._pending_move
        if back:
            if self.ready or pending is None:
                return False
            session, dirty = pending.previous, pending.was_dirty
        try:
            if pending is not None:
                self._pose(*(pending.previous_pose if back else pending.destination_pose))
            frame = self._prepare_frame(session)
            self._display(session, frame, notice)
        except Exception as exc:
            # A late overlay failure may already have installed the rejected
            # frame. Preserve both recovery choices, including after Back.
            self.session, self.dirty = original, original_dirty
            self._pending_move = pending
            self._unavailable(exc)
            return False
        self.dirty = dirty
        self.canvas.focus_set()
        return True

    def _recover(self, *, back=False):
        if self.ready or self.session is None:
            return
        # Neither option issues a second walk, triggers a warp or reloads a
        # disk save. Both run the full viewport admission path again.
        self.render("已恢复到上一步，存档未变" if back else "已重新显示当前位置", back=back)

    def _unavailable(self, exc):
        self._clear()
        cx, cy = self.size[0]//2, self.size[1]//2
        self.back_button.configure(state="normal" if self._pending_move else "disabled")
        self.canvas.create_text(cx, cy-28, text="暂时无法显示目的地", fill="white")
        self.canvas.create_window(cx, cy+15, window=self.recovery)
        self.status.set(self._position_label()+" | 画面不可用，移动及存档暂停。"+str(exc))

    def new(self):
        self._open(start=True)

    def resume(self):
        self._open()

    def load_legacy(self):
        self._open(legacy=True)

    def _open(self, *, start=False, legacy=False):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if getattr(self, "_switching", False) or getattr(self, "_saving", False):
            return
        self._switching = True
        try:
            self._switch_game(start=start, legacy=legacy)
        finally:
            self._switching = False

    def _switch_game(self, *, start, legacy):
        if legacy and not self.allow_legacy:
            self.status.set("隔离模式不读取旧地图档")
            return
        if not self._confirm_discard():
            return
        previous_pose = self.pose_key, self.pose_index
        previous = self.session, self.dirty, self.revision, self._pending_move
        was_ready = self.ready
        presenting = False
        try:
            with self.facade.switching_game():
                revision = None
                if start:
                    candidate = self.facade.new_game(int(self.hometown.get()))
                    notice = "新游戏，尚未存档"
                else:
                    if not legacy:
                        revision = self.facade.save_revision(SAVE_KEY)
                        # Only absence permits fallback. A damaged R2 is an error.
                        if revision is None and not self.allow_legacy:
                            raise ValueError("未找到隔离R2存档，可选择新游戏")
                        legacy = revision is None
                    key = LEGACY_SAVE_KEY if legacy else SAVE_KEY
                    if legacy and self.facade.save_revision(key) is None:
                        raise ValueError("未找到旧地图档，可选择新游戏")
                    candidate = self.facade.continue_game(key)
                    notice = "已读取旧地图档，存档时另存为新版" if legacy else "已读取存档"
                self._pose("Down", 0)
                frame = self._prepare_frame(candidate)
                presenting = True
                self.ready = False
                self._display(candidate, frame, notice)
        except Exception as exc:
            # The facade has restored the original registry and encounter
            # state. Never pair a half-drawn candidate with the old save key.
            self.session, self.dirty, self.revision, self._pending_move = previous
            failure = ("新游戏" if start else "读档")+"失败："+str(exc)
            try:
                if (self.pose_key, self.pose_index) != previous_pose:
                    self._pose(*previous_pose)
                if not presenting:
                    self.status.set(failure)
                elif self.session is None:
                    self._clear()
                    self.status.set(failure)
                elif was_ready:
                    frame = self._prepare_frame(self.session)
                    self._display(self.session, frame, failure+"，已恢复原角色")
                else:
                    self._unavailable(failure)
            except Exception:
                self.session, self.dirty, self.revision, self._pending_move = previous
                self.ready = False
                if self.session is None:
                    self._clear()
                    self.status.set(failure)
                else:
                    self._unavailable(failure+"，原画面暂时无法恢复")
            return
        self.dirty = start
        self.revision = revision
        self.canvas.focus_set()

    def save(self):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        # A modal Tk question runs a nested event loop. Its answer belongs
        # only to this session, intended snapshot and on-disk revision.
        if (not self.ready or self.session is None or getattr(self, "_saving", False)
                or getattr(self, "_switching", False)):
            return
        self._saving = True
        session, facade, revision = self.session, self.facade, self.revision
        try:
            expected = facade.pending_save_revision(session)
            current = facade.save_revision(SAVE_KEY)
            if revision is None and current is not None:
                if not messagebox.askyesno("已有新版存档", "覆盖已有的新版进度？旧地图档会保留。",
                                          default="no", parent=self.root):
                    return
                if (not self.ready or self.session is not session or self.facade is not facade
                        or self.revision != revision or facade.pending_save_revision(session) != expected):
                    raise ValueError("确认期间游戏进度已变化，请重新确认存档")
                if facade.save_revision(SAVE_KEY) != current:
                    raise ValueError("确认期间存档已更改，请先核对进度")
            elif current != revision:
                raise ValueError("存档已在别处更改，请先核对进度")
            facade.save_game(SAVE_KEY, session)
            # Identical saves can have identical revisions. Compare against
            # the intended payload, never merely against the previous file.
            if facade.save_revision(SAVE_KEY) != expected:
                raise ValueError("写入后读回的内容与待保存进度不一致，请先核对存档")
            if not self.ready or self.session is not session or self.facade is not facade:
                raise ValueError("存档期间已切换进度，请核对存档")
            self.revision = expected
            self.dirty = False
            self.status.set(self._position_label()+" | 已存档")
        except Exception as exc:
            label = self._position_label()+" | " if self.session is not None else ""
            self.status.set(label+"存档失败："+str(exc))
        finally:
            self._saving = False

    def move(self,key):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if not self.ready or self.session is None or key not in DIRECTIONS:return
        previous=self.session
        p=previous.player_position
        dx,dy=DIRECTIONS[key]
        try:
            result=self.facade.move_one_cell(self.session,destination=MapPosition(p.floor_id,p.x+dx,p.y+dy))
            # Floor 40 has ordinary ingress, but the verified exits charge a fee.
            # Leave the caller's session at the threshold during a protected handover.
            if (p.floor_id not in (40,6000) and result.session.player_position.floor_id==40
                    and protect_handover(self)):
                return
            # Adopt the coordinator's final position even if a warp changes floors.
            self.session=result.session
            if result.resolution.moved:
                # Presentation only; blocked moves never advance the pose.
                # Step-driven preview, not native time-based animation.
                index=0 if result.resolution.warp_triggered else ((self.pose_index+1)%4 if key==self.pose_key else 0)
                self._pending_move = _PendingMove(
                    previous, (self.pose_key, self.pose_index), self.dirty, (key, index))
                self.dirty=True
                self.render("地图传送" if result.resolution.warp_triggered else "移动")
            else:
                self.status.set(self._position_label()+" | 无法移动："+str(result.resolution.blocked_reason))
        except Exception as exc:
            self.status.set(self._position_label()+" | 移动未完成："+str(exc))

    def close(self):
        from tools.stoneage_quest_quiz_desktop import guard as quiz_guard
        if quiz_guard(self):return
        if self._confirm_discard():
            self._stop_npc_animation()
            self.viewport.close()
            self.root.destroy()
