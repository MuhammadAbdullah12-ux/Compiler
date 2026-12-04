# ClearBlock Final Grammar (Phase 1 — LL(1)-Ready BNF)

This document defines the finalized, **left-recursion-free** and **left-factored** Context-Free Grammar (CFG) for ClearBlock. It refines the starter draft in `ClearBlock_14_Day_Plan.md` so a top-down recursive descent parser (`parser.py`) can parse every construct without infinite recursion or backtracking.

---

## 1. Grammar Transformations Applied

### 1.1 Removing Left Recursion
A rule of the form $A \to A\alpha \mid \beta$ causes infinite recursion in top-down parsers. Applying the standard transform $A \to \beta A'$, $A' \to \alpha A' \mid \varepsilon$:

| Draft Rule (Left-Recursive) | Final LL Rules (Right-Tail Form) |
| :--- | :--- |
| `<expr> ::= <expr> "OR" <and> \| <and>` | `<expr> ::= <and> <expr'>`<br>`<expr'> ::= "OR" <and> <expr'> \| ε` |
| `<and> ::= <and> "AND" <not> \| <not>` | `<and> ::= <not> <and'>`<br>`<and'> ::= "AND" <not> <and'> \| ε` |
| `<add> ::= <add> "+" <term> \| <add> "-" <term> \| <term>` | `<add> ::= <term> <add'>`<br>`<add'> ::= "+" <term> <add'> \| "-" <term> <add'> \| ε` |
| `<term> ::= <term> "*" <unary> \| <term> "/" <unary> \| <term> "%" <unary> \| <unary>` | `<term> ::= <unary> <term'>`<br>`<term'> ::= "*" <unary> <term'> \| "/" <unary> <term'> \| "%" <unary> <term'> \| ε` |

> **Associativity Note:** Rewriting left recursion to right-tail form changes the grammar shape, so `parser.py` uses an iterative `while` loop (`left = BinaryOp(left, op, right)`) to preserve **left associativity** in the AST.

### 1.2 Left Factoring Common Prefixes
Where two alternatives begin with the same prefix (`<rel>`), the common prefix is factored out so the parser decides on 1-token lookahead:

| Draft Rule | Final Factored Rules |
| :--- | :--- |
| `<rel> ::= <add> relop <add> \| <add>` | `<rel> ::= <add> <rel'>`<br>`<rel'> ::= <relop> <add> \| ε` |

---

## 2. Complete Final BNF Grammar

```bnf
; --- Program & Functions ---
<program>    ::= <funcs> "BEGIN" id <stmts> "END"
<funcs>      ::= <func> <funcs> | ε
<func>       ::= "FUNC" <type> id "(" <params> ")" <stmts> "ENDFUNC"
<params>     ::= <param> <paramtail> | ε
<paramtail>  ::= "," <param> <paramtail> | ε
<param>      ::= <type> id
<type>       ::= "NUM" | "DEC" | "CHAR" | "TEXT" | "FLAG"

; --- Statements ---
<stmts>      ::= <stmt> <stmts> | ε
<stmt>       ::= <decl>
               | <idstmt>
               | <when>
               | <choose>
               | <for>
               | <while>
               | <dowhile>
               | <input>
               | <show>
               | <return>

; Declarations (scalar, initialized scalar, fixed array, initialized array)
<decl>       ::= <type> id <decltail> ";"
<decltail>   ::= ":=" <expr>
               | "[" intlit "]" <arrayinit>
               | ε
<arrayinit>  ::= ":=" "[" <expr> <argtail> "]" | ε

; Identifier-led statements (assignment, array element assignment, procedure-style call)
<idstmt>     ::= id <idrest> ";"
<idrest>     ::= ":=" <expr>
               | "[" <expr> "]" ":=" <expr>
               | "(" <args> ")"

; Control flow
<when>       ::= "WHEN" "(" <expr> ")" "THEN" <stmts> <else> "ENDWHEN"
<else>       ::= "OTHERWISE" <stmts> | ε

<choose>     ::= "CHOOSE" "(" <expr> ")" <option> <options> <default> "ENDCHOOSE"
<option>     ::= "OPTION" <literal> ":" <stmts>
<options>    ::= <option> <options> | ε
<default>    ::= "DEFAULT" ":" <stmts> | ε

<for>        ::= "FOR" id ":=" <expr> "TO" <expr> <step> "DO" <stmts> "ENDFOR"
<step>       ::= "STEP" intlit | ε

<while>      ::= "WHILE" "(" <expr> ")" "DO" <stmts> "ENDWHILE"
<dowhile>    ::= "DO" <stmts> "DOWHILE" "(" <expr> ")" ";"

; I/O and return
<input>      ::= "INPUT" id <index> ";"
<show>       ::= "SHOW" <expr> ";"
<return>     ::= "RETURN" <expr> ";"

; --- Expressions (Left-Recursion Removed, Left-Factored) ---
<expr>       ::= <and> <expr'>
<expr'>      ::= "OR" <and> <expr'> | ε

<and>        ::= <not> <and'>
<and'>       ::= "AND" <not> <and'> | ε

<not>        ::= "NOT" <not> | <rel>

<rel>        ::= <add> <rel'>
<rel'>       ::= <relop> <add> | ε
<relop>      ::= "<" | ">" | "<=" | ">=" | "==" | "!="

<add>        ::= <term> <add'>
<add'>       ::= "+" <term> <add'>
               | "-" <term> <add'>
               | ε

<term>       ::= <unary> <term'>
<term'>      ::= "*" <unary> <term'>
               | "/" <unary> <term'>
               | "%" <unary> <term'>
               | ε

<unary>      ::= "-" <unary> | <primary>

<primary>    ::= <literal>
               | id <suffix>
               | "(" <expr> ")"

<suffix>     ::= "[" <expr> "]"
               | "(" <args> ")"
               | ε

<index>      ::= "[" <expr> "]" | ε
<args>       ::= <expr> <argtail> | ε
<argtail>    ::= "," <expr> <argtail> | ε
<literal>    ::= intlit | declit | charlit | textlit | "TRUE" | "FALSE"
```

---

## 3. Why Every `<stmt>` Alternative Is Disjoint (LL(1) Friendly)

Each statement production begins with a unique starting token, so `parser.py` can pick the exact rule using only the current token:

| Statement Rule | Starting Token(s) |
| :--- | :--- |
| `<decl>` | `NUM`, `DEC`, `CHAR`, `TEXT`, `FLAG` |
| `<idstmt>` | `id` |
| `<when>` | `WHEN` |
| `<choose>` | `CHOOSE` |
| `<for>` | `FOR` |
| `<while>` | `WHILE` |
| `<dowhile>` | `DO` |
| `<input>` | `INPUT` |
| `<show>` | `SHOW` |
| `<return>` | `RETURN` |
