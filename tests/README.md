# Test Suite (`tests/`)

Contains sample ClearBlock programs and automated tests for every compiler phase:

- `samples/` — Valid `.cb` programs exercising all ClearBlock language constructs
- `invalid/` — Intentionally broken programs for lexical, syntax, and semantic error checks
- `test_lexer.py` — Unit tests for Phase 2 (`lexer.py`)
- `test_parser_day4.py` — Unit tests for AST nodes, expressions, and declarations (`ast_nodes.py`, `parser.py`)
- `test_parser.py` — Full parser & panic-mode recovery unit tests (`parser.py`)
- `test_parsing_demos_day6.py` — FIRST/FOLLOW, LL(1) table, and operator-precedence tests (`parsing_demos.py`)
- `test_parsing_demos_day7.py` — LR(0), SLR(1), CLR(1), and LALR(1) conflict & parse tests (`parsing_demos.py`)
- `test_semantic.py` — Scoped symbol table, type rules, and 8 invalid semantic tests (`semantic.py`)
- `test_dag_day9.py` — Expression DAG sharing and annotated AST tests (`semantic.py`)
- `test_tac.py` — Three-address code generation tests across all constructs (`tac.py`)
- `test_optimizer_day11.py` — Basic blocks, CFG, and local optimization tests (`optimizer.py`)
- `test_optimizer_day12.py` — Liveness, global constants, LICM, strength reduction, and peephole tests (`optimizer.py`)
- `test_codegen_vm.py` — End-to-end target codegen, spilling, cost model, and VM execution tests (`codegen.py`, `vm.py`, `main.py`)
- `test_end_to_end_cli.py` — Subprocess CLI smoke tests for all 7 phases and invalid error exit codes
