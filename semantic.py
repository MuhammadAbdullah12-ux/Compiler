"""
Phase 4 — Semantic Analyzer (`semantic.py`)

Role:
    Maintains scoped symbol tables and validates program meaning: declare-before-use,
    duplicate declarations, type compatibility (including `NUM` -> `DEC` widening),
    function signatures/returns, and array bounds/indexing rules.

Pipeline:
    Program AST -> Validated / Annotated AST + Symbol Tables
"""
