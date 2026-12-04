"""
Unit Tests for Day 9 — Annotated AST & Expression DAG (`tests/test_dag_day9.py`)
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from parser import parse_expression  # noqa: E402
from semantic import (  # noqa: E402
    analyze_source,
    build_expr_dag,
    count_ast_expr_nodes,
    format_annotated_ast,
)


class TestDagDay9(unittest.TestCase):
    """Test suite for Day 9 expression DAG sharing and type-annotated AST output."""

    def test_dag_shares_repeated_subexpressions(self) -> None:
        expr = parse_expression("a + a * (b - c) + (b - c) * d")
        dag, root = build_expr_dag(expr)

        # AST has 13 nodes; DAG merges duplicate 'a' and '(b - c)' down to 9 nodes.
        self.assertEqual(count_ast_expr_nodes(expr), 13)
        self.assertEqual(len(dag.nodes), 9)
        self.assertEqual(root, 8)

        rendered = dag.format_dag(root)
        self.assertIn("VAR 'a'", rendered)
        self.assertIn("unique nodes: 9", rendered)

    def test_dag_respects_non_commutative_order(self) -> None:
        expr = parse_expression("(a - b) + (b - a)")
        dag, _ = build_expr_dag(expr)
        # a, b, (a-b), (b-a), root => 5 nodes (two distinct '-' nodes)
        self.assertEqual(len(dag.nodes), 5)

    def test_annotated_ast_shows_synthesized_types(self) -> None:
        src = (ROOT_DIR / "tests" / "samples" / "01_main_test.cb").read_text(encoding="utf-8")
        res = analyze_source(src)
        annotated = format_annotated_ast(res.program, res.expr_types)

        self.assertIn("[type=NUM]", annotated)
        self.assertIn("[type=FLAG]", annotated)
        self.assertIn("[type=TEXT]", annotated)


if __name__ == "__main__":
    unittest.main(verbosity=2)
