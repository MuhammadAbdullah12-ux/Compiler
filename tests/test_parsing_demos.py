"""
Unit Tests for Parsing Theory Demos (`tests/test_parsing_demos.py`)

Covers FIRST/FOLLOW, LL(1) table and simulator, operator-precedence parsing,
and LR(0), SLR(1), CLR(1), and LALR(1) conflict/state-count demos.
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
    LR_ARITH_GRAMMAR,
    LR_ASSIGN_GRAMMAR,
    Grammar,
    build_clr1_table,
    build_lalr1_table,
    build_ll1_table,
    build_lr0_table,
    build_slr1_table,
    compute_first,
    compute_follow,
    ll1_parse,
    lr_parse,
    operator_precedence_parse,
)


class TestLL1AndPrecedence(unittest.TestCase):
    """Tests for FIRST/FOLLOW, LL(1), and operator-precedence parsing."""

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

    def test_ll1_detects_conflict_on_non_factored_grammar(self) -> None:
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


class TestLRParsers(unittest.TestCase):
    """Tests for LR(0), SLR(1), CLR(1), and LALR(1) tables and conflicts."""

    def test_arith_grammar_lr0_conflict_resolved_by_slr1(self) -> None:
        lr0 = build_lr0_table(LR_ARITH_GRAMMAR)
        slr1 = build_slr1_table(LR_ARITH_GRAMMAR)

        self.assertGreater(len(lr0.conflicts), 0)
        self.assertEqual(slr1.conflicts, [])

        trace = lr_parse(slr1, ["id", "+", "id", "*", "id"])
        self.assertEqual(trace[-1][2], "accept")

    def test_assign_grammar_slr1_conflict_resolved_by_clr1_and_lalr1(self) -> None:
        slr1 = build_slr1_table(LR_ASSIGN_GRAMMAR)
        clr1 = build_clr1_table(LR_ASSIGN_GRAMMAR)
        lalr1 = build_lalr1_table(LR_ASSIGN_GRAMMAR)

        self.assertEqual(len(slr1.conflicts), 1)
        self.assertIn("on '='", slr1.conflicts[0])

        self.assertEqual(clr1.conflicts, [])
        self.assertEqual(lalr1.conflicts, [])

        # LALR(1) merges identical LR(0) cores, keeping SLR(1)/LR(0)'s small state count.
        self.assertEqual(len(lalr1.states), len(slr1.states))
        self.assertLess(len(lalr1.states), len(clr1.states))

    def test_lr_parse_accepts_and_rejects(self) -> None:
        lalr1 = build_lalr1_table(LR_ASSIGN_GRAMMAR)

        t1 = lr_parse(lalr1, ["*", "id", "=", "id"])
        self.assertEqual(t1[-1][2], "accept")

        t2 = lr_parse(lalr1, ["id"])
        self.assertEqual(t2[-1][2], "accept")

        with self.assertRaises(ValueError):
            lr_parse(lalr1, ["=", "id"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
