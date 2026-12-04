"""
Phase 4 — Semantic Analyzer (`semantic.py`)

Role:
    Validates program meaning over the AST constructed by `parser.py`:
        - Maintains a scoped `SymbolTable` (global functions, per-function local
          scopes pushed on entry and popped on exit, and main program scope).
        - Checks declare-before-use and duplicate declarations in the same scope.
        - Enforces ClearBlock type rules, including automatic `NUM -> DEC`
          widening, `+` overloading (`NUM`/`DEC` addition and `TEXT` joining),
          array indexing/bounds, function call signatures, and `RETURN` rules.

Pipeline:
    Program AST -> SemanticResult(Program, SymbolTable, expr_types)
"""

from __future__ import annotations

from dataclasses import dataclass, field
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
    format_ast,
)
from lexer import tokenize
from parser import Parser

ERROR_TYPE = "<error>"
NUMERIC_TYPES = frozenset({"NUM", "DEC"})
ORDERED_COMPARE_TYPES = frozenset({"NUM", "DEC", "CHAR"})


class SemanticError(Exception):
    """Single semantic error discovered at a specific source line and column."""

    def __init__(self, message: str, line: int, col: int) -> None:
        self.message = message
        self.line = line
        self.col = col
        super().__init__(f"Semantic error at line {line}, col {col}: {message}")


class SemanticErrorGroup(SemanticError):
    """Aggregate semantic exception carrying all errors discovered during analysis."""

    def __init__(self, errors: list[SemanticError]) -> None:
        self.errors = errors
        first = errors[0]
        Exception.__init__(self, "\n".join(str(err) for err in errors))
        self.message = first.message
        self.line = first.line
        self.col = first.col


@dataclass
class Symbol:
    """Symbol table entry for a scalar variable, 1D array, or function."""

    name: str
    kind: str  # "var" | "array" | "func"
    sym_type: str
    size: int | None = None
    params: list[tuple[str, str]] | None = None
    line: int = 0
    col: int = 0


@dataclass
class Scope:
    """Single lexical scope linking back to its enclosing parent scope."""

    name: str
    parent: Scope | None = None
    symbols: dict[str, Symbol] = field(default_factory=dict)
    children: list[Scope] = field(default_factory=list)


class SymbolTable:
    """Hierarchical scope stack supporting push/pop on function entry and exit."""

    def __init__(self) -> None:
        self.global_scope = Scope("global")
        self.current = self.global_scope

    def enter_scope(self, name: str) -> Scope:
        """Push a new child scope onto the stack (e.g., entering a FUNC)."""
        child = Scope(name=name, parent=self.current)
        self.current.children.append(child)
        self.current = child
        return child

    def exit_scope(self) -> Scope:
        """Pop the current scope and restore its enclosing parent scope."""
        if self.current.parent is None:
            raise RuntimeError("Cannot exit the global scope")
        popped = self.current
        self.current = self.current.parent
        return popped

    def define(self, symbol: Symbol) -> bool:
        """Insert a symbol into the current scope; returns False if already defined here."""
        if symbol.name in self.current.symbols:
            return False
        self.current.symbols[symbol.name] = symbol
        return True

    def lookup_current(self, name: str) -> Symbol | None:
        return self.current.symbols.get(name)

    def lookup(self, name: str) -> Symbol | None:
        """Search from the innermost scope outward to global scope."""
        scope: Scope | None = self.current
        while scope is not None:
            if name in scope.symbols:
                return scope.symbols[name]
            scope = scope.parent
        return None


@dataclass
class SemanticResult:
    """Annotated analysis output passed forward to TAC generation."""

    program: Program
    symbol_table: SymbolTable
    expr_types: dict[int, str]


def is_assignable(expected: str, actual: str) -> bool:
    """Return True if `actual` can be assigned/passed where `expected` is required."""
    if ERROR_TYPE in (expected, actual):
        return True
    if expected == actual:
        return True
    # NUM widens automatically to DEC; DEC -> NUM is disallowed.
    return expected == "DEC" and actual == "NUM"


