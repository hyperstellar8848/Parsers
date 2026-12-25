from __future__ import annotations

import sys
from typing import Dict, Iterable, List, Tuple

from grammar import EOF, EPS, Grammar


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
