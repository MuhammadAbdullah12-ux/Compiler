# ClearBlock Lexer Design (Phase 2)

This document defines the regular expressions, DFA state diagrams, and two-buffer sentinel input scheme implemented in `lexer.py`.

---

## 1. Token Regular Expressions (Chomsky Type 3)

| Token | Regular Expression | Notes |
| :--- | :--- | :--- |
| `ID` / Keyword | `[A-Za-z_][A-Za-z0-9_]*` | Longest match, then lookup in 33-keyword table |
| `INTLIT` | `[0-9]+` | Unsigned integer; unary `-` is a separate `MINUS` token |
| `DECLIT` | `[0-9]+\.[0-9]+` | Must have digits before and after `.` |
| `CHARLIT` | `'([^'\\\n]\|\\[ntr0'\\])'` | Single character or escape inside `'...'` |
| `TEXTLIT` | `"([^"\\\n]\|\\[ntr0"\\])*"` | Single-line double-quoted string |
| `ASSIGN` | `:=` | Distinct from `COLON` (`:`) |
| `RELOP` | `<= \| >= \| == \| != \| < \| >` | Longest match picks 2-char operators first |
| `ARITH` | `\+ \| - \| \* \| / \| %` | Single-character arithmetic operators |
| `DELIM` | `\( \| \) \| \[ \| \] \| , \| : \| ;` | Punctuation & grouping |
| `WS` | `[ \t\r\n]+` | Skipped; `\n` increments `line` and resets `col` |
| `COMMENT` | `//[^\n]*` or `/\*([^*]\|\*+[^*/])*\*/` | Skipped; `/* ... */` updates `line` on `\n` |

---

## 2. DFA State Diagrams

### 2.1 Identifiers & Keywords (with Table Lookup)

```mermaid
stateDiagram-v2
    [*] --> Start
    Start --> InIdent : "[A-Za-z_]"
    InIdent --> InIdent : "[A-Za-z0-9_]"
    InIdent --> CheckTable : "other (retract/peek)"
    CheckTable --> EmitKeyword : "lexeme in KEYWORDS"
    CheckTable --> EmitID : "otherwise"
```

### 2.2 Numbers (`INTLIT` vs `DECLIT`)

```mermaid
stateDiagram-v2
    [*] --> Start
    Start --> IntPart : "[0-9]"
    IntPart --> IntPart : "[0-9]"
    IntPart --> EmitINT : "not '.' (peek)"
    IntPart --> Dot : "'.' when next is [0-9]"
    IntPart --> LexError : "'.' when next not [0-9]"
    Dot --> DecPart : "[0-9]"
    DecPart --> DecPart : "[0-9]"
    DecPart --> EmitDEC : "other (peek)"
```

### 2.3 Two-Character Operators & Comments

```mermaid
stateDiagram-v2
    [*] --> Start
    Start --> Colon : "':'"
    Colon --> EmitASSIGN : "'='"
    Colon --> EmitCOLON : "other"

    Start --> Slash : "'/'"
    Slash --> LineComment : "'/'"
    Slash --> BlockComment : "'*'"
    Slash --> EmitDIV : "other"

    Start --> Equal : "'='"
    Equal --> EmitEQ : "'='"
    Equal --> LexError : "other (bare '=')"
```

---

## 3. Two-Buffer Input with Sentinels

To avoid checking *both* `end-of-buffer` and `end-of-file` on every single character read, `SentinelBuffer` in `lexer.py` alternates between two half-buffers, each terminated by a sentinel marker (`""`):

```text
Buffer 0: [ N ][ U ][ M ][   ][ "" ]   <-- sentinel at end of half 0
Buffer 1: [ x ][   ][ : ][ = ][ "" ]   <-- sentinel at end of half 1
```

1. Normally `advance()` only checks whether the next slot is the sentinel `""`.
2. When it hits `""`, it either refills/switches to the other half-buffer or recognizes true `EOF`.
3. This cuts per-character boundary checks in half while preserving clean `peek()` and `peek_next()` lookahead across buffer boundaries.
