from __future__ import annotations

from typing import Dict, FrozenSet, List, Set, Tuple

from cli_common import (
    configure_console_output,
    format_dot_automaton,
    format_lr_tables,
    print_trace_table,
    print_transitions_summary,
    prompt_grammar,
    prompt_tokens,
)
from cli_common import run_lr
from grammar import EOF, EPS, Grammar, Production, compute_first_sets, first_of_sequence

LR1Item = Tuple[str, Tuple[str, ...], int, str]


def lr1_closure(
    g: Grammar, first: Dict[str, Set[str]], items: Set[LR1Item]
) -> FrozenSet[LR1Item]:
    closure = set(items)
    changed = True
    while changed:
        changed = False
        added: Set[LR1Item] = set()
        for _, rhs, dot, la in closure:
            if rhs != (EPS,) and dot < len(rhs):
                sym = rhs[dot]
                if sym in g.nonterminals:
                    beta = rhs[dot + 1 :] + (la,)
                    for b in first_of_sequence(beta, first) - {EPS}:
                        for prod_rhs in g.prods_for(sym):
                            item: LR1Item = (sym, prod_rhs, 0, b)
                            if item not in closure:
                                added.add(item)
        if added:
            closure.update(added)
            changed = True
    return frozenset(closure)


def lr1_goto(
    g: Grammar, first: Dict[str, Set[str]], state: FrozenSet[LR1Item], sym: str
) -> FrozenSet[LR1Item]:
    moved: Set[LR1Item] = set()
    for lhs, rhs, dot, la in state:
        if rhs != (EPS,) and dot < len(rhs) and rhs[dot] == sym:
            moved.add((lhs, rhs, dot + 1, la))
    return lr1_closure(g, first, moved) if moved else frozenset()


def build_clr1_automaton(
    g: Grammar,
) -> Tuple[List[FrozenSet[LR1Item]], Dict[Tuple[int, str], int]]:
    assert g.aug_prod is not None
    first = compute_first_sets(g)
    start = lr1_closure(g, first, {(g.aug_prod[0], g.aug_prod[1], 0, EOF)})
    states: List[FrozenSet[LR1Item]] = [start]
    state_to_id: Dict[FrozenSet[LR1Item], int] = {start: 0}
    transitions: Dict[Tuple[int, str], int] = {}

    symbols = sorted(g.terminals | g.nonterminals)
    queue = [0]
    head = 0
    while head < len(queue):
        sid = queue[head]
        head += 1
        for sym in symbols:
            nxt = lr1_goto(g, first, states[sid], sym)
            if not nxt:
                continue
            if nxt not in state_to_id:
                state_to_id[nxt] = len(states)
                states.append(nxt)
                queue.append(state_to_id[nxt])
            transitions[(sid, sym)] = state_to_id[nxt]

    return states, transitions


def build_clr1_tables(
    g: Grammar,
) -> Tuple[
    Dict[Tuple[int, str], Tuple[str, object]],
    Dict[Tuple[int, str], int],
    List[str],
]:
    assert g.aug_prod is not None
    states, transitions = build_clr1_automaton(g)
    action: Dict[Tuple[int, str], Tuple[str, object]] = {}
    goto: Dict[Tuple[int, str], int] = {}
    conflicts: List[str] = []

    def set_action(sid: int, sym: str, entry: Tuple[str, object]) -> None:
        key = (sid, sym)
        if key in action and action[key] != entry:
            conflicts.append(f"CLR(1) conflict at {key}: {action[key]} vs {entry}")
        else:
            action[key] = entry

    for sid, state in enumerate(states):
        for lhs, rhs, dot, la in state:
            if rhs != (EPS,) and dot < len(rhs):
                sym = rhs[dot]
                if sym in g.terminals and (sid, sym) in transitions:
                    set_action(sid, sym, ("shift", transitions[(sid, sym)]))
            else:
                if (lhs, rhs) == g.aug_prod and la == EOF:
                    set_action(sid, EOF, ("accept", None))
                else:
                    set_action(sid, la, ("reduce", (lhs, rhs)))

        for nt in g.nonterminals:
            if (sid, nt) in transitions:
                goto[(sid, nt)] = transitions[(sid, nt)]

    return action, goto, conflicts


