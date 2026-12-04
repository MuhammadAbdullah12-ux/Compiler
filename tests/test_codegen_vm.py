"""
End-to-End Tests for Phase 7 & CLI Pipeline (`tests/test_codegen_vm.py`)

Verifies instruction cost calculation, register spilling, end-to-end execution
of all 5 valid sample programs, runtime errors, and CLI entry points across all phases.
"""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from codegen import TargetInstr  # noqa: E402
from main import compile_and_run  # noqa: E402
from studio import compile_for_studio, list_sample_programs  # noqa: E402
from vm import VMRuntimeError  # noqa: E402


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


class TestCodegenAndVM(unittest.TestCase):
    """End-to-end compilation and VM execution tests."""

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


class TestEndToEndCLI(unittest.TestCase):
    """Subprocess CLI smoke tests for all 7 phases."""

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


class TestStudioBackend(unittest.TestCase):
    """Tests for the ClearBlock Studio IDE backend."""

    def test_studio_executes_valid_program_and_io(self) -> None:
        samples = {s["label"]: s for s in list_sample_programs()}
        main_sample = samples["Valid: 01_main_test.cb"]
        res = compile_for_studio(main_sample["code"], optimize=True, num_registers=8)
        self.assertTrue(res["ok"])
        self.assertEqual(res["max_inputs"], 0)
        self.assertEqual(res["inputs_consumed"], 0)
        self.assertEqual(res["outputs"], ["High", "Correct"])
        self.assertGreater(len(res["tokens"]), 0)
        self.assertIn("[type=NUM]", res["ast"])
        self.assertGreater(res["total_cost"], 0)

        io_sample = samples["Valid: 02_types_and_io.cb"]
        self.assertEqual(io_sample["stdin"], "")
        res_wait = compile_for_studio(io_sample["code"], stdin_text="")
        self.assertFalse(res_wait["ok"])
        self.assertEqual(res_wait["status"], "awaiting_input")
        self.assertEqual(res_wait["max_inputs"], 1)
        self.assertEqual(res_wait["needs_input"], {"target": "count", "var_type": "NUM"})
        self.assertEqual(res_wait["outputs"], ["Final score: computed", "5.5", "A", "TRUE"])

        res_io = compile_for_studio(io_sample["code"], stdin_text="77\n88\n99")
        self.assertTrue(res_io["ok"])
        self.assertEqual(res_io["inputs_consumed"], 1)
        self.assertEqual(res_io["trimmed_stdin"], "77")
        self.assertEqual(res_io["outputs"][-1], "77")

    def test_studio_reports_lex_syntax_and_semantic_errors(self) -> None:
        lex_res = compile_for_studio("BEGIN T\n NUM x := @;\nEND")
        self.assertFalse(lex_res["ok"])
        self.assertEqual(lex_res["errors"][0]["phase"], "Lexical Error")

        syn_res = compile_for_studio("BEGIN T\n NUM a := ;\n SHOW (1 + );\nEND")
        self.assertFalse(syn_res["ok"])
        self.assertEqual(syn_res["errors"][0]["phase"], "Syntax Error")
        self.assertEqual(len(syn_res["errors"]), 2)

        sem_res = compile_for_studio("BEGIN T\n NUM x := 3.14;\nEND")
        self.assertFalse(sem_res["ok"])
        self.assertEqual(sem_res["errors"][0]["phase"], "Semantic Error")
        self.assertIn("NUM", sem_res["errors"][0]["message"])

    def test_studio_edge_cases_invalid_inputs_and_runtime_bounds(self) -> None:
        # Pressing 'f' or '3.5' for NUM must fail clearly with input_error=True.
        num_prog = "BEGIN T\n NUM n;\n INPUT n;\n SHOW n;\nEND"
        for bad in ("f", "3.5"):
            res = compile_for_studio(num_prog, stdin_text=bad)
            self.assertFalse(res["ok"], msg=bad)
            self.assertTrue(res["input_error"], msg=bad)
            self.assertIn("Invalid NUM input", res["errors"][0]["message"])

        # Bad DEC, FLAG, and CHAR inputs.
        dec_res = compile_for_studio("BEGIN T\n DEC d;\n INPUT d;\nEND", stdin_text="abc")
        self.assertTrue(dec_res["input_error"])
        self.assertIn("Invalid DEC input", dec_res["errors"][0]["message"])

        flag_res = compile_for_studio("BEGIN T\n FLAG b;\n INPUT b;\nEND", stdin_text="maybe")
        self.assertTrue(flag_res["input_error"])
        self.assertIn("Invalid FLAG input", flag_res["errors"][0]["message"])

        flag_yes = compile_for_studio("BEGIN T\n FLAG b;\n INPUT b;\n SHOW b;\nEND", stdin_text="yes")
        self.assertTrue(flag_yes["ok"])
        self.assertEqual(flag_yes["outputs"], ["TRUE"])

        flag_no = compile_for_studio("BEGIN T\n FLAG b;\n INPUT b;\n SHOW b;\nEND", stdin_text="no")
        self.assertTrue(flag_no["ok"])
        self.assertEqual(flag_no["outputs"], ["FALSE"])

        char_res = compile_for_studio("BEGIN T\n CHAR c;\n INPUT c;\nEND", stdin_text="hello")
        self.assertTrue(char_res["input_error"])
        self.assertIn("Invalid CHAR input", char_res["errors"][0]["message"])

        text_num_res = compile_for_studio("BEGIN T\n TEXT name;\n INPUT name;\nEND", stdin_text="4")
        self.assertTrue(text_num_res["input_error"])
        self.assertIn("Invalid TEXT input", text_num_res["errors"][0]["message"])

        # Runtime array bounds and modulo by zero.
        bounds_res = compile_for_studio("BEGIN T\n NUM a[2];\n NUM i := 5;\n SHOW a[i];\nEND")
        self.assertFalse(bounds_res["ok"])
        self.assertIn("out of bounds", bounds_res["errors"][0]["message"])

        mod_res = compile_for_studio("BEGIN T\n NUM z := 0;\n INPUT z;\n SHOW 10 % z;\nEND", stdin_text="0")
        self.assertFalse(mod_res["ok"])
        self.assertIn("Modulo by zero", mod_res["errors"][0]["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
