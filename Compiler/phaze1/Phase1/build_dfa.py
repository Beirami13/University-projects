import csv
import os
import shutil
import subprocess
from collections import deque

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
DOCS = os.path.join(BASE, "docs")

CLASSES = [
    ("c1", "حرف i", "i", "حرف i کوچک"),
    ("c2", "حرف f", "f", "حرف f کوچک"),
    ("c3", "حرف n", "n", "حرف n کوچک"),
    ("c4", "حرف t", "t", "حرف t کوچک"),
    ("c5", "سایر حروف و زیرخط", "a..e g..h j..m o..s u..z A..Z _", "حروف و زیرخط"),
    ("c6", "رقم", "0..9", "ارقام ده‌دهی"),
    ("c7", "جمع", "+", "عملگر جمع"),
    ("c8", "ضرب", "*", "عملگر ضرب"),
    ("c9", "پرانتز باز", "(", "پرانتز باز"),
    ("c10", "پرانتز بسته", ")", "پرانتز بسته"),
    ("c11", "فاصله", "<SPACE> <TAB> <CR>", "فاصله، تب و بازگشت از خط"),
    ("c12", "اسلش", "/", "شروع کامنت"),
    ("c13", "مساوی", "=", "عملگر انتساب"),
    ("c14", "پایان خط", "<LF>", "پایان خط"),
    ("c15", "سایر نویسه‌ها", "<DEFAULT>", "نویسه‌های تعریف‌نشده"),
]
N = len(CLASSES)
LETTERS = {1, 2, 3, 4, 5}
DIGITS = {6}
ALL_CLASSES = set(range(1, N + 1))

TOKENS = [
    (1, "KW_IF", "emit", "کلمه کلیدی if"),
    (2, "KW_INT", "emit", "کلمه کلیدی int"),
    (3, "ID", "emit", "شناسه"),
    (4, "INT_LIT", "emit", "عدد صحیح"),
    (5, "PLUS", "emit", "عملگر جمع"),
    (6, "MUL", "emit", "عملگر ضرب"),
    (7, "LPAREN", "emit", "پرانتز باز"),
    (8, "RPAREN", "emit", "پرانتز بسته"),
    (9, "WS", "skip", "فاصله حذف می‌شود"),
    (10, "ASSIGN", "emit", "عملگر مساوی"),
    (11, "COMMENT", "skip", "کامنت حذف می‌شود"),
    (90, "ILLEGAL_CHAR", "error", "نویسه غیرمجاز"),
    (91, "UNTERMINATED_COMMENT", "error", "کامنت چندخطی بسته‌نشده"),
]
PRIORITY = {"KW_IF": 1, "KW_INT": 1, "ID": 2}

EDGES = []
def edge(src, dst, classes=None):
    EDGES.append((src, dst, None if classes is None else set(classes)))

for state in ("if1", "int1", "id1", "num1", "ws1"):
    edge("q0", state)
edge("if1", "if2", {1}); edge("if2", "if3", {2})
edge("int1", "int2", {1}); edge("int2", "int3", {3}); edge("int3", "int4", {4})
edge("id1", "id2", LETTERS); edge("id2", "id2", LETTERS | DIGITS)
edge("num1", "num2", DIGITS); edge("num2", "num2", DIGITS)
edge("q0", "plus", {7}); edge("q0", "mul", {8})
edge("q0", "lparen", {9}); edge("q0", "rparen", {10})
edge("q0", "assign", {13})
edge("ws1", "ws2", {11, 14}); edge("ws2", "ws2", {11, 14})

edge("q0", "slash1", {12})
edge("slash1", "line_comment", {12})
edge("line_comment", "line_comment", ALL_CLASSES - {14})

edge("slash1", "block_body", {8})
edge("block_body", "block_body", ALL_CLASSES - {8})
edge("block_body", "block_star", {8})
edge("block_star", "block_star", {8})
edge("block_star", "block_end", {12})
edge("block_star", "block_body", ALL_CLASSES - {8, 12})

