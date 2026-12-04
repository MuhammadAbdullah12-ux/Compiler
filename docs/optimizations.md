# ClearBlock TAC Optimizations — Before & After Guide (Phase 6)

This document shows before-and-after TAC examples for every local and global optimization implemented in `optimizer.py`.

---

## 1. Local Optimizations (Day 11 — Within One Basic Block)

| Technique | Before | After |
| :--- | :--- | :--- |
| **Constant Folding** | `t0 := 2 + 3` | `t0 := 5` |
| **Constant Propagation** | `x := 5`<br>`t0 := x + 1` | `x := 5`<br>`t0 := 6` |
| **Copy Propagation** | `x := a`<br>`t0 := x + 1` | `t0 := a + 1` |
| **DAG-Based CSE** | `t0 := a + b`<br>`t1 := a + b`<br>`p := t0 * t1` | `t0 := a + b`<br>`p := t0 * t0` |

---

## 2. Global, Loop & Peephole Optimizations (Day 12)

### 2.1 Dead-Code & Unreachable-Block Elimination (Liveness)
```text
BEFORE:                         AFTER:
    unused := a + b                 (deleted — 'unused' is dead)
    live := c + d                   live := c + d
    SHOW live                       SHOW live
```
- Pure scalar assignments whose target variable is not in `live_out` / live afterward are deleted. Side-effecting ops (`CALL`, `SHOW`, `INPUT`, `ARRAY_STORE`) are always preserved.

### 2.2 Global Constant Propagation (Across CFG Edges)
```text
BEFORE:                         AFTER:
    IFZ cond GOTO L_else            IFZ cond GOTO L_else
    x := 5                          x := 5
    GOTO L_join                     GOTO L_join
L_else:                         L_else:
    x := 5                          x := 5
L_join:                         L_join:
    SHOW x                          SHOW 5
```
- Because `x` equals `5` along **every** predecessor reaching `L_join`, `SHOW x` folds to `SHOW 5`. If one branch had `x := 6`, `meet(5, 6) = NAC` and `SHOW x` stays intact.

### 2.3 Loop-Invariant Code Motion (LICM)
```text
BEFORE:                         AFTER:
L_loop:                             k := a + b        (hoisted to preheader)
    t0 := i < n                 L_loop:
    IFZ t0 GOTO L_end               t0 := i < n
    k := a + b                      IFZ t0 GOTO L_end
    SHOW k                          SHOW k
    i := i + 1                      i := i + 1
    GOTO L_loop                     GOTO L_loop
```
**Safety guards (when NOT to hoist):**
1. Any operand is written inside the loop (`uses ∩ loop_defs ≠ ∅`).
2. The instruction has side effects or can fault (`CALL`, `SHOW`, `INPUT`, `/`, `%`).
3. The destination is live-in at the loop header (a 0-trip loop would lose its prior value).

### 2.4 Strength Reduction & Algebraic Identities
- `x * 2` → `x + x`
- `x * 1`, `x + 0`, `x - 0`, `x / 1` → `x`
- `x * 0` → `0`

### 2.5 Peephole Cleanup
- `GOTO L0` immediately followed by `LABEL L0:` → drop `GOTO L0`
- `a := b; b := a` → drop redundant `b := a`
- Unreachable instructions after `GOTO`/`RET` before the next `LABEL` → deleted
- Unreferenced `LABEL`s → deleted
