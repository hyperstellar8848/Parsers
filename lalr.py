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
from clr1 import LR1Item, build_clr1_automaton, format_lr1_item
from grammar import EOF, EPS, Grammar, Production

LR0Core = FrozenSet[Tuple[str, Tuple[str, ...], int]]


def _core(state: FrozenSet[LR1Item]) -> LR0Core:
    return frozenset((lhs, rhs, dot) for (lhs, rhs, dot, _) in state)


def build_lalr1_automaton(
    g: Grammar,
) -> Tuple[List[Set[LR1Item]], Dict[Tuple[int, str], int]]:
    clr_states, clr_transitions = build_clr1_automaton(g)

    core_to_id: Dict[LR0Core, int] = {}
    merged_states: List[Set[LR1Item]] = []
    clr_to_merged: Dict[int, int] = {}

    for cid, state in enumerate(clr_states):
        core = _core(state)
        if core not in core_to_id:
            core_to_id[core] = len(merged_states)
            merged_states.append(set())
        mid = core_to_id[core]
        clr_to_merged[cid] = mid
        merged_states[mid].update(state)

    transitions: Dict[Tuple[int, str], int] = {}
    for (src, sym), dst in clr_transitions.items():
        transitions[(clr_to_merged[src], sym)] = clr_to_merged[dst]

    return merged_states, transitions


def build_lalr1_tables(
    g: Grammar,
) -> Tuple[
    Dict[Tuple[int, str], Tuple[str, object]],
    Dict[Tuple[int, str], int],
    List[str],
]:
    assert g.aug_prod is not None
    states, transitions = build_lalr1_automaton(g)
    action: Dict[Tuple[int, str], Tuple[str, object]] = {}
    goto: Dict[Tuple[int, str], int] = {}
    conflicts: List[str] = []

    def set_action(sid: int, sym: str, entry: Tuple[str, object]) -> None:
        key = (sid, sym)
        if key in action and action[key] != entry:
            conflicts.append(f"LALR(1) conflict at {key}: {action[key]} vs {entry}")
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


def parse_lalr1_trace(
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


def parse_lalr1(
    tokens: List[str],
    action: Dict[Tuple[int, str], Tuple[str, object]],
    goto: Dict[Tuple[int, str], int],
) -> Tuple[bool, List[Production]]:
    ok, _ = parse_lalr1_trace(tokens, action, goto)
    return ok, []


def main() -> None:
    configure_console_output()
    g = prompt_grammar(
        "Assignment LALR(1)",
        "S",
        {
            "S": [["L", "=", "R"], ["R"]],
            "L": [["*", "R"], ["id"]],
            "R": [["L"]],
        },
    )
    states, transitions = build_lalr1_automaton(g)
    action, goto, conflicts = build_lalr1_tables(g)

    print("\n--- LALR(1) ACTION / GOTO Table ---")
    print(format_lr_tables(len(states), g.terminals, g.nonterminals, action, goto))

    if conflicts:
        print("\n--- Conflicts ---")
        for c in conflicts:
            print(" ", c)

    print("\n--- Transitions ---")
    print_transitions_summary(transitions)

    labels = [" / ".join(sorted(format_lr1_item(l, r, d, la) for (l, r, d, la) in st)) for st in states]
    print("\n--- Graphviz DOT ---")
    print(format_dot_automaton("LALR1", labels, transitions))

    tokens = prompt_tokens(["id", "=", "id"])
    ok, rows = parse_lalr1_trace(tokens, action, goto)
    print("\n--- Parse Trace (Appel style) ---")
    print_trace_table(rows)
    print(f"\nResult: {'ACCEPTED' if ok else 'REJECTED'}")


if __name__ == "__main__":
    main()
