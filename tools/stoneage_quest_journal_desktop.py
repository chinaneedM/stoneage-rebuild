"""Read-only courier log. The dialog receives display data, never a live session."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont

from tools.stoneage_quest_courier_doors import door_for, door_at

PAPER = "#f7f1e2"
CARD = "#fffdf5"
INK = "#332f27"
MUTED = "#645b4a"
GREEN = "#215746"
EDGE = "#d9cdb3"
FILTERS = ("全部", "当前相关", "已接取", "已完成")


def filtered(entries, label):
    if label == "全部":
        return entries
    if label == "当前相关":
        return tuple(row for row in entries if row.focus and not row.completed)
    if label == "已接取":
        return tuple(row for row in entries if row.accepted and not row.completed)
    if label == "已完成":
        return tuple(row for row in entries if row.completed)
    raise ValueError("unknown courier journal filter")


def location(point):
    floor, x, y = point
    return f"地图 {floor}   （{x}, {y}）"


def local_destination(row):
    # Prefer the room needed next. Never use a nearby map cell to choose
    # between the M and A entrances, which can be only one cell apart.
    site = row.sender if row.sender and not row.carried and not row.accepted else row.recipient
    door = door_for(site)
    if not door:
        return False
    floor = row.position[0]
    birth_village = {1006: 1000, 2006: 2000, 3006: 3000, 4006: 4000}
    return floor == site[0] or birth_village.get(floor, floor) == door.source[0]


def room_info(row):
    roles = [("收件", row.recipient)]
    if row.sender is not None:
        roles.insert(0, ("发件", row.sender))
    return tuple((role, site, door_for(site)) for role, site in roles)


def first_selection(entries):
    # Highlight the actual parcel after a reload, even on a blocked character.
    return min(range(len(entries)), key=lambda i: (
        entries[i].completed, not entries[i].carried, not entries[i].accepted, not entries[i].focus,
        not local_destination(entries[i]), i
    )) if entries else None


class JournalDialog(tk.Toplevel):
    """An immutable view for one visit. Closing has no persistence effects."""

    def __init__(self, parent, entries, *, dirty):
        super().__init__(parent)
        self.withdraw()
        self.title("任务记录 · 四村委托")
        self.configure(bg=PAPER)
        self.transient(parent)
        self.rows = tuple(entries)
        self.visible = ()
        self._buttons = {}
        self.bind("<Escape>", self.dismiss)
        self.bind("<F6>", self.dismiss)
        self.protocol("WM_DELETE_WINDOW", self.dismiss)
        base = tkfont.nametofont("TkDefaultFont", root=parent)
        self.fonts = []
        for size, weight in ((0, "normal"), (1, "bold"), (5, "bold")):
            font = base.copy()
            font.configure(size=max(10, abs(base.cget("size")))+size, weight=weight)
            self.fonts.append(font)
        self.body_font, self.strong, self.heading = self.fonts

        header = tk.Frame(self, bg=GREEN, padx=18, pady=11)
        header.pack(fill="x")
        tk.Label(header, text="四村委托", font=self.heading, fg="white", bg=GREEN).pack(side="left")
        completed = sum(row.completed for row in self.rows)
        pending = sum(row.accepted and not row.completed for row in self.rows)
        self.summary = f"已完成 {completed} / {len(self.rows)}    已接取 {pending}"
        tk.Label(header, text=self.summary, font=self.body_font, bg=GREEN,
                 fg="#f2ecd9").pack(side="right")
        controls = tk.Frame(self, bg=PAPER)
        controls.pack(fill="x", padx=16, pady=(12, 8))
        for label in FILTERS:
            button = tk.Button(controls, text=label, font=self.body_font, borderwidth=0, padx=10,
                               pady=4, relief="flat", cursor="hand2", activebackground=EDGE,
                               command=lambda option=label: self.select_filter(option))
            button.pack(side="left", padx=(0, 5))
            self._buttons[label] = button
        tk.Label(controls, text="进度尚未存档" if dirty else "当前角色进度", font=self.body_font,
                 bg=PAPER, fg="#934218" if dirty else MUTED).pack(side="right")

        panes = tk.Frame(self, bg=PAPER)
        panes.pack(fill="both", expand=True, padx=16)
        panes.columnconfigure(0, weight=1, uniform="panes")
        panes.columnconfigure(1, weight=1, uniform="panes")
        panes.rowconfigure(0, weight=1)
        left = tk.Frame(panes, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right = tk.Frame(panes, bg=CARD, padx=15, pady=12, highlightthickness=1, highlightbackground=EDGE)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        style = ttk.Style(self)
        line = self.body_font.metrics("linespace")
        style.configure("Courier.Treeview", font=self.body_font, rowheight=line+10,
                        background=CARD, fieldbackground=CARD, foreground=INK)
        style.map("Courier.Treeview", background=[("selected", GREEN)], foreground=[("selected", "white")])
        self.table = ttk.Treeview(left, columns=("recipient", "level", "progress"), show="headings",
                                  selectmode="browse", style="Courier.Treeview", height=10)
        bar = ttk.Scrollbar(left, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        for key, title, width in (("recipient", "收件地图", 92), ("level", "等级", 75), ("progress", "状态", 124)):
            self.table.heading(key, text=title)
            self.table.column(key, width=width, minwidth=56, anchor="center")
        self.table.bind("<<TreeviewSelect>>", self._show_selected)
        self.title_text = tk.StringVar(master=self)
        self.detail = tk.Text(right, borderwidth=0, highlightthickness=0, bg=CARD, fg=INK, wrap="char",
                              width=1, height=1, padx=0, pady=0, font=self.body_font,
                              cursor="arrow", takefocus=False, spacing2=3, spacing3=5)
        self.detail.tag_configure("label", foreground=MUTED, font=self.body_font)
        self.detail.tag_configure("value", foreground=INK, font=self.strong)
        self.detail.tag_configure("note", foreground=GREEN, font=self.body_font, spacing1=6)
        title_bar = tk.Frame(right, bg=CARD)
        title_bar.pack(fill="x", pady=(0, 7))
        self.room_view = False
        self.room_button = ttk.Button(title_bar, text="查看入口", command=self.toggle_rooms)
        self.room_button.pack(side="right")
        tk.Label(title_bar, textvariable=self.title_text, font=self.heading, fg=GREEN, bg=CARD,
                 anchor="w").pack(side="left", fill="x", expand=True)
        separator = tk.Frame(right, bg=EDGE, height=1)
        separator.pack(fill="x", pady=(0, 8))
        scroll = ttk.Scrollbar(right, orient="vertical", command=self.detail.yview)
        scroll.pack(side="right", fill="y")
        self.detail.configure(yscrollcommand=scroll.set)
        self.detail.pack(fill="both", expand=True)
        footer = tk.Frame(self, bg=PAPER)
        footer.pack(fill="x", padx=16, pady=11)
        ttk.Button(footer, text="关闭", command=self.dismiss).pack(side="right")
        tk.Label(footer, text="仅供查阅。请到人物邻格交谈，地图坐标不代表路线已通行。",
                 fg=MUTED, bg=PAPER, font=self.body_font, wraplength=510, justify="left").pack(side="left")
        self.select_filter("全部")
        self.update_idletasks()
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        width = min(screen_w-40, max(770, self.body_font.measure("地图 4011   （19, 16）")*4+100))
        height = min(screen_h-80, max(510, 210 + 11*(line+10)))
        self.minsize(min(680, width), min(410, height))
        x = max(0, min(screen_w-width, parent.winfo_rootx()+(parent.winfo_width()-width)//2))
        y = max(0, min(screen_h-height, parent.winfo_rooty()+(parent.winfo_height()-height)//2))
        self.geometry(f"{width}x{height}+{x}+{y}")

    def select_filter(self, label):
        self.visible = filtered(self.rows, label)
        for name, button in self._buttons.items():
            selected = name == label
            button.configure(bg=GREEN if selected else PAPER, fg="white" if selected else INK)
        self.table.delete(*self.table.get_children())
        for i, row in enumerate(self.visible):
            lo, hi = row.bounds
            self.table.insert("", "end", iid=str(i), values=(row.recipient[0], f"{lo}–{hi}", row.status))
        index = first_selection(self.visible)
        if index is not None:
            item = str(index)
            self.table.focus(item)
            self.table.selection_set(item)
            self.table.see(item)
        self._show_selected()

    def toggle_rooms(self):
        if self.table.selection():
            self.room_view = not self.room_view
            self._render_detail()

    def _show_selected(self, _event=None):
        self.room_view = False
        self._render_detail()

    def _show_rooms(self, row):
        self.title_text.set("房间入口")
        self.detail.insert("end", "当前版本尚未开放时段入室。\n", "note")
        self.detail.insert("end", "当前位置   ", "label")
        self.detail.insert("end", location(row.position)+"\n", "value")
        rooms = room_info(row)
        current = door_at(row.position)
        if current:
            here, kind = current
            if kind == "A":
                _, x, y = here.source
                self.detail.insert("end", f"脚下是另一间房的门。本村委托入口在（{x}, {y}）。\n", "note")
            else:
                self.detail.insert("end", f"你正站在委托房间 {here.target[0]} 的门外。\n", "note")
        for role, site, door in rooms:
            if door is None:
                self.detail.insert("end", role+"入口尚未核实。\n", "label")
                continue
            self.detail.insert("end", role+"外门   ", "label")
            self.detail.insert("end", location(door.source)+"\n", "value")
            self.detail.insert("end", "室内人物   ", "label")
            self.detail.insert("end", location(site)+"\n", "value")
        clock = next((d for _, _, d in rooms if d is not None), None)
        if clock is not None:
            low, high = clock.units
            minutes, seconds = divmod(clock.seconds, 60)
            self.detail.insert("end", "原版时段资料\n", "note")
            self.detail.insert("end",
                f"M 门对应游戏时间单位 {low}–{high}。每个 {clock.period // 60} 分钟的周期内"
                f"约占 {minutes} 分 {seconds} 秒。本地角色没有同步时钟，无法据此推算开门时间。", "label")

    def _render_detail(self):
        selection = self.table.selection()
        self.room_button.configure(state="normal" if selection else "disabled",
                                   text="返回详情" if self.room_view else "查看入口")
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        if not selection:
            self.title_text.set("暂无记录")
            self.detail.insert("end", "此分类下没有委托，可切换到「全部」查看。", "label")
        elif self.room_view:
            self._show_rooms(self.visible[int(selection[0])])
        else:
            row = self.visible[int(selection[0])]
            self.title_text.set(row.status)
            fields = [("已携带" if row.carried else "条件", row.requirement), ("奖励", f"{row.reward} 石币")]
            if row.sender is not None:
                fields.append(("发件", location(row.sender)))
            fields.append(("收件", location(row.recipient)))
            for label, value in fields:
                self.detail.insert("end", label+"   ", "label")
                self.detail.insert("end", value+"\n", "value")
            if not row.completed and any(door and row.position[0] != site[0]
                                         for _, site, door in room_info(row)):
                self.detail.insert("end", "时段入口尚未开放。可查看外门位置。\n", "label")
            self.detail.insert("end", row.guidance, "note")
        self.detail.configure(state="disabled")
        self.detail.yview_moveto(0)

    def show(self):
        self.deiconify()
        self.grab_set()
        self.table.focus_set()
        self.wait_window()

    def dismiss(self, _event=None):
        self.destroy()
        return "break"
