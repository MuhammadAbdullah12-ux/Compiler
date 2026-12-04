# Day 12 Study & Viva Notes (Phase 6b — Liveness, Global/Loop, & Peephole)

## Key Concepts Learned
- **Liveness & DCE:** Backward dataflow (`LIVE_IN = USE ∪ (LIVE_OUT - DEF)`) finds variables that are never read again; pure dead assignments are deleted while side-effecting ops (`CALL`, `SHOW`, `INPUT`, `ARRAY_STORE`) stay.
- **Global Constant Propagation:** Forward dataflow across CFG edges meets predecessor states (`UNDEF`, constant, `NAC`) so constants agreed on by all incoming paths propagate across blocks.
- **Dominators & Natural Loops:** A back edge `u -> h` where `h` dominates `u` identifies a natural loop. Pure loop-invariant expressions can be hoisted to a preheader.
- **Strength Reduction & Peephole:** Replaces `* 2` with `+`, drops `* 1` / `+ 0`, removes `GOTO L` before `LABEL L:`, and prunes unreferenced labels.

## Viva Practice Check
1. **When is it unsafe to move code out of a loop?**
   When any operand is modified inside the loop, when the instruction has side effects (`CALL`, `INPUT`, `SHOW`, `ARRAY_STORE`) or can fault (division by zero `/` or `%`), or when its target variable is live-in at the loop header (so a 0-iteration loop would see a clobbered value).
2. **Why is `RECV_PARAM` never deleted by dead-code elimination?**
   Even if a parameter isn't used in the body, the caller pushed an argument onto the call stack, so removing `RECV_PARAM` would misalign parameters.

## AI Assistance Log (Day 12)
- Used AI assistant to implement liveness/DCE, global constant propagation, dominator-based LICM, strength reduction, peephole optimization, and `optimize_tac()` in `optimizer.py`, write `docs/optimizations.md`, and add `tests/test_optimizer_day12.py`.
