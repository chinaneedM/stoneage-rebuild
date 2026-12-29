"""Read-only courier and exchange log. The dialog receives display data, never a live session."""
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


def _gate_lines(gates):
    for i, (source, landing) in enumerate(gates, 1):
        yield f"{i}   入口   {location(source)}      落点   {location(landing)}", "label"


def one_lines(row):
    """Show the next stop first. Every leg has a fixed, measured departure."""
    guidance = {
        "ready": "请先空包前往地图 3110 接取，再去地图 20105 取件。",
        "active": "已接取。请保持空包，到地图 20105 交谈。读完六页后选择「领取」，获得物品 2401。",
        "carrying": "已取件。请带着第 1 格的 2401 回到地图 3110，与原人物交谈，在第二页选择「交付」。",
        "completed": "已交付 2401，收到回礼 2427。可以按下方路线步行回家。",
        None: "当前角色或物品不符合此任务的条件。已有物品与进度会保留。",
    }
    lines = [(f"出生村 {row.home}    当前位置   {location(row.position)}", "label"),
             (guidance[row.phase], "value")]
    route = row.route
    if route:
        lines.append(("请按下列固定起点对照路线，自行步行。到站后点击人物交谈。", "label"))
    for leg in route:
        lines.append((f"{leg.title}    从 {location(leg.start)} 出发", "note"))
        lines.extend(_gate_lines(leg.gates))
        if leg.speaker is None:
            lines.append((f"进屋后走到出生点   {location(leg.end)}", "value"))
        else:
            lines.append((f"站位   {location(leg.end)}    面向东侧人物   {location(leg.speaker)}", "value"))
    lines.extend((
        ("单机任务条件", "note"),
        ("第 3 或第 4 村出生，1 级、未转生、存活且未在战斗中。装备栏、宠物栏均为空，无宠物死亡记录。", "label"),
        ("请保留开局余额。本任务仅核对单机默认开局 1000 万。接取时须空包且没有其他任务进度。", "label"),
        ("取件后只携带本次领取的 2401，其他任务的同号物品不能替代。", "label"),
    ))
    return tuple(lines)


def chain_lines(row):
    from tools.stoneage_quest_chain_runtime import hint
    lines=[(f"出生村 {row.home}    当前位置   {location(row.position)}","label"),
           ("1号已完成。"+row.status,"value"),(hint(row.phase),"value")]
    if row.route:
        lines.append(("固定路线从标明的起点出发，请自行步行。若不在起点，请先回到已验收的路线。","label"))
    if row.phase==0:
        lines.append(("先按1号任务回乡路线返回本村出生点，再走下列路线。","label"))
    for leg in row.route:
        lines.append((f"{leg.title}    从 {location(leg.start)} 出发","note"))
        if not leg.gates and leg.start==leg.end:
            lines.append(("同一人物，关闭上一页后重新交谈。","label"))
        lines.extend(_gate_lines(leg.gates))
        lines.append((f"站位   {location(leg.end)}    面向{leg.facing}侧人物   {location(leg.speaker)}","value"))
    if row.followup:
        lines.append(("17号 · "+("可接取" if row.followup=="ready" else "已接取，待材料"),"note"))
        lines.append(("17号仅接取并领取2505；缺少2457、2458、2459。材料门未开放，不执行传送。","value"))
        lines.append(("以下是已验收的固定路线，请自行步行。","label"))
        for leg in row.followup_route:
            lines.append((f"{leg.title}    从 {location(leg.start)} 出发","note"))
            lines.extend(_gate_lines(leg.gates))
            lines.append((f"站位   {location(leg.end)}    面向{leg.facing}侧人物   {location(leg.speaker)}","value"))
    lines.extend((("奖励服务边界","note"),
        ("6号发宠尚未开放。两件2414必须保留；7、8号可先接续。完成8号后保留1206，不会重复发放。","label"),
        ("本单机流程只接受已验收的1号回礼、领物记录和精确背包，保持开局余额。","label")))
    return tuple(lines)


