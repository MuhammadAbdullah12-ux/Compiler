"""
Unit Tests for Day 5 — Full Program Parser & Panic-Mode Recovery (`tests/test_parser.py`)

Verifies parsing of all statements, arrays, functions, all 5 valid sample
programs (including `01_main_test.cb`), and panic-mode error recovery across
multiple syntax errors.
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ast_nodes import (  # noqa: E402
    ArrayAssign,
    ArrayDecl,
    Assign,
    CallStmt,
    ChooseStmt,
    DoWhileStmt,
    ForStmt,
    InputStmt,
    Program,
    ReturnStmt,
    ShowStmt,
    VarDecl,
    WhenStmt,
    WhileStmt,
)
from lexer import tokenize  # noqa: E402
from parser import ParseErrorGroup, Parser, parse_source  # noqa: E402


class TestParserFull(unittest.TestCase):
    """Test suite for Day 5 full-program parsing and panic-mode recovery."""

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