FINALS = {
    "if3": "KW_IF", "int4": "KW_INT", "id2": "ID", "num2": "INT_LIT",
    "plus": "PLUS", "mul": "MUL", "lparen": "LPAREN", "rparen": "RPAREN",
    "assign": "ASSIGN", "ws2": "WS", "line_comment": "COMMENT",
    "block_end": "COMMENT",
}
ERROR_STATES = {"block_body", "block_star"}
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
                result.add(dest); stack.append(dest)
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
    if token: return token
    if "q0" in states: return "START"
    if "block_body" in states: return "BLOCK_COMMENT"
    if "block_star" in states: return "BLOCK_STAR"
    if "line_comment" in states: return "LINE_COMMENT"
    if "slash1" in states: return "SLASH"
    if "if2" in states: return "ID_i"
    if "int2" in states: return "ID_i_int"
    if "int3" in states: return "ID_in"
    return "میانی"

def build_dfa():
    start = closure({"q0"})
    states, indexes = [start], {start: 0}
    transitions, queue = {}, deque([start])
    while queue:
        current = queue.popleft()
        row = []
        for cls in range(1, N + 1):
            target = closure(move(current, cls))
            if not target: row.append(-1)
            else:
                if target not in indexes:
                    indexes[target] = len(states); states.append(target); queue.append(target)
                row.append(indexes[target])
        transitions[indexes[current]] = row
    return states, transitions

def write_outputs(states, transitions):
    os.makedirs(DATA, exist_ok=True); os.makedirs(DOCS, exist_ok=True)
    with open(os.path.join(DATA, "char_classes.csv"), "w", newline="", encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["class_id","class_name","chars","description"]); w.writerows(CLASSES)
    with open(os.path.join(DATA, "tokens.csv"), "w", newline="", encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["code","name","action","description"]); w.writerows(TOKENS)
    with open(os.path.join(DATA, "dfa_table.csv"), "w", newline="", encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["state","label","token","on_stuck"]+[x[0] for x in CLASSES])
        for i, ss in enumerate(states):
            err = "error:UNTERMINATED_COMMENT" if ss & ERROR_STATES else ""
            action = err or ("illegal" if i == 0 else ("accept" if accepting(ss) else "backtrack"))
            w.writerow([i,label(ss),accepting(ss),action]+transitions[i])
    with open(os.path.join(DOCS,"nfa_transitions.csv"),"w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["از حالت","به حالت","کلاس ورودی"])
        for src,dst,classes in EDGES:
            w.writerow([src,dst,"اپسیلون" if classes is None else ",".join(f"c{x}" for x in sorted(classes))])
    with open(os.path.join(DOCS,"subset_construction.csv"),"w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["حالت DFA","مجموعه حالت‌های NFA","توکن پذیرش"])
        for i,ss in enumerate(states):
            w.writerow([f"S{i}","{"+", ".join(sorted(ss))+"}",accepting(ss) or "-"])
    write_graphs()

def write_graphs():

    dot_path = os.path.join(DOCS, "nfa.dot")
    lines = ["digraph NFA {", "rankdir=LR;", 'node [fontname="DejaVu Sans"];',
             'start [shape=point];', 'start -> q0;']
    nodes = {"q0"}
    for src, dst, _ in EDGES:
        nodes.update((src, dst))
    for state in sorted(nodes):
        shape = "doublecircle" if state in FINALS else "circle"
        lines.append(f'"{state}" [shape={shape}];')
    for src, dst, classes in EDGES:
        label = "ε" if classes is None else ",".join(f"c{x}" for x in sorted(classes))
        lines.append(f'"{src}" -> "{dst}" [label="{label}"];')
    lines.append("}")
    with open(dot_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    dot = shutil.which("dot")
    if dot:
        subprocess.run([dot, "-Tpng", dot_path, "-o", os.path.join(DOCS, "nfa.png")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    states, trans = build_dfa(); write_outputs(states, trans)
    nfa_states={"q0"}
    for a,b,_ in EDGES: nfa_states.update((a,b))
    print(f"NFA: {len(nfa_states)} states, {len(EDGES)} transitions; DFA: {len(states)} states")
