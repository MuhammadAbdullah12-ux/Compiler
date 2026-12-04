"""
Unit Tests for Day 7 — LR(0), SLR(1), CLR(1), & LALR(1)
(`tests/test_parsing_demos_day7.py`)
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from parsing_demos import (  # noqa: E402
    LR_ARITH_GRAMMAR,
    LR_ASSIGN_GRAMMAR,
    build_clr1_table,
    build_lalr1_table,
    build_lr0_table,
    build_slr1_table,
    lr_parse,
)


class TestParsingDemosDay7(unittest.TestCase):
    """Test suite for Day 7 bottom-up LR item sets, conflicts, and parsing."""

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
