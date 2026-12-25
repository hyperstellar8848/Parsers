import importlib
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from clr1 import build_clr1_tables, parse_clr1_trace
from grammar import Grammar
from lalr1 import build_lalr1_tables, parse_lalr1_trace
from ll0 import build_ll0_table, parse_ll0_trace
from ll1 import build_ll1_table, parse_ll1_trace
from slr1 import build_slr1_tables, parse_slr1_trace


class ParserTests(unittest.TestCase):
    def test_default_cli_samples_run_and_print_tables_and_lr_graphs(self) -> None:
        for name in ("ll0", "ll1", "lr0", "slr1", "clr1", "lalr1"):
            with self.subTest(parser=name):
                output = StringIO()
                answers = [""] if name == "lr0" else ["", ""]
                with patch("builtins.input", side_effect=answers), redirect_stdout(output):
                    importlib.import_module(name).main()
                text = output.getvalue()
                if name != "lr0":
                    self.assertIn("Result: ACCEPTED", text)
                if name in ("lr0", "slr1", "clr1", "lalr1"):
                    self.assertIn("digraph ", text)

    def test_ll0_accepts_and_rejects_inputs(self) -> None:
        grammar = Grammar.from_dict("S", {"S": [["(", "A", ")"]], "A": [["id"]]})
        table, issues = build_ll0_table(grammar)
        self.assertEqual(issues, [])
        self.assertTrue(parse_ll0_trace(["(", "id", ")"], "S", table, grammar.nonterminals)[0])
        self.assertFalse(parse_ll0_trace(["(", ")"], "S", table, grammar.nonterminals)[0])

    def test_ll1_accepts_and_rejects_inputs(self) -> None:
        grammar = Grammar.from_dict(
            "S",
            {"S": [["id"], ["(", "S", ")"]]},
        )
        table, conflicts = build_ll1_table(grammar)
        self.assertEqual(conflicts, [])
        self.assertTrue(parse_ll1_trace(["(", "id", ")"], "S", table, grammar.nonterminals)[0])
        self.assertFalse(parse_ll1_trace(["(", "id"], "S", table, grammar.nonterminals)[0])

    def test_slr1_accepts_and_rejects_inputs(self) -> None:
        grammar = Grammar.from_dict(
            "E",
            {
                "E": [["E", "+", "T"], ["T"]],
                "T": [["T", "*", "F"], ["F"]],
                "F": [["(", "E", ")"], ["id"]],
            },
        )
        action, goto, conflicts = build_slr1_tables(grammar)
        self.assertEqual(conflicts, [])
        self.assertTrue(parse_slr1_trace(["id", "+", "id", "*", "id"], action, goto)[0])
        self.assertFalse(parse_slr1_trace(["id", "+"], action, goto)[0])

    def test_clr1_and_lalr1_handle_end_marker_in_first_of_sequence(self) -> None:
        grammar = Grammar.from_dict(
            "S",
            {
                "S": [["L", "=", "R"], ["R"]],
                "L": [["*", "R"], ["id"]],
                "R": [["L"]],
            },
        )
        for build_tables, parse_trace in (
            (build_clr1_tables, parse_clr1_trace),
            (build_lalr1_tables, parse_lalr1_trace),
        ):
            with self.subTest(parser=parse_trace.__name__):
                action, goto, conflicts = build_tables(grammar)
                self.assertEqual(conflicts, [])
                self.assertTrue(parse_trace(["id", "=", "id"], action, goto)[0])
                self.assertFalse(parse_trace(["id", "=", "="], action, goto)[0])

    def test_custom_grammar_prompt_retries_invalid_grammar(self) -> None:
        from cli_common import prompt_grammar

        output = StringIO()
        answers = ["2", "S", "S -> ε id", "", "S", "S -> id", ""]
        with patch("builtins.input", side_effect=answers), redirect_stdout(output):
            grammar = prompt_grammar("sample", "S", {"S": [["id"]]})

        self.assertEqual(grammar.productions, [("S", ("id",))])
        self.assertIn("Invalid grammar:", output.getvalue())


if __name__ == "__main__":
    unittest.main()
