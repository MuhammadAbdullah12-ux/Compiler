"""
Phase 7a — Target Code Generator (`codegen.py`)

Role:
    Translates optimized Three-Address Code (`TACProgram`) into ClearBlock's
    register-based target assembly (`TargetProgram`) using a register allocator
    (`R0`..`R(k-1)`) with LRU spilling, dirty-bit tracking, and instruction
    cost calculation (`1 + memory/constant operand count`).

Pipeline:
    Optimized TACProgram -> TargetProgram(instructions, total_cost)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from optimizer import BINARY_OPS, optimize_tac
from tac import TACInstr, TACProgram, generate_tac_from_source, parse_literal_operand

_REG_PATTERN = re.compile(r"^R\d+$")

_BIN_OPCODE_MAP: dict[str, str] = {
    "+": "ADD",
    "-": "SUB",
    "*": "MUL",
    "/": "DIV",
    "%": "MOD",
    "<": "CMPLT",
    ">": "CMPGT",
    "<=": "CMPLE",
    ">=": "CMPGE",
    "==": "CMPEQ",
    "!=": "CMPNE",
    "AND": "AND",
    "OR": "OR",
}


def is_register(operand: str) -> bool:
    """Return True if `operand` names a CPU register such as `R0`."""
    return bool(_REG_PATTERN.match(operand))


@dataclass(frozen=True)
class TargetInstr:
    """Single instruction in ClearBlock's target register assembly."""

    op: str
    operands: tuple[str, ...] = ()

    def cost(self) -> int:
        """Cost is 1 per executable instruction + 1 per memory or constant operand."""
        if self.op in ("FUNC", "LABEL"):
            return 0
        extra = sum(1 for opnd in self.operands if not is_register(opnd))
        return 1 + extra

    def __str__(self) -> str:
        if self.op == "LABEL":
            return f"{self.operands[0]}:"
        if self.op == "FUNC":
            return f"FUNC {self.operands[0]}:"
        if not self.operands:
            return self.op
        return f"{self.op} {', '.join(self.operands)}"


@dataclass
class TargetProgram:
    """Compiled target assembly program with cost metadata."""

    name: str
    entry_label: str
    instructions: list[TargetInstr]
    var_types: dict[str, dict[str, str]] = field(default_factory=dict)
    num_registers: int = 8

    @property
    def total_cost(self) -> int:
        return sum(ins.cost() for ins in self.instructions)

    def format(self) -> str:
        lines: list[str] = []
        for ins in self.instructions:
            if ins.op in ("FUNC", "LABEL"):
                lines.append(str(ins))
            else:
                lines.append(f"    {ins}")
        return "\n".join(lines)


class RegisterAllocator:
    """
    Manages `num_registers` general-purpose registers (`R0..R(k-1)`).

    Maintains register and address descriptors, pins active operands within a
    single instruction so source operands are never evicted mid-instruction,
    and spills dirty registers to memory (`STORE`) when out of registers.
    """

    def __init__(self, num_registers: int, emit_fn) -> None:
        if not (4 <= num_registers <= 16):
            raise ValueError("num_registers must be between 4 and 16")
        self.regs = [f"R{i}" for i in range(num_registers)]
        self._emit = emit_fn
        self.reg_var: dict[str, str | None] = {r: None for r in self.regs}
        self.reg_dirty: dict[str, bool] = {r: False for r in self.regs}
        self.reg_tick: dict[str, int] = {r: 0 for r in self.regs}
        self.var_reg: dict[str, str] = {}
        self.pinned: set[str] = set()
        self._clock = 0

    def _touch(self, reg: str) -> None:
        self._clock += 1
        self.reg_tick[reg] = self._clock
        self.pinned.add(reg)

    def unpin_all(self) -> None:
        self.pinned.clear()

    def _alloc_reg(self) -> str:
        for reg in self.regs:
            if self.reg_var[reg] is None and reg not in self.pinned:
                return reg

        candidates = [r for r in self.regs if r not in self.pinned]
        if not candidates:
            raise RuntimeError("No unpinned registers available to spill")
        victim = min(candidates, key=lambda r: self.reg_tick[r])
        self._spill_reg(victim)
        return victim

    def _spill_reg(self, reg: str) -> None:
        var = self.reg_var[reg]
        if var is not None:
            if self.reg_dirty[reg]:
                self._emit("STORE", var, reg)
            self.var_reg.pop(var, None)
        self.reg_var[reg] = None
        self.reg_dirty[reg] = False

    def get_reg_for_read(self, var: str) -> str:
        """Ensure `var` is loaded into a register and pin it for the current instruction."""
        if var in self.var_reg:
            reg = self.var_reg[var]
            self._touch(reg)
            return reg
        reg = self._alloc_reg()
        self._emit("LOAD", reg, var)
        self.reg_var[reg] = var
        self.reg_dirty[reg] = False
        self.var_reg[var] = reg
        self._touch(reg)
        return reg

    def get_reg_for_write(self, var: str) -> str:
        """Obtain a register for writing `var` and mark it dirty."""
        if var in self.var_reg:
            reg = self.var_reg[var]
            self.reg_dirty[reg] = True
            self._touch(reg)
            return reg
        reg = self._alloc_reg()
        self.reg_var[reg] = var
        self.reg_dirty[reg] = True
        self.var_reg[var] = reg
        self._touch(reg)
        return reg

    def get_scratch_reg(self) -> str:
        """Allocate and pin a temporary register not bound to any named variable."""
        reg = self._alloc_reg()
        self._touch(reg)
        return reg

    def drop_var(self, var: str) -> None:
        """Discard cached register copy of `var` (used after memory-direct `INPUT`)."""
        if var in self.var_reg:
            reg = self.var_reg.pop(var)
            self.reg_var[reg] = None
            self.reg_dirty[reg] = False

    def flush_all(self, invalidate: bool = True) -> None:
        """Write all dirty registers back to memory, optionally clearing descriptors."""
        for reg in self.regs:
            var = self.reg_var[reg]
            if var is not None and self.reg_dirty[reg]:
                self._emit("STORE", var, reg)
                self.reg_dirty[reg] = False
        if invalidate:
            self.invalidate_all()

    def invalidate_all(self) -> None:
        for reg in self.regs:
            self.reg_var[reg] = None
            self.reg_dirty[reg] = False
        self.var_reg.clear()
        self.pinned.clear()


