"""Non-modal viewer for an already selected local message."""
import tkinter as tk
from tkinter import font as tkfont, ttk

from tools.stoneage_quest_journal_desktop import CARD, EDGE, GREEN, INK, MUTED, PAPER, location


def show_note(root, note, *, reference=None):
    """Display verbatim text. Only the caller can provide a parameter lookup."""
    title, body, site = note.title, note.text, note.site
    if (type(title) is not str or type(body) is not str or type(site) is not tuple
            or len(site) != 3 or any(type(n) is not int for n in site)
            or (reference is not None and not callable(reference))):
        raise ValueError("invalid mine note display data")

    base = tkfont.nametofont("TkDefaultFont", root=root)
    family, size = base.actual("family"), max(12, abs(int(base.cget("size"))))
    win = tk.Toplevel(root)
    win.withdraw()
    win.transient(root)
    win.title(title + " · 原文查阅")
    win.configure(bg=PAPER)

    def dismiss(_event=None):
        win.destroy()
        return "break"

    win.bind("<Escape>", dismiss)
    win.protocol("WM_DELETE_WINDOW", dismiss)
    header = tk.Frame(win, bg=GREEN, padx=16, pady=10)
    header.pack(fill="x")
    tk.Label(header, text="原文查阅 · 空包分支", bg=GREEN, fg="#f2ecd9",
             font=(family, size-1)).pack(side="right")
    tk.Label(header, text=title, bg=GREEN, fg="white", font=(family, size+3, "bold")).pack(side="left")
    tk.Label(win, text=location(site), bg=PAPER, fg=MUTED, font=(family, size-1)).pack(
        anchor="w", padx=16, pady=7)

    if getattr(note, "parts", 1)==9:
        tk.Label(win, text="九段资料按文件顺序列出，原版翻页顺序待核。", bg=PAPER, fg=GREEN,
                 font=(family, size-1)).pack(anchor="w", padx=16, pady=(0, 6))

    footer = tk.Frame(win, bg=PAPER, padx=14, pady=10)
    footer.pack(side="bottom", fill="x")
    ttk.Button(footer, text="关闭", command=dismiss).pack(side="right")
    if reference is not None:
        ttk.Button(footer, text="查看原参数", command=reference).pack(side="right", padx=8)
    tk.Label(footer, text="不接取任务，不扣物或发奖", bg=PAPER, fg=GREEN,
             font=(family, size-1), wraplength=260, justify="left").pack(side="left")

    card = tk.Frame(win, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    card.pack(fill="both", expand=True, padx=14)
    text = tk.Text(card, width=58, height=16 if getattr(note,"parts",1)==9 else 9, font=(family, size), wrap="char",
                   bg=CARD, fg=INK, padx=14, pady=10, spacing2=4, spacing3=5,
                   borderwidth=0, highlightthickness=0, exportselection=False, cursor="arrow")
    bar = ttk.Scrollbar(card, orient="vertical", command=text.yview)
    bar.pack(side="right", fill="y")
    text.configure(yscrollcommand=bar.set)
    text.pack(fill="both", expand=True)
    text.insert("1.0", body)
    text.configure(state="disabled")

    win.update_idletasks()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    width = max(1, min(sw-48, max(540, win.winfo_reqwidth())))
    height = max(1, min(sh-96, win.winfo_reqheight()))
    x = max(0, min(sw-width-16, root.winfo_rootx() + (root.winfo_width()-width)//2))
    y = max(0, min(sh-height-64, root.winfo_rooty() + (root.winfo_height()-height)//2))
    win.geometry(f"{width}x{height}+{x}+{y}")
    win.deiconify()
    text.focus_set()
    return win, text
