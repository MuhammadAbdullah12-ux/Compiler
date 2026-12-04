# Day 2 Study & Viva Notes (Phase 1 — Grammar & Architecture)

## Key Concepts Learned
- **BNF & Derivations:** Context-free rules (`<lhs> ::= ...`) expand non-terminals step-by-step down to tokens. Leftmost derivation expands the leftmost non-terminal first.
- **Precedence by Grammar Layering:** Lower-precedence operators (`OR`, `AND`, `+`) live near the top of the expression grammar; higher-precedence operators (`*`, unary `-`, `( )`) live deeper so they evaluate first.
- **Left Recursion Removal:** Top-down recursive descent loops infinitely on `A ::= A α | β`, so we rewrite `<expr>`, `<and>`, `<add>`, and `<term>` into `A ::= β A'` and `A' ::= α A' | ε`.
- **Left Factoring:** Factoring `<rel> ::= <add> <rel'>` lets the parser read `<add>` once without guessing between two alternatives.
- **Chomsky Hierarchy:** Lexer = Type 3 (Regular), Parser = Type 2 (Context-Free), Semantic Analyzer = context-sensitive checks (declare-before-use, types).

## Viva Practice Check
1. **Why can't recursive descent handle left recursion?**
   Because `parse_A()` immediately calls `parse_A()` without consuming any token, causing infinite recursion until the call stack overflows.
2. **Why is `ENDWHEN` enough to solve the dangling else?**
   Every `WHEN` block has an explicit `ENDWHEN` terminator, so an `OTHERWISE` clause can only attach to the single innermost unclosed `WHEN`.
3. **In `a + b * c`, why does `b * c` evaluate first?**
   `b * c` is produced under `<term>` one level deeper in the parse tree than `+` in `<add'>`.

## AI Assistance Log (Day 2)
- Used AI assistant to transform the draft grammar into an LL(1)-ready BNF (`docs/grammar.md`), document precedence/ambiguity (`docs/precedence_and_ambiguity.md`), draft derivations/parse trees (`docs/derivations_and_chomsky.md`), and generate the 7-phase architecture diagram (`docs/architecture.md`).