def two_lines(row):
    """Separate the fixed walk origins from the character's current position."""
    first, last = row.origin.item, row.target.item
    lines = [(f"出生村 {row.home}    当前位置   {location(row.position)}", "label")]
    if row.phase == "available":
        lines.append((f"请空包到地图 {row.origin.site[0]} 接取。取得信物 {first} 后，前往另一村交付。", "value"))
    elif row.phase == "active":
        lines.append((f"请保留背包第 1 格的信物 {first}。到另一村交付后，原格换得回礼 {last}。", "value"))
    elif row.phase == "completed":
        lines.append((f"已交付信物 {first}，第 1 格已收到回礼 {last}。再次查阅不会重复领取。", "value"))
    else:
        lines.append(("当前角色或物品与这项任务的条件不符。已有物品与进度会保留。", "value"))
    if row.route:
        lines.append(("路线从下列固定地点开始。请自行步行，到站后点击人物。", "label"))
    for start, gates, stop in row.route:
        title = "出生屋到接取点" if stop == row.origin else "接取点到交付点"
        lines.append((f"{title}    从 {location(start)} 出发", "note"))
        lines.extend(_gate_lines(gates))
        lines.append((f"站位   {location(stop.stand)}    面向{stop.facing}侧人物   {location(stop.site)}", "value"))
    lines.extend((
        ("单机任务条件", "note"),
        ("第一或第二村出生，1 级、未转生、存活且未在战斗中。装备栏、宠物栏均为空，无宠物死亡记录。", "label"),
        ("请保留开局余额。当前单机版核对默认开局 1000 万和创建草稿 100 万。任务不收费。", "label"),
        ("接取时须空包且没有任务进度。接取后只保留本任务进度和第 1 格的一件信物，完成后该格为回礼。", "label"),
        (f"信物 {first} 必须来自本次接取，其他任务的同号物品不能替代。", "value"),
    ))
    return tuple(lines)


def ticket_route_lines(row):
    """Render a fixed departure, never an estimate of the player's location."""
    from tools.stoneage_quest_exchange_guide import item_list
    lines = []
    for i, leg in enumerate(row.route):
        if i == 0:
            lines.append((f"从出发屋到地图 {leg.site[0]} 的票台", "note"))
            labels = ("出屋", "进门")
        else:
            lines.append((f"从本站到下一站 · 地图 {leg.site[0]}", "note"))
            lines.append(("整包条件  " + item_list(leg.offer.inputs), "label"))
            lines.append(("对应获得  " + item_list(leg.offer.outputs), "value"))
            labels = ("出门", "出村", "入村", "进门")
        for number, (label, (source, landing)) in enumerate(zip(labels, leg.gates, strict=True), 1):
            lines.append((f"{number}   {label}   {location(source)}", "value"))
            lines.append(("     落点   " + location(landing), "label"))
        lines.append((f"{len(labels)+1}   站位   {location(leg.counter)}", "value"))
        lines.append((f"面向东侧，与（{leg.site[1]}, {leg.site[2]}）的票台人物交谈。", "label"))
    if lines:
        lines.append(("仅供对照。通行和交换条件请到现场确认。", "note"))
    return tuple(lines)


