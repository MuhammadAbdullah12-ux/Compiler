"""
Unit Tests for Phase 5 — Three-Address Code Generator (`tests/test_tac.py`)

Verifies TAC generation across all 5 valid sample programs, literal operand
encoding/decoding, FOR/WHILE/DO-DOWHILE/CHOOSE/WHEN control flow, short-circuit
boolean jumps, arrays, and function call/return lowering.
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tac import (  # noqa: E402
    format_literal_operand,
    generate_tac_from_source,
    parse_literal_operand,
)


class TestTAC(unittest.TestCase):
    """Test suite for Day 10 TAC lowering."""

    def test_literal_operand_roundtrip(self) -> None:
        cases = [
            (42, "NUM"),
            (3.14, "DEC"),
            ("A", "CHAR"),
            ("High", "TEXT"),
            (True, "FLAG"),
            (False, "FLAG"),
        ]
        for val, ctype in cases:
            encoded = format_literal_operand(val, ctype)
            ok, decoded, dec_type = parse_literal_operand(encoded)
            self.assertTrue(ok, msg=encoded)
            self.assertEqual(decoded, val, msg=encoded)
            self.assertEqual(dec_type, ctype, msg=encoded)

    def test_all_valid_samples_lower_to_tac(self) -> None:
        sample_files = sorted((ROOT_DIR / "tests" / "samples").glob("*.cb"))
        self.assertEqual(len(sample_files), 5)
        for path in sample_files:
            tac_prog = generate_tac_from_source(path.read_text(encoding="utf-8"))
            self.assertGreater(len(tac_prog.instructions), 2, msg=path.name)
            self.assertEqual(tac_prog.instructions[-1].op, "MAIN_END", msg=path.name)

    def test_main_test_tac_contains_func_array_for_when_choose_dowhile(self) -> None:
        src = (ROOT_DIR / "tests" / "samples" / "01_main_test.cb").read_text(encoding="utf-8")
        tac_prog = generate_tac_from_source(src)
        text = tac_prog.format()

        self.assertIn("FUNC_BEGIN square", text)
        self.assertIn("RECV_PARAM n", text)
        self.assertIn("FUNC_END square", text)
        self.assertIn("ALLOC a[3]", text)
        self.assertIn("CALL square, 1", text)
        self.assertIn('SHOW "High"', text)
        self.assertIn('SHOW "Correct"', text)

    def test_for_loop_and_short_circuit_logic(self) -> None:
        src = """
        BEGIN ShortCircuitAndFor
            NUM i;
            FLAG a := TRUE;
            FLAG b := FALSE;
            FLAG res := a AND b OR NOT b;
            FOR i := 1 TO 5 STEP 2 DO
                WHEN (a AND b) THEN
                    SHOW i;
                ENDWHEN
            ENDFOR
        END
        """
        tac_prog = generate_tac_from_source(src)
        ops = [ins.op for ins in tac_prog.instructions]

        # Short-circuit logic lowers AND/OR via IFNZ/GOTO without binary AND/OR ops.
        self.assertNotIn("AND", ops)
        self.assertNotIn("OR", ops)
        self.assertIn("IFNZ", ops)
        self.assertIn("IFZ", ops)
        self.assertIn("GOTO", ops)

        formatted = tac_prog.format()
        self.assertIn("<= t", formatted)
        self.assertIn("+ 2", formatted)


if __name__ == "__main__":
    unittest.main(verbosity=2)
