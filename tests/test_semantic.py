"""
Unit Tests for Phase 4 — Semantic Analyzer (`tests/test_semantic.py`)

Verifies scoped symbol tables (function entry/exit), NUM->DEC widening,
+ operator overloading, all 5 valid sample programs, and all 8 invalid
semantic programs (`tests/invalid/sem_01..sem_08`).
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from semantic import SemanticErrorGroup, analyze_source  # noqa: E402


class TestSemantic(unittest.TestCase):
    """Test suite for ClearBlock's semantic analyzer."""

    def test_all_valid_samples_pass_semantic_analysis(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            result = analyze_source(path.read_text(encoding="utf-8"))
            self.assertGreater(len(result.expr_types), 0, msg=path.name)

    def test_function_scope_entry_and_exit_isolation(self) -> None:
        # 'secret' is local to helper and must not be visible in BEGIN ... END.
        src = """
        FUNC NUM helper(NUM p)
            NUM secret := p + 1;
            RETURN secret;
        ENDFUNC

        BEGIN ScopeTest
            SHOW secret;
        END
        """
        with self.assertRaises(SemanticErrorGroup) as ctx:
            analyze_source(src)
        self.assertIn("Undeclared identifier 'secret'", str(ctx.exception))

    def test_widening_and_text_concatenation(self) -> None:
        src = """
        FUNC DEC addToDec(DEC a, NUM b)
            RETURN a + b;
        ENDFUNC

        BEGIN TypeRules
            DEC x := 5;
            TEXT greeting := "Hi " + "there";
            SHOW addToDec(x, 3);
            SHOW greeting;
        END
        """
        res = analyze_source(src)
        self.assertEqual(res.symbol_table.global_scope.symbols["addToDec"].sym_type, "DEC")

    def test_eight_bad_semantic_programs_report_clear_errors(self) -> None:
        invalid_dir = ROOT_DIR / "tests" / "invalid"
        expected_fragments = [
            ("sem_01_undeclared_var.cb", "Undeclared identifier 'y'"),
            ("sem_02_redeclared_var.cb", "already declared"),
            ("sem_03_narrowing_type.cb", "Cannot initialize NUM 'whole' with DEC"),
            ("sem_04_bad_operator.cb", "requires numeric operands"),
            ("sem_05_bad_condition.cb", "WHEN condition must be FLAG"),
            ("sem_06_bad_arg_count.cb", "expects 2 argument(s), got 1"),
            ("sem_07_bad_return.cb", "Cannot return TEXT"),
            ("sem_08_bad_array.cb", "out of bounds"),
        ]
        for filename, fragment in expected_fragments:
            src = (invalid_dir / filename).read_text(encoding="utf-8")
            with self.assertRaises(SemanticErrorGroup, msg=filename) as ctx:
                analyze_source(src)
            self.assertIn(fragment, str(ctx.exception), msg=filename)

    def test_return_outside_func_and_missing_return_path(self) -> None:
        outside_ret = """
        BEGIN Main
            RETURN 1;
        END
        """
        with self.assertRaises(SemanticErrorGroup) as ctx1:
            analyze_source(outside_ret)
        self.assertIn("only allowed inside a FUNC", str(ctx1.exception))

        missing_ret = """
        FUNC NUM f(NUM x)
            WHEN (x > 0) THEN
                RETURN x;
            ENDWHEN
        ENDFUNC

        BEGIN Main
            SHOW f(1);
        END
        """
        with self.assertRaises(SemanticErrorGroup) as ctx2:
            analyze_source(missing_ret)
        self.assertIn("may exit without a RETURN", str(ctx2.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
