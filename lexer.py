"""
Phase 1/2 — Lexical Analyzer (`lexer.py`)

Role:
    Scans raw ClearBlock source text character-by-character and groups it into
    a stream of typed tokens (keywords, identifiers, literals, operators, delimiters),
    while skipping whitespace and comments (`//` and `/* */`).

Pipeline:
    Source string (.cb) -> List[Token]
"""
