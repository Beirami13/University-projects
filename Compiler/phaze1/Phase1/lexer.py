"""
تحلیل‌گر لغوی جدول‌محور زبان NovaScript+ در فاز اول.

ماشین حالت اسکنر به‌صورت سخت‌کدشده تعریف نشده است. مشخصات زبان شامل کلاس‌های
کاراکتر، ماتریس انتقال DFA، حالت‌های پذیرش، کد توکن‌ها و رفتار خطا هنگام اجرا
از سه فایل CSV خوانده می‌شوند:

    data/char_classes.csv   نگاشت کاراکتر به کلاس
    data/dfa_table.csv      انتقال حالت و کلاس به حالت بعدی و توکن پذیرش
    data/tokens.csv         نام توکن، کد و رفتار آن (تولید، حذف یا خطا)\n\nکامنت‌های // و /* ... */ نیز از طریق مسیرهای تعریف‌شده در DFA شناسایی و حذف می‌شوند.

الگوریتم بر پایه بیشترین تطابق و بازگشت به آخرین حالت پذیرش است. اسکنر تا زمانی
که انتقال معتبر وجود داشته باشد پیش می‌رود و آخرین موقعیت پذیرش را نگه می‌دارد.
در صورت توقف، توکن پذیرفته‌شده تولید می‌شود؛ اگر هیچ توکنی پذیرفته نشده باشد،
کاراکتر نامعتبر گزارش و از ورودی رد می‌شود.

بازیابی خطا از روش حالت وحشت استفاده می‌کند: خطا همراه با شماره خط، ستون و
کاراکتر ثبت می‌شود، کاراکتر مسئله‌دار رد می‌شود و اسکن ادامه پیدا می‌کند.
"""
import csv
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

SPECIAL_CHARS = {"<SPACE>": " ", "<TAB>": "\t", "<CR>": "\r", "<LF>": "\n"}
VALID_STUCK = {"accept", "backtrack", "illegal"}


class TableError(Exception):
    """هنگام نامعتبر بودن ساختار فایل‌های CSV ایجاد می‌شود."""


@dataclass
class Token:
    code: int
    type: str
    lexeme: str
    line: int
    col: int

    def as_tuple(self):
        return (self.code, self.type, self.lexeme, self.line, self.col)


@dataclass
class LexError:
    kind: str
    message: str
    line: int
    col: int
    char: str = ""

    def __str__(self):
        return f"خطای لغوی [خط {self.line}، ستون {self.col}]: {self.message}"


@dataclass
class ScanResult:
    tokens: List[Token] = field(default_factory=list)
    errors: List[LexError] = field(default_factory=list)


def _read_csv(path):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r)]
    except OSError as exc:
        raise TableError(f"خواندن فایل {path} ممکن نیست: {exc}") from exc
    if len(rows) < 2:
        raise TableError(f"فایل {path} خالی است.")
    return rows[0], rows[1:]


# --------------------------------------------------------------------------
class CharClasses:
    """نگاشت نویسه‌ها به شناسه کلاس کاراکتری."""

    def __init__(self, path):
        header, rows = _read_csv(path)
        if header[:3] != ["class_id", "class_name", "chars"]:
            raise TableError("سرستون‌های فایل کلاس‌های کاراکتر نامعتبر است.")
        self.class_ids: List[str] = []
        self.names: Dict[str, str] = {}
        self.char_to_class: Dict[str, str] = {}
        self.default_class: Optional[str] = None
        for r in rows:
            cid, name, spec = r[0].strip(), r[1].strip(), r[2]
            if cid in self.names:
                raise TableError(f"شناسه کلاس کاراکتری تکراری است: {cid}")
            self.class_ids.append(cid)
            self.names[cid] = name
            if spec.strip() == "<DEFAULT>":
                if self.default_class is not None:
                    raise TableError("بیش از یک کلاس پیش‌فرض در فایل کلاس‌های کاراکتر تعریف شده است.")
                self.default_class = cid
                continue
            for item in spec.split():
                for ch in self._expand(item):
                    if ch in self.char_to_class:
                        raise TableError(f"نویسه {ch!r} در بیش از یک کلاس قرار گرفته است.")
                    self.char_to_class[ch] = cid
        if self.default_class is None:
            raise TableError("تعریف کلاس پیش‌فرض در فایل کلاس‌های کاراکتر الزامی است.")

    @staticmethod
    def _expand(item):
        if item in SPECIAL_CHARS:
            return [SPECIAL_CHARS[item]]
        if len(item) == 1:
            return [item]
        if len(item) == 4 and item[1:3] == "..":
            lo, hi = item[0], item[3]
            if ord(lo) > ord(hi):
                raise TableError(f"بازه نویسه‌ای نامعتبر است: {item}")
            return [chr(c) for c in range(ord(lo), ord(hi) + 1)]
        raise TableError(f"مشخصه نویسه قابل تشخیص نیست: {item!r}")

    def class_of(self, ch):
        return self.char_to_class.get(ch, self.default_class)


