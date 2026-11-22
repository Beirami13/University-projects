import csv
import os
import shutil
import subprocess
from collections import deque

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
DOCS = os.path.join(BASE, "docs")

CLASSES = [
    ("c1", "LETTER_I", "i", "letter i"),
    ("c2", "LETTER_F", "f", "letter f"),
    ("c3", "LETTER_N", "n", "letter n"),
    ("c4", "LETTER_T", "t", "letter t"),
    ("c5", "OTHER_LETTER", "a..d g..h j..m o..s u..z A..D F..Z _", "other letters and underscore"),
    ("c6", "DIGIT", "0..9", "decimal digit"),
    ("c7", "PLUS", "+", "plus sign"),
    ("c8", "STAR", "*", "asterisk, used only inside block comments"),
    ("c9", "LPAREN", "(", "left parenthesis"),
    ("c10", "RPAREN", ")", "right parenthesis"),
    ("c11", "BLANK", "<SPACE> <TAB> <CR>", "space, tab, carriage return"),
    ("c12", "SLASH", "/", "slash, start of a comment"),
    ("c13", "EQUAL", "=", "equal sign"),
    ("c14", "NEWLINE", "<LF>", "line feed"),
    ("c15", "OTHER", "<DEFAULT>", "any other character"),
    ("c16", "DOT", ".", "decimal point"),
    ("c17", "EXPONENT", "e E", "letter e or E"),
    ("c18", "MINUS", "-", "minus sign in an exponent"),
]
N = len(CLASSES)

LETTERS = {1, 2, 3, 4, 5, 17}
DIGITS = {6}
PLUS_C, STAR_C, LPAREN_C, RPAREN_C = 7, 8, 9, 10
SLASH_C, EQUAL_C, NEWLINE_C = 12, 13, 14
DOT, EXP, MINUS = 16, 17, 18
ALL_CLASSES = set(range(1, N + 1))

TOKENS = [
    (1, "KW_IF", "emit", "keyword if"),
    (2, "KW_INT", "emit", "keyword int"),
    (3, "ID", "emit", "identifier"),
    (4, "INT_LIT", "emit", "integer literal"),
    (5, "PLUS", "emit", "plus operator"),
    (6, "LPAREN", "emit", "left parenthesis"),
    (7, "RPAREN", "emit", "right parenthesis"),
    (8, "WS", "skip", "white space"),
    (9, "ASSIGN", "emit", "assignment operator"),
    (10, "COMMENT", "skip", "comment"),
    (11, "FLOAT_LIT", "emit", "floating point literal"),
    (90, "ILLEGAL_CHAR", "error", "illegal character"),
    (91, "UNTERMINATED_COMMENT", "error", "unterminated block comment"),
]
PRIORITY = {"KW_IF": 1, "KW_INT": 1, "ID": 2}

# ----------------------------------------------------------------------
# Thompson construction
# Every fragment has exactly one start state and one accept state.
# Rules used: single symbol, concatenation, union, star, plus, optional.
# A "symbol" here is a character class (a set of class ids such as
# {c1,c2,...}); it is the shorthand for a union of single-class symbols.
# ----------------------------------------------------------------------
EDGES = []  # (src, dst, set_of_classes or None for epsilon)
_counter = [0]


def new_state():
    _counter[0] += 1
    return f"q{_counter[0]}"


def edge(src, dst, classes=None):
    EDGES.append((src, dst, None if classes is None else set(classes)))


def sym(classes):
    s, a = new_state(), new_state()
    edge(s, a, classes)
    return s, a


def cat(f1, f2):
    edge(f1[1], f2[0])
    return f1[0], f2[1]


def alt(f1, f2):
    s, a = new_state(), new_state()
    edge(s, f1[0])
    edge(s, f2[0])
    edge(f1[1], a)
    edge(f2[1], a)
    return s, a


def star(f):
    s, a = new_state(), new_state()
    edge(s, f[0])
    edge(s, a)
    edge(f[1], f[0])
    edge(f[1], a)
    return s, a


def plus(f):
    s, a = new_state(), new_state()
    edge(s, f[0])
    edge(f[1], f[0])
    edge(f[1], a)
    return s, a


def opt(f):
    s, a = new_state(), new_state()
    edge(s, f[0])
    edge(s, a)
    edge(f[1], a)
    return s, a


def seq(*frags):
    result = frags[0]
    for f in frags[1:]:
        result = cat(result, f)
    return result


START = "q0"
FINALS = {}         # accept state -> token name
TAGS = {}           # state -> tag, used only for DFA state labels
INSIDE_BLOCK = set()  # states reached after "/*" and before the closing "*/"


def add_token(name, frag):
    FINALS[frag[1]] = name
    edge(START, frag[0])
    return frag