def widen_numeric(left: str, right: str) -> str:
    """Return the common numeric result type (`DEC` if either side is `DEC`)."""
    if ERROR_TYPE in (left, right):
        return ERROR_TYPE
    return "DEC" if "DEC" in (left, right) else "NUM"


class SemanticAnalyzer:
    """AST visitor performing scope management, name resolution, and type checking."""

    def __init__(self) -> None:
        self.symbols = SymbolTable()
        self.errors: list[SemanticError] = []
        self.expr_types: dict[int, str] = {}
        self._current_func: FuncDecl | None = None

    def _error(self, message: str, line: int, col: int) -> None:
        self.errors.append(SemanticError(message, line, col))

    def _record_type(self, expr: Expr, expr_type: str) -> str:
        self.expr_types[id(expr)] = expr_type
        return expr_type

    def analyze(self, program: Program) -> SemanticResult:
        """Validate all functions and the `BEGIN ... END` main body."""
        self.symbols = SymbolTable()
        self.errors = []
        self.expr_types = {}
        self._current_func = None

        for func in program.functions:
            self._check_func(func)

        self.symbols.enter_scope(f"main:{program.name}")
        for stmt in program.statements:
            self._check_stmt(stmt)
        self.symbols.exit_scope()

        return SemanticResult(program, self.symbols, self.expr_types)

    # ------------------------------------------------------------------
    # Functions
    # ------------------------------------------------------------------

    def _check_func(self, func: FuncDecl) -> None:
        param_sig = [(p.param_type, p.name) for p in func.params]
        func_sym = Symbol(
            name=func.name,
            kind="func",
            sym_type=func.return_type,
            params=param_sig,
            line=func.line,
            col=func.col,
        )
        if not self.symbols.define(func_sym):
            self._error(
                f"Function '{func.name}' is already declared (no overloading allowed)",
                func.line,
                func.col,
            )

        self.symbols.enter_scope(f"func:{func.name}")
        prev_func = self._current_func
        self._current_func = func

        for param in func.params:
            p_sym = Symbol(
                name=param.name,
                kind="var",
                sym_type=param.param_type,
                line=param.line,
                col=param.col,
            )
            if not self.symbols.define(p_sym):
                self._error(
                    f"Duplicate parameter name '{param.name}' in function '{func.name}'",
                    param.line,
                    param.col,
                )

        for stmt in func.body:
            self._check_stmt(stmt)

        if not self._guarantees_return(func.body):
            self._error(
                f"Function '{func.name}' (returns {func.return_type}) may exit without a RETURN statement",
                func.line,
                func.col,
            )

        self._current_func = prev_func
        self.symbols.exit_scope()

    def _guarantees_return(self, stmts: list[Stmt]) -> bool:
        for stmt in stmts:
            if isinstance(stmt, ReturnStmt):
                return True
            if isinstance(stmt, WhenStmt) and stmt.else_body is not None:
                if self._guarantees_return(stmt.then_body) and self._guarantees_return(
                    stmt.else_body
                ):
                    return True
            if isinstance(stmt, ChooseStmt) and stmt.default_body is not None:
                if all(self._guarantees_return(opt.body) for opt in stmt.options) and (
                    self._guarantees_return(stmt.default_body)
                ):
                    return True
        return False

    # ------------------------------------------------------------------
    # Statements
    # ------------------------------------------------------------------

    def _check_stmt(self, stmt: Stmt) -> None:
        if isinstance(stmt, VarDecl):
            self._check_var_decl(stmt)
        elif isinstance(stmt, ArrayDecl):
            self._check_array_decl(stmt)
        elif isinstance(stmt, Assign):
            self._check_assign(stmt)
        elif isinstance(stmt, ArrayAssign):
            self._check_array_assign(stmt)
        elif isinstance(stmt, CallStmt):
            self._check_call(stmt.name, stmt.args, stmt.line, stmt.col)
        elif isinstance(stmt, WhenStmt):
            cond_t = self._check_expr(stmt.condition)
            if cond_t not in (ERROR_TYPE, "FLAG"):
                self._error(f"WHEN condition must be FLAG, got {cond_t}", stmt.line, stmt.col)
            for s in stmt.then_body:
                self._check_stmt(s)
            if stmt.else_body is not None:
                for s in stmt.else_body:
                    self._check_stmt(s)
        elif isinstance(stmt, ChooseStmt):
            self._check_choose(stmt)
        elif isinstance(stmt, ForStmt):
            self._check_for(stmt)
        elif isinstance(stmt, WhileStmt):
            cond_t = self._check_expr(stmt.condition)
            if cond_t not in (ERROR_TYPE, "FLAG"):
                self._error(f"WHILE condition must be FLAG, got {cond_t}", stmt.line, stmt.col)
            for s in stmt.body:
                self._check_stmt(s)
        elif isinstance(stmt, DoWhileStmt):
            for s in stmt.body:
                self._check_stmt(s)
            cond_t = self._check_expr(stmt.condition)
            if cond_t not in (ERROR_TYPE, "FLAG"):
                self._error(f"DOWHILE condition must be FLAG, got {cond_t}", stmt.line, stmt.col)
        elif isinstance(stmt, InputStmt):
            self._check_input(stmt)
        elif isinstance(stmt, ShowStmt):
            self._check_expr(stmt.expr)
        elif isinstance(stmt, ReturnStmt):
            val_t = self._check_expr(stmt.expr)
            if self._current_func is None:
                self._error("RETURN statement is only allowed inside a FUNC", stmt.line, stmt.col)
            elif not is_assignable(self._current_func.return_type, val_t):
                self._error(
                    f"Cannot return {val_t} from function '{self._current_func.name}' "
                    f"(expected {self._current_func.return_type})",
                    stmt.line,
                    stmt.col,
                )

    def _check_var_decl(self, decl: VarDecl) -> None:
        if decl.initializer is not None:
            init_t = self._check_expr(decl.initializer)
            if not is_assignable(decl.var_type, init_t):
                self._error(
                    f"Cannot initialize {decl.var_type} '{decl.name}' with {init_t}",
                    decl.line,
                    decl.col,
                )
        sym = Symbol(decl.name, "var", decl.var_type, line=decl.line, col=decl.col)
        if not self.symbols.define(sym):
            self._error(
                f"Variable '{decl.name}' is already declared in this scope",
                decl.line,
                decl.col,
            )

    def _check_array_decl(self, decl: ArrayDecl) -> None:
        if decl.size <= 0:
            self._error(
                f"Array '{decl.name}' size must be greater than 0 (got {decl.size})",
                decl.line,
                decl.col,
            )
        if decl.initializers is not None:
            if len(decl.initializers) != decl.size:
                self._error(
                    f"Array '{decl.name}' expects {decl.size} initializer(s), "
                    f"got {len(decl.initializers)}",
                    decl.line,
                    decl.col,
                )
            for item in decl.initializers:
                item_t = self._check_expr(item)
                if not is_assignable(decl.elem_type, item_t):
                    self._error(
                        f"Array '{decl.name}' element expects {decl.elem_type}, got {item_t}",
                        item.line,
                        item.col,
                    )
        sym = Symbol(
            decl.name, "array", decl.elem_type, size=decl.size, line=decl.line, col=decl.col
        )
        if not self.symbols.define(sym):
            self._error(
                f"Array '{decl.name}' is already declared in this scope",
                decl.line,
                decl.col,
            )

    def _require_symbol(self, name: str, expected_kind: str, line: int, col: int) -> Symbol | None:
        sym = self.symbols.lookup(name)
        if sym is None:
            self._error(f"Undeclared identifier '{name}'", line, col)
            return None
        if sym.kind != expected_kind:
            self._error(
                f"Identifier '{name}' is a {sym.kind}, cannot be used as a {expected_kind}",
                line,
                col,
            )
            return None
        return sym

    def _check_array_index(self, array_sym: Symbol, index_expr: Expr) -> None:
        idx_t = self._check_expr(index_expr)
        if idx_t not in (ERROR_TYPE, "NUM"):
            self._error(
                f"Array index for '{array_sym.name}' must be NUM, got {idx_t}",
                index_expr.line,
                index_expr.col,
            )
            return
        if array_sym.size is None:
            return
        if isinstance(index_expr, Literal) and index_expr.literal_type == "NUM":
            if not (0 <= index_expr.value < array_sym.size):
                self._error(
                    f"Array index {index_expr.value} out of bounds for '{array_sym.name}[{array_sym.size}]'",
                    index_expr.line,
                    index_expr.col,
                )
        elif (
            isinstance(index_expr, UnaryOp)
            and index_expr.op == "-"
            and isinstance(index_expr.operand, Literal)
        ):
            self._error(
                f"Negative array index for '{array_sym.name}'",
                index_expr.line,
                index_expr.col,
            )

    def _check_assign(self, stmt: Assign) -> None:
        val_t = self._check_expr(stmt.value)
        sym = self._require_symbol(stmt.name, "var", stmt.line, stmt.col)
        if sym is None:
            return
        if not is_assignable(sym.sym_type, val_t):
            self._error(
                f"Cannot assign {val_t} to {sym.sym_type} variable '{stmt.name}'",
                stmt.line,
                stmt.col,
            )

    def _check_array_assign(self, stmt: ArrayAssign) -> None:
        val_t = self._check_expr(stmt.value)
        sym = self._require_symbol(stmt.name, "array", stmt.line, stmt.col)
        if sym is None:
            self._check_expr(stmt.index)
            return
        self._check_array_index(sym, stmt.index)
        if not is_assignable(sym.sym_type, val_t):
            self._error(
                f"Cannot assign {val_t} to {sym.sym_type} array '{stmt.name}'",
                stmt.line,
                stmt.col,
            )

    def _check_choose(self, stmt: ChooseStmt) -> None:
        expr_t = self._check_expr(stmt.expr)
        seen_values: set[tuple[str, object]] = set()
        for opt in stmt.options:
            opt_t = self._check_expr(opt.value)
            if not is_assignable(expr_t, opt_t):
                self._error(
                    f"OPTION literal of type {opt_t} does not match CHOOSE type {expr_t}",
                    opt.line,
                    opt.col,
                )
            key = (opt.value.literal_type, opt.value.value)
            if key in seen_values:
                self._error(
                    f"Duplicate OPTION value {opt.value.value!r} in CHOOSE",
                    opt.line,
                    opt.col,
                )
            seen_values.add(key)
            for s in opt.body:
                self._check_stmt(s)
        if stmt.default_body is not None:
            for s in stmt.default_body:
                self._check_stmt(s)

    def _check_for(self, stmt: ForStmt) -> None:
        sym = self._require_symbol(stmt.var_name, "var", stmt.line, stmt.col)
        if sym is not None and sym.sym_type != "NUM":
            self._error(
                f"FOR loop variable '{stmt.var_name}' must have type NUM, got {sym.sym_type}",
                stmt.line,
                stmt.col,
            )
        start_t = self._check_expr(stmt.start)
        end_t = self._check_expr(stmt.end)
        if start_t not in (ERROR_TYPE, "NUM"):
            self._error(f"FOR start value must be NUM, got {start_t}", stmt.start.line, stmt.start.col)
        if end_t not in (ERROR_TYPE, "NUM"):
            self._error(f"FOR end value must be NUM, got {end_t}", stmt.end.line, stmt.end.col)
        if stmt.step <= 0:
            self._error(f"FOR STEP must be a positive integer, got {stmt.step}", stmt.line, stmt.col)
        for s in stmt.body:
            self._check_stmt(s)

    def _check_input(self, stmt: InputStmt) -> None:
        if stmt.index is None:
            self._require_symbol(stmt.name, "var", stmt.line, stmt.col)
            return
        sym = self._require_symbol(stmt.name, "array", stmt.line, stmt.col)
        if sym is None:
            self._check_expr(stmt.index)
            return
        self._check_array_index(sym, stmt.index)

    # ------------------------------------------------------------------
    # Expressions & Function Calls
    # ------------------------------------------------------------------

    def _check_call(self, name: str, args: list[Expr], line: int, col: int) -> str:
        arg_types = [self._check_expr(arg) for arg in args]
        sym = self._require_symbol(name, "func", line, col)
        if sym is None or sym.params is None:
            return ERROR_TYPE

        if len(arg_types) != len(sym.params):
            self._error(
                f"Function '{name}' expects {len(sym.params)} argument(s), got {len(arg_types)}",
                line,
                col,
            )
            return sym.sym_type

        for idx, ((expected_t, param_name), actual_t) in enumerate(zip(sym.params, arg_types)):
            if not is_assignable(expected_t, actual_t):
                self._error(
                    f"Argument {idx + 1} ('{param_name}') of '{name}' expects {expected_t}, "
                    f"got {actual_t}",
                    args[idx].line,
                    args[idx].col,
                )
        return sym.sym_type

    def _check_expr(self, expr: Expr) -> str:
        if isinstance(expr, Literal):
            return self._record_type(expr, expr.literal_type)

        if isinstance(expr, VarRef):
            sym = self._require_symbol(expr.name, "var", expr.line, expr.col)
            return self._record_type(expr, sym.sym_type if sym else ERROR_TYPE)

        if isinstance(expr, ArrayAccess):
            sym = self._require_symbol(expr.name, "array", expr.line, expr.col)
            if sym is None:
                self._check_expr(expr.index)
                return self._record_type(expr, ERROR_TYPE)
            self._check_array_index(sym, expr.index)
            return self._record_type(expr, sym.sym_type)

        if isinstance(expr, CallExpr):
            ret_t = self._check_call(expr.name, expr.args, expr.line, expr.col)
            return self._record_type(expr, ret_t)

        if isinstance(expr, UnaryOp):
            op_t = self._check_expr(expr.operand)
            if op_t == ERROR_TYPE:
                return self._record_type(expr, ERROR_TYPE)
            if expr.op == "-":
                if op_t not in NUMERIC_TYPES:
                    self._error(f"Unary '-' requires NUM or DEC, got {op_t}", expr.line, expr.col)
                    return self._record_type(expr, ERROR_TYPE)
                return self._record_type(expr, op_t)
            if expr.op == "NOT":
                if op_t != "FLAG":
                    self._error(f"Logical 'NOT' requires FLAG, got {op_t}", expr.line, expr.col)
                    return self._record_type(expr, ERROR_TYPE)
                return self._record_type(expr, "FLAG")

        if isinstance(expr, BinaryOp):
            return self._record_type(expr, self._check_binary(expr))

        return self._record_type(expr, ERROR_TYPE)

    def _check_binary(self, expr: BinaryOp) -> str:
        left_t = self._check_expr(expr.left)
        right_t = self._check_expr(expr.right)
        if ERROR_TYPE in (left_t, right_t):
            return ERROR_TYPE

        op = expr.op
        if op == "+":
            if left_t == "TEXT" and right_t == "TEXT":
                return "TEXT"
            if left_t in NUMERIC_TYPES and right_t in NUMERIC_TYPES:
                return widen_numeric(left_t, right_t)
            self._error(
                f"Operator '+' cannot combine {left_t} and {right_t}",
                expr.line,
                expr.col,
            )
            return ERROR_TYPE

        if op in ("-", "*", "/"):
            if left_t in NUMERIC_TYPES and right_t in NUMERIC_TYPES:
                return widen_numeric(left_t, right_t)
            self._error(
                f"Operator '{op}' requires numeric operands, got {left_t} and {right_t}",
                expr.line,
                expr.col,
            )
            return ERROR_TYPE

        if op == "%":
            if left_t == "NUM" and right_t == "NUM":
                return "NUM"
            self._error(
                f"Operator '%' requires NUM operands, got {left_t} and {right_t}",
                expr.line,
                expr.col,
            )
            return ERROR_TYPE

        if op in ("<", ">", "<=", ">="):
            if (left_t in NUMERIC_TYPES and right_t in NUMERIC_TYPES) or (
                left_t == "CHAR" and right_t == "CHAR"
            ):
                return "FLAG"
            self._error(
                f"Comparison '{op}' cannot compare {left_t} and {right_t}",
                expr.line,
                expr.col,
            )
            return ERROR_TYPE

        if op in ("==", "!="):
            if is_assignable(left_t, right_t) or is_assignable(right_t, left_t):
                return "FLAG"
            self._error(
                f"Equality '{op}' cannot compare {left_t} and {right_t}",
                expr.line,
                expr.col,
            )
            return ERROR_TYPE

        if op in ("AND", "OR"):
            if left_t == "FLAG" and right_t == "FLAG":
                return "FLAG"
            self._error(
                f"Logical '{op}' requires FLAG operands, got {left_t} and {right_t}",
                expr.line,
                expr.col,
            )
            return ERROR_TYPE

        return ERROR_TYPE


