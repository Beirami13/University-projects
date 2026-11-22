import csv
import glob
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from lexer import Lexer, TableError

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
TESTS_DIR = os.path.join(BASE, "tests")

KEYWORDS = {"KW_IF", "KW_INT"}
NUMBERS = {"INT_LIT"}
OPERATORS = {"PLUS", "MUL", "ASSIGN", "LPAREN", "RPAREN"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("تحلیل‌گر لغوی NovaScript+ - فاز اول")
        self.geometry("1320x820")
        self.minsize(980, 640)
        self.lexer = None
        self.dfa_path = os.path.join(DATA_DIR, "dfa_table.csv")
        self.classes_path = os.path.join(DATA_DIR, "char_classes.csv")
        self.tokens_path = os.path.join(DATA_DIR, "tokens.csv")
        self.current_file = None
        self.last_result = None

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        families = set(tkfont.families())
        mono = next((f for f in ("Consolas", "DejaVu Sans Mono", "Menlo", "Courier New", "Courier")
                     if f in families), "TkFixedFont")
        self.mono = tkfont.Font(family=mono, size=11)
        self.mono_small = tkfont.Font(family=mono, size=10)
        self.ui_bold = tkfont.Font(family=tkfont.nametofont("TkDefaultFont").actual("family"), size=10, weight="bold")

        self._build_toolbar()
        self._build_tabs()
        self._build_status()
        self.bind("<F5>", lambda e: self.run_scan())
        self.bind("<Control-Return>", lambda e: self.run_scan())
        self.bind("<Control-o>", lambda e: self.open_file())

        self.reload_tables(initial=True)
        self._refresh_samples()
        self._load_default_sample()

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(side="top", fill="x")
        ttk.Button(bar, text="بازکردن فایل...", command=self.open_file).pack(side="left", padx=2)
        ttk.Label(bar, text="  نمونه آزمایشی:").pack(side="left")
        self.sample_var = tk.StringVar()
        self.sample_box = ttk.Combobox(bar, textvariable=self.sample_var, state="readonly", width=34)
        self.sample_box.pack(side="left", padx=4)
        self.sample_box.bind("<<ComboboxSelected>>", self._on_sample_selected)
        ttk.Button(bar, text="\u25B6  Run scan (F5)", command=self.run_scan).pack(side="left", padx=(14, 2))
        ttk.Button(bar, text="پاک‌کردن", command=self.clear_all).pack(side="left", padx=2)
        ttk.Separator(bar, orient="vertical").pack(side="left", fill="y", padx=10)
        ttk.Button(bar, text="بارگذاری مجدد جدول‌ها", command=self.reload_tables).pack(side="left", padx=2)

    def _build_tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 4))

        self.tab_lex = ttk.Frame(self.nb)
        self.tab_dfa = ttk.Frame(self.nb)
        self.nb.add(self.tab_lex, text="  تحلیل لغوی  ")
        self.nb.add(self.tab_dfa, text="  جدول DFA  ")
        self._build_lex_tab()
        self._build_dfa_tab()

    def _build_lex_tab(self):
        outer = ttk.PanedWindow(self.tab_lex, orient="vertical")
        outer.pack(fill="both", expand=True)
        top = ttk.PanedWindow(outer, orient="horizontal")
        outer.add(top, weight=4)

        left = ttk.Labelframe(top, text=" کد ورودی ", padding=4)
        top.add(left, weight=3)
        self.gutter = tk.Text(left, width=5, padx=4, takefocus=0, borderwidth=0, background="#eef0f3",
                              foreground="#6b7280", state="disabled", wrap="none", font=self.mono)
        self.vsb = ttk.Scrollbar(left, orient="vertical", command=self._on_vscroll)
        hsb = ttk.Scrollbar(left, orient="horizontal")
        self.src = tk.Text(left, wrap="none", undo=True, font=self.mono, background="#fcfcfd",
                           insertbackground="#111827", yscrollcommand=self._on_src_scroll,
                           xscrollcommand=hsb.set, borderwidth=0, padx=6)
        hsb.configure(command=self.src.xview)
        self.vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.gutter.pack(side="left", fill="y")
        self.src.pack(side="left", fill="both", expand=True)
        self.src.tag_configure("hl", background="#fde68a")
        self.src.tag_configure("errmark", background="#fecaca", underline=True, foreground="#991b1b")
        self.src.bind("<<Modified>>", self._on_modified)

        right = ttk.Labelframe(top, text=" جدول توکن‌ها ", padding=4)
        top.add(right, weight=3)
        cols = ("n", "code", "type", "lexeme", "line", "col")
        self.tree = ttk.Treeview(right, columns=cols, show="headings", selectmode="browse")
        heads = {"n": ("#", 44, "e"), "code": ("Code", 56, "center"), "type": ("Token", 120, "w"),
                 "lexeme": ("Lexeme", 110, "w"), "line": ("Line", 56, "center"), "col": ("Col", 56, "center")}
        for c in cols:
            t, w, a = heads[c]
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=a, stretch=(c == "lexeme"))
        tsb = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("kw", foreground="#1d4ed8")
        self.tree.tag_configure("id", foreground="#111827")
        self.tree.tag_configure("num", foreground="#047857")
        self.tree.tag_configure("op", foreground="#7e22ce")
        self.tree.bind("<<TreeviewSelect>>", self._on_token_selected)

        bottom = ttk.Labelframe(outer, text=" پیام‌ها و خطاها ", padding=4)
        outer.add(bottom, weight=1)
        self.console = tk.Text(bottom, height=9, wrap="word", font=self.mono_small, background="#111827",
                               foreground="#e5e7eb", state="disabled", borderwidth=0, padx=8, pady=4)
        csb = ttk.Scrollbar(bottom, orient="vertical", command=self.console.yview)
        self.console.configure(yscrollcommand=csb.set)
        csb.pack(side="right", fill="y")
        self.console.pack(side="left", fill="both", expand=True)
        self.console.tag_configure("ok", foreground="#34d399")
        self.console.tag_configure("err", foreground="#f87171")
        self.console.tag_configure("warn", foreground="#fbbf24")
        self.console.tag_configure("info", foreground="#9ca3af")
        self.console.bind("<Double-1>", self._on_console_click)

    def _build_dfa_tab(self):
        pw = ttk.PanedWindow(self.tab_dfa, orient="vertical")
        pw.pack(fill="both", expand=True)
        top = ttk.Labelframe(pw, text=" dfa_table.csv  (rows: states, columns: character classes, -1 = no transition) ",
                             padding=4)
        pw.add(top, weight=3)
        self.dfa_tree = ttk.Treeview(top, show="headings", selectmode="browse")
        dv = ttk.Scrollbar(top, orient="vertical", command=self.dfa_tree.yview)
        dh = ttk.Scrollbar(top, orient="horizontal", command=self.dfa_tree.xview)
        self.dfa_tree.configure(yscrollcommand=dv.set, xscrollcommand=dh.set)
        dv.pack(side="right", fill="y")
        dh.pack(side="bottom", fill="x")
        self.dfa_tree.pack(side="left", fill="both", expand=True)

        bot = ttk.Labelframe(pw, text=" char_classes.csv  (columns of the table) ", padding=4)
        pw.add(bot, weight=2)
        self.cls_tree = ttk.Treeview(bot, columns=("id", "name", "chars", "desc"), show="headings")
        for c, t, w in (("id", "Class", 70), ("name", "Name", 110), ("chars", "Characters", 380),
                        ("desc", "Description", 380)):
            self.cls_tree.heading(c, text=t)
            self.cls_tree.column(c, width=w, anchor="w")
        cv = ttk.Scrollbar(bot, orient="vertical", command=self.cls_tree.yview)
        self.cls_tree.configure(yscrollcommand=cv.set)
        cv.pack(side="right", fill="y")
        self.cls_tree.pack(side="left", fill="both", expand=True)

    def _build_status(self):
        self.status = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status, anchor="w", padding=(10, 3)).pack(side="bottom", fill="x")

    def _on_src_scroll(self, first, last):
        self.vsb.set(first, last)
        self.gutter.yview_moveto(first)

    def _on_vscroll(self, *args):
        self.src.yview(*args)

    def _on_modified(self, _event=None):
        if self.src.edit_modified():
            self._update_gutter()
            self.src.edit_modified(False)

    def _update_gutter(self):
        n = int(self.src.index("end-1c").split(".")[0])
        text = "\n".join(str(i) for i in range(1, n + 1))
        self.gutter.configure(state="normal")
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", text)
        self.gutter.configure(state="disabled")
        self.gutter.yview_moveto(self.src.yview()[0])

    def reload_tables(self, initial=False):
        try:
            self.lexer = Lexer(self.dfa_path, self.classes_path, self.tokens_path)
        except TableError as exc:
            self.lexer = None
            self._log(f"[x] بارگذاری جدول DFA ناموفق بود: {exc}", "err")
            if not initial:
                messagebox.showerror("خطای جدول DFA", str(exc))
            self.status.set("DFA tables NOT loaded")
            return False
        d = self.lexer.dfa
        self.status.set(f"DFA loaded from {os.path.basename(self.dfa_path)}: {len(d.next)} states x "
                        f"{len(d.class_ids)} کلاس کاراکتری | اسکنر مبتنی بر جدول انتقال")
        self._fill_dfa_view()
        if not initial:
            self._log(f"[i] Tables reloaded from {os.path.dirname(self.dfa_path)}", "info")
        return True

    def _fill_dfa_view(self):
        d = self.lexer.dfa
        cols = ["state", "label", "token", "on_stuck"] + d.class_ids
        self.dfa_tree.configure(columns=cols)
        for c in cols:
            self.dfa_tree.heading(c, text=c)
            wide = {"state": 56, "label": 110, "token": 110, "on_stuck": 190}.get(c, 44)
            self.dfa_tree.column(c, width=wide, anchor="w" if c in ("label", "token", "on_stuck") else "center",
                                 stretch=False)
        self.dfa_tree.delete(*self.dfa_tree.get_children())
        for s in range(len(d.next)):
            self.dfa_tree.insert("", "end", values=[s, d.labels[s], d.token[s], d.on_stuck[s]] + d.next[s])
        self.cls_tree.delete(*self.cls_tree.get_children())
        try:
            with open(self.classes_path, newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))[1:]
            for r in rows:
                self.cls_tree.insert("", "end", values=(r[0], r[1], r[2], r[3] if len(r) > 3 else ""))
        except OSError:
            pass

    def _refresh_samples(self):
        files = sorted(glob.glob(os.path.join(TESTS_DIR, "*.nova")))
        self.sample_paths = {os.path.basename(p): p for p in files}
        self.sample_box["values"] = list(self.sample_paths)

    def _load_default_sample(self):
        names = list(self.sample_paths)
        if names:
            pick = next((n for n in names if "mixed" in n), names[0])
            self.sample_var.set(pick)
            self._load_path(self.sample_paths[pick])

    def _on_sample_selected(self, _e=None):
        self._load_path(self.sample_paths[self.sample_var.get()])

    def open_file(self):
        path = filedialog.askopenfilename(title="Open source program", initialdir=TESTS_DIR,
                                          filetypes=[("NovaScript+ sources", "*.nova"), ("Text", "*.txt"),
                                                     ("All files", "*.*")])
        if path:
            self._load_path(path)

    def _load_path(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("خطا در بازکردن فایل", str(exc))
            return
        self.current_file = path
        self.src.delete("1.0", "end")
        self.src.insert("1.0", text)
        self._update_gutter()
        self.run_scan()

    def clear_all(self):
        self.src.delete("1.0", "end")
        self.tree.delete(*self.tree.get_children())
        self._set_console("")
        self.current_file = None
        self.last_result = None

    def run_scan(self):
        if self.lexer is None and not self.reload_tables():
            return
        text = self.src.get("1.0", "end-1c")
        res = self.lexer.scan(text)
        self.last_result = res
        self.nb.select(self.tab_lex)

        self.tree.delete(*self.tree.get_children())
        for i, t in enumerate(res.tokens, 1):
            tag = ("kw" if t.type in KEYWORDS else "num" if t.type in NUMBERS
                   else "op" if t.type in OPERATORS else "id")
            self.tree.insert("", "end", values=(i, t.code, t.type, t.lexeme, t.line, t.col), tags=(tag,))

        self.src.tag_remove("hl", "1.0", "end")
        self.src.tag_remove("errmark", "1.0", "end")
        for e in res.errors:
            start = f"{e.line}.{e.col - 1}"
            self.src.tag_add("errmark", start, f"{start}+{len(e.char) if e.char else 2}c")

        name = os.path.basename(self.current_file) if self.current_file else "(editor)"
        self._set_console("")
        self._log(f"[i] در حال تحلیل {name}: {len(text)} نویسه، {text.count(chr(10)) + 1} خط", "info")
        if res.errors:
            for e in res.errors:
                self._log(str(e), "err")
            self._log(f"[!] تحلیل با {len(res.errors)} خطای لغوی پایان یافت؛ اسکن پس از هر خطا ادامه پیدا کرد. "
                      f"تعداد توکن‌ها: {len(res.tokens)}", "warn")
        else:
            self._log(f"[\u2713] تحلیل با موفقیت پایان یافت؛ تعداد توکن‌ها: {len(res.tokens)}", "ok")
            self._log("[\u2713] فاصله‌ها از خروجی حذف شدند.", "ok")

    def _on_token_selected(self, _e=None):
        sel = self.tree.selection()
        if not sel:
            return
        _n, _code, _type, lexeme, line, col = self.tree.item(sel[0], "values")
        start = f"{line}.{int(col) - 1}"
        self.src.tag_remove("hl", "1.0", "end")
        self.src.tag_add("hl", start, f"{start}+{len(lexeme)}c")
        self.src.see(start)

    def _on_console_click(self, event):
        idx = self.console.index(f"@{event.x},{event.y}")
        line_text = self.console.get(f"{idx} linestart", f"{idx} lineend")
        m = re.search(r"\[خط (\d+)، ستون (\d+)\]", line_text)
        if m:
            start = f"{m.group(1)}.{int(m.group(2)) - 1}"
            self.src.tag_remove("hl", "1.0", "end")
            self.src.tag_add("hl", start, f"{start}+1c")
            self.src.see(start)

    def _set_console(self, text):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        if text:
            self.console.insert("1.0", text)
        self.console.configure(state="disabled")

    def _log(self, text, tag="info"):
        self.console.configure(state="normal")
        self.console.insert("end", text + "\n", tag)
        self.console.configure(state="disabled")
        self.console.see("end")



def run():
    App().mainloop()
