# Test Suite (`tests/`)

Contains sample ClearBlock programs and one organized test module per compiler phase:

- `samples/` — 5 valid `.cb` programs exercising all ClearBlock constructs
- `invalid/` — Intentionally broken `.cb` programs for lexical, syntax, and semantic error checks
- `test_lexer.py` — Phase 2 lexer, sentinel buffer, and lexical error tests
- `test_parser.py` — Phase 3 AST, expression precedence, declarations, statements, and panic-mode recovery tests
- `test_parsing_demos.py` — Parsing theory tests (FIRST/FOLLOW, LL(1), operator precedence, LR(0)/SLR(1)/CLR(1)/LALR(1))
- `test_semantic.py` — Phase 4 scoped symbol tables, type rules, 8 invalid semantic checks, annotated AST, and DAG tests
- `test_tac.py` — Phase 5 TAC lowering and short-circuit boolean tests
- `test_optimizer.py` — Phase 6 CFG, local, global, loop, strength reduction, and peephole optimization tests
- `test_codegen_vm.py` — Phase 7 codegen, cost model, register spilling, VM execution, and CLI tests