# ---------------------------------------------------------------------------
# Day 9: Annotated AST Printer & Value-Numbering Expression DAG
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DAGNode:
    """Unique node inside an expression Directed Acyclic Graph (DAG)."""

    node_id: int
    op: str
    value: Any = None
    children: tuple[int, ...] = ()


class ExprDAG:
    """Value-numbering DAG builder that shares identical subexpressions."""

    def __init__(self) -> None:
        self.nodes: list[DAGNode] = []
        self._key_to_id: dict[tuple[Any, ...], int] = {}

    def _intern(self, key: tuple[Any, ...], op: str, value: Any = None, children: tuple[int, ...] = ()) -> int:
        if key in self._key_to_id:
            return self._key_to_id[key]
        node_id = len(self.nodes)
        self.nodes.append(DAGNode(node_id=node_id, op=op, value=value, children=children))
        self._key_to_id[key] = node_id
        return node_id

    def add_expr(self, expr: Expr) -> int:
        """Insert `expr` into the DAG, returning its shared integer node ID."""
        if isinstance(expr, Literal):
            return self._intern(("LIT", expr.literal_type, expr.value), "LIT", expr.value)
        if isinstance(expr, VarRef):
            return self._intern(("VAR", expr.name), "VAR", expr.name)
        if isinstance(expr, ArrayAccess):
            idx_id = self.add_expr(expr.index)
            return self._intern(("INDEX", expr.name, idx_id), "INDEX", expr.name, (idx_id,))
        if isinstance(expr, CallExpr):
            arg_ids = tuple(self.add_expr(arg) for arg in expr.args)
            return self._intern(("CALL", expr.name, arg_ids), "CALL", expr.name, arg_ids)
        if isinstance(expr, UnaryOp):
            operand_id = self.add_expr(expr.operand)
            return self._intern(("UNARY", expr.op, operand_id), expr.op, None, (operand_id,))
        if isinstance(expr, BinaryOp):
            left_id = self.add_expr(expr.left)
            right_id = self.add_expr(expr.right)
            return self._intern(("BIN", expr.op, left_id, right_id), expr.op, None, (left_id, right_id))
        raise TypeError(f"Unsupported expression node for DAG: {type(expr).__name__}")

    def format_dag(self, root_id: int | None = None) -> str:
        """Return a readable table of deduplicated DAG nodes and child references."""
        lines: list[str] = []
        for node in self.nodes:
            if node.children:
                refs = ", ".join(f"n{cid}" for cid in node.children)
                label = f"{node.op} {node.value!r}" if node.value is not None else node.op
                lines.append(f"n{node.node_id}: {label} ({refs})")
            else:
                lines.append(f"n{node.node_id}: {node.op} {node.value!r}")
        if root_id is not None:
            lines.append(f"root -> n{root_id} (unique nodes: {len(self.nodes)})")
        return "\n".join(lines)


