"""Tk input/presentation adapter over one canonical local game session."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import ImageTk
from tools.stoneage_local_application_facade import LocalApplicationFacade
from tools.stoneage_singleplayer_domain import MapPosition

# Screen directions for the existing (x+y)*32, (y-x)*24 projection.
DIRECTIONS = {
    "Up": (1,-1), "Down": (-1,1), "Left": (-1,-1), "Right": (1,1),
    "q": (0,-1), "e": (1,0), "z": (-1,0), "c": (0,1),
}
# Same canonical save codec and directory. R1 remains a read-only source.
LEGACY_SAVE_KEY = "map-world-reference-r1"
SAVE_KEY = "world-reference-r2"


def session_summary(session):
    """Only the current world snapshot supplies roster and inventory counts."""
    state = session.player_state
    fields = state.character.fields if state.character is not None else {}
    name = " ".join(str(fields.get("name") or "").split())[:14] or "未命名"
    slot = state.default_pet_slot
    selected = "" if slot is None else f"（默认第 {slot.value + 1} 栏）"
    return f"{name}  |  持有宠物 {len(state.pets)}{selected}  |  物品 {len(state.inventory)} 格"


class MapWorldDesktop:
    def __init__(self, root, facade, viewport, *, radius=8, size=(960,640)):
        if not isinstance(facade,LocalApplicationFacade):
            raise TypeError("canonical application facade required")
        self.root=root
        self.facade=facade
        self.viewport=viewport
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
        self.summary=tk.StringVar(value="")
        self.root.title("石器时代 · 原版参考世界 R2")
        toolbar=ttk.Frame(root)
        toolbar.pack(fill="x",padx=8,pady=6)
        ttk.Label(toolbar,text="出生地编号").pack(side="left")
        self.hometown=ttk.Combobox(toolbar,values=("1","2","3","4"),width=4,state="readonly")
        self.hometown.set("1")
        self.hometown.pack(side="left",padx=4)
        ttk.Button(toolbar,text="新游戏",command=self.new).pack(side="left",padx=3)
        ttk.Button(toolbar,text="继续游戏",command=self.resume).pack(side="left",padx=3)
        self.legacy_button=ttk.Button(toolbar,text="读取旧地图档",command=self.load_legacy)
        self.legacy_button.pack(side="left",padx=3)
        self.save_button=ttk.Button(toolbar,text="存档",command=self.save,state="disabled")
        self.save_button.pack(side="left",padx=3)
        ttk.Label(toolbar,textvariable=self.summary).pack(side="right",padx=6)
        ttk.Label(root,text="方向键按画面方向移动；Q E Z C 斜向移动｜人物为原图候选预览（未认证原生动作）；未载入素材则显示位置标记").pack(fill="x",padx=8)
        self.canvas=tk.Canvas(root,width=size[0],height=size[1],bg="#11232a",highlightthickness=0)
        self.canvas.pack(padx=8,pady=4)
        self.status=tk.StringVar(value="请选择新游戏或继续游戏")
        ttk.Label(root,textvariable=self.status,wraplength=size[0]).pack(fill="x",padx=8,pady=4)
        self.controls=ttk.Frame(root)
        self.controls.pack(pady=4)
        self.move_buttons=[]
        for key,label in (("Left","←"),("Up","↑"),("Down","↓"),("Right","→"),("q","↖"),("e","↗"),("z","↙"),("c","↘")):
            button=ttk.Button(self.controls,text=label,width=4,command=lambda k=key:self.move(k),state="disabled")
            button.pack(side="left",padx=2)
            self.move_buttons.append(button)
            root.bind("<KeyPress-"+key+">",lambda event,k=key:self.keypress(k))
        root.protocol("WM_DELETE_WINDOW",self.close)

    def keypress(self,key):
        # Never let typing in a control trigger game movement.
        if self.root.focus_get() is self.hometown:
            return None
        self.move(key)
        return "break"

    def _controls(self,enabled):
        self.ready=bool(enabled)
        for b in (self.save_button,*self.move_buttons):
            b.configure(state="normal" if enabled else "disabled")

    def _confirm_discard(self):
        return not self.dirty or messagebox.askyesno("未保存的进度","放弃未保存的进度？",default="no",parent=self.root)

    def _clear(self):
        self.canvas.delete("all")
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

    def _prepare_frame(self, session):
        region = self.facade.read_viewport(session, radius=self.radius)
        image, receipt = self.viewport.frame(region, session.player_position, size=self.size)
        if image.size != self.size:
            raise ValueError("viewport canvas mismatch")
        photo = ImageTk.PhotoImage(image, master=self.root)
        suffix = " | 服务器布局参考画面（非原客户端同一性认证）" if receipt.get("server_layout_reference") else ""
        return photo, receipt, session_summary(session), suffix

    def _display(self, session, frame, notice):
        photo, receipt, summary, suffix = frame
        # Create first. A rejected image must not clear the current canvas.
        previous = self.canvas.find_all()
        self.canvas.create_image(0, 0, anchor="nw", image=photo)
        for item in previous:
            self.canvas.delete(item)
        self.session = session
        self.photo, self.frame_receipt = photo, receipt
        self.summary.set(summary)
        self._controls(True)
        self.status.set(self._position_label()+" | "+notice+suffix)

    def render(self, notice=""):
        if self.session is None:
            return False
        try:
            self._display(self.session, self._prepare_frame(self.session), notice)
            return True
        except Exception as exc:
            # A completed walk already changed the canonical position.
            self._unavailable(exc)
            return False

    def _unavailable(self, exc):
        self._clear()
        self.canvas.create_text(self.size[0]//2, self.size[1]//2,
                                text="当前地图来源未通过画面准入", fill="white")
        self.status.set(self._position_label()+" | 画面不可用，移动及存档暂停。"+str(exc))

    def new(self):
        self._open(start=True)

    def resume(self):
        self._open()

    def load_legacy(self):
        self._open(legacy=True)

    def _open(self, *, start=False, legacy=False):
        if not self._confirm_discard():
            return
        previous_pose = self.pose_key, self.pose_index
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
                        legacy = revision is None
                    key = LEGACY_SAVE_KEY if legacy else SAVE_KEY
                    if legacy and self.facade.save_revision(key) is None:
                        raise ValueError("未找到旧地图档，可选择新游戏")
                    candidate = self.facade.continue_game(key)
                    notice = "已读取旧地图档，存档时另存为新版" if legacy else "已读取存档"
                self._pose("Down", 0)
                self._display(candidate, self._prepare_frame(candidate), notice)
        except Exception as exc:
            if (self.pose_key, self.pose_index) != previous_pose:
                self._pose(*previous_pose)
            label = "新游戏" if start else "读档"
            self.status.set(label+"失败："+str(exc))
            return
        self.dirty = start
        self.revision = revision
        self.canvas.focus_set()

    def save(self):
        if not self.ready or self.session is None:
            return
        try:
            current = self.facade.save_revision(SAVE_KEY)
            if self.revision is None and current is not None:
                if not messagebox.askyesno("已有新版存档", "覆盖已有的新版进度？旧地图档会保留。",
                                          default="no", parent=self.root):
                    return
                if self.facade.save_revision(SAVE_KEY) != current:
                    raise ValueError("确认期间存档已更改，请先核对进度")
            elif current != self.revision:
                raise ValueError("存档已在别处更改，请先核对进度")
            self.facade.save_game(SAVE_KEY, self.session)
            self.revision = self.facade.save_revision(SAVE_KEY)
            self.dirty = False
            self.status.set(self._position_label()+" | 已存档")
        except Exception as exc:
            self.status.set(self._position_label()+" | 存档失败："+str(exc))

    def move(self,key):
        if not self.ready or self.session is None or key not in DIRECTIONS:return
        p=self.session.player_position
        dx,dy=DIRECTIONS[key]
        try:
            result=self.facade.move_one_cell(self.session,destination=MapPosition(p.floor_id,p.x+dx,p.y+dy))
            # Adopt the coordinator's final position even if a warp changes floors.
            self.session=result.session
            if result.resolution.moved:
                self.dirty=True
                # Presentation only; blocked moves never advance the pose.
                # Step-driven preview, not native time-based animation.
                index=0 if result.resolution.warp_triggered else ((self.pose_index+1)%4 if key==self.pose_key else 0)
                try:
                    self._pose(key,index)
                except Exception as exc:
                    self._unavailable(exc)
                    return
                self.render("地图传送" if result.resolution.warp_triggered else "移动")
            else:
                self.status.set(self._position_label()+" | 无法移动："+str(result.resolution.blocked_reason))
        except Exception as exc:
            self.status.set(self._position_label()+" | 移动未完成："+str(exc))

    def close(self):
        if self._confirm_discard():
            self.viewport.close()
            self.root.destroy()
