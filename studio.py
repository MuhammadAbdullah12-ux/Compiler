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

from codegen import compile_tac_to_target
from lexer import LexicalError, tokenize
from optimizer import optimize_tac
from parser import Parser
from semantic import SemanticAnalyzer, format_annotated_ast
from tac import TACGenerator
from vm import VMRuntimeError, VirtualMachine

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_HTML = ROOT_DIR / "frontend" / "index.html"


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
    input_lines = iter(stdin_text.splitlines())

    def read_input(_prompt: str = "") -> str:
        try:
            return next(input_lines)
        except StopIteration as exc:
            raise VMRuntimeError(
                "Program requested INPUT, but no input values remained in the Input box."
            ) from exc

    vm = VirtualMachine(input_fn=read_input, echo_output=False)
    try:
        outputs = vm.run(target)
    except VMRuntimeError as err:
        result["errors"] = [
            {
                "phase": "Runtime Error",
                "line": 0,
                "col": 0,
                "message": str(err),
            }
        ]
        return result

    result["ok"] = True
    result["outputs"] = outputs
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
                "stdin": "42\n" if "02_types" in path.name else "",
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
    parser = argparse.ArgumentParser(description="Start the ClearBlock Studio browser IDE.")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the browser")
    args = parser.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioRequestHandler)
    url = f"http://127.0.0.1:{args.port}"
    print(f"ClearBlock Studio running at {url}")
    print("Press Ctrl+C to stop.")

    if not args.no_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down ClearBlock Studio.")
        server.server_close()


if __name__ == "__main__":
    main()