def count_ast_expr_nodes(expr: Expr) -> int:
    """Count total AST nodes in an expression tree (before DAG sharing)."""
    if isinstance(expr, (Literal, VarRef)):
        return 1
    if isinstance(expr, ArrayAccess):
        return 1 + count_ast_expr_nodes(expr.index)
    if isinstance(expr, CallExpr):
        return 1 + sum(count_ast_expr_nodes(a) for a in expr.args)
    if isinstance(expr, UnaryOp):
        return 1 + count_ast_expr_nodes(expr.operand)
    if isinstance(expr, BinaryOp):
        return 1 + count_ast_expr_nodes(expr.left) + count_ast_expr_nodes(expr.right)
    return 1


def build_expr_dag(expr: Expr) -> tuple[ExprDAG, int]:
    """Build a value-numbered DAG for `expr` and return `(dag, root_id)`."""
    dag = ExprDAG()
    root_id = dag.add_expr(expr)
    return dag, root_id


def format_annotated_ast(node: Any, expr_types: dict[int, str], indent: int = 0) -> str:
    """Format an AST node showing synthesized semantic `[type=...]` annotations."""
    return format_ast(
        node,
        indent=indent,
        node_tag_fn=lambda n: f" [type={expr_types[id(n)]}]" if id(n) in expr_types else "",
    )


