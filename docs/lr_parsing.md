# Bottom-Up Parsing: LR(0), SLR(1), CLR(1), & LALR(1) (Day 7)

This document summarizes the two Day 7 practice grammars verified by `parsing_demos.py --lr`.

---

## 1. Grammar 1: Why SLR(1) Resolves LR(0) Conflicts

```bnf
E -> E + T | T
T -> T * F | F
F -> ( E ) | id
```

- **LR(0) Conflict:** In the state reached after `T`, LR(0) contains both `E -> T •` (reduce on **all** terminals) and `T -> T • * F` (shift `*`). Because LR(0) ignores lookahead when reducing, it hits a **shift-reduce conflict** on `*`.
- **How SLR(1) Resolves It:** `FOLLOW(E) = { +, ), $ }`, which does **not** include `*`. SLR(1) places `reduce E -> T` only in columns `+`, `)`, `$`, and places `shift` in column `*` → **0 conflicts**.

---

## 2. Grammar 2: Why CLR(1) and LALR(1) Resolve SLR(1) Conflicts

```bnf
S -> L = R | R
L -> * R | id
R -> L
```

- **SLR(1) Conflict:** Computing `FOLLOW`:
  - `=` follows `L` in `S -> L = R`, so `= ∈ FOLLOW(L)`.
  - `L -> * R` ends with `R`, so `FOLLOW(L) ⊆ FOLLOW(R)` → **`= ∈ FOLLOW(R)`**!
  - In the state after shifting `L` from start (`S -> L • = R` and `R -> L •`), SLR(1) tries to both **shift `=`** and **reduce `R -> L`** (because `= ∈ FOLLOW(R)`) → **SLR(1) shift-reduce conflict**!
- **How CLR(1) & LALR(1) Resolve It:**
  - In that initial state, `[R -> L •, $]` only carries lookahead `$` (from `S' -> • S, $`), **not `=`** (`=` only appears as a lookahead on `R` inside `* R` when `L` is on the RHS of `=`, i.e., after `=`).
  - Therefore **CLR(1)** and **LALR(1)** reduce `R -> L` only on `$` and shift on `=` → **0 conflicts**.

---

## 3. CLR(1) vs. LALR(1) Comparison

| Property | LR(0) | SLR(1) | LALR(1) | CLR(1) |
| :--- | :---: | :---: | :---: | :---: |
| Lookahead in items? | No | No (`FOLLOW`) | Yes (merged cores) | Yes (exact per state) |
| Grammar 1 (`E -> E+T`) | Conflict | **Clean** | **Clean** | **Clean** |
| Grammar 2 (`S -> L=R`) | Conflict | Conflict | **Clean** | **Clean** |
| Table size (states) | Smallest | Same as LR(0) | Same as LR(0) | Largest |

> **Key Viva Point:** LALR(1) merges CLR(1) states that share the same LR(0) core items (unioning their lookaheads). It keeps the small LR(0) state count while still resolving `S -> L = R`. Merging can never introduce a new shift-reduce conflict (only, rarely, a reduce-reduce conflict).
