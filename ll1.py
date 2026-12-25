from __future__ import annotations

from typing import Dict, List, Set, Tuple

from cli_common import configure_console_output, print_trace_table, prompt_grammar, prompt_tokens
from grammar import (
    EOF,
    EPS,
    Grammar,
    Production,
    compute_first_sets,
    compute_follow_sets,
    first_of_sequence,
)


def build_ll1_table(
    g: Grammar,
) -> Tuple[Dict[Tuple[str, str], Tuple[str, ...]], List[str]]:
    first = compute_first_sets(g)
    follow = compute_follow_sets(g, first)
    table: Dict[Tuple[str, str], Tuple[str, ...]] = {}
    conflicts: List[str] = []

    for lhs, rhs in g.productions:
        first_alpha = first_of_sequence(rhs, first)
        terminals = set(first_alpha - {EPS})
        if EPS in first_alpha:
            terminals.update(follow[lhs])

        for term in terminals:
            key = (lhs, term)
            if key in table and table[key] != rhs:
                conflicts.append(f"LL(1) conflict at {key}: {table[key]} vs {rhs}")
            table[key] = rhs

    return table, conflicts


def parse_ll1_trace(
    tokens: List[str],
    start: str,
    table: Dict[Tuple[str, str], Tuple[str, ...]],
    nonterminals: Set[str],
) -> Tuple[bool, List[Tuple[int, str, str, str]]]:
    stack = [EOF, start]
    inp = list(tokens) + [EOF]
    cursor = 0
    step = 0
    rows: List[Tuple[int, str, str, str]] = []

    while stack:
        top = stack[-1]
        lookahead = inp[cursor]
        st_str = " ".join(stack)
        in_str = " ".join(inp[cursor:])

        if top == lookahead:
            if top == EOF:
                rows.append((step, st_str, in_str, "accept"))
                return True, rows
            stack.pop()
            cursor += 1
            rows.append((step, st_str, in_str, f"match '{lookahead}'"))
        elif top in nonterminals:
            prod = table.get((top, lookahead))
            if prod is None:
                rows.append((step, st_str, in_str, f"ERROR: M[{top}, {lookahead}] empty"))
                return False, rows
            stack.pop()
            if prod != (EPS,):
                for sym in reversed(prod):
                    stack.append(sym)
            rows.append((step, st_str, in_str, f"{top} -> {' '.join(prod)}"))
        else:
            rows.append((step, st_str, in_str, f"ERROR: mismatch '{top}' vs '{lookahead}'"))
            return False, rows
        step += 1

    return False, rows


def parse_ll1(
    tokens: List[str],
    start: str,
    table: Dict[Tuple[str, str], Tuple[str, ...]],
    nonterminals: Set[str],
) -> Tuple[bool, List[Production]]:
    ok, _ = parse_ll1_trace(tokens, start, table, nonterminals)
    return ok, []


def main() -> None:
    configure_console_output()
    g = prompt_grammar(
        "Expression LL(1)",
        "E",
        {
            "E": [["T", "E'"]],
            "E'": [["+", "T", "E'"], ["ε"]],
            "T": [["F", "T'"]],
            "T'": [["*", "F", "T'"], ["ε"]],
            "F": [["(", "E", ")"], ["id"]],
        },
    )
    first = compute_first_sets(g)
    follow = compute_follow_sets(g, first)
    table, conflicts = build_ll1_table(g)

    print("\n--- FIRST / FOLLOW ---")
    for nt in sorted(g.nonterminals):
        print(f"  {nt:<3} FIRST={sorted(first[nt])}  FOLLOW={sorted(follow[nt])}")

    print("\n--- LL(1) Table ---")
    for (nt, term), rhs in sorted(table.items()):
        print(f"  M[{nt}, {term}] = {nt} -> {' '.join(rhs)}")

    if conflicts:
        print("\n--- Conflicts ---")
        for c in conflicts:
            print(" ", c)

    tokens = prompt_tokens(["id", "+", "id", "*", "id"])
    ok, rows = parse_ll1_trace(tokens, g.start, table, g.nonterminals)
    print("\n--- Parse Trace (Appel style) ---")
    print_trace_table(rows)
    print(f"\nResult: {'ACCEPTED' if ok else 'REJECTED'}")


if __name__ == "__main__":
    main()