def analyze_source(source: str) -> SemanticResult:
    """Lex, parse, and semantically validate a ClearBlock program."""
    parser = Parser(tokenize(source))
    program = parser.parse_program()
    if parser.errors:
        from parser import ParseErrorGroup

        raise ParseErrorGroup(parser.errors)

    analyzer = SemanticAnalyzer()
    result = analyzer.analyze(program)
    if analyzer.errors:
        raise SemanticErrorGroup(analyzer.errors)
    return result


if __name__ == "__main__":
    import sys

    from parser import parse_expression

    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--dag":
        expr_ast = parse_expression(args[1])
        dag, root = build_expr_dag(expr_ast)
        print(f"AST nodes: {count_ast_expr_nodes(expr_ast)} | DAG nodes: {len(dag.nodes)}")
        print(dag.format_dag(root))
        sys.exit(0)

    annotate_mode = len(args) == 2 and args[0] == "--annotate"
    if len(args) == 1:
        file_path = args[0]
    elif annotate_mode:
        file_path = args[1]
    else:
        print("Usage:")
        print("  python semantic.py <source.cb>")
        print("  python semantic.py --annotate <source.cb>")
        print('  python semantic.py --dag "a + a * (b - c) + (b - c) * d"')
        sys.exit(1)

    with open(file_path, "r", encoding="utf-8") as handle:
        src = handle.read()

    try:
        res = analyze_source(src)
    except SemanticErrorGroup as err_group:
        for err in err_group.errors:
            print(err, file=sys.stderr)
        sys.exit(1)

    if annotate_mode:
        print(format_annotated_ast(res.program, res.expr_types))
    else:
        print(f"Semantic analysis passed for '{res.program.name}'!")
        print(f"Global symbols: {', '.join(res.symbol_table.global_scope.symbols.keys()) or '(none)'}")