def build_nfa():
    # KW_IF = if
    add_token("KW_IF", seq(sym({1}), sym({2})))
    # KW_INT = int
    add_token("KW_INT", seq(sym({1}), sym({3}), sym({4})))
    # ID = letter (letter | digit)*
    add_token("ID", cat(sym(LETTERS), star(alt(sym(LETTERS), sym(DIGITS)))))
    # INT_LIT = digit+
    add_token("INT_LIT", plus(sym(DIGITS)))
    # FLOAT_LIT = digit+ "." digit+ ( (e|E) (+|-)? digit+ )?
    dot = sym({DOT})
    exp = sym({EXP})
    sign = sym({PLUS_C, MINUS})
    TAGS[dot[1]] = "FLOAT_DOT"
    TAGS[exp[1]] = "FLOAT_EXP"
    TAGS[sign[1]] = "FLOAT_EXP"
    exp_part = opt(seq(exp, opt(sign), plus(sym(DIGITS))))
    add_token("FLOAT_LIT", seq(plus(sym(DIGITS)), dot, plus(sym(DIGITS)), exp_part))
    # PLUS = +    ASSIGN = =    LPAREN = (    RPAREN = )
    add_token("PLUS", sym({PLUS_C}))
    add_token("ASSIGN", sym({EQUAL_C}))
    add_token("LPAREN", sym({LPAREN_C}))
    add_token("RPAREN", sym({RPAREN_C}))
    # WS = (space | tab | CR | LF)+
    add_token("WS", plus(alt(sym({11}), sym({NEWLINE_C}))))
    # LINE_COMMENT = // .*
    s1, s2 = sym({SLASH_C}), sym({SLASH_C})
    TAGS[s1[1]] = "SLASH"
    add_token("COMMENT", seq(s1, s2, star(sym(ALL_CLASSES - {NEWLINE_C}))))
    # BLOCK_COMMENT = / [*] ( [^*] | [*]+ [^*/] )* [*]+ /
    b_slash, b_star = sym({SLASH_C}), sym({STAR_C})
    TAGS[b_slash[1]] = "SLASH"
    opening = cat(b_slash, b_star)
    mark = _counter[0]
    star_a, star_b = sym({STAR_C}), sym({STAR_C})
    TAGS[star_a[1]] = "BLOCK_STAR"
    TAGS[star_b[1]] = "BLOCK_STAR"
    body = star(alt(sym(ALL_CLASSES - {STAR_C}),
                    cat(plus(star_a), sym(ALL_CLASSES - {STAR_C, SLASH_C}))))
    closing = cat(plus(star_b), sym({SLASH_C}))
    whole = cat(opening, cat(body, closing))
    INSIDE_BLOCK.add(opening[1])
    for i in range(mark + 1, _counter[0] + 1):
        INSIDE_BLOCK.add(f"q{i}")
    INSIDE_BLOCK.discard(whole[1])
    add_token("COMMENT", whole)


build_nfa()

OUT = {}
for src, dst, classes in EDGES:
    OUT.setdefault(src, []).append((dst, classes))


def closure(states):
    result = set(states)
    stack = list(states)
    while stack:
        state = stack.pop()
        for dest, classes in OUT.get(state, []):
            if classes is None and dest not in result:
                result.add(dest)
                stack.append(dest)
    return frozenset(result)


def move(states, cls):
    result = set()
    for state in states:
        for dest, classes in OUT.get(state, []):
            if classes is not None and cls in classes:
                result.add(dest)
    return result


def accepting(states):
    names = [FINALS[s] for s in states if s in FINALS]
    return min(names, key=lambda name: PRIORITY.get(name, 3)) if names else ""


def label(states):
    token = accepting(states)
    if token:
        return token
    if START in states:
        return "START"
    tags = {TAGS[s] for s in states if s in TAGS}
    if states & INSIDE_BLOCK:
        return "BLOCK_STAR" if "BLOCK_STAR" in tags else "BLOCK_BODY"
    for name in ("SLASH", "FLOAT_DOT", "FLOAT_EXP"):
        if name in tags:
            return name
    return "MIDDLE"


def build_dfa():
    """Subset construction, then merge equivalent states."""
    start = closure({START})
    states, indexes = [start], {start: 0}
    transitions, queue = {}, deque([start])
    while queue:
        current = queue.popleft()
        row = []
        for cls in range(1, N + 1):
            target = closure(move(current, cls))
            if not target:
                row.append(-1)
            else:
                if target not in indexes:
                    indexes[target] = len(states)
                    states.append(target)
                    queue.append(target)
                row.append(indexes[target])
        transitions[indexes[current]] = row
    return minimize(states, [transitions[i] for i in range(len(states))])


def stuck_action(group, i):
    if group & INSIDE_BLOCK:
        return "error:UNTERMINATED_COMMENT"
    if i == 0:
        return "illegal"
    return "accept" if accepting(group) else "backtrack"


