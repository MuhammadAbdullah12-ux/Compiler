"""
Phase 7 — Target Code Generator (`codegen.py`)

Role:
    Translates optimized TAC into ClearBlock's custom register-based target
    assembly instructions with register allocation and instruction cost tracking.

Pipeline:
    Optimized List[TACInstruction] -> List[TargetInstruction]
"""
