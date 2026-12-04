# Day 8 Study & Viva Notes (Phase 4 — Semantic Analysis)

## Key Concepts Learned
- **Symbol Table & Scopes:** `SymbolTable` maintains a `global` scope for `FUNC` definitions and pushes/pops a dedicated child scope when entering/leaving each function and `BEGIN ... END`.
- **Declare-Before-Use & Redeclaration:** `lookup()` walks outward from the current scope to global; `define()` checks `current.symbols` to reject duplicates in the same scope.
- **Type Rules:** `NUM` widens automatically to `DEC`, while `DEC -> NUM` is rejected. `+` handles both numeric addition and `TEXT` concatenation, `%` requires `NUM`, and conditions (`WHEN`, `WHILE`, `DOWHILE`) require `FLAG`.
- **Functions & Arrays:** Calls verify argument count and compatible types; array indices must be `NUM` (constant indices are bounds-checked `0 <= idx < size`).

## Viva Practice Check
1. **What happens in the symbol table when a function is entered and left?**
   When entering a `FUNC`, `enter_scope("func:<name>")` pushes a new local `Scope` (pointing `parent` to `global`), and its parameters and local variables are inserted there. When leaving the function, `exit_scope()` pops back to `global` so local names are no longer visible outside.
2. **Why is `DEC x := 5;` valid while `NUM y := 5.0;` is an error?**
   `NUM -> DEC` is safe widening (no precision lost), whereas `DEC -> NUM` would silently truncate decimals and is forbidden in ClearBlock.

## AI Assistance Log (Day 8)
- Used AI assistant to implement `SymbolTable`, `SemanticAnalyzer`, and `analyze_source()` in `semantic.py`, create the 8 invalid semantic `.cb` test programs, and write `tests/test_semantic.py`.
