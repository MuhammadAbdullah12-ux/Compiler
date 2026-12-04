# FIRST, FOLLOW, LL(1) Table & Operator Precedence (Day 6)

This document summarizes the hand-computed sets and parsing tables verified by `parsing_demos.py`.

---

## 1. ClearBlock Expression Grammar (Subset for Hand Computation)

```bnf
Add   -> Term Add'
Add'  -> + Term Add' | - Term Add' | ε
Term  -> Unary Term'
Term' -> * Unary Term' | / Unary Term' | % Unary Term' | ε
Unary -> - Unary | Primary
Primary -> id | intlit | ( Expr )
```

---

## 2. Hand-Computed `FIRST` & `FOLLOW` Sets

| Non-Terminal | `FIRST` | `FOLLOW` |
| :--- | :--- | :--- |
| `Expr` | `{ NOT, -, id, intlit, ( }` | `{ $, ) }` |
| `Expr'` | `{ OR, ε }` | `{ $, ) }` |
| `And` | `{ NOT, -, id, intlit, ( }` | `{ OR, $, ) }` |
| `And'` | `{ AND, ε }` | `{ OR, $, ) }` |
| `Not` | `{ NOT, -, id, intlit, ( }` | `{ AND, OR, $, ) }` |
| `Rel` | `{ -, id, intlit, ( }` | `{ AND, OR, $, ) }` |
| `Rel'` | `{ relop, ε }` | `{ AND, OR, $, ) }` |
| `Add` | `{ -, id, intlit, ( }` | `{ relop, AND, OR, $, ) }` |
| `Add'` | `{ +, -, ε }` | `{ relop, AND, OR, $, ) }` |
| `Term` | `{ -, id, intlit, ( }` | `{ +, -, relop, AND, OR, $, ) }` |
| `Term'` | `{ *, /, %, ε }` | `{ +, -, relop, AND, OR, $, ) }` |
| `Unary` | `{ -, id, intlit, ( }` | `{ *, /, %, +, -, relop, AND, OR, $, ) }` |
| `Primary` | `{ id, intlit, ( }` | `{ *, /, %, +, -, relop, AND, OR, $, ) }` |

> Every `Nullable` tail (`Expr'`, `And'`, `Rel'`, `Add'`, `Term'`) has `FIRST - {ε}` **completely disjoint** from its `FOLLOW` set, confirming **zero LL(1) conflicts**.

---

## 3. LL(1) Parsing Table Excerpt (`Add` & `Term`)

| Non-Terminal | `id` / `intlit` / `(` / `-` | `+` | `-` (binary) | `*` / `/` / `%` | `)` / `$` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `Add` | `Add -> Term Add'` | — | `Add -> Term Add'` (unary) | — | — |
| `Add'` | — | `Add' -> + Term Add'` | `Add' -> - Term Add'` | — | `Add' -> ε` |
| `Term` | `Term -> Unary Term'` | — | `Term -> Unary Term'` (unary) | — | — |
| `Term'` | — | `Term' -> ε` | `Term' -> ε` | `Term' -> op Unary Term'` | `Term' -> ε` |

---

## 4. Operator-Precedence Relation Matrix (`<·` shift, `·>` reduce, `=` match)

| Stack Top \ Next | `id` | `+`, `-` | `*`, `/`, `%` | `(` | `)` | `$` |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`id`** | — | `·>` | `·>` | — | `·>` | `·>` |
| **`+`, `-`** | `<·` | `·>` | `<·` | `<·` | `·>` | `·>` |
| **`*`, `/`, `%`** | `<·` | `·>` | `·>` | `<·` | `·>` | `·>` |
| **`(`** | `<·` | `<·` | `<·` | `<·` | `=` | — |
| **`)`** | — | `·>` | `·>` | — | `·>` | `·>` |
| **`$`** | `<·` | `<·` | `<·` | `<·` | — | `ACC` |

- `+ <· *` forces multiplication to shift and evaluate before addition.
- `- ·> -` forces `10 - 3 - 2` to reduce `(10 - 3)` first (left associativity).
