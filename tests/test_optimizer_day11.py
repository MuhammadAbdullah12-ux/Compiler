"""
Unit Tests for Day 11 — Basic Blocks, CFG, & Local Optimizations
(`tests/test_optimizer_day11.py`)
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from optimizer import (  # noqa: E402
    build_cfg,
    copy_propagate_block,
    cse_block,
    find_leaders,
    fold_and_propagate_block,
    optimize_local,
)
from tac import TACInstr, generate_tac_from_source  # noqa: E402


class TestOptimizerDay11(unittest.TestCase):
    """Test suite for Day 11 CFG and local optimization passes."""

    def test_find_leaders_and_cfg_edges(self) -> None:
        body = [
            TACInstr("ASSIGN", "0", None, "i"),
            TACInstr("LABEL", None, None, "L0"),
            TACInstr("<=", "i", "2", "t0"),
            TACInstr("IFZ", "t0", None, "L1"),
            TACInstr("SHOW", "i"),
            TACInstr("GOTO", None, None, "L0"),
            TACInstr("LABEL", None, None, "L1"),
            TACInstr("SHOW", "0"),
        ]
        self.assertEqual(find_leaders(body), [0, 1, 4, 6])

        cfg = build_cfg("demo", body)
        self.assertEqual(len(cfg.blocks), 4)
        self.assertEqual(cfg.blocks[0].successors, [1])
        self.assertEqual(cfg.blocks[1].successors, [3, 2])
        self.assertEqual(cfg.blocks[2].successors, [1])
        self.assertEqual(cfg.blocks[3].successors, [])

    def test_constant_folding_and_propagation(self) -> None:
        src = """
        BEGIN FoldTest
            NUM x := 2 + 3 * 4;
            NUM y := x + 6;
            SHOW y;
        END
        """
        opt = optimize_local(generate_tac_from_source(src))
        shows = [ins for ins in opt.instructions if ins.op == "SHOW"]
        self.assertEqual(shows, [TACInstr("SHOW", arg1="20")])

    def test_copy_propagation_block(self) -> None:
        block = [
            TACInstr("ASSIGN", "a", None, "x"),
            TACInstr("+", "x", "1", "t0"),
            TACInstr("ASSIGN", "t0", None, "y"),
            TACInstr("SHOW", "y"),
        ]
        out = copy_propagate_block(block)
        self.assertIn(TACInstr("+", "a", "1", "t0"), out)
        self.assertIn(TACInstr("SHOW", "t0"), out)

    def test_cse_shares_pure_expression_and_invalidates_on_write(self) -> None:
        src = """
        BEGIN CseTest
            NUM a := 0;
            NUM b := 0;
            INPUT a;
            INPUT b;
            NUM p := (a + b) * (a + b);
            SHOW p;
        END
        """
        raw = generate_tac_from_source(src)
        opt = optimize_local(raw)
        plus_ops = [ins for ins in opt.instructions if ins.op == "+"]
        self.assertEqual(len(plus_ops), 1)

        # Invalidation: changing 'a' forces recomputation of 'a + b'.
        unsafe_block = [
            TACInstr("+", "a", "b", "t0"),
            TACInstr("ASSIGN", "99", None, "a"),
            TACInstr("+", "a", "b", "t1"),
        ]
        after = cse_block(unsafe_block)
        self.assertEqual(after[2], TACInstr("+", "a", "b", "t1"))

    def test_constant_branch_folded_to_goto(self) -> None:
        block = [
            TACInstr("NOT", "FALSE", None, "t0"),
            TACInstr("IFZ", "t0", None, "L_else"),
            TACInstr("GOTO", None, None, "L_then"),
        ]
        folded = fold_and_propagate_block(block)
        self.assertEqual(folded, [TACInstr("ASSIGN", "TRUE", None, "t0"), TACInstr("GOTO", None, None, "L_then")])

    def test_optimize_local_runs_on_all_five_samples(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            raw = generate_tac_from_source(path.read_text(encoding="utf-8"))
            opt = optimize_local(raw)
            self.assertLessEqual(len(opt.instructions), len(raw.instructions), msg=path.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
