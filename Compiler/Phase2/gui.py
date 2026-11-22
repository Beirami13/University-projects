import glob
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from lexer.lexer import scan

BASE = os.path.dirname(os.path.abspath(__file__))
TESTS_DIR = os.path.join(BASE, "tests")


def token_tag(token_type):
    if token_type.startswith("KW_") or token_type == "BOOL_LIT":
        return "kw"
    if token_type in ("INT_LIT", "FLOAT_LIT", "CHAR_LIT", "STRING_LIT"):
        return "lit"
    if token_type == "ID":
        return "id"
    return "op"


def error_text(err):
    return f"Error line {err['line']} column {err['column']} {err['message'].lower()} {err['character']}"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NovaScript+ Lexer")
        self.geometry("1280x780")
        self.minsize(960, 620)
        self.current_file = None

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        families = set(tkfont.families())
        mono = next((f for f in ("Consolas", "DejaVu Sans Mono", "Menlo", "Courier New", "Courier")
                     if f in families), "TkFixedFont")
        self.mono = tkfont.Font(family=mono, size=11)
        self.mono_small = tkfont.Font(family=mono, size=10)

        self._build_toolbar()
        self._build_body()
        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status, anchor="w", padding=(10, 3)).pack(side="bottom", fill="x")
        self.bind("<F5>", lambda e: self.run_scan())
        self._fill_samples()

    def _build_toolbar(self):
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(side="top", fill="x")
        ttk.Button(bar, text="Open file", command=self.open_file).pack(side="left", padx=2)
        ttk.Label(bar, text="Test programs").pack(side="left", padx=(12, 4))
        self.sample_var = tk.StringVar()
        self.sample_box = ttk.Combobox(bar, textvariable=self.sample_var, state="readonly", width=30)
        self.sample_box.pack(side="left", padx=4)
        self.sample_box.bind("<<ComboboxSelected>>", self._on_sample)
        ttk.Button(bar, text="Run scanner", command=self.run_scan).pack(side="left", padx=(12, 2))
        ttk.Button(bar, text="Clear", command=self.clear_all).pack(side="left", padx=2)

    def _build_body(self):
        pw = ttk.PanedWindow(self, orient="vertical")
        pw.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 4))

        top = ttk.PanedWindow(pw, orient="horizontal")
        pw.add(top, weight=4)

        left = ttk.Labelframe(top, text="Source code", padding=4)
        top.add(left, weight=2)
        self.gutter = tk.Text(left, width=5, padx=4, takefocus=0, borderwidth=0, background="#eef0f3",
                              foreground="#6b7280", state="disabled", wrap="none", font=self.mono)
        self.vsb = ttk.Scrollbar(left, orient="vertical", command=self._yview)
        hsb = ttk.Scrollbar(left, orient="horizontal")
        self.src = tk.Text(left, wrap="none", undo=True, font=self.mono, background="#fcfcfd",
                           borderwidth=0, padx=6, yscrollcommand=self._on_scroll, xscrollcommand=hsb.set)
        hsb.configure(command=self.src.xview)
        self.vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.gutter.pack(side="left", fill="y")
        self.src.pack(side="left", fill="both", expand=True)
        self.src.tag_configure("errmark", background="#fecaca", underline=True, foreground="#991b1b")
        self.src.tag_configure("hl", background="#fde68a")
        self.src.bind("<<Modified>>", self._on_modified)

        right = ttk.Labelframe(top, text="Tokens", padding=4)
        top.add(right, weight=3)
        cols = ("n", "type", "lexeme", "line", "col")
        self.tree = ttk.Treeview(right, columns=cols, show="headings", selectmode="browse")
        heads = {"n": ("#", 36, "e"), "type": ("Token", 125, "w"), "lexeme": ("Lexeme", 110, "w"),
                 "line": ("Line", 55, "center"), "col": ("Column", 85, "center")}
        for c in cols:
            title, width, anchor = heads[c]
            self.tree.heading(c, text=title)
            self.tree.column(c, width=width, anchor=anchor, stretch=(c == "lexeme"))
        tsb = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        for tag, color in (("kw", "#1d4ed8"), ("lit", "#047857"), ("op", "#7e22ce"), ("id", "#111827")):
            self.tree.tag_configure(tag, foreground=color)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bottom = ttk.Labelframe(pw, text="Console", padding=4)
        pw.add(bottom, weight=1)
        self.console = tk.Text(bottom, height=9, wrap="word", font=self.mono_small, background="#111827",
                               foreground="#e5e7eb", state="disabled", borderwidth=0, padx=8, pady=4)
        csb = ttk.Scrollbar(bottom, orient="vertical", command=self.console.yview)
        self.console.configure(yscrollcommand=csb.set)
        csb.pack(side="right", fill="y")
        self.console.pack(side="left", fill="both", expand=True)
        for tag, color in (("ok", "#34d399"), ("err", "#f87171"), ("info", "#9ca3af"), ("warn", "#fbbf24")):
            self.console.tag_configure(tag, foreground=color)

    def _yview(self, *args):
        self.src.yview(*args)

    def _on_scroll(self, first, last):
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

    def _fill_samples(self):
        files = sorted(glob.glob(os.path.join(TESTS_DIR, "*.nova")))
        self.sample_paths = {os.path.basename(p): p for p in files}
        self.sample_box["values"] = list(self.sample_paths)
        if files:
            self.sample_var.set(os.path.basename(files[0]))
            self._load(files[0])

    def _on_sample(self, _event=None):
        self._load(self.sample_paths[self.sample_var.get()])

    def open_file(self):
        path = filedialog.askopenfilename(title="Open program", initialdir=TESTS_DIR,
                                          filetypes=[("NovaScript+ programs", "*.nova"), ("All files", "*.*")])
        if path:
            self._load(path)

    def _load(self, path):
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("Cannot open file", str(exc))
            return
        self.current_file = path
        self.sample_var.set(os.path.basename(path))
        self.src.delete("1.0", "end")
        self.src.insert("1.0", text)
        self._update_gutter()
        self.run_scan()

    def clear_all(self):
        self.src.delete("1.0", "end")
        self.tree.delete(*self.tree.get_children())
        self._set_console()
        self.current_file = None
        self.status.set("Ready")

    def run_scan(self):
        text = self.src.get("1.0", "end-1c")
        tokens, errors = scan(text)

        self.tree.delete(*self.tree.get_children())
        for index, tok in enumerate(tokens, 1):
            self.tree.insert("", "end", values=(index, tok["type"], tok["lexeme"], tok["line"], tok["column"]),
                             tags=(token_tag(tok["type"]),))

        self.src.tag_remove("errmark", "1.0", "end")
        self.src.tag_remove("hl", "1.0", "end")
        for err in errors:
            start = f"{err['line']}.{err['column'] - 1}"
            length = len(err["character"]) if err["character"] else 1
            self.src.tag_add("errmark", start, f"{start}+{length}c")

        self._set_console()
        self._log(f"Scanning {len(text)} characters", "info")
        for err in errors:
            self._log(error_text(err), "err")
        self._log("Scan finished", "info")
        n = len(errors)
        self._log(f"Errors {n}", "warn" if n else "ok")
        m = len(tokens)
        self._log(f"Tokens {m}", "info")
        self.status.set("Scan finished")

    def _on_select(self, _event=None):
        selected = self.tree.selection()
        if not selected:
            return
        values = self.tree.item(selected[0], "values")
        line, col, lexeme = int(values[3]), int(values[4]), str(values[2])
        start = f"{line}.{col - 1}"
        self.src.tag_remove("hl", "1.0", "end")
        self.src.tag_add("hl", start, f"{start}+{len(lexeme)}c")
        self.src.see(start)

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
