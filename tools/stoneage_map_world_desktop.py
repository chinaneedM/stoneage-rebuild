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
SAVE_KEY = "map-world-reference-r1"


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
        self.root.title("石器时代 · 原版参考世界 R1")
        toolbar=ttk.Frame(root)
        toolbar.pack(fill="x",padx=8,pady=6)
        ttk.Label(toolbar,text="出生地编号").pack(side="left")
        self.hometown=ttk.Combobox(toolbar,values=("1","2","3","4"),width=4,state="readonly")
        self.hometown.set("1")
        self.hometown.pack(side="left",padx=4)
        ttk.Button(toolbar,text="新游戏",command=self.new).pack(side="left",padx=3)
        ttk.Button(toolbar,text="继续游戏",command=self.resume).pack(side="left",padx=3)
        self.save_button=ttk.Button(toolbar,text="存档",command=self.save,state="disabled")
        self.save_button.pack(side="left",padx=3)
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
        return not self.dirty or messagebox.askyesno("未保存的地图进度","放弃未保存的进度？",parent=self.root)

    def _clear(self):
        self.canvas.delete("all")
        self.photo=None
        self.frame_receipt=None
        self._controls(False)

    def _position_label(self):
        p=self.session.player_position
        return f"地图 {p.floor_id} | 坐标 ({p.x}, {p.y})"

    def _pose(self,key,index):
        self.pose_key,self.pose_index=key,index
        setter=getattr(self.viewport,"set_actor_pose",None)
        if setter is not None:setter(key,index)

    def render(self,notice=""):
        self._clear()
        if self.session is None:return False
        try:
            region=self.facade.read_viewport(self.session,radius=self.radius)
            image,receipt=self.viewport.frame(region,self.session.player_position,size=self.size)
            if image.size!=self.size:
                raise ValueError("viewport canvas mismatch")
            self.photo=ImageTk.PhotoImage(image,master=self.root)
            self.canvas.create_image(0,0,anchor="nw",image=self.photo)
            self.frame_receipt=receipt
            self._controls(True)
            suffix=" | 服务器布局参考画面（非原客户端同一性认证）" if receipt.get("server_layout_reference") else ""
            self.status.set(self._position_label()+" | "+notice+suffix)
            return True
        except Exception as exc:
            self._clear()
            self.canvas.create_text(self.size[0]//2,self.size[1]//2,text="当前地图来源未通过画面准入",fill="white")
            self.status.set(self._position_label()+" | 画面不可用，移动及存档暂停。"+type(exc).__name__+"："+str(exc))
            return False

    def new(self):
        if not self._confirm_discard():return
        try:
            self.session=self.facade.new_game(int(self.hometown.get()))
            self.dirty=True
            self._pose("Down",0)
            self.render("新游戏（地图运行预览）")
            self.canvas.focus_set()
        except Exception as exc:
            self._clear()
            self.session=None
            self.status.set("新游戏失败："+str(exc))

    def resume(self):
        if not self._confirm_discard():return
        try:
            self.session=self.facade.continue_game(SAVE_KEY)
            self.dirty=False
            self._pose("Down",0)
            self.render("已读取存档")
            self.canvas.focus_set()
        except Exception as exc:
            self._clear()
            self.session=None
            self.status.set("读档失败："+str(exc))

    def save(self):
        if not self.ready or self.session is None:return
        try:
            self.facade.save_game(SAVE_KEY,self.session)
            self.dirty=False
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
                self._pose(key,index)
                self.render("地图传送" if result.resolution.warp_triggered else "移动")
            else:
                self.status.set(self._position_label()+" | 无法移动："+str(result.resolution.blocked_reason))
        except Exception as exc:
            self.status.set(self._position_label()+" | 移动未完成："+str(exc))

    def close(self):
        if self._confirm_discard():
            self.viewport.close()
            self.root.destroy()
