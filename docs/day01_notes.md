# Day 1 Study & Viva Notes

## Key Concepts Learned
- **Tokens (Lexical Units):** Raw characters grouped into meaningful categories (`NUM`, `ID`, `ASSIGN`, `INTLIT`, `SEMI`), ignoring whitespace and comments (`//`, `/* */`).
- **Syntax vs. Semantics:**
  - *Syntax* checks token structure against grammar rules (e.g., missing `ENDWHEN` or `;`).
  - *Semantics* checks program meaning (e.g., undeclared variable, `DEC` assigned into `NUM`, wrong function argument count).
- **Language Freeze:** Locking keywords, 0-based arrays, `NUM -> DEC` widening, and `FUNC` placement before `BEGIN` ensures all 7 compiler phases agree on one contract.

## Viva Practice Check
1. **How does the lexer tell a keyword from an identifier?**
   It reads a maximal identifier match `[A-Za-z_][A-Za-z0-9_]*`, then checks the reserved keyword table before falling back to `ID`.
2. **Why does ClearBlock include `ENDWHEN` and `DOWHILE`?**
   `ENDWHEN` explicitly closes every `WHEN` block (solving the dangling-else ambiguity), and `DOWHILE` prevents `DO ... WHILE` from clashing with nested `WHILE` loops.
3. **Why is `CHOOSE` free of `BREAK`?**
   ClearBlock forbids fall-through between `OPTION` branches.

## AI Assistance Log (Day 1)
- Used AI assistant to organize the repository layout, draft `docs/language_spec.md`, `docs/tokens.md`, `README.md`, and author the 5 `.cb` sample programs against `ClearBlock_14_Day_Plan.md`.
