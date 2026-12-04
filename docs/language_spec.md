# ClearBlock Language Specification (Frozen — Day 1)

ClearBlock is a statically typed, block-structured imperative programming language compiled in 7 phases to a custom register-based virtual machine.

---

## 1. Program Structure

A ClearBlock program consists of zero or more function declarations followed by a single `BEGIN <ProgramName> ... END` entry block:

```text
FUNC <return_type> <name>(<params>)
    <statements>
ENDFUNC

BEGIN <ProgramName>
    <statements>
END
```

- All functions must be declared **before** `BEGIN` so every function signature is known prior to any call.
- Statements inside functions and the `BEGIN ... END` block terminate with `;` (or with their explicit block-closing keyword such as `ENDWHEN`, `ENDCHOOSE`, `ENDFOR`, `ENDWHILE`).

---

## 2. Lexical Rules

### 2.1 Case Sensitivity & Identifiers
- ClearBlock is **case-sensitive** (`total` and `Total` are distinct identifiers; keywords are uppercase).
- Identifiers must start with an ASCII letter (`A-Z`, `a-z`) or underscore (`_`), followed by zero or more letters, digits (`0-9`), or underscores.
- Reserved keywords cannot be used as identifiers.

### 2.2 Comments
- **Single-line:** `// comment until end of line`
- **Multi-line:** `/* block comment */` (non-nesting)

---

## 3. Data Types & Type Rules

| Keyword | Meaning | Example Literals |
| :--- | :--- | :--- |
| `NUM` | Signed integer | `0`, `42`, `-7` |
| `DEC` | Floating-point decimal | `3.14`, `-0.5`, `10.0` |
| `CHAR` | Single character | `'A'`, `'0'`, `'\n'` |
| `TEXT` | Character string | `"High"`, `""` |
| `FLAG` | Boolean truth value | `TRUE`, `FALSE` |

### 3.1 Type Conversion & Overloading
- **Widening (Implicit):** `NUM` automatically widens to `DEC` in mixed arithmetic (`NUM + DEC` → `DEC`) and when assigning a `NUM` expression to a `DEC` variable.
- **Narrowing (Disallowed):** Assigning or passing a `DEC` value where `NUM` is expected is a **semantic error**.
- **`+` Operator Overloading:**
  - Adds numeric operands (`NUM`, `DEC`).
  - Concatenates `TEXT` operands (`TEXT + TEXT` → `TEXT`).
- **`SHOW` Statement:** Accepts an expression of any built-in type (`NUM`, `DEC`, `CHAR`, `TEXT`, `FLAG`).
- **Functions:** No function overloading; every function must have a unique name.

---

## 4. Variables & Arrays

- **Scalar Declaration:**
  - Uninitialized: `NUM i;`
  - Initialized: `NUM total := 0;`
- **1D Array Declaration (0-indexed):**
  - Uninitialized fixed size: `NUM a[3];`
  - Initialized: `NUM a[3] := [1, 2, 3];`
  - Array size must be a positive integer literal (`> 0`). Valid indices run from `0` to `size - 1`.
- **Assignment:**
  - Scalar: `total := total + 1;`
  - Array element: `a[0] := 10;`

---

## 5. Operators & Precedence

Listed from **highest** precedence to **lowest**:

| Precedence | Operators | Associativity | Notes |
| :--- | :--- | :--- | :--- |
| 1 (Highest) | `( )`, `a[i]`, `f(x)` | Left | Grouping, array indexing, function call |
| 2 | Unary `-` | Right | Numeric negation |
| 3 | `*`, `/`, `%` | Left | `%` applies to `NUM` |
| 4 | `+`, `-` | Left | `+` also joins `TEXT` |
| 5 | `<`, `>`, `<=`, `>=`, `==`, `!=` | None | No chained comparisons (e.g. `a < b < c` is invalid) |
| 6 | `NOT` | Right | Logical negation on `FLAG` |
| 7 | `AND` | Left | Logical conjunction on `FLAG` |
| 8 (Lowest) | `OR` | Left | Logical disjunction on `FLAG` |

---

## 6. Control Flow & I/O Statements

### 6.1 Conditional (`WHEN` / `OTHERWISE` / `ENDWHEN`)
```text
WHEN (total >= 10 AND NOT FALSE) THEN
    SHOW "High";
OTHERWISE
    SHOW "Low";
ENDWHEN
```
- Explicit `ENDWHEN` binds every `OTHERWISE` unambiguously, eliminating the dangling-else problem.

### 6.2 Multi-way Branch (`CHOOSE` / `OPTION` / `DEFAULT` / `ENDCHOOSE`)
```text
CHOOSE (total)
    OPTION 14: SHOW "Correct";
    DEFAULT: SHOW "Check again";
ENDCHOOSE
```
- **No fall-through:** Only the matching `OPTION` (or `DEFAULT` if none match) executes, so `BREAK` is not needed.
- Each `OPTION` takes a constant literal (`intlit`, `declit`, `charlit`, `textlit`, `TRUE`, or `FALSE`).

### 6.3 Loops (`FOR`, `WHILE`, `DO ... DOWHILE`)
- **Counted loop (`FOR`):**
  ```text
  FOR i := 0 TO 2 STEP 1 DO
      total := total + a[i];
  ENDFOR
  ```
  `STEP <intlit>` is optional and defaults to `1`; step must be a positive integer literal.
- **Pre-test loop (`WHILE`):**
  ```text
  WHILE (total > 0) DO
      total := total - 1;
  ENDWHILE
  ```
- **Post-test loop (`DO ... DOWHILE`):**
  ```text
  DO
      total := total - 1;
  DOWHILE (total > 0);
  ```
  Uses the distinct `DOWHILE` keyword so nested `WHILE` loops remain unambiguous.

### 6.4 Input, Output, and Return
- `INPUT x;` or `INPUT a[i];` — Reads a value from standard input into a scalar variable or array element.
- `SHOW expr;` — Evaluates `expr` and prints it to standard output.
- `RETURN expr;` — Returns a value from a `FUNC` matching its declared return type (or `NUM` widening to `DEC`).

---

## 7. Error Classification

| Phase | Error Kind | Example |
| :--- | :--- | :--- |
| Lexer | Lexical error | Unknown character `@`, unclosed string `"abc`, bare `=` instead of `:=` or `==` |
| Parser | Syntax error | Missing `;`, missing `THEN` after `WHEN (...)`, missing `ENDFUNC` |
| Semantic | Semantic error | Undeclared variable, redeclared variable in same scope, assigning `DEC` to `NUM`, wrong argument count |
