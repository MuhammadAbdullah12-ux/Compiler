"""
End-to-End Tests for Phase 7 — Codegen, Register Spilling, Cost Model & VM
(`tests/test_codegen_vm.py`)
"""

from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from codegen import TargetInstr  # noqa: E402
from main import compile_and_run  # noqa: E402
from vm import VMRuntimeError  # noqa: E402


class TestCodegenAndVM(unittest.TestCase):
    """End-to-end compilation and execution tests from ClearBlock source to VM output."""

    def test_instruction_cost_formula(self) -> None:
        self.assertEqual(TargetInstr("LABEL", ("L0",)).cost(), 0)
        self.assertEqual(TargetInstr("ADD", ("R0", "R0", "R1")).cost(), 1)
        self.assertEqual(TargetInstr("LOAD", ("R0", "total")).cost(), 2)
        self.assertEqual(TargetInstr("MOV", ("R0", "#14")).cost(), 2)
        self.assertEqual(TargetInstr("STORE_ARR", ("a", "R0", "R1")).cost(), 2)

    def test_main_test_program_end_to_end(self) -> None:
        src = (ROOT_DIR / "tests" / "samples" / "01_main_test.cb").read_text(encoding="utf-8")
        res = compile_and_run(src, optimize=True, echo_output=False)
        self.assertEqual(res.outputs, ["High", "Correct"])
        self.assertGreater(res.target.total_cost, 0)
        self.assertGreater(res.vm_steps, 0)

    def test_all_five_samples_produce_expected_output(self) -> None:
        samples = ROOT_DIR / "tests" / "samples"

        res2 = compile_and_run(
            (samples / "02_types_and_io.cb").read_text(encoding="utf-8"),
            input_values=["99"],
            echo_output=False,
        )
        self.assertEqual(res2.outputs, ["Final score: computed", "5.5", "A", "TRUE", "99"])

        res3 = compile_and_run(
            (samples / "03_loops.cb").read_text(encoding="utf-8"),
            echo_output=False,
        )
        self.assertEqual(res3.outputs, ["12", "3", "2", "1", "0"])

        res4 = compile_and_run(
            (samples / "04_conditionals.cb").read_text(encoding="utf-8"),
            echo_output=False,
        )
        self.assertEqual(res4.outputs, ["Merit", "Good"])

        res5 = compile_and_run(
            (samples / "05_functions_arrays.cb").read_text(encoding="utf-8"),
            echo_output=False,
        )
        self.assertEqual(res5.outputs, ["19", "11.0"])

    def test_register_spilling_with_four_registers(self) -> None:
        # Force high register pressure with 6 live variables across 4 registers.
        src = """
        BEGIN SpillTest
            NUM a := 0;
            NUM b := 0;
            NUM c := 0;
            NUM d := 0;
            NUM e := 0;
            NUM f := 0;
            INPUT a;
            INPUT b;
            INPUT c;
            INPUT d;
            INPUT e;
            INPUT f;
            NUM sum := (a + b) + (c + d) + (e + f);
            SHOW sum;
        END
        """
        res = compile_and_run(
            src,
            optimize=False,
            num_registers=4,
            input_values=["1", "2", "3", "4", "5", "6"],
            echo_output=False,
        )
        self.assertEqual(res.outputs, ["21"])
        stores = [ins for ins in res.target.instructions if ins.op == "STORE"]
        self.assertGreater(len(stores), 0)

    def test_optimized_and_unoptimized_outputs_match(self) -> None:
        src = (ROOT_DIR / "tests" / "samples" / "01_main_test.cb").read_text(encoding="utf-8")
        raw_res = compile_and_run(src, optimize=False, echo_output=False)
        opt_res = compile_and_run(src, optimize=True, echo_output=False)
        self.assertEqual(raw_res.outputs, opt_res.outputs)
        self.assertLess(opt_res.target.total_cost, raw_res.target.total_cost)

    def test_runtime_division_by_zero_raises(self) -> None:
        src = """
        BEGIN DivZero
            NUM a := 10;
            NUM b := 0;
            INPUT b;
            SHOW a / b;
        END
        """
        with self.assertRaises(VMRuntimeError):
            compile_and_run(src, input_values=["0"], echo_output=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
