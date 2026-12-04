"""
Unit Tests for Day 4 — AST & Expression/Declaration Parsing (`tests/test_parser_day4.py`)

Verifies operator precedence, associativity, non-chaining comparisons,
primary expressions (`a[i]`, `f(args)`, `(expr)`), all declaration forms,
AST formatting, and syntax error positions.
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ast_nodes import (  # noqa: E402
    ArrayAccess,
    ArrayDecl,
    BinaryOp,
    CallExpr,
    Literal,
    UnaryOp,
    VarDecl,
    VarRef,
    format_ast,
)
from parser import ParseError, parse_declaration, parse_expression  # noqa: E402


class TestParserDay4(unittest.TestCase):
    """Test suite for Day 4 expression and declaration parsing."""

    def test_precedence_mul_over_add(self) -> None:
        ast = parse_expression("a + b * c")
        self.assertEqual(
            ast,
            BinaryOp(
                VarRef("a", 1, 1),
                "+",
                BinaryOp(VarRef("b", 1, 5), "*", VarRef("c", 1, 9), 1, 7),
                1,
                3,
            ),
        )

    def test_left_associativity_sub_and_and(self) -> None:
        sub_ast = parse_expression("10 - 3 - 2")
        self.assertIsInstance(sub_ast, BinaryOp)
        self.assertEqual(sub_ast.op, "-")
        self.assertIsInstance(sub_ast.left, BinaryOp)
        self.assertEqual(sub_ast.left.left.value, 10)
        self.assertEqual(sub_ast.left.right.value, 3)
        self.assertEqual(sub_ast.right.value, 2)

        logic_ast = parse_expression("a OR b AND c")
        self.assertEqual(logic_ast.op, "OR")
        self.assertEqual(logic_ast.right.op, "AND")

    def test_right_associative_unary_and_not(self) -> None:
        neg_ast = parse_expression("--x")
        self.assertEqual(neg_ast.op, "-")
        self.assertIsInstance(neg_ast.operand, UnaryOp)
        self.assertEqual(neg_ast.operand.operand, VarRef("x", 1, 3))

        not_ast = parse_expression("NOT FALSE AND TRUE")
        self.assertEqual(not_ast.op, "AND")
        self.assertIsInstance(not_ast.left, UnaryOp)
        self.assertEqual(not_ast.left.op, "NOT")

    def test_relational_non_chaining_raises(self) -> None:
        ok = parse_expression("a + 1 <= b * 2")
        self.assertEqual(ok.op, "<=")

        with self.assertRaises(ParseError):
            parse_expression("a < b < c")

    def test_primary_parentheses_array_and_call(self) -> None:
        ast = parse_expression("(a + b) * square(arr[i + 1], 2)")
        self.assertEqual(ast.op, "*")
        self.assertEqual(ast.left.op, "+")
        self.assertIsInstance(ast.right, CallExpr)
        self.assertEqual(ast.right.name, "square")
        self.assertIsInstance(ast.right.args[0], ArrayAccess)
        self.assertEqual(ast.right.args[1], Literal(2, "NUM", 1, 30))

    def test_scalar_and_array_declarations(self) -> None:
        d1 = parse_declaration("NUM i;")
        self.assertEqual(d1, VarDecl("NUM", "i", None, 1, 1))

        d2 = parse_declaration("DEC total := 0 + 1.5;")
        self.assertIsInstance(d2, VarDecl)
        self.assertEqual(d2.var_type, "DEC")
        self.assertEqual(d2.name, "total")
        self.assertIsInstance(d2.initializer, BinaryOp)

        d3 = parse_declaration("CHAR buf[8];")
        self.assertEqual(d3, ArrayDecl("CHAR", "buf", 8, None, 1, 1))

        d4 = parse_declaration("NUM a[3] := [1, 2, 3];")
        self.assertIsInstance(d4, ArrayDecl)
        self.assertEqual(d4.size, 3)
        self.assertEqual([x.value for x in d4.initializers], [1, 2, 3])

    def test_declaration_syntax_errors_report_position(self) -> None:
        with self.assertRaises(ParseError) as ctx:
            parse_declaration("NUM x := 10")
        self.assertEqual((ctx.exception.line, ctx.exception.col), (1, 12))

        with self.assertRaises(ParseError):
            parse_declaration("NUM a[3] := [];")

    def test_format_ast_outputs_readable_tree(self) -> None:
        tree_text = format_ast(parse_expression("a + b * c"))
        self.assertIn("BinaryOp(", tree_text)
        self.assertIn("op='+'", tree_text)
        self.assertIn("op='*'", tree_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
