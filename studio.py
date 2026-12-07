"""
ClearBlock Studio — Local Web IDE & Compiler Playground (`studio.py`)

Role:
    Serves a zero-dependency browser IDE (`frontend/index.html`) backed by the
    complete 7-phase ClearBlock compiler (`lexer` -> `parser` -> `semantic` ->
    `tac` -> `optimizer` -> `codegen` -> `vm`) for live coding and viva demos.

Usage:
    python studio.py
"""

from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any
import webbrowser

from ast_nodes import (
    ChooseStmt,
    DoWhileStmt,
    ForStmt,
    InputStmt,
    Program,
    Stmt,
    WhenStmt,
    WhileStmt,
)
from codegen import compile_tac_to_target
from lexer import LexicalError, tokenize
from optimizer import optimize_tac
from parser import Parser
from semantic import SemanticAnalyzer, format_annotated_ast
from tac import TACGenerator
from vm import VMInputRequired, VMRuntimeError, VirtualMachine

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_HTML = ROOT_DIR / "frontend" / "index.html"


def _analyze_program_inputs(program: Program) -> int | None:
    """
    Count static `INPUT` statements in `program`.

    Returns `None` if any `INPUT` appears inside a loop or inside a helper `FUNC`
    (meaning runtime input count can vary dynamically), otherwise the exact integer count.
    """
    dynamic = False
    count = 0

    def walk(stmts: list[Stmt], in_loop_or_func: bool) -> None:
        nonlocal dynamic, count
        for stmt in stmts:
            if isinstance(stmt, InputStmt):
                if in_loop_or_func:
                    dynamic = True
                else:
                    count += 1
            elif isinstance(stmt, WhenStmt):
                walk(stmt.then_body, in_loop_or_func)
                if stmt.else_body is not None:
                    walk(stmt.else_body, in_loop_or_func)
            elif isinstance(stmt, ChooseStmt):
                for opt in stmt.options:
                    walk(opt.body, in_loop_or_func)
                if stmt.default_body is not None:
                    walk(stmt.default_body, in_loop_or_func)
            elif isinstance(stmt, (ForStmt, WhileStmt, DoWhileStmt)):
                walk(stmt.body, True)

    for func in program.functions:
        walk(func.body, True)
    walk(program.statements, False)
    return None if dynamic else count


def compile_for_studio(
    source: str,
    stdin_text: str = "",
    optimize: bool = True,
    num_registers: int = 8,
) -> dict[str, Any]:
    """
    Run ClearBlock compilation step-by-step and return all phase artifacts or errors.
    """
    result: dict[str, Any] = {
        "ok": False,
        "status": "error",
        "needs_input": None,
        "input_error": False,
        "max_inputs": None,
        "inputs_consumed": 0,
        "trimmed_stdin": None,
        "errors": [],
        "outputs": [],
        "tokens": [],
        "ast": "",
        "raw_tac": "",
        "raw_tac_count": 0,
        "opt_tac": "",
        "opt_tac_count": 0,
        "assembly": "",
        "asm_count": 0,
        "total_cost": 0,
        "vm_steps": 0,
    }

    # Phase 2: Lexer
    try:
        tokens = tokenize(source)
    except LexicalError as err:
        result["errors"] = [
            {
                "phase": "Lexical Error",
                "line": err.line,
                "col": err.col,
                "message": err.message,
            }
        ]
        return result

    result["tokens"] = [
        {
            "type": tok.type.name,
            "lexeme": tok.lexeme,
            "line": tok.line,
            "col": tok.col,
        }
        for tok in tokens
        if tok.type.name != "EOF"
    ]

    # [VIVA] Lexical-only mode (select lines 138-141 and press Ctrl+/ to toggle).
    # result["ok"] = True
    # result["status"] = "ok"
    # result["outputs"] = [f"Lexical check passed ({len(result['tokens'])} tokens)."]
    # return result

    # Phase 3: Parser
    parser = Parser(tokens)
    program = parser.parse_program()
    if parser.errors:
        result["errors"] = [
            {
                "phase": "Syntax Error",
                "line": err.line,
                "col": err.col,
                "message": err.message,
            }
            for err in parser.errors
        ]
        return result

    # [VIVA] Syntax-only mode: uncomment below to diagnose only syntax errors and skip semantic/VM.
    # result["ast"] = format_annotated_ast(program, {})
    # result["ok"] = True
    # result["status"] = "ok"
    # result["outputs"] = ["Syntax check passed (valid AST)."]
    # return result

    # Phase 4: Semantic Analyzer
    analyzer = SemanticAnalyzer()
    sem_res = analyzer.analyze(program)
    result["ast"] = format_annotated_ast(program, sem_res.expr_types)
    if analyzer.errors:
        result["errors"] = [
            {
                "phase": "Semantic Error",
                "line": err.line,
                "col": err.col,
                "message": err.message,
            }
            for err in analyzer.errors
        ]
        return result

    # [VIVA] Semantic-only mode: uncomment below to stop after semantic checks and skip TAC/VM.
    result["ok"] = True
    result["status"] = "ok"
    result["outputs"] = ["Semantic check passed (scopes and types valid)."]
    return result

    max_inputs = _analyze_program_inputs(program)
    result["max_inputs"] = max_inputs

    # Phase 5 & 6: TAC & Optimizer
    raw_tac = TACGenerator().generate(program, sem_res)
    selected_tac = optimize_tac(raw_tac) if optimize else raw_tac
    result["raw_tac"] = raw_tac.format()
    result["raw_tac_count"] = len(raw_tac.instructions)
    result["opt_tac"] = selected_tac.format()
    result["opt_tac_count"] = len(selected_tac.instructions)

    # Phase 7a: Target Codegen
    target = compile_tac_to_target(selected_tac, num_registers=num_registers)
    result["assembly"] = target.format()
    result["asm_count"] = len(target.instructions)
    result["total_cost"] = target.total_cost

    # Phase 7b: Register VM Execution
    cleaned_lines = stdin_text.splitlines() if stdin_text.strip() else []
    while cleaned_lines and cleaned_lines[-1] == "":
        cleaned_lines.pop()
    if max_inputs is not None and len(cleaned_lines) > max_inputs:
        cleaned_lines = cleaned_lines[:max_inputs]
        result["trimmed_stdin"] = "\n".join(cleaned_lines)
    input_lines = iter(cleaned_lines)

    def read_input(_prompt: str = "") -> str:
        try:
            return next(input_lines)
        except StopIteration as exc:
            raise EOFError("No more input values") from exc

    vm = VirtualMachine(input_fn=read_input, echo_output=False)
    try:
        outputs = vm.run(target)
    except VMInputRequired as req:
        result["status"] = "awaiting_input"
        result["outputs"] = req.partial_outputs
        result["inputs_consumed"] = len(cleaned_lines)
        result["needs_input"] = {
            "target": req.target,
            "var_type": req.var_type,
        }
        return result
    except VMRuntimeError as err:
        msg = str(err)
        result["input_error"] = msg.startswith("Invalid ") and " input " in msg
        result["errors"] = [
            {
                "phase": "Runtime Error",
                "line": 0,
                "col": 0,
                "message": msg,
            }
        ]
        return result

    result["ok"] = True
    result["status"] = "ok"
    result["outputs"] = outputs
    result["inputs_consumed"] = vm.last_inputs_count
    result["vm_steps"] = vm.last_steps
    return result


