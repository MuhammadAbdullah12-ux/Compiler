# Operator Precedence, Associativity & Ambiguity Resolution

This document explains how ClearBlock's grammar (`docs/grammar.md`) enforces operator precedence, associativity, and unambiguous control structures without extra parser hints.

---

## 1. Operator Precedence & Associativity Table

Ordered from **highest** precedence (binds tightest, deepest in the parse tree) to **lowest** precedence (root of the expression tree):

| Level | Non-Terminal | Operators / Constructs | Associativity | Example | Grouping |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 (Highest) | `<primary>`, `<suffix>` | `( )`, `a[i]`, `f(x)` | Left | `(a + b) * c` | Parentheses override precedence |
| 2 | `<unary>` | Unary `-` | Right | `--x` | `-(-x)` |
| 3 | `<term>` | `*`, `/`, `%` | Left | `a / b * c` | `(a / b) * c` |
| 4 | `<add>` | `+`, `-` | Left | `a - b + c` | `(a - b) + c` |
| 5 | `<rel>` | `<`, `>`, `<=`, `>=`, `==`, `!=` | None (Non-associative) | `a < b` | `a < b < c` is a syntax error |
| 6 | `<not>` | `NOT` | Right | `NOT NOT x` | `NOT (NOT x)` |
| 7 | `<and>` | `AND` | Left | `a AND b AND c` | `(a AND b) AND c` |
| 8 (Lowest) | `<expr>` | `OR` | Left | `a OR b OR c` | `(a OR b) OR c` |

---

## 2. How Grammar Layering Enforces Precedence

Instead of a flat ambiguous rule like `<expr> ::= <expr> op <expr>`, ClearBlock splits expressions into **8 nested layers**:

1. `<expr>` (`OR`) calls `<and>` (`AND`).
2. `<and>` calls `<not>` (`NOT`).
3. `<not>` calls `<rel>` (`<`, `>`, `<=`, `>=`, `==`, `!=`).
4. `<rel>` calls `<add>` (`+`, `-`).
5. `<add>` calls `<term>` (`*`, `/`, `%`).
6. `<term>` calls `<unary>` (unary `-`).
7. `<unary>` calls `<primary>` (literals, identifiers, calls, indexing, `( <expr> )`).

Because lower-precedence rules sit **closer to the root** and higher-precedence rules sit **deeper** in the parse tree, `a + b * c` can only be parsed as `a + (b * c)`—never `(a + b) * c`.

---

## 3. How ClearBlock Eliminates Grammar Ambiguity

| Potential Ambiguity | How ClearBlock Prevents It |
| :--- | :--- |
| **Dangling `ELSE` (`OTHERWISE`)** | Every `WHEN` block must end with `ENDWHEN`. In a nested `WHEN` inside another `WHEN`, an `OTHERWISE` always attaches to the innermost unclosed `WHEN`, leaving only **one** valid parse tree. |
| **`DO ... WHILE` vs. `WHILE` loops** | Post-test loops end with `DOWHILE (expr);` instead of `WHILE (expr);`, so a `WHILE` inside a `DO` block cannot be confused with the loop's closing condition. |
| **Chained comparisons (`a < b < c`)** | `<rel'> ::= <relop> <add> \| ε` is **not** recursive, so relational operators cannot chain and produce ambiguous boolean/numeric types. |
| **Assignment (`:=`) vs. equality (`==`)** | Distinct tokens prevent `x = 5` ambiguity in conditions or statements. |
| **`CHOOSE` fall-through** | Each `OPTION` owns a `<stmts>` block up to the next `OPTION`, `DEFAULT`, or `ENDCHOOSE`, with no fall-through and no `BREAK` needed. |
