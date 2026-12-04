"""
Phase 2/3 — Recursive Descent Parser (`parser.py`)

Role:
    Consumes the token stream from `lexer.py`, enforces ClearBlock's context-free
    grammar (BNF), constructs an Abstract Syntax Tree (AST), and reports syntax
    errors with line/column numbers using panic-mode recovery.

Pipeline:
    List[Token] -> Program AST
"""
