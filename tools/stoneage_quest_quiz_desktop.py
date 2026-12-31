"""Explicitly bound modern quiz dialog, on the existing desktop session.

Only joint acceptance binds this candidate. No production switch, save,
natural ticket grant or network service. Labels are modern; private source
question, choices, start and result text remain in local memory.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from types import MappingProxyType

from tools import stoneage_quest_quiz_world_transaction as world
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_owner_inputs as owner
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_journal_desktop import CARD, EDGE, GREEN, INK, MUTED, PAPER
from tools.stoneage_quiz_usage_probe import field


def starts(npc_dir):
    out={}
    for r in owner.manifest()["sites"]:
        raw=owner.read_exact(owner.child(npc_dir,r["argument"]),r["argument_pin"])
        value=field(world.model._merged(raw),b"StartMsg")
        require(type(value) is bytes and value and b"\0" not in value,"invalid start text")
        out[r["floor"]]=value.decode("cp950","strict")
    return MappingProxyType(out)


class DesktopBinding:
    def __init__(self,controller,start_text,source):
        require(type(controller) is world.WorldController and callable(source)
                and set(start_text)==set(controller._sources)
                and all(type(v) is str and v and "\0" not in v for v in start_text.values()),
                "unqualified desktop quiz binding")
        self.controller=controller
        self.starts=MappingProxyType(dict(start_text))
        self.source=source
        self.dialog=None
        self.keys=frozenset(r["key"] for r in controller._sources.values())

    def blocked(self):
        return self.dialog is not None or not self.controller.save_allowed()


def binding(app):
    b=getattr(getattr(app,"npc_visuals",None),"quest_quiz_desktop",None)
    return b if type(b) is DesktopBinding else None


def guard(app):
    b=binding(app)
    if b is None or not b.blocked():
        return False
    app.status.set(app._position_label()+" | 请先结束当前答题或完成结算。")
    return True


def visit(app,key):
    b=binding(app)
    if b is None or key not in b.keys:
        return False
    if b.dialog is not None:
        if b.dialog.window.winfo_exists():
            b.dialog.window.lift()
            b.dialog.window.focus_set()
        return True
    if (not app.ready or app.session is None or app.facade is not b.controller.facade
            or app.npc_visuals is not b.controller.pack or not b.controller.save_allowed()
            or getattr(app,"_switching",False) or getattr(app,"_saving",False)):
        return True
    state=app.session
    quote=b.controller.open(key,state,app.npc_visible_keys)
    if quote is None:
        app.status.set(app._position_label()+" | 答题条件未满足：请核对站位、入场券及任务状态。")
        return True
    b.dialog=Dialog(app,b,key,state,quote)
    return True


class Dialog:
    """One local grab, one-use per-render button closures, one canonical session."""
    def __init__(self,app,b,key,state,quote):
        self.app,self.binding,self.key=app,b,key
        self.expected,self.token=state,quote
        self.phase="admission"
        self.serial,self.busy,self.closed=0,False,False
        win=self.window=tk.Toplevel(app.root)
        win.withdraw();win.transient(app.root);win.title("猜谜答题");win.configure(bg=PAPER)
        win.protocol("WM_DELETE_WINDOW",self.dismiss)
        win.bind("<Escape>",lambda _:self.dismiss())
        win.bind("<Destroy>",self.destroyed,add="+")
        head=tk.Frame(win,bg=GREEN,padx=16,pady=10);head.pack(fill="x")
        tk.Label(head,text="猜谜答题",bg=GREEN,fg="white",font=("TkDefaultFont",14,"bold")).pack(side="left")
        self.progress=tk.Label(head,bg=GREEN,fg="white");self.progress.pack(side="right")
        card=tk.Frame(win,bg=CARD,highlightthickness=1,highlightbackground=EDGE)
        card.pack(fill="both",expand=True,padx=12,pady=10)
        self.body=tk.Text(card,width=54,height=7,wrap="char",bg=CARD,fg=INK,padx=12,pady=8,
                          borderwidth=0,highlightthickness=0,exportselection=False)
        scroll=ttk.Scrollbar(card,orient="vertical",command=self.body.yview)
        scroll.pack(side="right",fill="y")
        self.body.configure(yscrollcommand=scroll.set);self.body.pack(fill="both",expand=True)
        self.note=tk.StringVar(master=win,value="")
        tk.Label(win,textvariable=self.note,bg=PAPER,fg=MUTED,justify="left",wraplength=480).pack(
            fill="x",padx=14,pady=(0,8))
        self.footer=tk.Frame(win,bg=PAPER,padx=12,pady=8);self.footer.pack(fill="x")
        self.actions={};self.input=None
        self.refresh()
        win.update_idletasks();win.deiconify();win.update_idletasks()
        win.grab_set();win.focus_set()

    def destroyed(self,event):
        if event.widget is self.window:
            self.closed=True;self.serial+=1
            if self.binding.dialog is self:self.binding.dialog=None

    def _retire(self):
        self.closed=True;self.serial+=1
        if self.binding.dialog is self:self.binding.dialog=None
        if self.window.winfo_exists():
            self.window.grab_release();self.window.destroy()

    def _body(self,text):
        self.body.configure(state="normal")
        self.body.delete("1.0","end");self.body.insert("1.0",text)
        self.body.configure(state="disabled")

    def _button(self,key,label,action):
        generation=self.serial
        def command():
            if (self.closed or self.busy or generation!=self.serial
                    or self.binding.dialog is not self):
                return
            self.busy=True
            try:
                action()
            except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError,StopIteration):
                if not self.closed:
                    self.note.set("操作未通过核验，已保留当前会话。")
            finally:
                self.busy=False
        button=ttk.Button(self.footer,text=label,command=command)
        button.pack(fill="x",pady=2);self.actions[key]=button

    def refresh(self):
        self.serial+=1
        for child in self.footer.winfo_children():child.destroy()
        self.actions={};self.input=None;self.note.set("")
        if self.phase=="admission":
            q=self.token
            self.progress.configure(text="入场确认")
            self._body(self.binding.starts[q.site.floor])
            name=self.binding.controller._base._views[q.item]["name"]
            self.note.set(f"确认后扣除背包第 {q.slot+1} 格的一张{name}。中途退出不退票。")
            self._button("confirm","确认入场",self.confirm)
            self._button("cancel","取消",self.cancel)
        elif self.phase=="question":
            v=self.token.view
            self.progress.configure(text=f"第 {v.number} / {v.count} 题")
            self._body(v.text)
            if v.kind==4:
                self.input=ttk.Entry(self.footer)
                self.input.pack(fill="x",pady=(0,4));self.input.focus_set()
                self._button("submit","提交答案",lambda:self.answer(self.input.get()))
            else:
                require(v.kind in (1,2) and len(v.options)=={1:2,2:3}[v.kind],
                        "different numeric window")
                for i,text in enumerate(v.options,1):
                    self._button(i,f"{i}. {text}",lambda i=i:self.answer(i))
            self._button("cancel","退出答题（不退票）",self.cancel)
        elif self.phase=="completion":
            c=self.token
            self.progress.configure(text="答题结束")
            self._body(c.message or "")
            self.note.set(f"得分 {c.score}。请完成结算；若暂时受阻可重试。")
            self._button("settle","结算",self.settle)
            self._button("abandon","放弃未保存进度并退出游戏",self.abandon)
        else:raise ValueError("invalid quiz dialog phase")

    def _same(self):
        return self.app.session is self.expected and self.app.facade is self.binding.controller.facade

    def confirm(self):
        if self.phase!="admission" or not self._same() or not self.app.ready:
            self.note.set("会话已变化，请取消后重新交谈。");return
        updated,token=self.binding.controller.confirm(self.key,self.expected,
            self.app.npc_visible_keys,self.token,True,self.binding.source)
        if type(token) is not tx.Turn:
            self.note.set("入场未获准，未扣票。请取消后重新交谈。");return
        self.expected,self.token,self.phase=updated,token,"question"
        self.app.session,self.app.dirty=updated,True
        self.refresh()
        self.app._show_quest_result(updated)

    def answer(self,value):
        if self.phase!="question" or not self._same():
            self.note.set("当前会话已变化，不能提交。");return
        same,token=self.binding.controller.answer(self.key,self.expected,
            self.app.npc_visible_keys,self.token,value,self.binding.source)
        if same is not self.expected or type(token) not in (tx.Turn,tx.Completion):
            self.note.set("本次答题未获准，已保留题目。");return
        self.token=token
        self.phase="completion" if type(token) is tx.Completion else "question"
        self.refresh()

    def cancel(self):
        if self.phase=="admission":
            self.binding.controller.confirm(self.key,self.expected,
                self.app.npc_visible_keys,self.token,False,self.binding.source)
            self._retire()
        elif self.phase=="question":
            if not self._same():
                self.note.set("会话已变化，不能修改存档。");return
            same,status=self.binding.controller.cancel(self.key,self.expected,self.token)
            if same is self.expected and status=="cancelled":
                self._retire()
                self.app.status.set(self.app._position_label()+" | 已退出答题，已扣票券不退还。")
                self.app.canvas.focus_set()
            else:self.note.set("当前答题不能取消。")
        else:self.note.set("已完成的答题须结算，或明确放弃未保存的游戏进度。")

    def dismiss(self):
        if not self.busy and not self.closed:self.cancel()
        return "break"

    def settle(self):
        if self.phase!="completion" or not self._same():
            self.note.set("会话已变化，暂不能结算。");return
        updated,status=self.binding.controller.settle(self.key,self.expected,
            self.app.npc_visible_keys,self.token)
        if status!="settled":
            self.note.set("结算暂缓，奖励和位置尚未提交。可以重试。");return
        # Keep the canonical committed state if the renderer enters recovery.
        self.app.session,self.app.dirty=updated,True
        self._retire()
        self.app.render("答题结算完成，尚未存档")

    def abandon(self):
        if self.phase!="completion" or not self._same():return
        if not messagebox.askyesno("退出游戏","放弃全部未保存进度并退出游戏？",
                                   default="no",parent=self.window):return
        self.app._stop_npc_animation()
        self.app.viewport.close()
        self._retire()
        self.app.root.destroy()