def parse_clr1_trace(
    tokens: List[str],
    action: Dict[Tuple[int, str], Tuple[str, object]],
    goto: Dict[Tuple[int, str], int],
) -> Tuple[bool, List[Tuple[int, str, str, str]]]:
    stack = [0]
    inp = list(tokens) + [EOF]
    cursor = 0
    step = 0
    rows: List[Tuple[int, str, str, str]] = []

    while True:
        st_str = " ".join(str(x) for x in stack)
        in_str = " ".join(inp[cursor:])
        entry = action.get((stack[-1], inp[cursor]))
        if entry is None:
            rows.append((step, st_str, in_str, f"ERROR: no action for ({stack[-1]}, {inp[cursor]})"))
            return False, rows

        kind, payload = entry
        if kind == "shift":
            assert isinstance(payload, int)
            rows.append((step, st_str, in_str, f"shift {payload}"))
            stack.append(payload)
            cursor += 1
        elif kind == "reduce":
            assert isinstance(payload, tuple)
            lhs, rhs = payload
            rows.append((step, st_str, in_str, f"reduce {lhs} -> {' '.join(rhs)}"))
            if rhs != (EPS,):
                for _ in rhs:
                    stack.pop()
            nxt = goto.get((stack[-1], lhs))
            if nxt is None:
                return False, rows
            stack.append(nxt)
        elif kind == "accept":
            rows.append((step, st_str, in_str, "accept"))
            return True, rows
        else:
            return False, rows
        step += 1


def parse_clr1(
    tokens: List[str],
    action: Dict[Tuple[int, str], Tuple[str, object]],
    goto: Dict[Tuple[int, str], int],
) -> Tuple[bool, List[Production]]:
    ok, _ = parse_clr1_trace(tokens, action, goto)
    return ok, []


def format_lr1_item(lhs: str, rhs: Tuple[str, ...], dot: int, la: str) -> str:
    parts = list(rhs[:dot]) + ["·"] + list(rhs[dot:])
    return f"[{lhs} -> {' '.join(parts)}, {la}]"


def main() -> None:
    configure_console_output()
    g = prompt_grammar(
        "Assignment CLR(1)",
        "S",
        {
            "S": [["L", "=", "R"], ["R"]],
            "L": [["*", "R"], ["id"]],
            "R": [["L"]],
        },
    )
    run_lr(g, "clr1", ["id", "=", "id"])


if __name__ == "__main__":
    main()from __future__ import annotations

from typing import Dict, FrozenSet, List, Set, Tuple

from cli_common import (
    configure_console_output,
    format_dot_automaton,
    format_lr_tables,
    print_trace_table,
    print_transitions_summary,
    prompt_grammar,
    prompt_tokens,
)
from cli_common import run_lr
from grammar import EOF, EPS, Grammar, Production, compute_first_sets, first_of_sequence

LR1Item = Tuple[str, Tuple[str, ...], int, str]


def lr1_closure(
    g: Grammar, first: Dict[str, Set[str]], items: Set[LR1Item]
) -> FrozenSet[LR1Item]:
    closure = set(items)
    changed = True
    while changed:
        changed = False
        added: Set[LR1Item] = set()
        for _, rhs, dot, la in closure:
            if rhs != (EPS,) and dot < len(rhs):
                sym = rhs[dot]
                if sym in g.nonterminals:
                    beta = rhs[dot + 1 :] + (la,)
                    for b in first_of_sequence(beta, first) - {EPS}:
                        for prod_rhs in g.prods_for(sym):
                            item: LR1Item = (sym, prod_rhs, 0, b)
                            if item not in closure:
                                added.add(item)
        if added:
            closure.update(added)
            changed = True
    return frozenset(closure)


def lr1_goto(
    g: Grammar, first: Dict[str, Set[str]], state: FrozenSet[LR1Item], sym: str
) -> FrozenSet[LR1Item]:
    moved: Set[LR1Item] = set()
    for lhs, rhs, dot, la in state:
        if rhs != (EPS,) and dot < len(rhs) and rhs[dot] == sym:
            moved.add((lhs, rhs, dot + 1, la))
    return lr1_closure(g, first, moved) if moved else frozenset()


