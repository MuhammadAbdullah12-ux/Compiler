# ClearBlock Target Register Machine ISA & Cost Model (Phase 7)

ClearBlock compiles optimized Three-Address Code (TAC) onto a custom register-based virtual machine (`vm.py`) with **4 to 8 general-purpose registers** (`R0`–`R7`, default 8).

---

## 1. Operand Forms & Cost Formula

- **Register (`Rn`):** Fast CPU register (`R0`..`R7`) → **+0 cost**
- **Memory (`var`):** Variable slot in the active stack frame → **+1 cost**
- **Constant (`#lit`):** Immediate literal (e.g., `#14`, `#3.14`, `#"High"`, `#TRUE`) → **+1 cost**
- **Directives (`FUNC`, `LABEL`):** Assembly markers, not executed → **0 cost**

$$\text{Instruction Cost} = 1 + (\text{number of memory or constant operands})$$

| Example Instruction | Meaning | Cost |
| :--- | :--- | :---: |
| `ADD R0, R0, R1` | `R0 := R0 + R1` (register-only) | `1` |
| `LOAD R0, total` | `R0 := mem[total]` | `2` |
| `MOV R0, #14` | `R0 := 14` | `2` |
| `STORE total, R0` | `mem[total] := R0` | `2` |
| `ADD R0, R0, #1` | `R0 := R0 + 1` | `2` |

---

## 2. Instruction Set Summary

| Group | Instructions |
| :--- | :--- |
| **Data** | `LOAD Rd, var`, `STORE var, Rs`, `MOV Rd, src` |
| **Arithmetic** | `ADD`, `SUB`, `MUL`, `DIV`, `MOD` (`OP Rd, R1, src`), `NEG Rd, Rs` |
| **Compare & Logic** | `CMPLT`, `CMPGT`, `CMPLE`, `CMPGE`, `CMPEQ`, `CMPNE`, `AND`, `OR`, `NOT Rd, Rs` |
| **Arrays** | `ALLOC_ARR arr, #size`, `LOAD_ARR Rd, arr, idx`, `STORE_ARR arr, idx, val` |
| **Branching** | `JMP lbl`, `JZ Rs, lbl`, `JNZ Rs, lbl` |
| **Functions** | `PARAM src`, `POP_PARAM var`, `CALL func_lbl, #argc [, Rd]`, `RET src` |
| **I/O & Control** | `IN var, #type`, `IN_ARR arr, idx, #type`, `OUT src`, `HALT` |

---

## 3. Register Allocation & Spilling

When all registers `R0..R(k-1)` are occupied and a new value needs a register:
1. `RegisterAllocator` selects the **least-recently-used** unpinned register `Rv` as a victim.
2. If `Rv` is **dirty** (modified since last `LOAD`/`STORE`), it emits `STORE var, Rv` to spill `Rv` safely to memory.
3. `Rv` is then reassigned to the new variable.
4. At basic-block boundaries (before jumps, `CALL`, and `LABEL`), all dirty registers are flushed to memory so every branch sees consistent state.
