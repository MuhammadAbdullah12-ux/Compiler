# Derivations, Parse Trees & Chomsky Classification

This document shows concrete leftmost derivations, parse trees, and how ClearBlock maps onto the Chomsky Hierarchy.

---

## 1. Derivation & Parse Tree for `a + b * c`

### 1.1 Leftmost Derivation (Using Final LL Grammar)
Starting from `<add>` (and expanding the leftmost non-terminal at each step):

```text
<add>
  => <term> <add'>
  => <unary> <term'> <add'>
  => <primary> <term'> <add'>
  => a <term'> <add'>                  (id = a, <suffix> => ε)
  => a ε <add'>                         (<term'> => ε)
  => a + <term> <add'>                  (<add'> => "+" <term> <add'>)
  => a + <unary> <term'> <add'>
  => a + <primary> <term'> <add'>
  => a + b <term'> <add'>              (id = b, <suffix> => ε)
  => a + b * <unary> <term'> <add'>    (<term'> => "*" <unary> <term'>)
  => a + b * <primary> <term'> <add'>
  => a + b * c <term'> <add'>          (id = c, <suffix> => ε)
  => a + b * c ε <add'>                (<term'> => ε)
  => a + b * c                         (<add'> => ε)
```

### 1.2 Parse Tree (Visualizing Why `*` Runs Before `+`)

```mermaid
flowchart TD
    Add["&lt;add&gt;"] --> Term1["&lt;term&gt;"]
    Add --> AddP["&lt;add'&gt;"]

    Term1 --> Unary1["&lt;unary&gt;"]
    Term1 --> TermP1["&lt;term'&gt; -> ε"]
    Unary1 --> Prim1["&lt;primary&gt;"]
    Prim1 --> IdA["a"]

    AddP --> Plus["+"]
    AddP --> Term2["&lt;term&gt;"]
    AddP --> AddP2["&lt;add'&gt; -> ε"]

    Term2 --> Unary2["&lt;unary&gt;"]
    Term2 --> TermP2["&lt;term'&gt;"]
    Unary2 --> Prim2["&lt;primary&gt;"]
    Prim2 --> IdB["b"]

    TermP2 --> Mul["*"]
    TermP2 --> Unary3["&lt;unary&gt;"]
    TermP2 --> TermP3["&lt;term'&gt; -> ε"]
    Unary3 --> Prim3["&lt;primary&gt;"]
    Prim3 --> IdC["c"]
```

Notice that `b * c` is grouped inside `<term>` **below** `+` in `<add'>`. Even in a quick hand-drawn tree, `b * c` always sits deeper than `+`, proving `*` has higher precedence than `+`.

---

## 2. Derivation of a ClearBlock `WHEN` Statement

Input:
```text
WHEN (a > 0) THEN
    SHOW a;
ENDWHEN
```

Leftmost derivation from `<when>`:
```text
<when>
  => "WHEN" "(" <expr> ")" "THEN" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" <and> <expr'> ")" "THEN" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" <not> <and'> <expr'> ")" "THEN" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" <rel> <and'> <expr'> ")" "THEN" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" <add> <rel'> <and'> <expr'> ")" "THEN" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" a ">" 0 ")" "THEN" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" a ">" 0 ")" "THEN" <stmt> <stmts> <else> "ENDWHEN"
  => "WHEN" "(" a ">" 0 ")" "THEN" "SHOW" <expr> ";" <stmts> <else> "ENDWHEN"
  => "WHEN" "(" a ">" 0 ")" "THEN" "SHOW" a ";" ε ε "ENDWHEN"
```

---

## 3. Chomsky Hierarchy Classification for ClearBlock

| Chomsky Type | Language Class | Recognizer / Phase | ClearBlock Examples |
| :--- | :--- | :--- | :--- |
| **Type 3** | Regular | Finite Automaton / DFA (`lexer.py`) | Keywords (`WHEN`), identifiers (`[A-Za-z_][A-Za-z0-9_]*`), `INTLIT`, `DECLIT`, comments |
| **Type 2** | Context-Free | Pushdown Automaton / Recursive Descent (`parser.py`) | Balanced `( ... )`, nested `WHEN ... ENDWHEN`, `FOR ... ENDFOR`, `FUNC ... ENDFUNC` |
| **Type 1 / Beyond CFG** | Context-Sensitive & Semantic Rules | Symbol Table & Type Checker (`semantic.py`) | Declare-before-use, no duplicate names in same scope, `NUM` vs `DEC` type rules, matching argument count |

> **Why CFG (Type 2) cannot check declare-before-use:** A context-free grammar only tracks local nested structure; remembering an arbitrary variable name declared 50 lines earlier requires symbol-table state (semantic analysis).
