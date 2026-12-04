"""
Unit Tests for Day 12 — Liveness, Global Constants, LICM, Strength Reduction, & Peephole
(`tests/test_optimizer_day12.py`)
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from optimizer import (  # noqa: E402
    build_cfg,
    eliminate_dead_code,
    flatten_cfg,
    global_constant_propagate,
    hoist_loop_invariants,
    optimize_tac,
    peephole_pass,
    remove_unreachable_blocks,
    strength_reduce_block,
)
from tac import TACInstr, generate_tac_from_source  # noqa: E402


class TestOptimizerDay12(unittest.TestCase):
    """Test suite for Day 12 global, loop, and peephole optimization passes."""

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
        # Both branches agree x == 5 -> join block gets SHOW 5.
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

        # Disagreement (5 vs 6) -> join block must still read variable x.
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
            TACInstr("+", "a", "b", "inv"),      # safe loop-invariant
            TACInstr("/", "a", "b", "risky"),    # unsafe: potential div-by-zero
            TACInstr("+", "i", "1", "i"),        # variant: depends on i
            TACInstr("GOTO", None, None, "L_loop"),
            TACInstr("LABEL", None, None, "L_end"),
        ]
        cfg = hoist_loop_invariants(build_cfg("licm", body))
        # Block 0 is preheader; 'inv' must move into Block 0, while 'risky' stays inside loop.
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
