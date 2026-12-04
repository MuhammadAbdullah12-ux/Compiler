# ClearBlock Token & Lexical Specification

This document defines every valid token produced by `lexer.py` (Phase 2) and serves as the contract for `parser.py`.

---

## 1. Reserved Keywords (33 Total)

Keywords are **case-sensitive** (uppercase only).

| Category | Keywords |
| :--- | :--- |
| Program & Functions | `BEGIN`, `END`, `FUNC`, `ENDFUNC`, `RETURN` |
| Data Types | `NUM`, `DEC`, `CHAR`, `TEXT`, `FLAG` |
| Boolean Literals | `TRUE`, `FALSE` |
| Conditionals | `WHEN`, `THEN`, `OTHERWISE`, `ENDWHEN`, `CHOOSE`, `OPTION`, `DEFAULT`, `ENDCHOOSE` |
| Loops | `FOR`, `TO`, `STEP`, `DO`, `ENDFOR`, `WHILE`, `ENDWHILE`, `DOWHILE` |
| I/O | `INPUT`, `SHOW` |
| Logical Operators | `AND`, `OR`, `NOT` |

> **Keyword vs. Identifier Rule:** The lexer scans a maximal `[A-Za-z_][A-Za-z0-9_]*` sequence first (longest match), then checks the reserved keyword table. If found, it emits the specific keyword token; otherwise it emits `ID`.

---

## 2. Identifiers & Literals

| Token Type | Pattern (Informal Regex) | Examples | Notes |
| :--- | :--- | :--- | :--- |
| `ID` | `[A-Za-z_][A-Za-z0-9_]*` | `total`, `a`, `_idx2` | Not in keyword table |
| `INTLIT` | `[0-9]+` | `0`, `14`, `100` | Sign `-` is lexed as unary `MINUS` |
| `DECLIT` | `[0-9]+\.[0-9]+` | `3.14`, `0.5`, `10.0` | Requires digits on both sides of `.` |
| `CHARLIT` | `'([^'\\\n]|\\[ntr0'\\])'` | `'A'`, `'\n'`, `'\''` | Single character or valid escape |
| `TEXTLIT` | `"([^"\\\n]|\\[ntr0"\\])*"` | `"High"`, `""` | Must close on the same line |

---

## 3. Operators & Delimiters

| Token Type | Lexeme | Meaning |
| :--- | :--- | :--- |
| `ASSIGN` | `:=` | Variable / array assignment |
| `PLUS` | `+` | Addition / `TEXT` concatenation |
| `MINUS` | `-` | Subtraction / unary negation |
| `MUL` | `*` | Multiplication |
| `DIV` | `/` | Division |
| `MOD` | `%` | Integer modulo |
| `LT` | `<` | Less than |
| `GT` | `>` | Greater than |
| `LE` | `<=` | Less than or equal |
| `GE` | `>=` | Greater than or equal |
| `EQ` | `==` | Equal to |
| `NE` | `!=` | Not equal to |
| `LPAREN` | `(` | Open parenthesis |
| `RPAREN` | `)` | Close parenthesis |
| `LBRACKET` | `[` | Open bracket (arrays) |
| `RBRACKET` | `]` | Close bracket (arrays) |
| `COMMA` | `,` | Parameter / argument / array item separator |
| `COLON` | `:` | `OPTION` / `DEFAULT` separator |
| `SEMI` | `;` | Statement terminator |
| `EOF` | *(end of input)* | Marks end of token stream |

---

## 4. Ignored Input & Edge Cases

- **Whitespace:** Spaces, tabs (`\t`), carriage returns (`\r`) are skipped; newlines (`\n`) advance the line counter and reset the column counter.
- **Comments:**
  - `// ...` is skipped up to `\n` or EOF.
  - `/* ... */` is skipped across lines; line numbers still increment on `\n` inside block comments.
- **Longest-Match Disambiguation:**
  - `<=` emits `LE`, not `LT` followed by `=`.
  - `:=` emits `ASSIGN`, not `COLON` followed by `=`.
  - `//` and `/*` start comments, not `DIV`.
- **Lexical Errors (must report line and column):**
  - Standalone `=` (neither `:=` nor `==` nor `<=`/`>=`/`!=`).
  - Standalone `!` not followed by `=`.
  - Unterminated `TEXTLIT`, `CHARLIT`, or `/* ...` block comment.
  - Any unrecognized symbol (e.g., `@`, `#`, `$`).
