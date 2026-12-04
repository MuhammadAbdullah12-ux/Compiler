# Day 7 Study & Viva Notes (LR(0), SLR(1), CLR(1), LALR(1))

## Key Concepts Learned
- **Shift-Reduce Parsing:** Bottom-up parsing shifts tokens onto a stack and reduces completed right-hand sides back to non-terminals until reaching the augmented start rule (`accept`).
- **Conflict Progression:**
  - `E -> E+T | T, T -> T*F | F, F -> (E) | id` causes an **LR(0)** shift-reduce conflict (reducing on all terminals, including `*`). **SLR(1)** removes it because `* ∉ FOLLOW(E)`.
  - `S -> L=R | R, L -> *R | id, R -> L` causes an **SLR(1)** shift-reduce conflict on `=` because `= ∈ FOLLOW(R)` via `L -> *R`. **CLR(1)** and **LALR(1)** remove it using per-item lookaheads.
- **CLR(1) vs. LALR(1):** LALR(1) merges CLR(1) states that share identical LR(0) cores, giving the same compact state count as LR(0)/SLR(1) while handling almost all practical grammars.

## Viva Practice Check
1. **How do CLR(1) and LALR(1) differ?**
   CLR(1) keeps states separate whenever their lookahead sets differ (largest tables). LALR(1) merges states with the same LR(0) core items and unions their lookaheads (small LR(0)-sized tables; merging can never create a shift-reduce conflict, only rarely a reduce-reduce conflict).
2. **Why does `S -> L=R | R, L -> *R | id, R -> L` fail in SLR(1)?**
   Because `FOLLOW(R)` contains `=` (propagated from `L -> *R` and `S -> L=R`), SLR(1) puts `reduce R -> L` under `=` in the state that also wants to `shift =` for `S -> L • = R`.

## AI Assistance Log (Day 7)
- Used AI assistant to implement LR(0), SLR(1), CLR(1), LALR(1), and `lr_parse()` in `parsing_demos.py`, write `docs/lr_parsing.md`, and add `tests/test_parsing_demos_day7.py`.
