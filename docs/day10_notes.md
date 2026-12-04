# Day 10 Study & Viva Notes (Phase 5 — Three-Address Code)

## Key Concepts Learned
- **Three-Address Code (TAC):** Linear intermediate instructions with at most one operator (`result := arg1 op arg2`) plus temporaries (`t0`, `t1`, ...) and labels (`L0`, `L1`, ...).
- **Short-Circuit Evaluation:** `AND`, `OR`, and `NOT` never blindly evaluate both sides; `_gen_cond()` emits `IFNZ` / `GOTO` jumps to skip the right operand whenever the left operand decides the result.
- **Control-Flow Lowering:**
  - `WHEN ... OTHERWISE ... ENDWHEN` → conditional jumps to `then_lbl` / `else_lbl` with `GOTO end_lbl`.
  - `CHOOSE ... OPTION ... DEFAULT ... ENDCHOOSE` → chained `==` + `IFZ` checks with `GOTO end_lbl` after every option (zero fall-through).
  - `FOR`, `WHILE`, `DO ... DOWHILE` → loop labels and back-edge `GOTO` jumps.

## Hand-Translated `FOR` Loop Example
`FOR i := 0 TO 2 STEP 1 DO total := total + i; ENDFOR`

```text
    i := 0
    t0 := 2
L0:
    t1 := i <= t0
    IFZ t1 GOTO L1
    t2 := total + i
    total := t2
    t3 := i + 1
    i := t3
    GOTO L0
L1:
```

## AI Assistance Log (Day 10)
- Used AI assistant to design `TACInstr`, `TACProgram`, literal operand helpers, and `TACGenerator` in `tac.py`, plus `tests/test_tac.py`.
