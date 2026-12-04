"""
Phase 5 — Three-Address Code (TAC) Generator (`tac.py`)

Role:
    Lowers the semantically validated AST into linear Three-Address Code (TAC)
    using temporaries (`t0`, `t1`, ...), labels (`L0`, `L1`, ...), short-circuit
    boolean jumps (`AND`, `OR`, `NOT`), and explicit instructions for every
    ClearBlock construct (arrays, functions, loops, `WHEN`, `CHOOSE`, I/O).

Pipeline:
    Validated AST -> TACProgram(instructions, symbol_types)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any

from ast_nodes import (
    ArrayAccess,
    ArrayAssign,
    ArrayDecl,
    Assign,
    BinaryOp,
    CallExpr,
    CallStmt,
    ChooseStmt,
    DoWhileStmt,
    Expr,
    ForStmt,
    FuncDecl,
    InputStmt,
    Literal,
    Program,
    ReturnStmt,
    ShowStmt,
    Stmt,
    UnaryOp,
    VarDecl,
    VarRef,
    WhenStmt,
    WhileStmt,
)
from semantic import SemanticResult, analyze_source


def format_literal_operand(value: Any, literal_type: str) -> str:
    """Encode a ClearBlock literal into an unambiguous TAC operand string."""
    if literal_type == "NUM":
        return str(int(value))
    if literal_type == "DEC":
        return repr(float(value))
    if literal_type == "FLAG":
        return "TRUE" if value else "FALSE"
    if literal_type == "CHAR":
        return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\t", "\\t") + "'"
    if literal_type == "TEXT":
        return json.dumps(str(value))
    raise ValueError(f"Unknown literal type: {literal_type}")


def parse_literal_operand(operand: str) -> tuple[bool, Any, str | None]:
    """
    Attempt to decode a TAC operand string as a constant literal.

    Returns:
        (is_literal, python_value, clearblock_type)
    """
    if operand == "TRUE":
        return True, True, "FLAG"
    if operand == "FALSE":
        return True, False, "FLAG"
    if operand.startswith('"') and operand.endswith('"') and len(operand) >= 2:
        return True, json.loads(operand), "TEXT"
    if operand.startswith("'") and operand.endswith("'") and len(operand) >= 3:
        inner = operand[1:-1].replace("\\n", "\n").replace("\\t", "\t").replace("\\'", "'").replace("\\\\", "\\")
        return True, inner, "CHAR"
    if operand and (operand[0].isdigit() or (operand[0] == "-" and len(operand) > 1 and operand[1].isdigit())):
        if "." in operand:
            return True, float(operand), "DEC"
        return True, int(operand), "NUM"
    return False, None, None


@dataclass(frozen=True)
class TACInstr:
    """Single Three-Address Code instruction."""

    op: str
    arg1: str | None = None
    arg2: str | None = None
    result: str | None = None

    def __str__(self) -> str:
        op = self.op
        if op == "LABEL":
            return f"{self.result}:"
        if op == "FUNC_BEGIN":
            return f"FUNC_BEGIN {self.result}"
        if op == "FUNC_END":
            return f"FUNC_END {self.result}"
        if op == "MAIN_BEGIN":
            return f"MAIN_BEGIN {self.result}"
        if op == "MAIN_END":
            return f"MAIN_END {self.result}"
        if op == "RECV_PARAM":
            return f"RECV_PARAM {self.result}"
        if op == "ASSIGN":
            return f"{self.result} := {self.arg1}"
        if op in ("NEG", "NOT"):
            return f"{self.result} := {op} {self.arg1}"
        if op == "ARRAY_ALLOC":
            return f"ALLOC {self.result}[{self.arg1}]"
        if op == "ARRAY_LOAD":
            return f"{self.result} := {self.arg1}[{self.arg2}]"
        if op == "ARRAY_STORE":
            return f"{self.result}[{self.arg1}] := {self.arg2}"
        if op == "GOTO":
            return f"GOTO {self.result}"
        if op in ("IFZ", "IFNZ"):
            return f"{op} {self.arg1} GOTO {self.result}"
        if op == "PARAM":
            return f"PARAM {self.arg1}"
        if op == "CALL":
            if self.result is not None:
                return f"{self.result} := CALL {self.arg1}, {self.arg2}"
            return f"CALL {self.arg1}, {self.arg2}"
        if op == "RET":
            return f"RETURN {self.arg1}"
        if op == "INPUT":
            return f"INPUT {self.result}"
        if op == "INPUT_ARR":
            return f"INPUT {self.result}[{self.arg1}]"
        if op == "SHOW":
            return f"SHOW {self.arg1}"
        return f"{self.result} := {self.arg1} {op} {self.arg2}"


@dataclass
class TACProgram:
    """Complete TAC representation of a ClearBlock program."""

    name: str
    instructions: list[TACInstr]
    var_types: dict[str, dict[str, str]] = field(default_factory=dict)

    def format(self) -> str:
        """Render TAC instructions with indentation inside functions and main."""
        lines: list[str] = []
        for instr in self.instructions:
            if instr.op in ("FUNC_BEGIN", "FUNC_END", "MAIN_BEGIN", "MAIN_END", "LABEL"):
                lines.append(str(instr))
            else:
                lines.append(f"    {instr}")
        return "\n".join(lines)


class TACGenerator:
    """Lowers a ClearBlock AST into Three-Address Code."""

    def __init__(self) -> None:
        self.instructions: list[TACInstr] = []
        self._temp_counter = 0
        self._label_counter = 0

    def _new_temp(self) -> str:
        name = f"t{self._temp_counter}"
        self._temp_counter += 1
        return name

    def _new_label(self) -> str:
        name = f"L{self._label_counter}"
        self._label_counter += 1
        return name

    def _emit(
        self,
        op: str,
        arg1: str | None = None,
        arg2: str | None = None,
        result: str | None = None,
    ) -> None:
        self.instructions.append(TACInstr(op=op, arg1=arg1, arg2=arg2, result=result))

    def generate(self, program: Program, semantic_result: SemanticResult | None = None) -> TACProgram:
        """Translate `program` into a `TACProgram`."""
        self.instructions = []
        self._temp_counter = 0
        self._label_counter = 0

        for func in program.functions:
            self._gen_func(func)

        self._emit("MAIN_BEGIN", result=program.name)
        for stmt in program.statements:
            self._gen_stmt(stmt)
        self._emit("MAIN_END", result=program.name)

        var_types: dict[str, dict[str, str]] = {}
        if semantic_result is not None:
            for scope in semantic_result.symbol_table.global_scope.children:
                var_types[scope.name] = {
                    name: sym.sym_type for name, sym in scope.symbols.items()
                }

        return TACProgram(program.name, self.instructions, var_types)

    # ------------------------------------------------------------------
    # Functions & Statements
    # ------------------------------------------------------------------

    def _gen_func(self, func: FuncDecl) -> None:
        self._emit("FUNC_BEGIN", result=func.name)
        for param in func.params:
            self._emit("RECV_PARAM", result=param.name)
        for stmt in func.body:
            self._gen_stmt(stmt)
        self._emit("FUNC_END", result=func.name)

    def _gen_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, VarDecl):
            if stmt.initializer is not None:
                val = self._gen_expr(stmt.initializer)
                self._emit("ASSIGN", arg1=val, result=stmt.name)
        elif isinstance(stmt, ArrayDecl):
            self._emit("ARRAY_ALLOC", arg1=str(stmt.size), result=stmt.name)
            if stmt.initializers is not None:
                for idx, item in enumerate(stmt.initializers):
                    val = self._gen_expr(item)
                    self._emit("ARRAY_STORE", arg1=str(idx), arg2=val, result=stmt.name)
        elif isinstance(stmt, Assign):
            val = self._gen_expr(stmt.value)
            self._emit("ASSIGN", arg1=val, result=stmt.name)
        elif isinstance(stmt, ArrayAssign):
            idx = self._gen_expr(stmt.index)
            val = self._gen_expr(stmt.value)
            self._emit("ARRAY_STORE", arg1=idx, arg2=val, result=stmt.name)
        elif isinstance(stmt, CallStmt):
            self._emit_call(stmt.name, stmt.args, result=None)
        elif isinstance(stmt, WhenStmt):
            self._gen_when(stmt)
        elif isinstance(stmt, ChooseStmt):
            self._gen_choose(stmt)
        elif isinstance(stmt, ForStmt):
            self._gen_for(stmt)
        elif isinstance(stmt, WhileStmt):
            self._gen_while(stmt)
        elif isinstance(stmt, DoWhileStmt):
            self._gen_do_while(stmt)
        elif isinstance(stmt, InputStmt):
            if stmt.index is None:
                self._emit("INPUT", result=stmt.name)
            else:
                idx = self._gen_expr(stmt.index)
                self._emit("INPUT_ARR", arg1=idx, result=stmt.name)
        elif isinstance(stmt, ShowStmt):
            val = self._gen_expr(stmt.expr)
            self._emit("SHOW", arg1=val)
        elif isinstance(stmt, ReturnStmt):
            val = self._gen_expr(stmt.expr)
            self._emit("RET", arg1=val)

    def _gen_when(self, stmt: WhenStmt) -> None:
        then_lbl = self._new_label()
        else_lbl = self._new_label()
        end_lbl = self._new_label() if stmt.else_body is not None else else_lbl

        self._gen_cond(stmt.condition, then_lbl, else_lbl)

        self._emit("LABEL", result=then_lbl)
        for s in stmt.then_body:
            self._gen_stmt(s)

        if stmt.else_body is not None:
            self._emit("GOTO", result=end_lbl)
            self._emit("LABEL", result=else_lbl)
            for s in stmt.else_body:
                self._gen_stmt(s)

        self._emit("LABEL", result=end_lbl)

    def _gen_choose(self, stmt: ChooseStmt) -> None:
        selector = self._gen_expr(stmt.expr)
        end_lbl = self._new_label()
        next_labels = [self._new_label() for _ in stmt.options]
        default_lbl = self._new_label() if stmt.default_body is not None else end_lbl

        for idx, opt in enumerate(stmt.options):
            self._emit("LABEL", result=next_labels[idx])
            lit_op = format_literal_operand(opt.value.value, opt.value.literal_type)
            cmp_temp = self._new_temp()
            self._emit("==", arg1=selector, arg2=lit_op, result=cmp_temp)
            fail_target = next_labels[idx + 1] if idx + 1 < len(stmt.options) else default_lbl
            self._emit("IFZ", arg1=cmp_temp, result=fail_target)

            for s in opt.body:
                self._gen_stmt(s)
            self._emit("GOTO", result=end_lbl)

        if stmt.default_body is not None:
            self._emit("LABEL", result=default_lbl)
            for s in stmt.default_body:
                self._gen_stmt(s)

        self._emit("LABEL", result=end_lbl)

    def _gen_for(self, stmt: ForStmt) -> None:
        start_val = self._gen_expr(stmt.start)
        self._emit("ASSIGN", arg1=start_val, result=stmt.var_name)
        end_val = self._gen_expr(stmt.end)
        end_hold = self._new_temp()
        self._emit("ASSIGN", arg1=end_val, result=end_hold)

        loop_lbl = self._new_label()
        done_lbl = self._new_label()

        self._emit("LABEL", result=loop_lbl)
        cond_temp = self._new_temp()
        self._emit("<=", arg1=stmt.var_name, arg2=end_hold, result=cond_temp)
        self._emit("IFZ", arg1=cond_temp, result=done_lbl)

        for s in stmt.body:
            self._gen_stmt(s)

        inc_temp = self._new_temp()
        self._emit("+", arg1=stmt.var_name, arg2=str(stmt.step), result=inc_temp)
        self._emit("ASSIGN", arg1=inc_temp, result=stmt.var_name)
        self._emit("GOTO", result=loop_lbl)
        self._emit("LABEL", result=done_lbl)

    def _gen_while(self, stmt: WhileStmt) -> None:
        cond_lbl = self._new_label()
        body_lbl = self._new_label()
        end_lbl = self._new_label()

        self._emit("LABEL", result=cond_lbl)
        self._gen_cond(stmt.condition, body_lbl, end_lbl)

        self._emit("LABEL", result=body_lbl)
        for s in stmt.body:
            self._gen_stmt(s)
        self._emit("GOTO", result=cond_lbl)
        self._emit("LABEL", result=end_lbl)

    def _gen_do_while(self, stmt: DoWhileStmt) -> None:
        body_lbl = self._new_label()
        end_lbl = self._new_label()

        self._emit("LABEL", result=body_lbl)
        for s in stmt.body:
            self._gen_stmt(s)
        self._gen_cond(stmt.condition, body_lbl, end_lbl)
        self._emit("LABEL", result=end_lbl)

    # ------------------------------------------------------------------
    # Expressions & Short-Circuit Condition Lowering
    # ------------------------------------------------------------------

    def _emit_call(self, name: str, args: list[Expr], result: str | None) -> None:
        arg_ops = [self._gen_expr(arg) for arg in args]
        for op in arg_ops:
            self._emit("PARAM", arg1=op)
        self._emit("CALL", arg1=name, arg2=str(len(arg_ops)), result=result)

    def _gen_cond(self, expr: Expr, true_lbl: str, false_lbl: str) -> None:
        """Emit short-circuit jumps to `true_lbl` or `false_lbl`."""
        if isinstance(expr, BinaryOp) and expr.op == "AND":
            mid_lbl = self._new_label()
            self._gen_cond(expr.left, mid_lbl, false_lbl)
            self._emit("LABEL", result=mid_lbl)
            self._gen_cond(expr.right, true_lbl, false_lbl)
            return

        if isinstance(expr, BinaryOp) and expr.op == "OR":
            mid_lbl = self._new_label()
            self._gen_cond(expr.left, true_lbl, mid_lbl)
            self._emit("LABEL", result=mid_lbl)
            self._gen_cond(expr.right, true_lbl, false_lbl)
            return

        if isinstance(expr, UnaryOp) and expr.op == "NOT":
            self._gen_cond(expr.operand, false_lbl, true_lbl)
            return

        val = self._gen_expr(expr)
        self._emit("IFNZ", arg1=val, result=true_lbl)
        self._emit("GOTO", result=false_lbl)

    def _gen_expr(self, expr: Expr) -> str:
        if isinstance(expr, Literal):
            return format_literal_operand(expr.value, expr.literal_type)

        if isinstance(expr, VarRef):
            return expr.name

        if isinstance(expr, ArrayAccess):
            idx = self._gen_expr(expr.index)
            temp = self._new_temp()
            self._emit("ARRAY_LOAD", arg1=expr.name, arg2=idx, result=temp)
            return temp

        if isinstance(expr, CallExpr):
            temp = self._new_temp()
            self._emit_call(expr.name, expr.args, result=temp)
            return temp

        if isinstance(expr, UnaryOp):
            if expr.op == "NOT":
                return self._gen_bool_value(expr)
            operand = self._gen_expr(expr.operand)
            temp = self._new_temp()
            self._emit("NEG", arg1=operand, result=temp)
            return temp

        if isinstance(expr, BinaryOp):
            if expr.op in ("AND", "OR"):
                return self._gen_bool_value(expr)
            left = self._gen_expr(expr.left)
            right = self._gen_expr(expr.right)
            temp = self._new_temp()
            self._emit(expr.op, arg1=left, arg2=right, result=temp)
            return temp

        raise TypeError(f"Unsupported expression node for TAC: {type(expr).__name__}")

    def _gen_bool_value(self, expr: Expr) -> str:
        """Materialize a short-circuit boolean expression into a temporary."""
        true_lbl = self._new_label()
        false_lbl = self._new_label()
        end_lbl = self._new_label()
        dest = self._new_temp()

        self._gen_cond(expr, true_lbl, false_lbl)
        self._emit("LABEL", result=true_lbl)
        self._emit("ASSIGN", arg1="TRUE", result=dest)
        self._emit("GOTO", result=end_lbl)
        self._emit("LABEL", result=false_lbl)
        self._emit("ASSIGN", arg1="FALSE", result=dest)
        self._emit("LABEL", result=end_lbl)
        return dest


def generate_tac_from_source(source: str) -> TACProgram:
    """Lex, parse, semantically validate, and lower ClearBlock source to TAC."""
    sem_res = analyze_source(source)
    return TACGenerator().generate(sem_res.program, sem_res)


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python tac.py <source.cb>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as handle:
        src = handle.read()

    tac_prog = generate_tac_from_source(src)
    print(tac_prog.format())