def station_route_lines(row):
    """Describe an observed departure, keeping a level NPC distinct from a walkable gate."""
    path = row.station
    if path is None:
        return ()
    lines = []
    if not path.approach:
        a, b = path.origins
        lines.append((f"仅核实了从第 {a}、{b} 村出发的路线。", "note"))
        lines.append(("暂时无法核实从此角色的出发屋到本站的走法。这里只列站内位置。", "label"))
    else:
        home = path.approach[0][0][0] // 1000
        lines.append((f"从第 {home} 村出发屋到地图 {row.site[0]}", "note"))
        labels = ("出屋", "出村") if path.level else ("出屋", "出村", "进村", "进屋")
        for i, (label, (source, landing)) in enumerate(zip(labels, path.approach, strict=True), 1):
            lines.append((f"{i}   {label}   {location(source)}", "value"))
            lines.append(("     落点   " + location(landing), "label"))
        if path.level:
            actor, landing = path.level
            lines.append(("3   传送人物   " + location(actor), "value"))
            lines.append(("站在人物上下左右相邻的一格交谈。等级须大于 0。"
                          "若有「等级条件传送（参考）」，请核对目标后再确认。", "label"))
            lines.append(("     落点   " + location(landing), "label"))
            for i, (source, landing) in enumerate(path.interior, 4):
                lines.append((f"{i}   换层   {location(source)}", "value"))
                lines.append(("     落点   " + location(landing), "label"))
        if path.final_steps:
            lines.append((f"从最后的落点到站位，实走 {path.final_steps} 步。", "note"))
    lines.append(("站位   " + location(path.stand), "value"))
    lines.append(("人物   " + location(row.site), "value"))
    if row.counter:
        lines.append(("面向东侧，与同一排的柜台人物交谈。", "label"))
    elif row.site[0] == 3305:
        lines.append(("进屋时已在人物邻格，可原地交谈。离开后再踏回这格会回村。", "label"))
    else:
        lines.append(("站在人物西侧的相邻一格交谈。", "label"))
    lines.append(("材料来源尚未核实。通行和交换条件请在现场核对。", "note"))
    return tuple(lines)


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

    def __init__(self, parent, entries, *, dirty, exchanges=(), two=None, one=None, chain=None):
        if two is not None and (one is not None or chain is not None):
            raise ValueError("ambiguous hometown task")
        super().__init__(parent)
        self.withdraw()
        self.title("任务记录 · 四村委托")
        self.configure(bg=PAPER)
        self.transient(parent)
        self.rows = tuple(entries)
        self.exchanges = tuple(exchanges)
        self.one, self.two, self.chain = one, two, chain
        self.one_button = self.two_button = self.one_detail = self.two_detail = None
        self.in_one = self.in_two = self.in_chain = False
        self.chain_button = self.chain_detail = None
        self._save_label = "进度尚未存档" if dirty else "当前角色进度"
        self.in_guide = False
        self.guide_button = None
        self.last_filter = "全部"
        self.last_index = None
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
        self.heading_label = tk.Label(header, text="四村委托", font=self.heading, fg="white", bg=GREEN)
        self.heading_label.pack(side="left")
        if self.exchanges:
            self.guide_button = ttk.Button(header, text="查交换点", command=self.switch_page)
            self.guide_button.pack(side="left", padx=14)
        if self.one is not None:
            self.one_button = ttk.Button(header, text=f"1 号任务 · {one.status}", command=self.toggle_one)
            self.one_button.pack(side="left", padx=(6, 0))
        elif self.two is not None:
            self.two_button = ttk.Button(header, text=f"2 号任务 · {two.status}", command=self.toggle_two)
            self.two_button.pack(side="left", padx=(6, 0))
        if self.chain is not None:
            self.chain_button=ttk.Button(header,text=self.chain.label,command=self.toggle_chain)
            self.chain_button.pack(side="left",padx=(6,0))
        completed = sum(row.completed for row in self.rows)
        pending = sum(row.accepted and not row.completed for row in self.rows)
        self.summary = f"已完成 {completed} / {len(self.rows)}    已接取 {pending}"
        self.summary_label = tk.Label(header, text=self.summary, font=self.body_font, bg=GREEN, fg="#f2ecd9")
        self.summary_label.pack(side="right")
        self.pages = tk.Frame(self, bg=PAPER)
        self.pages.pack(fill="both", expand=True)
        toolbar = tk.Frame(self.pages, bg=PAPER)
        toolbar.pack(fill="x", padx=16, pady=(12, 8))
        self.filters = controls = tk.Frame(toolbar, bg=PAPER)
        controls.pack(side="left")
        if self.exchanges:
            self.search_bar = tk.Frame(toolbar, bg=PAPER)
            tk.Label(self.search_bar, text="地图号、物品名或编号", font=self.body_font,
                     bg=PAPER, fg=INK).pack(side="left", padx=(0, 6))
            self.query = tk.StringVar(master=self)
            self.search_box = ttk.Entry(self.search_bar, width=15, textvariable=self.query)
            self.search_box.pack(side="left")
            ttk.Button(self.search_bar, text="清空", width=6, command=lambda: self.query.set("")).pack(
                side="left", padx=5)
            self.only_matches = tk.BooleanVar(master=self, value=False)
            self.match_button = tk.Checkbutton(self.search_bar, text="仅看条件相符", bg=PAPER,
                                               font=self.body_font, variable=self.only_matches,
                                               command=self.refresh_guide)
            self.match_button.pack(side="left")
            self.query_trace = self.query.trace_add("write", self.refresh_guide)
        for label in FILTERS:
            button = tk.Button(controls, text=label, font=self.body_font, borderwidth=0, padx=10,
                               pady=4, relief="flat", cursor="hand2", activebackground=EDGE,
                               command=lambda option=label: self.select_filter(option))
            button.pack(side="left", padx=(0, 5))
            self._buttons[label] = button
        tk.Label(toolbar, text=self._save_label, font=self.body_font,
                 bg=PAPER, fg="#934218" if dirty else MUTED).pack(side="right")

        panes = tk.Frame(self.pages, bg=PAPER)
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
        self.route_view = False
        self.route_button = ttk.Button(title_bar, text="查看路线", command=self.toggle_route)
        self.detail_title = tk.Label(title_bar, textvariable=self.title_text, font=self.heading, fg=GREEN,
                                     bg=CARD, anchor="w")
        self.detail_title.pack(side="left", fill="x", expand=True)
        separator = tk.Frame(right, bg=EDGE, height=1)
        separator.pack(fill="x", pady=(0, 8))
        scroll = ttk.Scrollbar(right, orient="vertical", command=self.detail.yview)
        scroll.pack(side="right", fill="y")
        self.detail.configure(yscrollcommand=scroll.set)
        self.detail.pack(fill="both", expand=True)
        self.footer = footer = tk.Frame(self, bg=PAPER)
        footer.pack(fill="x", padx=16, pady=11)
        ttk.Button(footer, text="关闭", command=self.dismiss).pack(side="right")
        tk.Label(footer, text="仅供查阅。请到现场交谈，地图坐标不代表路线已通行。",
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

    def _build_task_page(self, lines):
        page = tk.Frame(self, bg=CARD, padx=16, pady=12, highlightthickness=1, highlightbackground=EDGE)
        text = tk.Text(page, borderwidth=0, highlightthickness=0, bg=CARD, fg=INK, wrap="char",
                       width=1, height=1, font=self.body_font, cursor="arrow", exportselection=False,
                       spacing2=3, spacing3=5)
        text.tag_configure("label", foreground=MUTED)
        text.tag_configure("value", font=self.strong)
        text.tag_configure("note", foreground=GREEN, font=self.strong, spacing1=7)
        scroll = ttk.Scrollbar(page, orient="vertical", command=text.yview)
        scroll.pack(side="right", fill="y")
        text.configure(yscrollcommand=scroll.set)
        text.pack(fill="both", expand=True)
        for line, tag in lines:
            text.insert("end", line+"\n", tag)
        text.configure(state="disabled")
        return page, text

    def toggle_one(self):
        if self.one is None or getattr(self,'in_chain',False):
            return
        if self.one_detail is None:
            self.one_page, self.one_detail = self._build_task_page(one_lines(self.one))
        self.in_one = not self.in_one
        self._show_task(self.in_one, "1 号任务", "取件往返", self.one.status,
                        self.one_button, self.one_page, self.one_detail)

    def toggle_two(self):
        if self.two is None:
            return
        if self.two_detail is None:
            self.two_page, self.two_detail = self._build_task_page(two_lines(self.two))
        self.in_two = not self.in_two
        self._show_task(self.in_two, "2 号任务", "两村信物", self.two.status,
                        self.two_button, self.two_page, self.two_detail)

    def toggle_chain(self):
        if self.chain is None or self.in_one or self.in_two:
            return
        if self.chain_detail is None:
            self.chain_page,self.chain_detail=self._build_task_page(chain_lines(self.chain))
        self.in_chain=not self.in_chain
        self._show_task(self.in_chain,self.chain.label,"连续委托",self.chain.status,
                        self.chain_button,self.chain_page,self.chain_detail)
        if not self.in_chain:
            self.chain_button.configure(text=self.chain.label)

    def _show_task(self, visible, title, name, status, button, page, text):
        others=[b for b in (getattr(self,"one_button",None),getattr(self,"two_button",None),
                             getattr(self,"chain_button",None)) if b is not None and b is not button]
        if visible:
            self._previous_header = self.title(), self.heading_label.cget("text"), self.summary_label.cget("text")
            self.pages.pack_forget()
            for other in others:
                other.pack_forget()
            if self.guide_button is not None:
                self.guide_button.pack_forget()
            self.title(f"任务记录 · {title}")
            self.heading_label.configure(text=f"{title} · {name}")
            self.summary_label.configure(text=f"{status}    {self._save_label}")
            button.configure(text="返回交换点" if self.in_guide else "返回委托")
            page.pack(fill="both", expand=True, before=self.footer, padx=16, pady=(12, 0))
            text.yview_moveto(0)
            text.focus_set()
        else:
            page.pack_forget()
            self.pages.pack(fill="both", expand=True, before=self.footer)
            if self.guide_button is not None:
                self.guide_button.pack(side="left", padx=14, before=button)
            window_title, heading, summary = self._previous_header
            self.title(window_title)
            self.heading_label.configure(text=heading)
            self.summary_label.configure(text=summary)
            button.configure(text=f"{title} · {status}")
            for other in others:
                other.pack(side="left",padx=(6,0))
            self.table.focus_set()

    def switch_page(self):
        if self.in_one or self.in_two or self.in_chain or not self.exchanges:
            return
        if self.in_guide:
            self.in_guide = False
            self.search_bar.pack_forget()
            self.filters.pack(side="left")
            self.heading_label.configure(text="四村委托")
            self.summary_label.configure(text=self.summary)
            self.guide_button.configure(text="查交换点")
            self.title("任务记录 · 四村委托")
            self.room_button.pack(side="right", before=self.detail_title)
            self._headings(("收件地图", "等级", "状态"))
            self.select_filter(self.last_filter, restore=self.last_index)
        else:
            selected = self.table.selection()
            self.last_index = int(selected[0]) if selected else None
            self.in_guide = True
            self.filters.pack_forget()
            self.search_bar.pack(side="left")
            self.heading_label.configure(text="交换点")
            self.guide_button.configure(text="返回委托")
            self.title("任务记录 · 交换点")
            self.room_button.pack_forget()
            self._headings(("人物地图", "坐标", "当前条件"))
            self.refresh_guide()
        self.table.focus_set()

    def _headings(self, headings):
        for column, text in zip(("recipient", "level", "progress"), headings, strict=True):
            self.table.heading(column, text=text)

    def refresh_guide(self, *_args):
        if not self.in_guide:
            return
        from tools.stoneage_quest_exchange_guide import search
        self.visible = search(self.exchanges, self.query.get(), self.only_matches.get())
        self.table.delete(*self.table.get_children())
        current = self.rows[0].position[0] if self.rows else None
        for i, row in enumerate(self.visible):
            floor, x, y = row.site
            self.table.insert("", "end", iid=str(i), values=(floor, f"{x}, {y}", row.status))
        self.summary_label.configure(text=f"显示 {len(self.visible)} / {len(self.exchanges)} 处")
        if self.visible:
            index = min(range(len(self.visible)), key=lambda i: (
                not self.visible[i].matches, self.visible[i].site[0] != current, i))
            self.table.focus(str(index))
            self.table.selection_set(str(index))
            self.table.see(str(index))
        self._show_selected()

    def _show_guide(self, selection):
        from tools.stoneage_quest_exchange_guide import item_list
        if not selection:
            self.title_text.set("未找到交换点")
            self.detail.insert("end", "可清空搜索内容，或取消「仅看条件相符」查看其他站点。", "label")
            return
        row = self.visible[int(selection[0])]
        if self.route_view and row.has_directions:
            if row.ticket:
                self.title_text.set("票台路线")
                lines = ticket_route_lines(row)
            else:
                self.title_text.set("交换点路线" if row.station.approach else "站位参考")
                lines = station_route_lines(row)
            for line, tag in lines:
                self.detail.insert("end", line+"\n", tag)
            return
        self.title_text.set("村内票台" if row.ticket else "物品交换")
        self.detail.insert("end", location(row.site)+"\n", "value")
        if row.counter:
            _, x, y = row.counter
            self.detail.insert("end", f"请走到（{x}, {y}）面向东侧柜台。\n", "label")
        self.detail.insert("end", row.reason+"\n", "note")
        self.detail.insert("end", "每项都按完整背包从第 1 格起核对，每格一件，顺序也要一致。\n", "label")
        choices = (row.issue, *row.offers) if row.issue else row.offers
        for i, offer in enumerate(choices, 1):
            title = "空背包领票" if not offer.inputs else f"组合 {i - int(row.issue is not None)}"
            if offer.matches:
                title += "    条件相符"
            if offer.keyword:
                title += "    需原词"
            self.detail.insert("end", title+"\n", "note")
            if offer.inputs:
                self.detail.insert("end", "交出  "+item_list(offer.inputs)+"\n", "label")
            self.detail.insert("end", "获得  "+item_list(offer.outputs)+"\n", "value")

    def select_filter(self, label, *, restore=None):
        self.last_filter = label
        self.visible = filtered(self.rows, label)
        for name, button in self._buttons.items():
            selected = name == label
            button.configure(bg=GREEN if selected else PAPER, fg="white" if selected else INK)
        self.table.delete(*self.table.get_children())
        for i, row in enumerate(self.visible):
            lo, hi = row.bounds
            self.table.insert("", "end", iid=str(i), values=(row.recipient[0], f"{lo}–{hi}", row.status))
        index = restore if restore is not None and 0 <= restore < len(self.visible) else first_selection(self.visible)
        if index is not None:
            item = str(index)
            self.table.focus(item)
            self.table.selection_set(item)
            self.table.see(item)
        self._show_selected()

    def toggle_rooms(self):
        if not self.in_guide and self.table.selection():
            self.room_view = not self.room_view
            self._render_detail()

    def toggle_route(self):
        selected = self.table.selection()
        if self.in_guide and selected and self.visible[int(selected[0])].has_directions:
            self.route_view = not self.route_view
            self._render_detail()

    def _show_selected(self, _event=None):
        self.room_view = False
        self.route_view = False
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
        if self.in_guide and selection and self.visible[int(selection[0])].has_directions:
            self.route_button.configure(text="返回组合" if self.route_view else "查看路线")
            self.route_button.pack(side="right", before=self.detail_title)
        else:
            self.route_button.pack_forget()
        self.room_button.configure(state="normal" if selection else "disabled",
                                   text="返回详情" if self.room_view else "查看入口")
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        if self.in_guide:
            self._show_guide(selection)
        elif not selection:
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

    def destroy(self):
        # The Tcl variable outlives the entry widget unless its callback
        # is removed. Reopening F6 must not retain old private item labels.
        if getattr(self, "query_trace", None):
            self.query.trace_remove("write", self.query_trace)
            self.query_trace = None
        super().destroy()

    def dismiss(self, _event=None):
        self.destroy()
        return "break"