# --------------------------------------------------------------------------
class DFATable:
    """بارگذاری ماتریس انتقال و اطلاعات هر حالت از فایل CSV."""

    FIXED = ["state", "label", "token", "on_stuck"]

    def __init__(self, path):
        header, rows = _read_csv(path)
        if header[:4] != self.FIXED:
            raise TableError("سرستون‌های فایل جدول انتقال نامعتبر است.")
        self.class_ids = [h.strip() for h in header[4:]]
        self.labels: List[str] = []
        self.token: List[str] = []
        self.on_stuck: List[str] = []
        self.next: List[List[int]] = []
        for expected, r in enumerate(rows):
            if len(r) != 4 + len(self.class_ids):
                raise TableError(f"تعداد خانه‌های سطر {expected} در جدول انتقال نامعتبر است: {len(r)}؛ "
                                 f"تعداد مورد انتظار {4 + len(self.class_ids)}")
            if int(r[0]) != expected:
                raise TableError(f"شماره حالت در سطر {expected} باید {expected} باشد، اما {r[0]} ثبت شده است.")
            stuck = r[3].strip()
            if stuck not in VALID_STUCK and not stuck.startswith("error:"):
                raise TableError(f"رفتار توقف {stuck!r} برای حالت {expected} معتبر نیست.")
            self.labels.append(r[1])
            self.token.append(r[2].strip())
            self.on_stuck.append(stuck)
            self.next.append([int(x) for x in r[4:]])
        n = len(self.next)
        for s, row in enumerate(self.next):
            for t in row:
                if t < -1 or t >= n:
                    raise TableError(f"انتقال حالت {s} به حالت تعریف‌نشده {t} اشاره می‌کند.")


# --------------------------------------------------------------------------
class Lexer:
    def __init__(self, dfa_csv, classes_csv, tokens_csv):
        self.classes = CharClasses(classes_csv)
        self.dfa = DFATable(dfa_csv)
        self.tokens = self._load_tokens(tokens_csv)
        missing = set(self.classes.class_ids) ^ set(self.dfa.class_ids)
        if missing:
            raise TableError(f"شناسه کلاس‌های دو جدول یکسان نیست: {sorted(missing)}")
        col_of = {cid: i for i, cid in enumerate(self.dfa.class_ids)}
        self._col = {ch: col_of[cid] for ch, cid in self.classes.char_to_class.items()}
        self._default_col = col_of[self.classes.default_class]
        for name in self.dfa.token:
            if name and name not in self.tokens:
                raise TableError(f"جدول انتقال از توکن تعریف‌نشده {name!r} استفاده می‌کند.")

    @classmethod
    def from_dir(cls, data_dir):
        return cls(os.path.join(data_dir, "dfa_table.csv"),
                   os.path.join(data_dir, "char_classes.csv"),
                   os.path.join(data_dir, "tokens.csv"))

    @staticmethod
    def _load_tokens(path):
        header, rows = _read_csv(path)
        if header[:3] != ["code", "name", "action"]:
            raise TableError("سرستون‌های فایل توکن‌ها نامعتبر است.")
        out = {}
        for r in rows:
            out[r[1].strip()] = (int(r[0]), r[2].strip(), r[3] if len(r) > 3 else r[1])
        return out

    # ----------------------------------------------------------------------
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
                end, fstate = last
                code, kind, _desc = self.tokens[tok_of[fstate]]
                if kind == "emit":
                    res.tokens.append(Token(code, tok_of[fstate], text[pos:end], line, col))

            if err_kind is not None:
                desc = self.tokens[err_kind][2]
                ch = text[pos] if err_kind == "ILLEGAL_CHAR" else ""
                msg = f"{desc} «{self._show(ch)}»" if ch else desc
                res.errors.append(LexError(err_kind, msg, line, col, ch))

            for ch in text[pos:end]:
                if ch == "\n":
                    line, col = line + 1, 1
                else:
                    col += 1
            pos = end
        return res


# --------------------------------------------------------------------------
def format_tokens(result: ScanResult) -> str:
    rows = [f"{'ردیف':>4}  {'کد':>4}  {'نوع توکن':<12} {'لکسیم':<14} {'خط':>4} {'ستون':>4}"]
    for i, t in enumerate(result.tokens, 1):
        rows.append(f"{i:>4}  {t.code:>4}  {t.type:<12} {t.lexeme:<14} {t.line:>4} {t.col:>4}")
    return "\n".join(rows)
