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


def body(rhs):
    return () if rhs == (EPS,) else rhs


def fmt(s):
    return "{" + " ".join(sorted(s)) + "}"


def transform(g):
    """Remove immediate left recursion, then left factor. Returns the new grammar."""
    rules = {}
    for x, rhs in g.productions:
        rules.setdefault(x, []).append(body(rhs))
    used = set(g.terminals) | set(rules)

    def fresh(x):
        name, n = "R", 0
        while name in used:
            n += 1
            name = f"R{n}"
        used.add(name)
        return name

    def say(x):
        print(f"    {x} -> " + " | ".join(" ".join(r) or EPS for r in rules[x]))

    for x in list(rules):
        rec = [r[1:] for r in rules[x] if r[:1] == (x,) and len(r) > 1]
        base = [r for r in rules[x] if r[:1] != (x,)]
        if rec and base:
            y = fresh(x)
            rules[x] = [b + (y,) for b in base]
            rules[y] = [a + (y,) for a in rec] + [()]
            print(f"  Remove left recursion in {x}:")
            say(x), say(y)
    queue = list(rules)
    for x in queue:
        groups = {}
        for r in rules[x]:
            groups.setdefault(r[:1], []).append(r)
        for head, alts in groups.items():
            if not head or len(alts) < 2:
                continue
            k = 1
            while all(len(a) > k for a in alts) and len({a[k] for a in alts}) == 1:
                k += 1
            y = fresh(x)
            rules[x] = [r for r in rules[x] if r not in alts] + [alts[0][:k] + (y,)]
            rules[y] = [a[k:] for a in alts]
            print(f"  Left factor {x}:")
            say(x), say(y)
            queue += [x, y]
            break
    return Grammar.from_dict(g.start, {x: [list(r) or [EPS] for r in rs] for x, rs in rules.items()})


def accepts(g, tokens):
    """Earley recognizer: is the string in the language? Works for ANY grammar."""
    first = compute_first_sets(g)
    chart = [set() for _ in range(len(tokens) + 1)]
    chart[0].add((*g.aug_prod, 0, 0))
    for i in range(len(tokens) + 1):
        queue = list(chart[i])
        for lhs, rhs, dot, origin in queue:  # queue grows while we walk it
            body = () if rhs == (EPS,) else rhs
            new = []
            if dot == len(body):
                new = [(l, r, d + 1, o) for l, r, d, o in list(chart[origin])
                       if r != (EPS,) and d < len(r) and r[d] == lhs]
            elif body[dot] in g.nonterminals:
                new = [(body[dot], r, 0, i) for r in g.prods_for(body[dot])]
                if EPS in first[body[dot]]:
                    new.append((lhs, rhs, dot + 1, origin))
            elif i < len(tokens) and body[dot] == tokens[i]:
                chart[i + 1].add((lhs, rhs, dot + 1, origin))
            for item in new:
                if item not in chart[i]:
                    chart[i].add(item)
                    queue.append(item)
    return (*g.aug_prod, 1, 0) in chart[len(tokens)]
