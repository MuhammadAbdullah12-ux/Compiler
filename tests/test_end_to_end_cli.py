"""
End-to-End CLI Smoke Tests (`tests/test_end_to_end_cli.py`)

Verifies that every phase module CLI (`main.py`, `lexer.py`, `parser.py`,
`parsing_demos.py`, `semantic.py`, `tac.py`, `optimizer.py`, `codegen.py`)
runs cleanly from the command line and reports non-zero exit codes on errors.
"""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


class TestEndToEndCLI(unittest.TestCase):
    """Subprocess integration tests for ClearBlock CLI entry points."""

    def test_main_cli_runs_main_test_with_flags(self) -> None:
        res = _run_cli("main.py", "tests/samples/01_main_test.cb", "--show-tac", "--show-asm", "--regs", "4")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("High", res.stdout)
        self.assertIn("Correct", res.stdout)
        self.assertIn("=== TAC ===", res.stdout)
        self.assertIn("=== Target Assembly", res.stdout)

    def test_phase_clis_succeed_on_valid_inputs(self) -> None:
        commands = [
            ("lexer.py", "tests/samples/01_main_test.cb"),
            ("parser.py", "tests/samples/01_main_test.cb"),
            ("parsing_demos.py", "--ll1"),
            ("parsing_demos.py", "--prec", "a + b * c"),
            ("parsing_demos.py", "--lr"),
            ("semantic.py", "tests/samples/01_main_test.cb"),
            ("semantic.py", "--annotate", "tests/samples/01_main_test.cb"),
            ("semantic.py", "--dag", "a + a * (b - c) + (b - c) * d"),
            ("tac.py", "tests/samples/01_main_test.cb"),
            ("optimizer.py", "--cfg", "tests/samples/01_main_test.cb"),
            ("optimizer.py", "--compare", "tests/samples/01_main_test.cb"),
            ("codegen.py", "tests/samples/01_main_test.cb"),
        ]
        for cmd in commands:
            res = _run_cli(*cmd)
            self.assertEqual(res.returncode, 0, msg=f"{cmd} failed: {res.stderr}")

    def test_invalid_inputs_exit_nonzero_with_diagnostics(self) -> None:
        bad_cases = [
            ("lexer.py", "tests/invalid/lex_bad_char.cb"),
            ("parser.py", "tests/invalid/syn_multi_errors.cb"),
            ("semantic.py", "tests/invalid/sem_03_narrowing_type.cb"),
        ]
        for cmd in bad_cases:
            res = _run_cli(*cmd)
            self.assertNotEqual(res.returncode, 0, msg=f"Expected non-zero for {cmd}")
            self.assertTrue(res.stderr.strip(), msg=f"Expected stderr diagnostic for {cmd}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
