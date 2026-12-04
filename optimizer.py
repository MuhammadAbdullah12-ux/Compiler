"""
Phase 6 — Intermediate Code Optimizer (`optimizer.py`)

Role:
    Partitions TAC into basic blocks and a Control Flow Graph (CFG), then applies
    local and global optimizations (constant folding/propagation, copy propagation,
    CSE, dead-code elimination, loop-invariant motion, strength reduction, peephole).

Pipeline:
    List[TACInstruction] -> Optimized List[TACInstruction]
"""
