"""
Phase 7b — Register Virtual Machine (`vm.py`)

Role:
    Executes `TargetProgram` instructions produced by `codegen.py` using
    a register file (`R0..R(k-1)`), per-call memory frames, 1D array storage,
    a call stack, and typed `IN` / `OUT` I/O.

Pipeline:
    TargetProgram -> Program Output & Execution Metrics
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any, Callable

from codegen import TargetInstr, TargetProgram, is_register
from tac import parse_literal_operand


class VMRuntimeError(Exception):
    """Raised on runtime faults such as divide-by-zero or out-of-bounds array access."""


class VMInputRequired(Exception):
    """Raised when the VM hits `IN`/`IN_ARR` and no interactive input remains."""

    def __init__(self, target: str, var_type: str, partial_outputs: list[str]) -> None:
        self.target = target
        self.var_type = var_type
        self.partial_outputs = partial_outputs
        super().__init__(f"Input required for '{target}' ({var_type})")


@dataclass
class Frame:
    """Activation record storing local variables, arrays, and return metadata."""

    memory: dict[str, Any] = field(default_factory=dict)
    arrays: dict[str, list[Any]] = field(default_factory=dict)
    pending_args: list[Any] = field(default_factory=list)
    return_pc: int = -1
    return_reg: str | None = None


_INPUT_HINTS: dict[str, str] = {
    "NUM": "a whole integer (e.g. 42)",
    "DEC": "a decimal number (e.g. 3.14)",
    "CHAR": "a single character (e.g. A)",
    "TEXT": "non-empty text (not a bare number, e.g. Sara)",
    "FLAG": "TRUE/FALSE, YES/NO, or 1/0",
}


def _parse_input_value(raw: str, ctype: str) -> Any:
    text = raw.strip()
    if ctype == "NUM":
        return int(text)
    if ctype == "DEC":
        val = float(text)
        if not math.isfinite(val):
            raise ValueError("Non-finite decimal")
        return val
    if ctype == "CHAR":
        clean = raw.rstrip("\r\n")
        if len(clean) != 1:
            raise ValueError("Expected single character")
        return clean
    if ctype == "FLAG":
        upper = text.upper()
        if upper in ("TRUE", "YES", "1"):
            return True
        if upper in ("FALSE", "NO", "0"):
            return False
        raise ValueError("Invalid boolean literal")
    clean = raw.rstrip("\r\n")
    if not text:
        raise ValueError("Empty text input")
    try:
        float(text)
    except ValueError:
        return clean
    raise ValueError("Numeric value given for TEXT")


def _format_output_value(val: Any) -> str:
    if isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    return str(val)


class VirtualMachine:
    """Executes compiled ClearBlock target register-machine code."""

    def __init__(
        self,
        input_fn: Callable[[str], str] = input,
        echo_output: bool = True,
        max_steps: int = 1_000_000,
    ) -> None:
        self.input_fn = input_fn
        self.echo_output = echo_output
        self.max_steps = max_steps

    def run(self, program: TargetProgram) -> list[str]:
        """Execute `program` from its entry label until `HALT`, returning output lines."""
        labels: dict[str, int] = {}
        for idx, ins in enumerate(program.instructions):
            if ins.op in ("FUNC", "LABEL"):
                labels[ins.operands[0]] = idx

        if program.entry_label not in labels:
            raise VMRuntimeError(f"Missing program entry label '{program.entry_label}'")

        regs: dict[str, Any] = {f"R{i}": 0 for i in range(program.num_registers)}
        frames: list[Frame] = [Frame()]
        param_queue: list[Any] = []
        outputs: list[str] = []
        pc = labels[program.entry_label] + 1
        steps = 0
        inputs_count = 0

        def read_val(opnd: str) -> Any:
            if is_register(opnd):
                return regs[opnd]
            if opnd.startswith("#"):
                ok, val, _ = parse_literal_operand(opnd[1:])
                if ok:
                    return val
                return opnd[1:]
            raise VMRuntimeError(f"Expected register or immediate operand, got {opnd!r}")

        def get_array(name: str) -> list[Any]:
            if name not in frames[-1].arrays:
                raise VMRuntimeError(f"Array '{name}' is not allocated in current frame")
            return frames[-1].arrays[name]

        def read_typed_input(target_label: str, ctype: str) -> Any:
            nonlocal inputs_count
            try:
                raw = self.input_fn("")
            except EOFError as exc:
                raise VMInputRequired(target_label, ctype, list(outputs)) from exc
            try:
                val = _parse_input_value(raw, ctype)
                inputs_count += 1
                return val
            except ValueError as exc:
                hint = _INPUT_HINTS.get(ctype, ctype)
                raise VMRuntimeError(
                    f"Invalid {ctype} input {raw!r} for '{target_label}' — expected {hint}."
                ) from exc

        while pc < len(program.instructions):
            steps += 1
            if steps > self.max_steps:
                raise VMRuntimeError(f"Execution exceeded max step limit ({self.max_steps})")

            ins: TargetInstr = program.instructions[pc]
            op = ins.op
            args = ins.operands
            frame = frames[-1]

            if op in ("FUNC", "LABEL"):
                pc += 1
            elif op == "HALT":
                break
            elif op == "LOAD":
                regs[args[0]] = frame.memory.get(args[1], 0)
                pc += 1
            elif op == "STORE":
                frame.memory[args[0]] = regs[args[1]]
                pc += 1
            elif op == "MOV":
                regs[args[0]] = read_val(args[1])
                pc += 1
            elif op == "NEG":
                regs[args[0]] = -regs[args[1]]
                pc += 1
            elif op == "NOT":
                regs[args[0]] = not bool(regs[args[1]])
                pc += 1
            elif op in ("ADD", "SUB", "MUL", "DIV", "MOD", "CMPLT", "CMPGT", "CMPLE", "CMPGE", "CMPEQ", "CMPNE", "AND", "OR"):
                lhs = read_val(args[1])
                rhs = read_val(args[2])
                regs[args[0]] = self._exec_binary(op, lhs, rhs)
                pc += 1
            elif op == "ALLOC_ARR":
                size = int(read_val(args[1]))
                frame.arrays[args[0]] = [0] * size
                pc += 1
            elif op == "LOAD_ARR":
                arr = get_array(args[1])
                idx = int(read_val(args[2]))
                if not (0 <= idx < len(arr)):
                    raise VMRuntimeError(f"Array index {idx} out of bounds for '{args[1]}[{len(arr)}]'")
                regs[args[0]] = arr[idx]
                pc += 1
            elif op == "STORE_ARR":
                arr = get_array(args[0])
                idx = int(read_val(args[1]))
                if not (0 <= idx < len(arr)):
                    raise VMRuntimeError(f"Array index {idx} out of bounds for '{args[0]}[{len(arr)}]'")
                arr[idx] = read_val(args[2])
                pc += 1
            elif op == "JMP":
                pc = labels[args[0]] + 1
            elif op == "JZ":
                pc = (labels[args[1]] + 1) if not bool(regs[args[0]]) else (pc + 1)
            elif op == "JNZ":
                pc = (labels[args[1]] + 1) if bool(regs[args[0]]) else (pc + 1)
            elif op == "PARAM":
                param_queue.append(read_val(args[0]))
                pc += 1
            elif op == "POP_PARAM":
                if not frame.pending_args:
                    raise VMRuntimeError(f"Missing argument for parameter '{args[0]}'")
                frame.memory[args[0]] = frame.pending_args.pop(0)
                pc += 1
            elif op == "CALL":
                func_lbl = args[0]
                argc = int(read_val(args[1]))
                ret_reg = args[2] if len(args) > 2 else None
                if argc > len(param_queue):
                    raise VMRuntimeError(f"Call to '{func_lbl}' expected {argc} args, got {len(param_queue)}")
                call_args = param_queue[len(param_queue) - argc :] if argc > 0 else []
                del param_queue[len(param_queue) - argc :]
                frames.append(Frame(pending_args=call_args, return_pc=pc + 1, return_reg=ret_reg))
                pc = labels[func_lbl] + 1
            elif op == "RET":
                ret_val = read_val(args[0])
                finished = frames.pop()
                if not frames:
                    break
                if finished.return_reg is not None:
                    regs[finished.return_reg] = ret_val
                pc = finished.return_pc
            elif op == "IN":
                ctype = args[1].lstrip("#")
                frame.memory[args[0]] = read_typed_input(args[0], ctype)
                pc += 1
            elif op == "IN_ARR":
                arr = get_array(args[0])
                idx = int(read_val(args[1]))
                if not (0 <= idx < len(arr)):
                    raise VMRuntimeError(f"Array index {idx} out of bounds for '{args[0]}[{len(arr)}]'")
                ctype = args[2].lstrip("#")
                arr[idx] = read_typed_input(f"{args[0]}[{idx}]", ctype)
                pc += 1
            elif op == "OUT":
                text = _format_output_value(read_val(args[0]))
                outputs.append(text)
                if self.echo_output:
                    print(text)
                pc += 1
            else:
                raise VMRuntimeError(f"Unknown target opcode: {op}")

        self.last_steps = steps
        self.last_inputs_count = inputs_count
        return outputs

    @staticmethod
    def _exec_binary(op: str, lhs: Any, rhs: Any) -> Any:
        if op == "ADD":
            return lhs + rhs
        if op == "SUB":
            return lhs - rhs
        if op == "MUL":
            return lhs * rhs
        if op == "DIV":
            if rhs == 0:
                raise VMRuntimeError("Division by zero")
            if isinstance(lhs, int) and not isinstance(lhs, bool) and isinstance(rhs, int) and not isinstance(rhs, bool):
                return int(lhs / rhs)
            return lhs / rhs
        if op == "MOD":
            if rhs == 0:
                raise VMRuntimeError("Modulo by zero")
            return lhs % rhs
        if op == "CMPLT":
            return lhs < rhs
        if op == "CMPGT":
            return lhs > rhs
        if op == "CMPLE":
            return lhs <= rhs
        if op == "CMPGE":
            return lhs >= rhs
        if op == "CMPEQ":
            return lhs == rhs
        if op == "CMPNE":
            return lhs != rhs
        if op == "AND":
            return bool(lhs) and bool(rhs)
        if op == "OR":
            return bool(lhs) or bool(rhs)
        raise VMRuntimeError(f"Unsupported binary op: {op}")