class CodeGenerator:
    """Translates a `TACProgram` into register-allocated `TargetProgram` assembly."""

    def __init__(self, num_registers: int = 8) -> None:
        self.num_registers = num_registers
        self.instructions: list[TargetInstr] = []
        self.alloc = RegisterAllocator(num_registers, self._emit)
        self._current_scope_types: dict[str, str] = {}

    def _emit(self, op: str, *operands: str) -> None:
        self.instructions.append(TargetInstr(op=op, operands=operands))

    def _operand_for_read(self, tac_op: str) -> str:
        is_lit, _, _ = parse_literal_operand(tac_op)
        if is_lit:
            return f"#{tac_op}"
        return self.alloc.get_reg_for_read(tac_op)

    def _var_type_tag(self, name: str) -> str:
        return f"#{self._current_scope_types.get(name, 'TEXT')}"

    def generate(self, tac_program: TACProgram) -> TargetProgram:
        """Compile `tac_program` into target register instructions."""
        self.instructions = []
        self.alloc = RegisterAllocator(self.num_registers, self._emit)
        entry_label = f"MAIN_{tac_program.name}"

        for instr in tac_program.instructions:
            self.alloc.unpin_all()
            self._lower_instr(instr, tac_program)

        return TargetProgram(
            name=tac_program.name,
            entry_label=entry_label,
            instructions=self.instructions,
            var_types=tac_program.var_types,
            num_registers=self.num_registers,
        )

    def _lower_instr(self, ins: TACInstr, tac_prog: TACProgram) -> None:
        op = ins.op

        if op == "FUNC_BEGIN":
            self.alloc.invalidate_all()
            self._current_scope_types = tac_prog.var_types.get(f"func:{ins.result}", {})
            self._emit("FUNC", f"FUNC_{ins.result}")
            return

        if op == "MAIN_BEGIN":
            self.alloc.invalidate_all()
            self._current_scope_types = tac_prog.var_types.get(f"main:{ins.result}", {})
            self._emit("FUNC", f"MAIN_{ins.result}")
            return

        if op == "FUNC_END":
            self.alloc.invalidate_all()
            return

        if op == "MAIN_END":
            self.alloc.flush_all(invalidate=True)
            self._emit("HALT")
            return

        if op == "RECV_PARAM":
            assert ins.result is not None
            self.alloc.drop_var(ins.result)
            self._emit("POP_PARAM", ins.result)
            return

        if op == "LABEL":
            self.alloc.flush_all(invalidate=True)
            assert ins.result is not None
            self._emit("LABEL", ins.result)
            return

        if op == "GOTO":
            self.alloc.flush_all(invalidate=True)
            assert ins.result is not None
            self._emit("JMP", ins.result)
            return

        if op in ("IFZ", "IFNZ"):
            assert ins.arg1 is not None and ins.result is not None
            is_lit, _, _ = parse_literal_operand(ins.arg1)
            if is_lit:
                r_cond = self.alloc.get_scratch_reg()
                self._emit("MOV", r_cond, f"#{ins.arg1}")
            else:
                r_cond = self.alloc.get_reg_for_read(ins.arg1)
            self.alloc.flush_all(invalidate=False)
            self._emit("JZ" if op == "IFZ" else "JNZ", r_cond, ins.result)
            self.alloc.invalidate_all()
            return

        if op == "ASSIGN":
            assert ins.arg1 is not None and ins.result is not None
            src = self._operand_for_read(ins.arg1)
            rd = self.alloc.get_reg_for_write(ins.result)
            if rd != src:
                self._emit("MOV", rd, src)
            return

        if op in ("NEG", "NOT"):
            assert ins.arg1 is not None and ins.result is not None
            is_lit, _, _ = parse_literal_operand(ins.arg1)
            if is_lit:
                rs = self.alloc.get_scratch_reg()
                self._emit("MOV", rs, f"#{ins.arg1}")
            else:
                rs = self.alloc.get_reg_for_read(ins.arg1)
            rd = self.alloc.get_reg_for_write(ins.result)
            self._emit(op, rd, rs)
            return

        if op in BINARY_OPS:
            assert ins.arg1 is not None and ins.arg2 is not None and ins.result is not None
            is_lit1, _, _ = parse_literal_operand(ins.arg1)
            if is_lit1:
                r1 = self.alloc.get_scratch_reg()
                self._emit("MOV", r1, f"#{ins.arg1}")
            else:
                r1 = self.alloc.get_reg_for_read(ins.arg1)
            rhs = self._operand_for_read(ins.arg2)
            rd = self.alloc.get_reg_for_write(ins.result)
            self._emit(_BIN_OPCODE_MAP[op], rd, r1, rhs)
            return

        if op == "ARRAY_ALLOC":
            assert ins.result is not None and ins.arg1 is not None
            self._emit("ALLOC_ARR", ins.result, f"#{ins.arg1}")
            return

        if op == "ARRAY_LOAD":
            assert ins.result is not None and ins.arg1 is not None and ins.arg2 is not None
            idx = self._operand_for_read(ins.arg2)
            rd = self.alloc.get_reg_for_write(ins.result)
            self._emit("LOAD_ARR", rd, ins.arg1, idx)
            return

        if op == "ARRAY_STORE":
            assert ins.result is not None and ins.arg1 is not None and ins.arg2 is not None
            idx = self._operand_for_read(ins.arg1)
            val = self._operand_for_read(ins.arg2)
            self._emit("STORE_ARR", ins.result, idx, val)
            return

        if op == "PARAM":
            assert ins.arg1 is not None
            val = self._operand_for_read(ins.arg1)
            self._emit("PARAM", val)
            return

        if op == "CALL":
            assert ins.arg1 is not None and ins.arg2 is not None
            self.alloc.flush_all(invalidate=True)
            func_lbl = f"FUNC_{ins.arg1}"
            if ins.result is not None:
                rd = self.alloc.get_reg_for_write(ins.result)
                self._emit("CALL", func_lbl, f"#{ins.arg2}", rd)
            else:
                self._emit("CALL", func_lbl, f"#{ins.arg2}")
            return

        if op == "RET":
            assert ins.arg1 is not None
            val = self._operand_for_read(ins.arg1)
            self._emit("RET", val)
            self.alloc.invalidate_all()
            return

        if op == "INPUT":
            assert ins.result is not None
            self.alloc.drop_var(ins.result)
            self._emit("IN", ins.result, self._var_type_tag(ins.result))
            return

        if op == "INPUT_ARR":
            assert ins.result is not None and ins.arg1 is not None
            idx = self._operand_for_read(ins.arg1)
            self._emit("IN_ARR", ins.result, idx, self._var_type_tag(ins.result))
            return

        if op == "SHOW":
            assert ins.arg1 is not None
            val = self._operand_for_read(ins.arg1)
            self._emit("OUT", val)
            return

        raise ValueError(f"Unsupported TAC opcode in codegen: {op}")


def compile_tac_to_target(tac_program: TACProgram, num_registers: int = 8) -> TargetProgram:
    """Convenience helper to generate target instructions from TAC."""
    return CodeGenerator(num_registers=num_registers).generate(tac_program)


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python codegen.py <source.cb>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as handle:
        src = handle.read()

    opt_tac = optimize_tac(generate_tac_from_source(src))
    target = compile_tac_to_target(opt_tac)
    print(f"=== Target Assembly ({len(target.instructions)} instructions, cost={target.total_cost}) ===")
    print(target.format())
