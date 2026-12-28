# Parsers

#### Solves compiler parsing questions step by step, the way they're worked out by hand (MY hand, cuz it seems like Appel's formatting is *a bit* different. Appel is textbook, but this is MY repo
##### FIRST/FOLLOW, parsing tables, state graphs and stack traces.

## Methods

| File       | Method         | Built-in sample          |
|------------|----------------|--------------------------|
| `ll0.py`   | LL(0)          | `S → ( A )`, `A → id`    |
| `ll1.py`   | LL(1)          | Arithmetic expressions   |
| `lr0.py`   | LR(0)          | Arithmetic expressions (shows conflicts) |
| `slr1.py`  | SLR(1)         | Arithmetic expressions   |
| `clr1.py`  | LR(1) / CLR(1) | `S → L = R \| R`         |
| `lalr1.py` | LALR(1)        | `S → L = R \| R`         |

Shared code lives in `grammar.py` (grammar logic) and `cli_common.py` (input, tables and drawing).

## Requirements

- Python 3
- No third-party packages
- Tkinter for the drawing window

Without Tkinter, the tables still print in the terminal.

## Usage

```bash
python slr1.py
```

Press Enter to use the built-in sample, or choose `2` to enter your own grammar:

```text
Start symbol: E
Production: E -> E + T | T
Production: T -> T * F | F
Production: F -> ( E ) | id
Production:            (blank line to finish)
Input tokens: id * id + id
```

- Separate every symbol with spaces.
- Use `eps` for ε.
- Don't type `$`; it's added automatically.

## Output

- **LL(1):** FIRST, FOLLOW, parsing table and a `stack | string` trace
- **LR methods:** numbered rules, state boxes and transitions, parsing table and a stack trace
- **SLR(1):** the LR(0) table first, then reductions limited to FOLLOW
- **LALR(1):** which LR(1) states were merged

If the grammar doesn't fit a method, the conflicts are shown, along with whether the string is still in the language.

### output exp for SLR:
<img src="1.png" width=700>
<img src="2.png" width=700>
<img src="3.png" width=700>
