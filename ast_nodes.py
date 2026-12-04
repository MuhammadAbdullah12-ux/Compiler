"""
Abstract Syntax Tree (AST) Node Definitions (`ast_nodes.py`)

Role:
    Defines the immutable-style dataclass nodes representing ClearBlock programs,
    functions, declarations, statements, and expressions, plus `format_ast()`
    for readable tree inspection.

Pipeline:
    Constructed by `parser.py` and consumed by `semantic.py` and `tac.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from typing import Any, Callable, Union


# ---------------------------------------------------------------------------
# Expression Nodes
# ---------------------------------------------------------------------------


@dataclass
class Literal:
    """Constant literal value (`NUM`, `DEC`, `CHAR`, `TEXT`, or `FLAG`)."""

    value: Any
    literal_type: str
    line: int = 0
    col: int = 0


@dataclass
class VarRef:
    """Reference to a scalar variable (e.g., `total`)."""

    name: str
    line: int = 0
    col: int = 0


@dataclass
class ArrayAccess:
    """Indexed array read (e.g., `a[i]`)."""

    name: str
    index: Expr
    line: int = 0
    col: int = 0


@dataclass
class CallExpr:
    """Function call used inside an expression (e.g., `square(a[i])`)."""

    name: str
    args: list[Expr]
    line: int = 0
    col: int = 0


@dataclass
class UnaryOp:
    """Prefix unary operation (`-x` or `NOT flag`)."""

    op: str
    operand: Expr
    line: int = 0
    col: int = 0


@dataclass
class BinaryOp:
    """Binary operation (`+`, `-`, `*`, `/`, `%`, `<`, `<=`, `==`, `AND`, `OR`, ...)."""

    left: Expr
    op: str
    right: Expr
    line: int = 0
    col: int = 0


Expr = Union[Literal, VarRef, ArrayAccess, CallExpr, UnaryOp, BinaryOp]


# ---------------------------------------------------------------------------
# Declaration & Statement Nodes
# ---------------------------------------------------------------------------


@dataclass
class VarDecl:
    """Scalar variable declaration with optional initializer (`NUM total := 0;`)."""

    var_type: str
    name: str
    initializer: Expr | None = None
    line: int = 0
    col: int = 0


@dataclass
class ArrayDecl:
    """Fixed-size 1D array declaration (`NUM a[3] := [1, 2, 3];`)."""

    elem_type: str
    name: str
    size: int
    initializers: list[Expr] | None = None
    line: int = 0
    col: int = 0


@dataclass
class Assign:
    """Scalar variable assignment (`total := total + 1;`)."""

    name: str
    value: Expr
    line: int = 0
    col: int = 0


@dataclass
class ArrayAssign:
    """Array element assignment (`a[0] := 10;`)."""

    name: str
    index: Expr
    value: Expr
    line: int = 0
    col: int = 0


@dataclass
class CallStmt:
    """Standalone function call statement (`logValue(x);`)."""

    name: str
    args: list[Expr]
    line: int = 0
    col: int = 0


@dataclass
class WhenStmt:
    """Conditional statement (`WHEN (cond) THEN ... [OTHERWISE ...] ENDWHEN`)."""

    condition: Expr
    then_body: list[Stmt]
    else_body: list[Stmt] | None = None
    line: int = 0
    col: int = 0


@dataclass
class ChooseOption:
    """Single branch inside a `CHOOSE` block (`OPTION 14: ...`)."""

    value: Literal
    body: list[Stmt]
    line: int = 0
    col: int = 0


@dataclass
class ChooseStmt:
    """Multi-way branch (`CHOOSE (expr) OPTION ... [DEFAULT: ...] ENDCHOOSE`)."""

    expr: Expr
    options: list[ChooseOption]
    default_body: list[Stmt] | None = None
    line: int = 0
    col: int = 0


@dataclass
class ForStmt:
    """Counted loop (`FOR i := start TO end [STEP n] DO ... ENDFOR`)."""

    var_name: str
    start: Expr
    end: Expr
    step: int
    body: list[Stmt]
    line: int = 0
    col: int = 0


@dataclass
class WhileStmt:
    """Pre-test loop (`WHILE (cond) DO ... ENDWHILE`)."""

    condition: Expr
    body: list[Stmt]
    line: int = 0
    col: int = 0


@dataclass
class DoWhileStmt:
    """Post-test loop (`DO ... DOWHILE (cond);`)."""

    body: list[Stmt]
    condition: Expr
    line: int = 0
    col: int = 0


@dataclass
class InputStmt:
    """Reads user input into a scalar variable or array element."""

    name: str
    index: Expr | None = None
    line: int = 0
    col: int = 0


@dataclass
class ShowStmt:
    """Evaluates and prints an expression (`SHOW expr;`)."""

    expr: Expr
    line: int = 0
    col: int = 0


@dataclass
class ReturnStmt:
    """Returns a value from a function (`RETURN expr;`)."""

    expr: Expr
    line: int = 0
    col: int = 0


Stmt = Union[
    VarDecl,
    ArrayDecl,
    Assign,
    ArrayAssign,
    CallStmt,
    WhenStmt,
    ChooseStmt,
    ForStmt,
    WhileStmt,
    DoWhileStmt,
    InputStmt,
    ShowStmt,
    ReturnStmt,
]


# ---------------------------------------------------------------------------
# Program & Function Nodes
# ---------------------------------------------------------------------------


@dataclass
class Param:
    """Typed parameter in a function signature (`NUM n`)."""

    param_type: str
    name: str
    line: int = 0
    col: int = 0


@dataclass
class FuncDecl:
    """Top-level function definition (`FUNC <type> name(...) ... ENDFUNC`)."""

    return_type: str
    name: str
    params: list[Param]
    body: list[Stmt]
    line: int = 0
    col: int = 0


@dataclass
class Program:
    """Root AST node containing top-level functions and the `BEGIN ... END` body."""

    name: str
    functions: list[FuncDecl]
    statements: list[Stmt]
    line: int = 0
    col: int = 0


# ---------------------------------------------------------------------------
# AST Formatting Helper
# ---------------------------------------------------------------------------


def format_ast(
    node: Any,
    indent: int = 0,
    node_tag_fn: Callable[[Any], str] | None = None,
) -> str:
    """Return a clean, indented string representation of any AST node."""
    pad = "  " * indent
    if is_dataclass(node) and not isinstance(node, type):
        tag = node_tag_fn(node) if node_tag_fn is not None else ""
        node_fields = [f for f in fields(node) if f.name not in ("line", "col")]
        if not node_fields:
            return f"{pad}{type(node).__name__}(){tag}"
        lines = [f"{pad}{type(node).__name__}{tag}("]
        for f in node_fields:
            val = getattr(node, f.name)
            if is_dataclass(val) and not isinstance(val, type):
                lines.append(f"{pad}  {f.name}=")
                lines.append(format_ast(val, indent + 2, node_tag_fn))
            elif isinstance(val, list):
                if not val:
                    lines.append(f"{pad}  {f.name}=[]")
                else:
                    lines.append(f"{pad}  {f.name}=[")
                    for item in val:
                        lines.append(format_ast(item, indent + 2, node_tag_fn))
                    lines.append(f"{pad}  ]")
            else:
                lines.append(f"{pad}  {f.name}={val!r}")
        lines.append(f"{pad})")
        return "\n".join(lines)
    return f"{pad}{node!r}"
