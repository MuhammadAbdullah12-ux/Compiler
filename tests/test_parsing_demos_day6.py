"""
Unit Tests for Day 6 — FIRST, FOLLOW, LL(1) Table, & Operator Precedence
(`tests/test_parsing_demos_day6.py`)
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ast_nodes import BinaryOp, Literal, VarRef  # noqa: E402
from parsing_demos import (  # noqa: E402
    CLEARBLOCK_EXPR_GRAMMAR,
    EPSILON,
    Grammar,
    build_ll1_table,
    compute_first,
    compute_follow,
    ll1_parse,
    operator_precedence_parse,
)


class TestParsingDemosDay6(unittest.TestCase):
    """Test suite for Day 6 LL(1) and operator-precedence demos."""

    def test_first_and_follow_clearblock_expr(self) -> None:
        first = compute_first(CLEARBLOCK_EXPR_GRAMMAR)
        follow = compute_follow(CLEARBLOCK_EXPR_GRAMMAR, first)

        self.assertEqual(first["Add"], {"-", "id", "intlit", "("})
        self.assertEqual(first["Add'"], {"+", "-", EPSILON})
        self.assertEqual(first["Term'"], {"*", "/", "%", EPSILON})
        self.assertEqual(first["Expr"], {"NOT", "-", "id", "intlit", "("})

        self.assertEqual(follow["Expr"], {"$", ")"})
        self.assertEqual(follow["Add'"], {"relop", "AND", "OR", "$", ")"})
        self.assertEqual(follow["Term'"], {"+", "-", "relop", "AND", "OR", "$", ")"})

    def test_clearblock_expr_has_zero_ll1_conflicts(self) -> None:
        _, conflicts = build_ll1_table(CLEARBLOCK_EXPR_GRAMMAR)
        self.assertEqual(conflicts, [])

    def test_ll1_detects_conflict_on_left_factored_needed_grammar(self) -> None:
        ambiguous = Grammar(
            start_symbol="S",
            productions={"S": [("a", "b"), ("a", "c")]},
        )
        _, conflicts = build_ll1_table(ambiguous)
        self.assertEqual(len(conflicts), 1)

    def test_ll1_parse_accepts_valid_and_rejects_invalid(self) -> None:
        trace = ll1_parse(CLEARBLOCK_EXPR_GRAMMAR, ["id", "+", "id", "*", "id"])
        self.assertEqual(trace[-1][2], "ACCEPT")

        trace2 = ll1_parse(
            CLEARBLOCK_EXPR_GRAMMAR,
            ["NOT", "(", "id", "relop", "intlit", ")", "AND", "id"],
        )
        self.assertEqual(trace2[-1][2], "ACCEPT")

        with self.assertRaises(ValueError):
            ll1_parse(CLEARBLOCK_EXPR_GRAMMAR, ["id", "+", "*", "id"])

    def test_operator_precedence_ast_and_errors(self) -> None:
        ast1, trace1 = operator_precedence_parse("a + b * c")
        self.assertEqual(trace1[-1][2], "ACCEPT")
        self.assertEqual(
            ast1,
            BinaryOp(VarRef("a", 1, 1), "+", BinaryOp(VarRef("b", 1, 5), "*", VarRef("c", 1, 9))),
        )

        ast2, _ = operator_precedence_parse("(a + b) * c")
        self.assertEqual(
            ast2,
            BinaryOp(BinaryOp(VarRef("a", 1, 2), "+", VarRef("b", 1, 6)), "*", VarRef("c", 1, 11)),
        )

        ast3, _ = operator_precedence_parse("10 - 3 - 2")
        self.assertEqual(
            ast3,
            BinaryOp(
                BinaryOp(Literal(10, "NUM", 1, 1), "-", Literal(3, "NUM", 1, 6)),
                "-",
                Literal(2, "NUM", 1, 10),
            ),
        )

        with self.assertRaises(ValueError):
            operator_precedence_parse("()")


if __name__ == "__main__":
    unittest.main(verbosity=2)
