"""
Unit Tests for Phase 4 — Semantic Analyzer, Annotated AST, & Expression DAG
(`tests/test_semantic.py`)

Verifies scoped symbol tables, NUM->DEC widening, + overloading, all 5 valid
samples, all 8 invalid semantic programs (`sem_01..sem_08`), annotated AST
output, and value-numbering DAG sharing.
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from parser import parse_expression  # noqa: E402
from semantic import (  # noqa: E402
    SemanticErrorGroup,
    analyze_source,
    build_expr_dag,
    count_ast_expr_nodes,
    format_annotated_ast,
)


class TestSemantic(unittest.TestCase):
    """Tests for semantic validation, type rules, annotated ASTs, and DAGs."""

    def test_all_valid_samples_pass_semantic_analysis(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            result = analyze_source(path.read_text(encoding="utf-8"))
            self.assertGreater(len(result.expr_types), 0, msg=path.name)

    def test_function_scope_entry_and_exit_isolation(self) -> None:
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

    def test_dag_shares_repeated_subexpressions_and_respects_order(self) -> None:
        expr = parse_expression("a + a * (b - c) + (b - c) * d")
        dag, root = build_expr_dag(expr)
        self.assertEqual(count_ast_expr_nodes(expr), 13)
        self.assertEqual(len(dag.nodes), 9)
        self.assertEqual(root, 8)
        self.assertIn("unique nodes: 9", dag.format_dag(root))

        expr2 = parse_expression("(a - b) + (b - a)")
        dag2, _ = build_expr_dag(expr2)
        self.assertEqual(len(dag2.nodes), 5)

    def test_annotated_ast_shows_synthesized_types(self) -> None:
        src = (ROOT_DIR / "tests" / "samples" / "01_main_test.cb").read_text(encoding="utf-8")
        res = analyze_source(src)
        annotated = format_annotated_ast(res.program, res.expr_types)
        self.assertIn("[type=NUM]", annotated)
        self.assertIn("[type=FLAG]", annotated)
        self.assertIn("[type=TEXT]", annotated)


if __name__ == "__main__":
    unittest.main(verbosity=2)
