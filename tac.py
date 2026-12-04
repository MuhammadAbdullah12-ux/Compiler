"""
Phase 5 — Three-Address Code Generator (`tac.py`)

Role:
    Lowers the validated AST into linear Three-Address Code (TAC) instructions
    using temporaries, labels, conditional jumps, and short-circuit boolean logic.

Pipeline:
    Validated AST -> List[TACInstruction]
"""