def minimize(states, rows):
    """Merge states with the same token, label, stop rule and behaviour."""
    info = [(accepting(g), label(g), stuck_action(g, i)) for i, g in enumerate(states)]
    block = {}
    part = []
    for i, k in enumerate(info):
        part.append(block.setdefault(k, len(block)))
    while True:
        sig = {}
        new_part = []
        for i, row in enumerate(rows):
            key = (part[i], tuple(part[t] if t >= 0 else -1 for t in row))
            new_part.append(sig.setdefault(key, len(sig)))
        if len(sig) == len(set(part)):
            break
        part = new_part
    # renumber in breadth-first order from the start state
    order, seen, queue = [], {part[0]: 0}, deque([0])
    rep = {}
    for i, p in enumerate(part):
        rep.setdefault(p, i)
    order_blocks = [part[0]]
    while queue:
        cur = queue.popleft()
        for t in rows[cur]:
            if t >= 0 and part[t] not in seen:
                seen[part[t]] = len(seen)
                order_blocks.append(part[t])
                queue.append(rep[part[t]])
    final_states, final_rows, final_info = [], [], []
    for b in order_blocks:
        i = rep[b]
        final_states.append(states[i])
        final_info.append(info[i])
        final_rows.append([seen[part[t]] if t >= 0 else -1 for t in rows[i]])
    return final_states, final_rows, final_info


def write_tables(dfa):
    states, rows, info = dfa
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "char_classes.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["class_id", "class_name", "chars", "description"])
        w.writerows(CLASSES)
    with open(os.path.join(DATA, "tokens.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "name", "action", "description"])
        w.writerows(TOKENS)
    with open(os.path.join(DATA, "dfa_table.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["state", "label", "token", "on_stuck"] + [c[0] for c in CLASSES])
        for i, (token, lab, action) in enumerate(info):
            w.writerow([i, lab, token, action] + rows[i])


def draw(name, lines):
    os.makedirs(DOCS, exist_ok=True)
    dot_path = os.path.join(DOCS, name + ".dot")
    with open(dot_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    dot = shutil.which("dot")
    if dot:
        subprocess.run([dot, "-Tpng", "-Gdpi=170", dot_path, "-o", os.path.join(DOCS, name + ".png")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def class_text(classes):
    """ε for empty move; long sets are written as Σ minus the missing classes."""
    if classes is None:
        return "ε"
    if len(classes) > 9:
        missing = sorted(ALL_CLASSES - classes)
        return "Σ-" + ",".join(f"c{x}" for x in missing)
    return ",".join(f"c{x}" for x in sorted(classes))


def draw_nfa():
    lines = ["digraph NFA {", "rankdir=LR;", "nodesep=0.12; ranksep=0.25;",
             'node [fontname="DejaVu Sans", shape=circle, fixedsize=true, width=0.38, fontsize=10];',
             'edge [fontname="DejaVu Sans", fontsize=9, arrowsize=0.6];',
             "start [shape=point];", f"start -> {START};"]
    nodes = {START}
    for src, dst, _ in EDGES:
        nodes.update((src, dst))
    for state in sorted(nodes, key=lambda s: int(s[1:])):
        if state in FINALS:
            lines.append(f'"{state}" [shape=doublecircle, fixedsize=false, label="{state}\\n{FINALS[state]}"];')
        else:
            lines.append(f'"{state}" [shape=circle];')
    for src, dst, classes in EDGES:
        lines.append(f'"{src}" -> "{dst}" [label="{class_text(classes)}"];')
    lines.append("}")
    draw("nfa", lines)


def draw_dfa(dfa):
    states, rows, info = dfa
    lines = ["digraph DFA {", "rankdir=LR;", "nodesep=0.9; ranksep=1.4; splines=true;",
             'node [fontname="DejaVu Sans"];', "start [shape=point];", "start -> S0;"]
    for i, (token, _lab, _act) in enumerate(info):
        shape = "doublecircle" if token else "circle"
        text = f"S{i}" + (f"\\n{token}" if token else "")
        lines.append(f'S{i} [shape={shape}, label="{text}"];')
    for i, row in enumerate(rows):
        groups = {}
        for cls, dst in enumerate(row, 1):
            if dst >= 0:
                groups.setdefault(dst, []).append(f"c{cls}")
        for dst, names in groups.items():
            lines.append(f'S{i} -> S{dst} [label="{",".join(names)}"];')
    lines.append("}")
    draw("dfa", lines)


if __name__ == "__main__":
    dfa = build_dfa()
    write_tables(dfa)
    draw_nfa()
    draw_dfa(dfa)
    names = {START}
    for a, b, _ in EDGES:
        names.update((a, b))
    print(f"NFA: {len(names)} states, {len(EDGES)} transitions; DFA: {len(dfa[0])} states")
