"""
ClearBlock Compiler Driver (`main.py`)

Role:
    End-to-end entry point connecting all 7 ClearBlock phases:
    lexer -> parser -> semantic analyzer -> TAC -> optimizer -> codegen -> VM.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from codegen import TargetProgram, compile_tac_to_target
from optimizer import optimize_tac
from tac import TACProgram, generate_tac_from_source
from vm import VirtualMachine


@dataclass
class CompileRunResult:
    """Complete artifacts and output from compiling and executing a ClearBlock program."""

    raw_tac: TACProgram
    optimized_tac: TACProgram
    target: TargetProgram
    outputs: list[str]
    vm_steps: int


def compile_and_run(
    source: str,
    optimize: bool = True,
    num_registers: int = 8,
    input_values: list[str] | None = None,
    echo_output: bool = True,
) -> CompileRunResult:
    """Compile ClearBlock source through all 7 phases and execute it on the VM."""
    raw_tac = generate_tac_from_source(source)
    selected_tac = optimize_tac(raw_tac) if optimize else raw_tac
    target = compile_tac_to_target(selected_tac, num_registers=num_registers)

    input_fn: Callable[[str], str] = input
    if input_values is not None:
        it = iter(input_values)

        def scripted_input(_prompt: str = "") -> str:
            try:
                return next(it)
            except StopIteration as exc:
                raise EOFError("No more scripted input values available") from exc

        input_fn = scripted_input

    vm = VirtualMachine(input_fn=input_fn, echo_output=echo_output)
    outputs = vm.run(target)
    return CompileRunResult(raw_tac, selected_tac, target, outputs, vm.last_steps)


if __name__ == "__main__":
    import argparse
    import sys

    arg_parser = argparse.ArgumentParser(description="Compile and run a ClearBlock (.cb) program.")
    arg_parser.add_argument("source", help="Path to ClearBlock .cb source file")
    arg_parser.add_argument("--no-opt", action="store_true", help="Disable Phase 6 TAC optimizations")
    arg_parser.add_argument("--regs", type=int, default=8, help="Number of VM registers (4-8)")
    arg_parser.add_argument("--show-tac", action="store_true", help="Print TAC before execution")
    arg_parser.add_argument("--show-asm", action="store_true", help="Print target assembly before execution")
    parsed = arg_parser.parse_args()

    try:
        with open(parsed.source, "r", encoding="utf-8") as handle:
            src_text = handle.read()
        result = compile_and_run(
            src_text,
            optimize=not parsed.no_opt,
            num_registers=parsed.regs,
            echo_output=True,
        )
    except Exception as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)

    if parsed.show_tac:
        print("\n=== TAC ===")
        print(result.optimized_tac.format())
    if parsed.show_asm:
        print(f"\n=== Target Assembly (cost={result.target.total_cost}) ===")
        print(result.target.format())
