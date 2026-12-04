"""
Unit Tests for Phase 6 — CFG, Local & Global TAC Optimizations (`tests/test_optimizer.py`)

Covers leader detection, CFG construction, local constant/copy propagation,
DAG-based CSE, liveness/DCE, global constant propagation, safe LICM,
strength reduction, and peephole optimization.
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
    eliminate_dead_code,
    find_leaders,
    flatten_cfg,
    fold_and_propagate_block,
    hoist_loop_invariants,
    optimize_local,
    optimize_tac,
    peephole_pass,
    remove_unreachable_blocks,
    strength_reduce_block,
)
from tac import TACInstr, generate_tac_from_source  # noqa: E402


class TestOptimizerLocal(unittest.TestCase):
    """Tests for basic blocks, CFG edges, and local optimization passes."""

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
        self.assertEqual(
            folded,
            [TACInstr("ASSIGN", "TRUE", None, "t0"), TACInstr("GOTO", None, None, "L_then")],
        )


class TestOptimizerGlobal(unittest.TestCase):
    """Tests for liveness DCE, global constants, LICM, strength reduction, and peephole."""

    def test_unreachable_and_dead_code_elimination(self) -> None:
        body = [
            TACInstr("ASSIGN", "1", None, "dead_x"),
            TACInstr("+", "a", "b", "dead_y"),
            TACInstr("+", "a", "b", "live_z"),
            TACInstr("SHOW", "live_z"),
            TACInstr("GOTO", None, None, "L_end"),
            TACInstr("LABEL", None, None, "L_dead"),
            TACInstr("SHOW", "999"),
            TACInstr("LABEL", None, None, "L_end"),
        ]
        cfg = remove_unreachable_blocks(build_cfg("dce", body))
        cfg = eliminate_dead_code(cfg)
        result = flatten_cfg(cfg)

        self.assertNotIn(TACInstr("SHOW", "999"), result)
        self.assertNotIn(TACInstr("ASSIGN", "1", None, "dead_x"), result)
        self.assertNotIn(TACInstr("+", "a", "b", "dead_y"), result)
        self.assertIn(TACInstr("+", "a", "b", "live_z"), result)

    def test_global_constant_propagation_across_branches(self) -> None:
        agree_src = """
        BEGIN AgreeConst
            NUM cond := 0;
            INPUT cond;
            NUM x := 0;
            WHEN (cond > 0) THEN
                x := 5;
            OTHERWISE
                x := 5;
            ENDWHEN
            SHOW x;
        END
        """
        opt_agree = optimize_tac(generate_tac_from_source(agree_src))
        shows = [ins for ins in opt_agree.instructions if ins.op == "SHOW"]
        self.assertEqual(shows, [TACInstr("SHOW", arg1="5")])

        disagree_src = agree_src.replace("x := 5;\n            ENDWHEN", "x := 6;\n            ENDWHEN")
        opt_disagree = optimize_tac(generate_tac_from_source(disagree_src))
        shows2 = [ins for ins in opt_disagree.instructions if ins.op == "SHOW"]
        self.assertEqual(shows2, [TACInstr("SHOW", arg1="x")])

    def test_licm_hoists_invariant_and_blocks_unsafe_code(self) -> None:
        body = [
            TACInstr("ASSIGN", "0", None, "i"),
            TACInstr("LABEL", None, None, "L_loop"),
            TACInstr("<", "i", "5", "t0"),
            TACInstr("IFZ", "t0", None, "L_end"),
            TACInstr("+", "a", "b", "inv"),
            TACInstr("/", "a", "b", "risky"),
            TACInstr("+", "i", "1", "i"),
            TACInstr("GOTO", None, None, "L_loop"),
            TACInstr("LABEL", None, None, "L_end"),
        ]
        cfg = hoist_loop_invariants(build_cfg("licm", body))
        self.assertIn(TACInstr("+", "a", "b", "inv"), cfg.blocks[0].instructions)
        self.assertNotIn(TACInstr("+", "a", "b", "inv"), cfg.blocks[2].instructions)
        self.assertIn(TACInstr("/", "a", "b", "risky"), cfg.blocks[2].instructions)

    def test_strength_reduction_and_peephole(self) -> None:
        reduced = strength_reduce_block(
            [
                TACInstr("*", "x", "2", "t0"),
                TACInstr("*", "y", "1", "t1"),
                TACInstr("+", "z", "0", "t2"),
                TACInstr("*", "w", "0", "t3"),
            ]
        )
        self.assertEqual(
            reduced,
            [
                TACInstr("+", "x", "x", "t0"),
                TACInstr("ASSIGN", "y", None, "t1"),
                TACInstr("ASSIGN", "z", None, "t2"),
                TACInstr("ASSIGN", "0", None, "t3"),
            ],
        )

        cleaned = peephole_pass(
            [
                TACInstr("GOTO", None, None, "L0"),
                TACInstr("LABEL", None, None, "L0"),
                TACInstr("ASSIGN", "b", None, "a"),
                TACInstr("ASSIGN", "a", None, "b"),
                TACInstr("LABEL", None, None, "L_unused"),
                TACInstr("SHOW", "a"),
            ]
        )
        self.assertEqual(
            cleaned,
            [
                TACInstr("ASSIGN", "b", None, "a"),
                TACInstr("SHOW", "a"),
            ],
        )

    def test_full_optimize_tac_reduces_all_five_samples(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            raw = generate_tac_from_source(path.read_text(encoding="utf-8"))
            opt = optimize_tac(raw)
            self.assertLess(len(opt.instructions), len(raw.instructions), msg=path.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
