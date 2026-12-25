from __future__ import annotations

from typing import Dict, List, Set, Tuple

from cli_common import configure_console_output, print_trace_table, prompt_grammar, prompt_tokens
from grammar import EOF, EPS, Grammar


def check_ll0_grammar(g: Grammar) -> Tuple[bool, List[str]]:
    """Validate strict LL(0) conditions (zero lookahead)."""
    issues: List[str] = []

    for nt in sorted(g.nonterminals):
        rhss = g.prods_for(nt)
        if len(rhss) > 1:
            issues.append(
                f"LL(0) violation for '{nt}': {len(rhss)} productions ({rhss}) require lookahead"
            )
        for rhs in rhss:
            if rhs == (EPS,):
                issues.append(
                    f"LL(0) violation for '{nt}': epsilon production requires lookahead"
                )

    return len(issues) == 0, issues


def build_ll0_table(g: Grammar) -> Tuple[Dict[str, Tuple[str, ...]], List[str]]:
    """Build a lookahead-free LL(0) dispatch map: nonterminal -> single rhs."""
    is_ll0, issues = check_ll0_grammar(g)
    table: Dict[str, Tuple[str, ...]] = {}

    for nt in sorted(g.nonterminals):
        rhss = g.prods_for(nt)
        if rhss:
            table[nt] = rhss[0]

    return (table if is_ll0 else {}), issues


def format_ll0_table(table: Dict[str, Tuple[str, ...]]) -> str:
    if not table:
        return "(no LL(0) table — grammar failed LL(0) check)"
    lines = ["Nonterminal | Production (no lookahead)", "------------+----------------------------"]
    for nt in sorted(table):
        rhs = " ".join(table[nt])
        lines.append(f"{nt:<11} | {nt} -> {rhs}")
    return "\n".join(lines)


def parse_ll0_trace(
    tokens: List[str],
    start: str,
    table: Dict[str, Tuple[str, ...]],
    nonterminals: Set[str],
) -> Tuple[bool, List[Tuple[int, str, str, str]]]:
    """Run LL(0) parser and record Appel-style trace rows.

    Row format: (step, stack_str, remaining_input_str, action_str)
    """
    stack: List[str] = [EOF, start]
    inp = list(tokens) + [EOF]
    cursor = 0
    step = 0
    rows: List[Tuple[int, str, str, str]] = []

    while stack:
        top = stack[-1]
        lookahead = inp[cursor]
        stack_str = " ".join(stack)
        rem_str = " ".join(inp[cursor:])

        if top == lookahead:
            if top == EOF:
                rows.append((step, stack_str, rem_str, "accept"))
                return True, rows
            stack.pop()
            cursor += 1
            rows.append((step, stack_str, rem_str, f"match '{lookahead}'"))
        elif top in nonterminals:
            prod = table.get(top)
            if prod is None:
                rows.append((step, stack_str, rem_str, f"ERROR: no rule for {top}"))
                return False, rows
            stack.pop()
            if prod != (EPS,):
                for sym in reversed(prod):
                    stack.append(sym)
            rows.append((step, stack_str, rem_str, f"{top} -> {' '.join(prod)}"))
        else:
            rows.append((step, stack_str, rem_str, f"ERROR: mismatch '{top}' vs '{lookahead}'"))
            return False, rows

        step += 1

    return False, rows


def main() -> None:
    configure_console_output()
    g = prompt_grammar(
        "LL(0): S -> ( A ), A -> id",
        "S",
        {
            "S": [["(", "A", ")"]],
            "A": [["id"]],
        },
    )
    table, issues = build_ll0_table(g)

    print("\n--- LL(0) Table ---")
    print(format_ll0_table(table))

    if issues:
        print("\n--- LL(0) Issues ---")
        for issue in issues:
            print(" -", issue)
        return

    tokens = prompt_tokens(["(", "id", ")"])

    accepted, rows = parse_ll0_trace(tokens, g.start, table, g.nonterminals)
    print("\n--- Parse Trace (Appel style) ---")
    print_trace_table(rows)
    print(f"\nResult: {'ACCEPTED' if accepted else 'REJECTED'}")


if __name__ == "__main__":
    main()