def build_clr1_automaton(
    g: Grammar,
) -> Tuple[List[FrozenSet[LR1Item]], Dict[Tuple[int, str], int]]:
    assert g.aug_prod is not None
    first = compute_first_sets(g)
    start = lr1_closure(g, first, {(g.aug_prod[0], g.aug_prod[1], 0, EOF)})
    states: List[FrozenSet[LR1Item]] = [start]
    state_to_id: Dict[FrozenSet[LR1Item], int] = {start: 0}
    transitions: Dict[Tuple[int, str], int] = {}

    symbols = sorted(g.terminals | g.nonterminals)
    queue = [0]
    head = 0
    while head < len(queue):
        sid = queue[head]
        head += 1
        for sym in symbols:
            nxt = lr1_goto(g, first, states[sid], sym)
            if not nxt:
                continue
            if nxt not in state_to_id:
                state_to_id[nxt] = len(states)
                states.append(nxt)
                queue.append(state_to_id[nxt])
            transitions[(sid, sym)] = state_to_id[nxt]

    return states, transitions


def build_clr1_tables(
    g: Grammar,
) -> Tuple[
    Dict[Tuple[int, str], Tuple[str, object]],
    Dict[Tuple[int, str], int],
    List[str],
]:
    assert g.aug_prod is not None
    states, transitions = build_clr1_automaton(g)
    action: Dict[Tuple[int, str], Tuple[str, object]] = {}
    goto: Dict[Tuple[int, str], int] = {}
    conflicts: List[str] = []

    def set_action(sid: int, sym: str, entry: Tuple[str, object]) -> None:
        key = (sid, sym)
        if key in action and action[key] != entry:
            conflicts.append(f"CLR(1) conflict at {key}: {action[key]} vs {entry}")
        else:
            action[key] = entry

    for sid, state in enumerate(states):
        for lhs, rhs, dot, la in state:
            if rhs != (EPS,) and dot < len(rhs):
                sym = rhs[dot]
                if sym in g.terminals and (sid, sym) in transitions:
                    set_action(sid, sym, ("shift", transitions[(sid, sym)]))
            else:
                if (lhs, rhs) == g.aug_prod and la == EOF:
                    set_action(sid, EOF, ("accept", None))
                else:
                    set_action(sid, la, ("reduce", (lhs, rhs)))

        for nt in g.nonterminals:
            if (sid, nt) in transitions:
                goto[(sid, nt)] = transitions[(sid, nt)]

    return action, goto, conflicts


def parse_clr1_trace(
    tokens: List[str],
    action: Dict[Tuple[int, str], Tuple[str, object]],
    goto: Dict[Tuple[int, str], int],
) -> Tuple[bool, List[Tuple[int, str, str, str]]]:
    stack = [0]
    inp = list(tokens) + [EOF]
    cursor = 0
    step = 0
    rows: List[Tuple[int, str, str, str]] = []

    while True:
        st_str = " ".join(str(x) for x in stack)
        in_str = " ".join(inp[cursor:])
        entry = action.get((stack[-1], inp[cursor]))
        if entry is None:
            rows.append((step, st_str, in_str, f"ERROR: no action for ({stack[-1]}, {inp[cursor]})"))
            return False, rows

        kind, payload = entry
        if kind == "shift":
            assert isinstance(payload, int)
            rows.append((step, st_str, in_str, f"shift {payload}"))
            stack.append(payload)
            cursor += 1
        elif kind == "reduce":
            assert isinstance(payload, tuple)
            lhs, rhs = payload
            rows.append((step, st_str, in_str, f"reduce {lhs} -> {' '.join(rhs)}"))
            if rhs != (EPS,):
                for _ in rhs:
                    stack.pop()
            nxt = goto.get((stack[-1], lhs))
            if nxt is None:
                return False, rows
            stack.append(nxt)
        elif kind == "accept":
            rows.append((step, st_str, in_str, "accept"))
            return True, rows
        else:
            return False, rows
        step += 1


def parse_clr1(
    tokens: List[str],
    action: Dict[Tuple[int, str], Tuple[str, object]],
    goto: Dict[Tuple[int, str], int],
) -> Tuple[bool, List[Production]]:
    ok, _ = parse_clr1_trace(tokens, action, goto)
    return ok, []


def format_lr1_item(lhs: str, rhs: Tuple[str, ...], dot: int, la: str) -> str:
    parts = list(rhs[:dot]) + ["·"] + list(rhs[dot:])
    return f"[{lhs} -> {' '.join(parts)}, {la}]"


def main() -> None:
    configure_console_output()
    g = prompt_grammar(
        "Assignment CLR(1)",
        "S",
        {
            "S": [["L", "=", "R"], ["R"]],
            "L": [["*", "R"], ["id"]],
            "R": [["L"]],
        },
    )
    run_lr(g, "clr1", ["id", "=", "id"])


if __name__ == "__main__":
    main()
