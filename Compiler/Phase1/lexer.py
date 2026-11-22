import csv
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

SPECIAL_CHARS = {"<SPACE>": " ", "<TAB>": "\t", "<CR>": "\r", "<LF>": "\n"}
VALID_STUCK = {"accept", "backtrack", "illegal"}


class TableError(Exception):
    pass


@dataclass
class Token:
    code: int
    type: str
    lexeme: str
    line: int
    col: int


@dataclass
class LexError:
    kind: str
    message: str
    line: int
    col: int
    char: str = ""

    def __str__(self):
        return f"Lexical error line {self.line} column {self.col} {self.message}"


@dataclass
class ScanResult:
    tokens: List[Token] = field(default_factory=list)
    errors: List[LexError] = field(default_factory=list)


def _read_csv(path):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r)]
    except OSError as exc:
        raise TableError("Cannot read the file") from exc
    if len(rows) < 2:
        raise TableError("The file is empty")
    return rows[0], rows[1:]


class CharClasses:
    def __init__(self, path):
        header, rows = _read_csv(path)
        if header[:3] != ["class_id", "class_name", "chars"]:
            raise TableError("Class file has a wrong header")
        self.class_ids: List[str] = []
        self.char_to_class: Dict[str, str] = {}
        self.default_class: Optional[str] = None
        for r in rows:
            cid, spec = r[0].strip(), r[2]
            if cid in self.class_ids:
                raise TableError(f"Duplicate class {cid}")
            self.class_ids.append(cid)
            if spec.strip() == "<DEFAULT>":
                if self.default_class is not None:
                    raise TableError("Class file has more than one default class")
                self.default_class = cid
                continue
            for item in spec.split():
                for ch in self._expand(item):
                    if ch in self.char_to_class:
                        raise TableError(f"Character {ch} is in two classes")
                    self.char_to_class[ch] = cid
        if self.default_class is None:
            raise TableError("Class file needs a default class")

    @staticmethod
    def _expand(item):
        if item in SPECIAL_CHARS:
            return [SPECIAL_CHARS[item]]
        if len(item) == 1:
            return [item]
        if len(item) == 4 and item[1:3] == "..":
            lo, hi = item[0], item[3]
            if ord(lo) > ord(hi):
                raise TableError(f"Bad range {item}")
            return [chr(c) for c in range(ord(lo), ord(hi) + 1)]
        raise TableError(f"Cannot understand {item}")


class DFATable:
    FIXED = ["state", "label", "token", "on_stuck"]

    def __init__(self, path):
        header, rows = _read_csv(path)
        if header[:4] != self.FIXED:
            raise TableError("DFA table has a wrong header")
        self.class_ids = [h.strip() for h in header[4:]]
        self.labels: List[str] = []
        self.token: List[str] = []
        self.on_stuck: List[str] = []
        self.next: List[List[int]] = []
        for expected, r in enumerate(rows):
            if len(r) != 4 + len(self.class_ids):
                raise TableError(f"DFA row {expected} has {len(r)} cells but "
                                 f"{4 + len(self.class_ids)} are needed")
            try:
                number = int(r[0])
                cells = [int(x) for x in r[4:]]
            except ValueError as exc:
                raise TableError(f"DFA row {expected} has a cell that is not a number") from exc
            if number != expected:
                raise TableError(f"State {r[0]} should be number {expected}")
            stuck = r[3].strip()
            if stuck not in VALID_STUCK and not stuck.startswith("error:"):
                raise TableError(f"Bad stop rule {stuck} in state {expected}")
            self.labels.append(r[1])
            self.token.append(r[2].strip())
            self.on_stuck.append(stuck)
            self.next.append(cells)
        n = len(self.next)
        for s, row in enumerate(self.next):
            for t in row:
                if t < -1 or t >= n:
                    raise TableError(f"State {s} points to unknown state {t}")


class Lexer:
    def __init__(self, dfa_csv, classes_csv, tokens_csv):
        self.classes = CharClasses(classes_csv)
        self.dfa = DFATable(dfa_csv)
        self.tokens = self._load_tokens(tokens_csv)
        if set(self.classes.class_ids) != set(self.dfa.class_ids):
            raise TableError("Class ids of the two tables are different")
        column = {cid: i for i, cid in enumerate(self.dfa.class_ids)}
        self._col = {ch: column[cid] for ch, cid in self.classes.char_to_class.items()}
        self._default_col = column[self.classes.default_class]
        for name in self.dfa.token:
            if name and name not in self.tokens:
                raise TableError(f"DFA table uses unknown token {name}")

    @classmethod
    def from_dir(cls, data_dir):
        return cls(os.path.join(data_dir, "dfa_table.csv"),
                   os.path.join(data_dir, "char_classes.csv"),
                   os.path.join(data_dir, "tokens.csv"))

    @staticmethod
    def _load_tokens(path):
        header, rows = _read_csv(path)
        if header[:3] != ["code", "name", "action"]:
            raise TableError("Token file has a wrong header")
        out = {}
        for r in rows:
            if len(r) < 3:
                raise TableError("A token row has too few cells")
            try:
                code = int(r[0])
            except ValueError as exc:
                raise TableError(f"Token code {r[0]} is not a number") from exc
            action = r[2].strip()
            if action not in ("emit", "skip", "error"):
                raise TableError(f"Unknown action {action} for token {r[1].strip()}")
            out[r[1].strip()] = (code, action, r[3] if len(r) > 3 else "")
        return out

    @staticmethod
    def _show(ch):
        return ch if ch.isprintable() and ch != " " else f"U+{ord(ch):04X}"

    def scan(self, text: str) -> ScanResult:
        res = ScanResult()
        nxt, tok_of, stuck_of = self.dfa.next, self.dfa.token, self.dfa.on_stuck
        col_of, default = self._col, self._default_col
        n, pos, line, col = len(text), 0, 1, 1
        while pos < n:
            state, i, last = 0, pos, None
            while i < n:
                t = nxt[state][col_of.get(text[i], default)]
                if t < 0:
                    break
                state, i = t, i + 1
                if tok_of[state]:
                    last = (i, state)
            action = stuck_of[state]
            err_kind = None
            if action.startswith("error:"):
                err_kind, end = action[6:], i
            elif last is None:
                err_kind, end = "ILLEGAL_CHAR", pos + 1
            else:
                end, final_state = last
                code, kind, _msg = self.tokens[tok_of[final_state]]
                if kind == "emit":
                    res.tokens.append(Token(code, tok_of[final_state], text[pos:end], line, col))
            if err_kind is not None:
                msg = self.tokens[err_kind][2]
                ch = text[pos] if err_kind == "ILLEGAL_CHAR" else ""
                if ch:
                    msg = f"{msg} {self._show(ch)}"
                res.errors.append(LexError(err_kind, msg, line, col, ch))
            for ch in text[pos:end]:
                if ch == "\n":
                    line, col = line + 1, 1
                else:
                    col += 1
            pos = end
        return res
