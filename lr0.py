from __future__ import annotations

from typing import Dict, FrozenSet, List, Set, Tuple

from cli_common import (
    configure_console_output,
    format_dot_automaton,
    print_transitions_summary,
    prompt_grammar,
)
from grammar import EPS, Grammar

LR0Item = Tuple[str, Tuple[str, ...], int]  # (lhs, rhs, dot)


def lr0_closure(g: Grammar, items: Set[LR0Item]) -> FrozenSet[LR0Item]:
    closure = set(items)
    changed = True
    while changed:
        changed = False
        added: Set[LR0Item] = set()
        for _, rhs, dot in closure:
            if rhs != (EPS,) and dot < len(rhs):
                sym = rhs[dot]
                if sym in g.nonterminals:
                    for prod_rhs in g.prods_for(sym):
                        item: LR0Item = (sym, prod_rhs, 0)
                        if item not in closure:
                            added.add(item)
        if added:
            closure.update(added)
            changed = True
    return frozenset(closure)


def lr0_goto(g: Grammar, state: FrozenSet[LR0Item], sym: str) -> FrozenSet[LR0Item]:
    moved: Set[LR0Item] = set()
    for lhs, rhs, dot in state:
        if rhs != (EPS,) and dot < len(rhs) and rhs[dot] == sym:
            moved.add((lhs, rhs, dot + 1))
    return lr0_closure(g, moved) if moved else frozenset()


def build_lr0_automaton(
    g: Grammar,
) -> Tuple[List[FrozenSet[LR0Item]], Dict[Tuple[int, str], int]]:
    assert g.aug_prod is not None
    start = lr0_closure(g, {(g.aug_prod[0], g.aug_prod[1], 0)})
    states: List[FrozenSet[LR0Item]] = [start]
    state_to_id: Dict[FrozenSet[LR0Item], int] = {start: 0}
    transitions: Dict[Tuple[int, str], int] = {}

    symbols = sorted(g.terminals | g.nonterminals)
    queue = [0]
    head = 0
    while head < len(queue):
        sid = queue[head]
        head += 1
        for sym in symbols:
            nxt = lr0_goto(g, states[sid], sym)
            if not nxt:
                continue
            if nxt not in state_to_id:
                state_to_id[nxt] = len(states)
                states.append(nxt)
                queue.append(state_to_id[nxt])
            transitions[(sid, sym)] = state_to_id[nxt]

    return states, transitions


def format_item(lhs: str, rhs: Tuple[str, ...], dot: int) -> str:
    parts = list(rhs[:dot]) + ["·"] + list(rhs[dot:])
    return f"[{lhs} -> {' '.join(parts)}]"


def main() -> None:
    configure_console_output()
    grammar = prompt_grammar(
        "Expression LR(0)",
        "E",
        {
            "E": [["E", "+", "T"], ["T"]],
            "T": [["T", "*", "F"], ["F"]],
            "F": [["(", "E", ")"], ["id"]],
        },
    )
    states, transitions = build_lr0_automaton(grammar)
    labels = [
        " / ".join(sorted(format_item(lhs, rhs, dot) for lhs, rhs, dot in state))
        for state in states
    ]

    print("\n--- LR(0) Item Sets ---")
    for state_id, label in enumerate(labels):
        print(f"  I{state_id}: {label}")

    print("\n--- Transitions ---")
    print_transitions_summary(transitions)
    print("\n--- Graphviz DOT ---")
    print(format_dot_automaton("LR0", labels, transitions))


if __name__ == "__main__":
    main()
