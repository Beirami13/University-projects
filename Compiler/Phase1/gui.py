import glob
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from lexer import Lexer, TableError

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
TESTS_DIR = os.path.join(BASE, "tests")

KEYWORDS = {"KW_IF", "KW_INT"}
NUMBERS = {"INT_LIT"}
OPERATORS = {"PLUS", "ASSIGN", "LPAREN", "RPAREN"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NovaScript+ Lexical Analyzer")
        self.geometry("1280x780")
        self.minsize(960, 620)
        self.lexer = None
        self.dfa_path = os.path.join(DATA_DIR, "dfa_table.csv")
        self.classes_path = os.path.join(DATA_DIR, "char_classes.csv")
        self.tokens_path = os.path.join(DATA_DIR, "tokens.csv")
        self.current_file = None
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        families = set(tkfont.families())
        mono = next((f for f in ("JetBrains Mono", "Consolas", "DejaVu Sans Mono", "Menlo", "Courier New", "Courier")
                     if f in families), "TkFixedFont")
        self.mono = tkfont.Font(family=mono, size=11)
        self.mono_small = tkfont.Font(family=mono, size=10)
        self._build_toolbar()
        self._build_tabs()
        self.status = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status, anchor="w", padding=(10, 3)).pack(side="bottom", fill="x")
        self.bind("<F5>", lambda e: self.run_scan())
        self._load_tables(show_error=False)
        self._fill_samples()

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(side="top", fill="x")
        ttk.Button(bar, text="Open file", command=self.open_file).pack(side="left", padx=2)
        ttk.Label(bar, text="Test programs").pack(side="left")
        self.sample_var = tk.StringVar()
        self.sample_box = ttk.Combobox(bar, textvariable=self.sample_var, state="readonly", width=34)
        self.sample_box.pack(side="left", padx=4)
        self.sample_box.bind("<<ComboboxSelected>>", self._on_sample)
        ttk.Button(bar, text="Run scanner", command=self.run_scan).pack(side="left", padx=(14, 2))
        ttk.Button(bar, text="Clear", command=self.clear_all).pack(side="left", padx=2)
        ttk.Button(bar, text="Load DFA table", command=self.choose_table).pack(side="left", padx=(14, 2))

    def _build_tabs(self):
        self.tab_lex = ttk.Frame(self)
        self.tab_lex.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 4))
        outer = ttk.PanedWindow(self.tab_lex, orient="vertical")
        outer.pack(fill="both", expand=True)
        top = ttk.PanedWindow(outer, orient="horizontal")
        outer.add(top, weight=4)

        left = ttk.Labelframe(top, text=" Source code ", padding=4)
        top.add(left, weight=3)
        self.gutter = tk.Text(left, width=5, padx=4, takefocus=0, borderwidth=0, background="#eef0f3",
                              foreground="#6b7280", state="disabled", wrap="none", font=self.mono)
        self.vsb = ttk.Scrollbar(left, orient="vertical", command=lambda *a: self.src.yview(*a))
        hsb = ttk.Scrollbar(left, orient="horizontal")
        self.src = tk.Text(left, wrap="none", undo=True, font=self.mono, background="#fcfcfd",
                           yscrollcommand=self._on_src_scroll, xscrollcommand=hsb.set, borderwidth=0, padx=6)
        hsb.configure(command=self.src.xview)
        self.vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.gutter.pack(side="left", fill="y")
        self.src.pack(side="left", fill="both", expand=True)
        self.src.tag_configure("errmark", background="#fecaca", underline=True, foreground="#991b1b")
        self.src.bind("<<Modified>>", self._on_modified)

        right = ttk.Labelframe(top, text=" Token table ", padding=4)
        top.add(right, weight=3)
        cols = ("n", "code", "type", "lexeme", "line", "col")
        self.tree = ttk.Treeview(right, columns=cols, show="headings", selectmode="browse")
        heads = {"n": ("#", 44, "e"), "code": ("Code", 56, "center"), "type": ("Token", 120, "w"),
                 "lexeme": ("Lexeme", 110, "w"), "line": ("Line", 56, "center"), "col": ("Col", 56, "center")}
        for c in cols:
            title, width, anchor = heads[c]
            self.tree.heading(c, text=title)
            self.tree.column(c, width=width, anchor=anchor, stretch=(c == "lexeme"))
        tsb = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.tag_configure("kw", foreground="#1d4ed8")
        self.tree.tag_configure("id", foreground="#111827")
        self.tree.tag_configure("num", foreground="#047857")
        self.tree.tag_configure("op", foreground="#7e22ce")

        bottom = ttk.Labelframe(outer, text=" Console ", padding=4)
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

    def _on_src_scroll(self, first, last):
        self.vsb.set(first, last)
        self.gutter.yview_moveto(first)

    def _on_modified(self, _event=None):
        if self.src.edit_modified():
            self._update_gutter()
            self.src.edit_modified(False)

    def _update_gutter(self):
        count = int(self.src.index("end-1c").split(".")[0])
        self.gutter.configure(state="normal")
        self.gutter.delete("1.0", "end")
        self.gutter.insert("1.0", "\n".join(str(i) for i in range(1, count + 1)))
        self.gutter.configure(state="disabled")
        self.gutter.yview_moveto(self.src.yview()[0])

    def _load_tables(self, show_error=True):
        try:
            self.lexer = Lexer(self.dfa_path, self.classes_path, self.tokens_path)
        except TableError as exc:
            self.lexer = None
            self.status.set("DFA table was not loaded")
            self._log(f"Cannot load DFA table {exc}", "err")
            if show_error:
                messagebox.showerror("DFA table error", str(exc))
            return False
        dfa = self.lexer.dfa
        self.status.set("DFA table loaded")
        return True

    def choose_table(self):
        path = filedialog.askopenfilename(title="Choose DFA table file", initialdir=DATA_DIR,
                                          filetypes=[("CSV", "*.csv"), ("All files", "*.*")])
        if not path:
            return
        old = (self.dfa_path, self.classes_path, self.tokens_path)
        folder = os.path.dirname(path)
        self.dfa_path = path
        self.classes_path = os.path.join(folder, "char_classes.csv")
        self.tokens_path = os.path.join(folder, "tokens.csv")
        if self._load_tables():
            self._log("DFA table loaded", "info")
        else:
            self.dfa_path, self.classes_path, self.tokens_path = old
            self._load_tables(show_error=False)

    def _fill_samples(self):
        files = sorted(glob.glob(os.path.join(TESTS_DIR, "*.nova")))
        self.sample_paths = {os.path.basename(p): p for p in files}
        self.sample_box["values"] = list(self.sample_paths)
        if self.sample_paths:
            first = next(iter(self.sample_paths))
            self.sample_var.set(first)
            self._load_path(self.sample_paths[first])

    def _on_sample(self, _event=None):
        self._load_path(self.sample_paths[self.sample_var.get()])

    def open_file(self):
        path = filedialog.askopenfilename(title="Open program", initialdir=TESTS_DIR,
                                          filetypes=[("NovaScript+ programs", "*.nova"), ("All files", "*.*")])
        if path:
            self._load_path(path)

    def _load_path(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("Cannot open file", str(exc))
            return
        self.current_file = path
        self.src.delete("1.0", "end")
        self.src.insert("1.0", text)
        self._update_gutter()
        self.run_scan()

    def clear_all(self):
        self.src.delete("1.0", "end")
        self.tree.delete(*self.tree.get_children())
        self._set_console()
        self.current_file = None

    def run_scan(self):
        if self.lexer is None and not self._load_tables():
            return
        text = self.src.get("1.0", "end-1c")
        result = self.lexer.scan(text)
        self.tree.delete(*self.tree.get_children())
        for i, t in enumerate(result.tokens, 1):
            tag = ("kw" if t.type in KEYWORDS else "num" if t.type in NUMBERS
                   else "op" if t.type in OPERATORS else "id")
            self.tree.insert("", "end", values=(i, t.code, t.type, t.lexeme, t.line, t.col), tags=(tag,))
        self.src.tag_remove("errmark", "1.0", "end")
        for e in result.errors:
            start = f"{e.line}.{e.col - 1}"
            self.src.tag_add("errmark", start, f"{start}+{len(e.char) if e.char else 2}c")
        name = os.path.basename(self.current_file) if self.current_file else "editor text"
        self._set_console()
        self._log(f"Scanning {len(text)} characters", "info")
        for e in result.errors:
            self._log(str(e), "err")
        if result.errors:
            self._log("Scan finished", "info")
            n = len(result.errors)
            self._log(f"Found {n} {'error' if n == 1 else 'errors'}", "warn")
            t = len(result.tokens)
            self._log(f"Found {t} {'token' if t == 1 else 'tokens'}", "info")
        else:
            self._log("Scan finished", "ok")
            self._log("Found no errors", "ok")
            t = len(result.tokens)
            self._log(f"Found {t} {'token' if t == 1 else 'tokens'}", "ok")

    def _set_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")

    def _log(self, text, tag="info"):
        self.console.configure(state="normal")
        self.console.insert("end", text + "\n", tag)
        self.console.configure(state="disabled")
        self.console.see("end")


def run():
    App().mainloop()
