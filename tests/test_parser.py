"""
Unit Tests for Phase 3 — AST & Recursive Descent Parser (`tests/test_parser.py`)

Covers expression precedence and associativity, scalar/array declarations,
all statement and function forms, valid `.cb` samples, and panic-mode
error recovery across multiple syntax errors.
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ast_nodes import (  # noqa: E402
    ArrayAccess,
    ArrayAssign,
    ArrayDecl,
    Assign,
    BinaryOp,
    CallExpr,
    CallStmt,
    ChooseStmt,
    DoWhileStmt,
    ForStmt,
    InputStmt,
    Literal,
    Program,
    ReturnStmt,
    ShowStmt,
    UnaryOp,
    VarDecl,
    VarRef,
    WhenStmt,
    WhileStmt,
    format_ast,
)
from lexer import tokenize  # noqa: E402
from parser import (  # noqa: E402
    ParseError,
    ParseErrorGroup,
    Parser,
    parse_declaration,
    parse_expression,
    parse_source,
)


class TestParserExpressionsAndDeclarations(unittest.TestCase):
    """Tests for expression precedence, associativity, and declarations."""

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


class TestParserFull(unittest.TestCase):
    """Tests for full-program parsing and panic-mode recovery."""

    def test_parse_all_valid_samples(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            prog = parse_source(path.read_text(encoding="utf-8"))
            self.assertIsInstance(prog, Program, msg=path.name)
            self.assertGreater(len(prog.statements), 0, msg=path.name)

    def test_main_test_program_structure(self) -> None:
        src = (ROOT_DIR / "tests" / "samples" / "01_main_test.cb").read_text(encoding="utf-8")
        prog = parse_source(src)

        self.assertEqual(prog.name, "ClearBlock")
        self.assertEqual(len(prog.functions), 1)
        func = prog.functions[0]
        self.assertEqual((func.return_type, func.name), ("NUM", "square"))
        self.assertEqual(len(func.params), 1)
        self.assertIsInstance(func.body[0], ReturnStmt)

        self.assertEqual(
            [type(s) for s in prog.statements],
            [
                ArrayDecl,
                VarDecl,
                VarDecl,
                ForStmt,
                WhenStmt,
                ChooseStmt,
                DoWhileStmt,
            ],
        )

    def test_all_statement_variants_parse(self) -> None:
        src = """
        FUNC NUM helper(NUM a, DEC b)
            RETURN a;
        ENDFUNC

        BEGIN AllStmts
            NUM arr[2];
            NUM x;
            arr[0] := 1;
            x := 2;
            helper(x, 3.0);
            INPUT arr[1];
            FOR x := 1 TO 5 STEP 2 DO
                SHOW x;
            ENDFOR
            WHILE (x > 0) DO
                x := x - 1;
            ENDWHILE
            DO
                x := x + 1;
            DOWHILE (x < 2);
        END
        """
        prog = parse_source(src)
        self.assertIsInstance(prog.statements[2], ArrayAssign)
        self.assertIsInstance(prog.statements[3], Assign)
        self.assertIsInstance(prog.statements[4], CallStmt)
        self.assertIsInstance(prog.statements[5], InputStmt)
        self.assertIsNotNone(prog.statements[5].index)
        self.assertIsInstance(prog.statements[6], ForStmt)
        self.assertEqual(prog.statements[6].step, 2)
        self.assertIsInstance(prog.statements[7], WhileStmt)
        self.assertIsInstance(prog.statements[8], DoWhileStmt)
        self.assertIsInstance(prog.statements[6].body[0], ShowStmt)

    def test_invalid_syntax_files_raise_parse_error(self) -> None:
        invalid_dir = ROOT_DIR / "tests" / "invalid"
        for filename in ("syn_missing_semi.cb", "syn_missing_endwhen.cb"):
            src = (invalid_dir / filename).read_text(encoding="utf-8")
            with self.assertRaises(ParseErrorGroup, msg=filename) as ctx:
                parse_source(src)
            self.assertGreaterEqual(len(ctx.exception.errors), 1)

    def test_panic_mode_recovery_collects_multiple_errors(self) -> None:
        src = (ROOT_DIR / "tests" / "invalid" / "syn_multi_errors.cb").read_text(encoding="utf-8")
        parser = Parser(tokenize(src))
        prog = parser.parse_program()

        self.assertEqual([e.line for e in parser.errors], [5, 7, 9])
        self.assertEqual(len(prog.statements), 3)
        self.assertIsInstance(prog.statements[0], VarDecl)
        self.assertIsInstance(prog.statements[1], VarDecl)
        self.assertIsInstance(prog.statements[2], ShowStmt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
