# Day 11 Study & Viva Notes (Phase 6a — Basic Blocks, CFG, & Local Optimizations)

## Key Concepts Learned
- **Basic Blocks & Leaders (3 Rules):**
  1. First instruction of a function/`MAIN` is a leader.
  2. Any jump target (`LABEL`) is a leader.
  3. Any instruction immediately after a jump (`GOTO`, `IFZ`, `IFNZ`) or `RET` is a leader.
- **Control Flow Graph (CFG):** Connects basic blocks with directed edges (`successors` / `predecessors`), showing all possible execution paths inside a procedure.
- **Local Optimizations (Inside Each Block):**
  - *Constant Folding & Propagation:* `x := 2 + 3 * 4; y := x + 6;` → `20` at compile time.
  - *Copy Propagation:* Rewrites uses of `y` to `x` after `y := x` until either changes.
  - *DAG-Based CSE:* Caches `(op, arg1, arg2)` inside the block and invalidates any entry whose operand or holder is reassigned.

## Viva Practice Check
1. **How do you mark leaders in TAC?**
   Mark index 0, every `LABEL` instruction, and every instruction immediately following `GOTO`, `IFZ`, `IFNZ`, or `RET`.
2. **When must local CSE invalidate a cached expression `(+, a, b)`?**
   Whenever `a`, `b`, or the temporary/variable holding the cached result is overwritten (or assigned via `INPUT` / `CALL`).

## AI Assistance Log (Day 11)
- Used AI assistant to implement `find_leaders()`, `build_cfg()`, `fold_and_propagate_block()`, `copy_propagate_block()`, `cse_block()`, and `optimize_local()` in `optimizer.py`, plus `tests/test_optimizer_day11.py`.