def list_sample_programs() -> list[dict[str, str]]:
    """Collect valid samples and key invalid demos for the IDE preset menu."""
    presets: list[dict[str, str]] = []
    samples_dir = ROOT_DIR / "tests" / "samples"
    for path in sorted(samples_dir.glob("*.cb")):
        presets.append(
            {
                "label": f"Valid: {path.name}",
                "code": path.read_text(encoding="utf-8"),
                "stdin": "",
            }
        )

    invalid_dir = ROOT_DIR / "tests" / "invalid"
    for name in ("lex_bad_char.cb", "syn_multi_errors.cb", "sem_03_narrowing_type.cb"):
        path = invalid_dir / name
        if path.exists():
            presets.append(
                {
                    "label": f"Error Demo: {name}",
                    "code": path.read_text(encoding="utf-8"),
                    "stdin": "",
                }
            )
    return presets


class StudioRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the ClearBlock Studio UI and JSON compile API."""

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy per-request logs in the terminal during demos.
        return

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            if not FRONTEND_HTML.exists():
                self.send_error(HTTPStatus.NOT_FOUND, "frontend/index.html not found")
                return
            html_bytes = FRONTEND_HTML.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(html_bytes)))
            self.end_headers()
            self.wfile.write(html_bytes)
            return

        if self.path == "/api/samples":
            self._send_json({"samples": list_sample_programs()})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw_body) if raw_body else {}
            source = str(data.get("source", ""))
            stdin_text = str(data.get("stdin", ""))
            optimize = bool(data.get("optimize", True))
            num_registers = int(data.get("num_registers", 8))
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json({"ok": False, "errors": [{"phase": "Request Error", "line": 0, "col": 0, "message": str(exc)}]}, status=HTTPStatus.BAD_REQUEST)
            return

        self._send_json(compile_for_studio(source, stdin_text, optimize, num_registers))


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the Potato Compiler Studio browser IDE.")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the browser")
    args = parser.parse_args()

    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioRequestHandler)
    except OSError as exc:
        print(
            f"ERROR: Could not start on port {args.port} ({exc}). "
            "Stop the previous studio.py process first or pass --port 8001."
        )
        raise SystemExit(1) from exc

    url = f"http://localhost:{args.port}"
    print(f"Potato Compiler Studio running at {url} (also http://127.0.0.1:{args.port})")
    print("Press Ctrl+C to stop.")

    if not args.no_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Potato Compiler Studio.")
        server.server_close()


if __name__ == "__main__":
    main()
