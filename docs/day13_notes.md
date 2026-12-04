# Day 13 Study & Viva Notes (Phase 7 — Codegen & Register VM)

## Key Concepts Learned
- **Target ISA (`docs/target_isa.md`):** Register-based instruction set (`LOAD`, `STORE`, `MOV`, `ADD`..`MOD`, `CMP*`, `AND`/`OR`/`NOT`, `JMP`/`JZ`/`JNZ`, `ALLOC_ARR`/`LOAD_ARR`/`STORE_ARR`, `PARAM`/`POP_PARAM`/`CALL`/`RET`, `IN`/`OUT`/`HALT`) with 4–8 registers (`R0`–`R7`).
- **Instruction Cost Model:** `1` per executable instruction + `1` per memory or constant operand (`ADD R0, R0, R1` costs `1`; `LOAD R0, total` costs `2`).
- **Register Allocation & Spilling:** `RegisterAllocator` tracks which variable is in each register (`reg_var`) and whether it is `dirty`. When out of registers, the least-recently-used unpinned register is spilled (`STORE var, Rv` if dirty) and reassigned.
- **Full Pipeline (`main.py`):** Compiles ClearBlock `.cb` source end-to-end through all 7 phases and executes it on `VirtualMachine` (`vm.py`).

## Viva Practice Check
1. **What happens when you run out of registers?**
   The allocator chooses a victim register (LRU among unpinned registers), emits `STORE var, R_victim` if the register is dirty (modified and not yet in memory), frees its descriptor, and reuses `R_victim` for the new operand.
2. **Why do we flush dirty registers before `JMP`, `JZ`, `CALL`, and `LABEL`?**
   So every basic block and function call starts with up-to-date values in memory and never reads stale data after taking a branch.

## AI Assistance Log (Day 13)
- Used AI assistant to document `docs/target_isa.md`, implement `codegen.py`, `vm.py`, and `main.py`, and write end-to-end tests in `tests/test_codegen_vm.py`.
