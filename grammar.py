from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

EPS = "ε"
EOF = "$"

Production = Tuple[str, Tuple[str, ...]]


@dataclass
class Grammar:
    start: str
    productions: List[Production]
    terminals: Set[str]
    nonterminals: Set[str]
    aug_start: str = ""
    aug_prod: Optional[Production] = None

    def __post_init__(self) -> None:
        self.aug_start = f"{self.start}'"
        while self.aug_start in self.nonterminals or self.aug_start in self.terminals:
            self.aug_start += "'"
        self.aug_prod = (self.aug_start, (self.start,))

    @classmethod
    def from_dict(cls, start: str, rules: Dict[str, List[List[str]]]) -> "Grammar":
        nonterminals = set(rules)
        if not start:
            raise ValueError("The start symbol cannot be empty.")
        if start not in nonterminals:
            raise ValueError(f"Start symbol '{start}' has no production.")
        if any(not lhs for lhs in nonterminals):
            raise ValueError("Production left-hand sides cannot be empty.")

        terminals: Set[str] = set()
        productions: List[Production] = []

        for lhs, right_sides in rules.items():
            if not right_sides:
                raise ValueError(f"Nonterminal '{lhs}' has no productions.")
            for rhs in right_sides:
                rhs_tuple = tuple(rhs) if rhs else (EPS,)
                if EPS in rhs_tuple and rhs_tuple != (EPS,):
                    raise ValueError(
                        f"Epsilon must be the only symbol in production '{lhs} -> {' '.join(rhs_tuple)}'."
                    )
                productions.append((lhs, rhs_tuple))
                for symbol in rhs_tuple:
                    if symbol != EPS and symbol not in nonterminals:
                        terminals.add(symbol)

        return cls(
            start=start,
            productions=productions,
            terminals=terminals,
            nonterminals=nonterminals,
        )

    def prods_for(self, lhs: str) -> List[Tuple[str, ...]]:
        return [rhs for (nonterminal, rhs) in self.productions if nonterminal == lhs]


def compute_first_sets(g: Grammar) -> Dict[str, Set[str]]:
    first: Dict[str, Set[str]] = {nonterminal: set() for nonterminal in g.nonterminals}
    for terminal in g.terminals:
        first[terminal] = {terminal}
    first[EPS] = {EPS}
    first[EOF] = {EOF}

    changed = True
    while changed:
        changed = False
        for lhs, rhs in g.productions:
            before = len(first[lhs])
            if rhs == (EPS,):
                first[lhs].add(EPS)
            else:
                nullable = True
                for symbol in rhs:
                    first[lhs].update(first[symbol] - {EPS})
                    if EPS not in first[symbol]:
                        nullable = False
                        break
                if nullable:
                    first[lhs].add(EPS)
            if len(first[lhs]) != before:
                changed = True
    return first


def first_of_sequence(seq: Tuple[str, ...], first: Dict[str, Set[str]]) -> Set[str]:
    if not seq or seq == (EPS,):
        return {EPS}
    out: Set[str] = set()
    nullable = True
    for symbol in seq:
        out.update(first[symbol] - {EPS})
        if EPS not in first[symbol]:
            nullable = False
            break
    if nullable:
        out.add(EPS)
    return out


def compute_follow_sets(g: Grammar, first: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    follow: Dict[str, Set[str]] = {nonterminal: set() for nonterminal in g.nonterminals}
    follow[g.start].add(EOF)

    changed = True
    while changed:
        changed = False
        for lhs, rhs in g.productions:
            if rhs == (EPS,):
                continue
            for index, symbol in enumerate(rhs):
                if symbol not in g.nonterminals:
                    continue
                beta = rhs[index + 1 :]
                before = len(follow[symbol])
                if beta:
                    first_beta = first_of_sequence(beta, first)
                    follow[symbol].update(first_beta - {EPS})
                    if EPS in first_beta:
                        follow[symbol].update(follow[lhs])
                else:
                    follow[symbol].update(follow[lhs])
                if len(follow[symbol]) != before:
                    changed = True
    return follow
