from __future__ import annotations

import sys
from typing import Dict, Iterable, List, Tuple

from grammar import (EOF, EPS, Grammar, accepts, compute_first_sets, compute_follow_sets,
                     first_of_sequence, transform)


def configure_console_output() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")


def prompt_grammar(sample_name: str, start: str, rules: Dict[str, List[List[str]]]) -> Grammar:
    print("Choose input mode:")
    print(f"  [1] Built-in sample ({sample_name})")
    print("  [2] Enter a custom grammar")
    while True:
        choice = input("Selection [1]: ").strip() or "1"
        if choice in ("1", "2"):
            break
        print("Please enter 1 or 2.")

    if choice == "1":
        return Grammar.from_dict(start, rules)

    while True:
        user_start = input(f"Start symbol [{start}]: ").strip() or start
        print("Enter one production per line, for example: E -> E + T | T")
        print("Separate every symbol with spaces; use eps for an empty production.")
        print("Press Enter on a blank line when all productions have been entered.")

        user_rules: Dict[str, List[List[str]]] = {}
        while True:
            line = input("Production: ").strip()
            if not line:
                break
            if "->" not in line:
                print("  Expected '->'; try again (for example: E -> E + T | T).")
                continue
            lhs, rhs_part = [part.strip() for part in line.split("->", 1)]
            if not lhs or not rhs_part:
                print("  Both the left-hand side and right-hand side are required; try again.")
                continue
            alternatives: List[List[str]] = []
            for alternative in rhs_part.split("|"):
                symbols = [
                    EPS if symbol.lower() in ("eps", "epsilon", "ε") else symbol
                    for symbol in alternative.strip().split()
                ]
                alternatives.append(symbols if symbols else [EPS])
            user_rules.setdefault(lhs, []).extend(alternatives)

        try:
            return Grammar.from_dict(user_start, user_rules)
        except ValueError as error:
            print(f"Invalid grammar: {error}")
            print("Please enter the grammar again.")


def prompt_tokens(default_tokens: List[str]) -> List[str]:
    raw = input(
        f"\nInput tokens separated by spaces (do not type '$'; Enter for {' '.join(default_tokens)}): "
    ).strip()
    return raw.split() if raw else list(default_tokens)


def print_trace_table(rows: List[Tuple[int, str, str, str]]) -> None:
    if not rows:
        return
    w_stack = max([len("Stack")] + [len(row[1]) for row in rows])
    w_inp = max([len("Input")] + [len(row[2]) for row in rows])
    print(f"{'Step':>4} | {'Stack':<{w_stack}} | {'Input':<{w_inp}} | Action")
    print(f"{'-'*4}-+-{'-'*w_stack}-+-{'-'*w_inp}-+-------------------------------")
    for step, stack, input_string, action in rows:
        print(f"{step:>4} | {stack:<{w_stack}} | {input_string:<{w_inp}} | {action}")


