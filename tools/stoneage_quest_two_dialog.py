"""Non-modal event 2 text and choices. No actor, transaction, save or logging."""
import tkinter as tk
from tkinter import font as tkfont, ttk

from tools.stoneage_quest_journal_desktop import CARD, EDGE, GREEN, INK, MUTED, PAPER, location


def _commands(win, reference, confirm):
    """Retire every callback before destruction, including re-entrant calls."""
    closed = False

    def destroyed(event):
        nonlocal closed
        if event.widget is win:
            closed = True

    def dismiss(_event=None):
        nonlocal closed
        if not closed:
            closed = True
            win.destroy()
        return "break"

    def inspect():
        if not closed:
            reference()

    def choose():
        if not closed and confirm is not None:
            dismiss()
            confirm()

    win.bind("<Destroy>", destroyed, add="+")
    win.bind("<Escape>", dismiss)
    win.protocol("WM_DELETE_WINDOW", dismiss)
    return dismiss, inspect, choose


def show_dialog(root, prompt, *, reference, confirm):
    return _show(root, prompt, reference, confirm, "任务 2", ("接取", "交付"))


def show_one(root, prompt, *, reference, confirm):
    return _show(root, prompt, reference, confirm, "任务 1", ("接取", "同意", "下一页", "领取", "交付"))


def show_chain(root, prompt, *, reference, confirm):
    return _show(root, prompt, reference, confirm, "任务 6/7/8", ("接取", "同意", "领取", "交付"))


def show_seventeen(root, prompt, *, reference, confirm):
    return _show(root, prompt, reference, confirm, "任务 17", ("接取",))


def _show(root, prompt, reference, confirm, badge, actions):
    """Show the exact local text. Only an explicit choice asks the caller to confirm."""
    try:
        title, site, body, hint, action = prompt.title, prompt.site, prompt.body, prompt.hint, prompt.action
    except AttributeError:
        raise ValueError("invalid quest dialog data") from None
    if (any(type(s) is not str or "\0" in s for s in (title, body, hint))
            or type(site) is not tuple or len(site) != 3 or any(type(n) is not int for n in site)
            or (action is not None and (type(action) is not str or action not in actions))
            or not callable(reference) or (confirm is not None and not callable(confirm))
            or (action is not None and confirm is None)):
        raise ValueError("invalid quest dialog data")

    base = tkfont.nametofont("TkDefaultFont", root=root)
    family, size = base.actual("family"), max(12, abs(int(base.cget("size"))))
    win = tk.Toplevel(root)
    win.withdraw()
    win.transient(root)
    win.title(title + " · 任务对话")
    win.configure(bg=PAPER)
    dismiss, inspect, choose = _commands(win, reference, confirm if action is not None else None)

    header = tk.Frame(win, bg=GREEN, padx=16, pady=10)
    header.pack(fill="x")
    tk.Label(header, text=badge, bg=GREEN, fg="#f2ecd9", font=(family, size-1)).pack(side="right")
    tk.Label(header, text=title, bg=GREEN, fg="white", font=(family, size+3, "bold")).pack(side="left")
    tk.Label(win, text=location(site), bg=PAPER, fg=MUTED, font=(family, size-1)).pack(
        anchor="w", padx=16, pady=7)

    footer = tk.Frame(win, bg=PAPER, padx=14, pady=10)
    footer.pack(side="bottom", fill="x")
    ttk.Button(footer, text="查看原参数", command=inspect).pack(side="left")
    if action is not None:
        ttk.Button(footer, text=action, command=choose).pack(side="right", padx=(8, 0))
    ttk.Button(footer, text="关闭", command=dismiss).pack(side="right")

    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    tk.Label(win, text=hint, bg=PAPER, fg=GREEN, font=(family, size), justify="left",
             wraplength=max(1, min(580, sw-96))).pack(side="bottom", anchor="w", padx=16, pady=(10, 0))
    card = tk.Frame(win, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    card.pack(fill="both", expand=True, padx=14)
    text = tk.Text(card, width=58, height=11, font=(family, size), wrap="char", bg=CARD, fg=INK,
                   padx=14, pady=10, spacing2=4, spacing3=5, cursor="arrow",
                   borderwidth=0, highlightthickness=0, exportselection=False)
    bar = ttk.Scrollbar(card, orient="vertical", command=text.yview)
    bar.pack(side="right", fill="y")
    text.configure(yscrollcommand=bar.set)
    text.pack(fill="both", expand=True)
    text.insert("1.0", body)
    text.configure(state="disabled")

    win.update_idletasks()
    width = max(1, min(sw-48, max(540, win.winfo_reqwidth())))
    height = max(1, min(sh-96, win.winfo_reqheight()))
    x = max(0, min(sw-width-16, root.winfo_rootx() + (root.winfo_width()-width)//2))
    y = max(0, min(sh-height-64, root.winfo_rooty() + (root.winfo_height()-height)//2))
    win.geometry(f"{width}x{height}+{x}+{y}")
    win.deiconify()
    text.focus_set()
    return win, text
