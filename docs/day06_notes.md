# Day 6 Study & Viva Notes (FIRST, FOLLOW, LL(1), Operator Precedence)

## Key Concepts Learned
- **`FIRST(α)`:** The set of terminals that can start a string derived from `α` (including `ε` if `α` can vanish).
- **`FOLLOW(A)`:** The set of terminals that can appear immediately to the right of `A` in any valid derivation (`$` starts in `FOLLOW(StartSymbol)`).
- **LL(1) Table:** Uses `FIRST` for non-empty choices and `FOLLOW(A)` whenever `A` can derive `ε`. Zero conflicts means 1-token predictive parsing works without backtracking.
- **Operator-Precedence Parsing:** Uses `<·` (shift), `·>` (reduce), and `=` (match parentheses) to handle arithmetic precedence and associativity bottom-up.

## Viva Practice Check
1. **Why do we compute `FOLLOW(A)` when building an LL(1) table?**
   Whenever a production `A -> α` can produce `ε`, the parser needs to know which lookahead tokens tell it to take `A -> ε`—those tokens are exactly `FOLLOW(A)`.
2. **What causes an LL(1) conflict?**
   Either two alternatives of `A` share a token in their `FIRST` sets (needs left factoring), or a nullable `A` has `FIRST(A) ∩ FOLLOW(A) ≠ ∅`.

## AI Assistance Log (Day 6)
- Used AI assistant to implement `compute_first`, `compute_follow`, `build_ll1_table`, `ll1_parse`, and `operator_precedence_parse` in `parsing_demos.py`, document `docs/ll1_and_precedence.md`, and add `tests/test_parsing_demos_day6.py`.
