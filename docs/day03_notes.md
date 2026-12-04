# Day 3 Study & Viva Notes (Phase 2 — Lexical Analyzer)

## Key Concepts Learned
- **Regex & DFA:** Each token matches a regular expression (Type 3). `lexer.py` implements a deterministic finite-state scanner (no backtracking) with longest-match disambiguation (`<=` over `<`, `:=` over `:`).
- **Two-Buffer Input with Sentinels:** `SentinelBuffer` splits input into two half-buffers ending with an `EOF_SENTINEL` (`""`), so normal character reads do not check EOF every step—only when hitting the sentinel.
- **Lexical Errors:** Unrecognized characters (`@`), bare `=` or `!`, malformed decimals (`3.`), and unclosed `'...'`, `"..."`, or `/* ... */` report exact `(line, col)` locations.

## Character-by-Character Trace of `x := 10;`

| Step | Char Read | Scanner Action | Token Emitted |
| :---: | :---: | :--- | :--- |
| 1 | `'x'` | Starts identifier scan (`[A-Za-z_][A-Za-z0-9_]*`), peeks `' '` (stops) | `Token(ID, "x", 1, 1)` |
| 2 | `' '` | Skipped as whitespace | — |
| 3–4 | `':'`, `'='` | Sees `':'`, checks `match('=')` → True | `Token(ASSIGN, ":=", 1, 3)` |
| 5 | `' '` | Skipped as whitespace | — |
| 6–7 | `'1'`, `'0'` | Scans digits `"10"`, next char is `';'` (not `'.'`) | `Token(INTLIT, "10", 1, 6)` |
| 8 | `';'` | Matches single-char delimiter table | `Token(SEMI, ";", 1, 8)` |
| 9 | `""` (EOF) | End of stream reached | `Token(EOF, "", 1, 9)` |

## Viva Practice Check
1. **How does your lexer tell a keyword from an identifier?**
   It reads the full `[A-Za-z_][A-Za-z0-9_]*` word first (longest match), then looks it up in `KEYWORDS`. If present, it emits the keyword token; otherwise `ID`. That ensures `WHILEX` is `ID`, not `WHILE` + `X`.
2. **Why use two buffers with sentinels?**
   Checking *both* end-of-buffer and end-of-file on every character doubles branch checks; placing a sentinel at the end of each half-buffer reduces the common case to one check.

## AI Assistance Log (Day 3)
- Used AI assistant to draft `docs/lexer_design.md`, implement `SentinelBuffer` and `Lexer` in `lexer.py`, create invalid lexical `.cb` samples, and build `tests/test_lexer.py`.