def format_dot_automaton(
    name: str,
    state_labels: List[str],
    transitions: Dict[Tuple[int, str], int],
) -> str:
    def esc(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    lines = [f"digraph {name} {{", "  rankdir=LR;", '  node [shape=box, fontname="monospace"];']
    for state_id, label in enumerate(state_labels):
        lines.append(f'  I{state_id} [label="I{state_id}\\n{esc(label)}"];')
    for (source, symbol), destination in sorted(transitions.items()):
        lines.append(f'  I{source} -> I{destination} [label="{esc(symbol)}"];')
    lines.append("}")
    return "\n".join(lines)


def print_transitions_summary(transitions: Dict[Tuple[int, str], int]) -> None:
    grouped: Dict[int, List[str]] = {}
    for (source, symbol), destination in sorted(transitions.items()):
        grouped.setdefault(source, []).append(f"{symbol}->I{destination}")
    for source in sorted(grouped):
        print(f"  I{source}: " + ", ".join(grouped[source]))


def format_lr_tables(
    num_states: int,
    terminals: Iterable[str],
    nonterminals: Iterable[str],
    action: Dict[Tuple[int, str], Tuple[str, object]],
    goto: Dict[Tuple[int, str], int],
) -> str:
    terms = sorted(set(terminals) | {EOF})
    nts = sorted(nonterminals)
    columns = [f"A:{terminal}" for terminal in terms] + [f"G:{nonterminal}" for nonterminal in nts]

    def cell_str(state_id: int, column: str) -> str:
        if column.startswith("A:"):
            symbol = column[2:]
            entry = action.get((state_id, symbol))
            if not entry:
                return ""
            kind, payload = entry
            if kind == "shift":
                return f"s{payload}"
            if kind == "reduce" and isinstance(payload, tuple):
                lhs, rhs = payload
                return f"r({lhs}->{' '.join(rhs)})"
            if kind == "accept":
                return "acc"
            return str(entry)
        destination = goto.get((state_id, column[2:]))
        return str(destination) if destination is not None else ""

    widths = {
        column: max(
            len(column),
            max((len(cell_str(state_id, column)) for state_id in range(num_states)), default=0),
        )
        for column in columns
    }
    header = f"{'St':>2} | " + " | ".join(f"{column:<{widths[column]}}" for column in columns)
    separator = "--+-" + "-+-".join("-" * widths[column] for column in columns)
    lines = [header, separator]
    for state_id in range(num_states):
        cells = " | ".join(
            f"{cell_str(state_id, column):<{widths[column]}}" for column in columns
        )
        lines.append(f"{state_id:>2} | " + cells)
    return "\n".join(lines)


# ---------------- "my notebook" style output ----------------
BLOCKS = []


def say(text=""):
    print(text)
    BLOCKS.append(("text", text))


def grid(headers, rows):
    rows = [[str(c) for c in r] for r in rows]
    w = [max(len(str(x)) for x in col) for col in zip(headers, *rows)]
    bar = lambda a, m, z: a + m.join("─" * (n + 2) for n in w) + z
    line = lambda r: "│ " + " │ ".join(c.ljust(n) for c, n in zip(r, w)) + " │"
    print("\n".join([bar("┌", "┬", "┐"), line(headers), bar("├", "┼", "┤"),
                     *map(line, rows), bar("└", "┴", "┘")]))
    BLOCKS.append(("table", [list(headers)] + rows))


def show_window():
    """Draw everything (tables, state boxes, arrows). Skipped when output is not a screen."""
    if not sys.stdout.isatty():
        return
    try:
        import tkinter as tk
        root = tk.Tk()
    except Exception as error:
        print("(No window:", error, ")")
        return
    root.geometry("1100x750")
    cv = tk.Canvas(root, bg="white")
    for orient, cmd, side, fill, key in (("vertical", cv.yview, "right", "y", "yscrollcommand"),
                                          ("horizontal", cv.xview, "bottom", "x", "xscrollcommand")):
        bar = tk.Scrollbar(root, orient=orient, command=cmd)
        bar.pack(side=side, fill=fill)
        cv[key] = bar.set
    cv.pack(fill="both", expand=True)
    font, y = ("Courier", 11), 20

    def text(x, yy, s, color="black", anchor="nw"):
        cv.create_text(x, yy, text=s, font=font, anchor=anchor, fill=color)

    for kind, data in BLOCKS:
        if kind == "text":
            text(20, y, data, "#c2187a")
            y += 20 * (data.count("\n") + 1)
        elif kind == "table":
            widths = [max(len(r[i]) for r in data) * 9 + 18 for i in range(len(data[0]))]
            for n, row in enumerate(data):
                x = 20
                for cell, width in zip(row, widths):
                    fill = "#d6f4ff" if n == 0 else "#ffd1e6" if " / " in cell else "white"
                    cv.create_rectangle(x, y, x + width, y + 26, fill=fill)
                    text(x + 8, y + 5, cell, "#c2187a" if cell.startswith("R") else "black")
                    x += width
                y += 26
            y += 20
        else:
            boxes, edges = data
            depth = {0: 0}
            for s, _, t in edges:
                depth.setdefault(t, depth[s] + 1)
            pos, x = {}, 20
            bottom = y
            for d in range(max(depth.values()) + 1):
                ids = [i for i in range(len(boxes)) if depth[i] == d]
                width = max(len(l) for i in ids for l in boxes[i]) * 9 + 24
                top = y + 25
                for i in ids:
                    height = 18 * len(boxes[i]) + 36
                    pos[i] = (x, top, width, height)
                    top += height + 35
                bottom = max(bottom, top)
                x += width + 120
            for s, symbol, t in edges:
                sx, sy, sw, sh = pos[s]
                tx, ty, tw, th = pos[t]
                if s == t:
                    pts = [sx + 20, sy, sx + 10, sy - 22, sx + 55, sy - 22, sx + 45, sy]
                    label = (sx + 62, sy - 16)
                elif tx > sx:
                    pts = [sx + sw, sy + sh / 2, tx, ty + th / 2]
                    label = (sx + sw + (tx - sx - sw) * .35, sy + sh / 2 + (ty + th / 2 - sy - sh / 2) * .35 - 10)
                else:
                    low = max(sy + sh, ty + th) + 22
                    pts = [sx + sw / 2, sy + sh, (sx + tx + tw) / 2, low, tx + tw / 2, ty + th]
                    label = ((sx + tx + tw) / 2, low - 8)
                    bottom = max(bottom, low)
                cv.create_line(*pts, arrow="last", smooth=len(pts) > 4, fill="#555")
                text(*label, symbol, "#0a7", "center")
            for i, (x0, y0, width, height) in pos.items():
                cv.create_rectangle(x0, y0, x0 + width, y0 + height, fill="white")
                text(x0 + width / 2, y0 + 12, f"S{i}", "#1565c0", "center")
                cv.create_line(x0, y0 + 24, x0 + width, y0 + 24)
                text(x0 + 12, y0 + 30, "\n".join(boxes[i]))
            y = bottom + 30
    cv["scrollregion"] = cv.bbox("all")
    root.mainloop()


def symbols_of(g):
    terms = list(dict.fromkeys(s for _, r in g.productions for s in r if s in g.terminals))
    return terms, list(dict.fromkeys(l for l, _ in g.productions))


def braces(s):
    return "{" + ", ".join(sorted(s)) + "}"


def rule(lhs, rhs):
    return f"{lhs} → {' '.join(rhs)}"


def run_lr(g, kind, default):
    """kind: lr0, slr1, clr1 (LR(1)) or lalr1. State and table order as in the notebook."""
    BLOCKS.clear()
    rules = [g.aug_prod] + g.productions  # rule 1 is S' → S
    terms, nts = symbols_of(g)
    first = compute_first_sets(g)
    follow = compute_follow_sets(g, first)
    lr1 = kind in ("clr1", "lalr1")

    def close(kernel):
        items = sorted(kernel, key=lambda i: (rules.index(i[:2]), i[2:]))
        for item in items:  # the list grows while we walk it
            lhs, rhs, dot = item[:3]
            if rhs == (EPS,) or dot >= len(rhs) or rhs[dot] not in g.nonterminals:
                continue
            looks = [()]
            if lr1:  # lookahead = FIRST(what follows), else the old one
                looks = [(a,) for a in sorted(first_of_sequence(rhs[dot + 1:] + (item[3],), first) - {EPS})]
            for prod in g.prods_for(rhs[dot]):
                for look in looks:
                    new = (rhs[dot], prod, 0) + look
                    if new not in items:
                        items.append(new)
        return items

    start = close([g.aug_prod + ((0, EOF) if lr1 else (0,))])
    states, ids, edges = [start], {frozenset(start): 0}, []
    for n, state in enumerate(states):
        moves = {}
        for item in state:
            lhs, rhs, dot = item[:3]
            if rhs != (EPS,) and dot < len(rhs):
                moves.setdefault(rhs[dot], []).append((lhs, rhs, dot + 1) + item[3:])
        for symbol, kernel in moves.items():
            target = close(kernel)
            key = frozenset(target)
            if key not in ids:
                ids[key] = len(states)
                states.append(target)
            edges.append((n, symbol, ids[key]))

    say("Rules:\n" + "\n".join(f"{n}) {rule(*p)}" for n, p in enumerate(rules, 1)))
    if kind == "lalr1":
        groups = {}
        for n, state in enumerate(states):
            groups.setdefault(frozenset(i[:3] for i in state), []).append(n)
        new_id = {old: new for new, olds in enumerate(groups.values()) for old in olds}
        merged = [f"S{new} = LR(1) states {' + '.join(map(str, olds))}"
                  for new, olds in enumerate(groups.values()) if len(olds) > 1]
        states = [list(dict.fromkeys(i for old in olds for i in states[old])) for olds in groups.values()]
        edges = list(dict.fromkeys((new_id[s], x, new_id[t]) for s, x, t in edges))
        say("LALR: merge LR(1) states with the same dotted rules\n" + "\n".join(merged))

    def box(state):
        looks = {}
        for item in state:
            looks.setdefault(item[:3], []).extend(item[3:])
        lines = []
        for (lhs, rhs, dot), las in looks.items():
            body = [] if rhs == (EPS,) else list(rhs)
            body.insert(dot, ".")
            lines.append(f"{lhs} → {' '.join(body)}" + (f" , {'/'.join(dict.fromkeys(las))}" if las else ""))
        return lines

    boxes = [box(s) for s in states]
    say("\nStep 1: parsing graph")
    for n, lines in enumerate(boxes):
        grid([f"S{n}"], [[line] for line in lines])
    grid(["from", "edge", "to"], [[f"S{s}", x, f"S{t}"] for s, x, t in edges])
    BLOCKS[:] = [b for b in BLOCKS if b[0] != "table"] + [("graph", (boxes, edges))]

    def table(mode):
        cells = {}
        put = lambda key, v: v in cells.setdefault(key, []) or cells[key].append(v)
        for s, x, t in edges:
            put((s, x), str(t) if x in g.nonterminals else f"S{t}")
        for n, state in enumerate(states):
            for item in state:
                lhs, rhs, dot = item[:3]
                if rhs != (EPS,) and dot < len(rhs):
                    continue
                if (lhs, rhs) == g.aug_prod:
                    put((n, EOF), "Accept")
                    continue
                las = terms + [EOF] if mode == "lr0" else follow[lhs] if mode == "slr1" else [item[3]]
                for a in las:
                    put((n, a), f"R{rules.index((lhs, rhs)) + 1}")
        columns = terms + [EOF] + nts
        grid(["state"] + columns, [[n] + [" / ".join(cells.get((n, c), [])) for c in columns]
                                   for n in range(len(states))])
        return cells

    if kind == "slr1":
        say("\nStep 2: the LR(0) table (R in every column)")
        table("lr0")
        say("SLR: keep every S, put each R only under FOLLOW of its left side\n" +
            "\n".join(f"FOLLOW({x}) = {braces(follow[x])}" for x in nts))
    say(f"\nStep {3 if kind == 'slr1' else 2}: {'LR(1)' if kind == 'clr1' else kind.upper()} table")
    cells = table(kind)
    tokens = prompt_tokens(default)
    clash = [f"state {n}, '{c}': {' / '.join(v)}" for (n, c), v in cells.items() if len(v) > 1]
    if clash:
        say("Conflict, so this method can't check the string:\n" + "\n".join(clash))
        say(f"(The string {'IS' if accepts(g, tokens) else 'is NOT'} in the language.)")
        return show_window()

    say("\nLast step: check the string with the stack")
    stack, inp, rows, ok = ["0"], tokens + [EOF], [], False
    for _ in range(1000):
        shown, state, a = "".join(stack), int(stack[-1]), inp[0]
        cell = cells.get((state, a))
        if not cell:
            rows.append([shown, " ".join(inp), f"({state}, {a}) → empty", ""])
            break
        act, note = cell[0], ""
        row = [shown, " ".join(inp), f"({state}, {a}) → {act}"]
        if act == "Accept":
            rows.append(row + [""])
            ok = True
            break
        if act[0] == "S":
            stack += [inp.pop(0), act[1:]]
        else:
            lhs, rhs = rules[int(act[1:]) - 1]
            if rhs != (EPS,):
                del stack[-2 * len(rhs):]
            goto = cells[(int(stack[-1]), lhs)][0]
            note = f"{rule(lhs, rhs)} , ({stack[-1]}, {lhs}) → {goto}"
            stack += [lhs, goto]
        rows.append(row + [note])
    grid(["stack", "string", "table", "reduce, goto"], rows)
    say(f"Result: {'ACCEPTED' if ok else 'REJECTED'}")
    show_window()


def run_ll(g, kind, default, trace):
    BLOCKS.clear()
    say("Grammar:\n" + "\n".join(rule(*p) for p in g.productions))

    def build(g):
        terms, nts = symbols_of(g)
        first = compute_first_sets(g)
        follow = compute_follow_sets(g, first)
        say("\nStep 1: FIRST\n" + "\n".join(
            f"first({' '.join(r)}) = {braces(first_of_sequence(r, first))}" for _, r in g.productions))
        say("\nStep 2: FOLLOW (only for variables that can make ε)\n" + "\n".join(
            f"follow({x}) = {braces(follow[x])}" for x in nts if EPS in first[x]))
        cells = {}
        for lhs, rhs in g.productions:
            f = first_of_sequence(rhs, first)
            for c in (f - {EPS}) | (follow[lhs] if EPS in f else set()):
                cells.setdefault((lhs, c), []).append(rhs)
        say("\nStep 3: parsing table")
        grid([""] + terms + [EOF], [[x] + [" / ".join(rule(x, r) for r in cells.get((x, c), []))
                                          for c in terms + [EOF]] for x in nts])
        clash = []
        for (x, c), v in cells.items():
            if len(v) > 1:
                both = sum(c in first_of_sequence(r, first) for r in v) > 1
                clash.append(f"[{x}, {c}] First/{'First' if both else 'Follow'} conflict")
        if clash:
            say("\n".join(clash))
        return cells, clash

    cells, clash = build(g)
    bad = bool(clash)
    if kind == "ll0":
        bad = any(len(g.prods_for(x)) > 1 for x in g.nonterminals) or any(r == (EPS,) for _, r in g.productions)
    elif bad:
        say("\nFix: remove left recursion (A → βR, R → αR | ε), then left factor")
        g = transform(g)
        cells, clash = build(g)
        bad = bool(clash)
    tokens = prompt_tokens(default)
    if bad:
        say(f"Not {kind.upper()}. (The string {'IS' if accepts(g, tokens) else 'is NOT'} in the language.)")
        return show_window()
    if kind == "ll0":
        table = {x: g.prods_for(x)[0] for x in g.nonterminals}
    else:
        table = {key: v[0] for key, v in cells.items()}
    ok, rows = trace(tokens, g.start, table, g.nonterminals)
    say("\nStep 4: check the string with the stack")
    grid(["stack", "string"], [[r[1], r[2]] for r in rows])
    say(f"Result: {'ACCEPTED' if ok else 'REJECTED'}" + ("" if ok else " (stuck at the last row)"))
    show_window()
