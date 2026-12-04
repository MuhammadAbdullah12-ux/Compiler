"""
Unit Tests for Phase 2 — Lexical Analyzer (`tests/test_lexer.py`)

Verifies token streams, keyword vs identifier disambiguation, literals,
comments, two-buffer sentinel reloads, all 5 valid sample programs, and
accurate line/column reporting on lexical errors.
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from lexer import LexicalError, TokenType, tokenize  # noqa: E402


class TestLexer(unittest.TestCase):
    """Test suite for ClearBlock's lexer."""

    def test_trace_simple_assignment(self) -> None:
        tokens = tokenize("x := 10;")
        self.assertEqual(
            [(t.type, t.lexeme, t.value) for t in tokens],
            [
                (TokenType.ID, "x", None),
                (TokenType.ASSIGN, ":=", None),
                (TokenType.INTLIT, "10", 10),
                (TokenType.SEMI, ";", None),
                (TokenType.EOF, "", None),
            ],
        )

    def test_keywords_vs_identifiers_and_case_sensitivity(self) -> None:
        tokens = tokenize("WHILE WHILEX num NUM TRUE false_flag")
        self.assertEqual(
            [t.type for t in tokens[:-1]],
            [
                TokenType.WHILE,
                TokenType.ID,
                TokenType.ID,
                TokenType.NUM,
                TokenType.TRUE,
                TokenType.ID,
            ],
        )
        self.assertIs(tokens[4].value, True)

    def test_numbers_and_malformed_decimal(self) -> None:
        tokens = tokenize("0 42 3.14 10.0")
        self.assertEqual(
            [(t.type, t.value) for t in tokens[:-1]],
            [
                (TokenType.INTLIT, 0),
                (TokenType.INTLIT, 42),
                (TokenType.DECLIT, 3.14),
                (TokenType.DECLIT, 10.0),
            ],
        )
        with self.assertRaises(LexicalError):
            tokenize("3.")

    def test_char_and_text_literals_with_escapes(self) -> None:
        tokens = tokenize("'A' '\\n' \"hi\\t!\"")
        self.assertEqual(tokens[0].type, TokenType.CHARLIT)
        self.assertEqual(tokens[0].value, "A")
        self.assertEqual(tokens[1].type, TokenType.CHARLIT)
        self.assertEqual(tokens[1].value, "\n")
        self.assertEqual(tokens[2].type, TokenType.TEXTLIT)
        self.assertEqual(tokens[2].value, "hi\t!")

    def test_comments_and_line_tracking(self) -> None:
        src = "// header comment\nNUM /* multi\nline */ x := 5;\n"
        tokens = tokenize(src)
        self.assertEqual(
            [(t.type, t.line, t.col) for t in tokens[:-1]],
            [
                (TokenType.NUM, 2, 1),
                (TokenType.ID, 3, 9),
                (TokenType.ASSIGN, 3, 11),
                (TokenType.INTLIT, 3, 14),
                (TokenType.SEMI, 3, 15),
            ],
        )

    def test_two_buffer_sentinel_small_buffers(self) -> None:
        src = "FUNC NUM f(NUM a) RETURN a <= 10; ENDFUNC"
        expected = [(t.type, t.lexeme, t.line, t.col) for t in tokenize(src)]
        for size in (1, 2, 3, 7):
            actual = [(t.type, t.lexeme, t.line, t.col) for t in tokenize(src, buffer_size=size)]
            self.assertEqual(actual, expected, msg=f"Mismatch with buffer_size={size}")

    def test_all_valid_samples_tokenize(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            tokens = tokenize(path.read_text(encoding="utf-8"))
            self.assertEqual(tokens[-1].type, TokenType.EOF, msg=f"Missing EOF for {path.name}")
            self.assertGreater(len(tokens), 5, msg=f"Too few tokens in {path.name}")

    def test_invalid_lexical_files_raise_with_positions(self) -> None:
        invalid_dir = ROOT_DIR / "tests" / "invalid"
        cases = [
            ("lex_bad_char.cb", 5, 16),
            ("lex_bare_assign.cb", 4, 11),
            ("lex_unclosed_string.cb", 4, 10),
            ("lex_unclosed_comment.cb", 4, 5),
        ]
        for filename, expected_line, expected_col in cases:
            src = (invalid_dir / filename).read_text(encoding="utf-8")
            with self.assertRaises(LexicalError, msg=f"Expected LexicalError for {filename}") as ctx:
                tokenize(src)
            self.assertEqual(ctx.exception.line, expected_line, msg=filename)
            self.assertEqual(ctx.exception.col, expected_col, msg=filename)


if __name__ == "__main__":
    unittest.main(verbosity=2)
