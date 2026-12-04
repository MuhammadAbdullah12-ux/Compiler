# Invalid Test Programs (`tests/invalid/`)

Intentionally broken `.cb` programs used to verify ClearBlock's error detection:

- `lex_*.cb` — Lexical errors (Phase 2: illegal characters, bare `=`, unclosed strings/comments)
- `syn_*.cb` — Syntax errors (Phase 3: missing semicolons or block closers)
- `sem_*.cb` — Semantic errors (Phase 4: undeclared names, type mismatches, bad calls)
