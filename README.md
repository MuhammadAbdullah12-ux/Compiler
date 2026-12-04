# ClearBlock Compiler

A 7-phase compiler and register-based virtual machine for the **ClearBlock** programming language, written in Python 3.

## Compilation Pipeline

| Phase | Module(s) | Responsibility |
| :--- | :--- | :--- |
| 1 & 2 | [lexer.py](lexer.py) | Tokenizes `.cb` source files and reports lexical errors |
| 2 & 3 | [parser.py](parser.py), [ast_nodes.py](ast_nodes.py) | Recursive descent parser, AST construction, panic-mode recovery |
| 3 (Theory) | [parsing_demos.py](parsing_demos.py) | FIRST/FOLLOW sets, LL(1) table, LR(0)/SLR(1)/LALR(1) demos |
| 4 | [semantic.py](semantic.py) | Scoped symbol table, declare-before-use, type & signature checks |
| 5 | [tac.py](tac.py) | Lowers AST to Three-Address Code (TAC) with labels & short-circuiting |
| 6 | [optimizer.py](optimizer.py) | Basic blocks, CFG, local & global optimizations, peephole pass |
| 7 | [codegen.py](codegen.py), [vm.py](vm.py) | Target register-machine code generation and VM execution |
| Driver | [main.py](main.py) | CLI entry point running all phases end-to-end |

## Repository Layout

- `docs/` — Frozen [language_spec.md](docs/language_spec.md), [tokens.md](docs/tokens.md), grammar/diagram notes, and daily study logs
- `tests/` — Valid sample programs (`tests/samples/`) and invalid test cases (`tests/invalid/`)
- Root `.py` modules — Compiler phase implementations (built step-by-step across the 14-day schedule)

## Status

- **Day 1 Complete (Docs & Samples):** Repository initialized, ClearBlock language frozen, token contract documented, and 5 valid `.cb` sample programs added.
- **Day 2 Complete (Phase 1 — Grammar & Architecture):** Left-recursion-free BNF grammar, precedence/ambiguity rules, derivations & parse trees, Chomsky table, and 7-phase architecture diagram added in `docs/`.
- **Day 3 Complete (Phase 2 — Lexical Analyzer):** Implemented two-buffer sentinel scanner and DFA lexer in [lexer.py](lexer.py), regex/DFA docs, invalid lexical samples, and `tests/test_lexer.py`.
- **Day 4 Complete (Phase 3a — AST & Expressions/Declarations):** Defined AST dataclasses and `format_ast()` in [ast_nodes.py](ast_nodes.py), implemented 8-level precedence expressions and scalar/array declarations in [parser.py](parser.py), and added `tests/test_parser_day4.py`.
- **Day 5 Complete (Phase 3b — Full Parser & Error Recovery):** Added statement, array, control-flow, function, and program parsing with panic-mode recovery in [parser.py](parser.py), invalid syntax samples, and `tests/test_parser.py`.
- **Day 6 Complete (Parsing Theory — LL(1) & Operator Precedence):** Implemented `FIRST`/`FOLLOW`, LL(1) predictive table + simulator, and operator-precedence parser in [parsing_demos.py](parsing_demos.py), documented in `docs/ll1_and_precedence.md`.
- **Day 7 Complete (Phase 3 Theory — Bottom-Up LR Parsers):** Added LR(0), SLR(1), CLR(1), and LALR(1) item-set builders, conflict demos, and shift-reduce tracer in [parsing_demos.py](parsing_demos.py), documented in `docs/lr_parsing.md`.
- **Day 8 Complete (Phase 4 — Semantic Analyzer):** Implemented scoped symbol tables, `NUM -> DEC` widening, `+` overloading, array/function/return checks in [semantic.py](semantic.py), 8 bad semantic `.cb` samples, and `tests/test_semantic.py`.
- **Day 9 Complete (Phase 4 Theory — SDD/SDT & DAGs):** Documented SDD/SDT and annotated trees (`docs/sdd_sdt.md`, `docs/annotated_tree.md`), added `ExprDAG` and `format_annotated_ast()` to [semantic.py](semantic.py), and added `tests/test_dag_day9.py`.
- **Day 10 Complete (Phase 5 — Three-Address Code):** Implemented full TAC lowering (short-circuit logic, arrays, functions, loops, `WHEN`, `CHOOSE`, I/O) in [tac.py](tac.py) and added `tests/test_tac.py`.
- **Day 11 Complete (Phase 6a — Basic Blocks, CFG & Local Optimization):** Implemented leader detection, CFG construction, constant folding/propagation, copy propagation, and local DAG CSE in [optimizer.py](optimizer.py), plus `tests/test_optimizer_day11.py`.
- **Day 12 Complete (Phase 6b — Global, Loop & Peephole Optimization):** Added liveness/DCE, global constant propagation, dominator-based LICM, strength reduction, and peephole cleanup in [optimizer.py](optimizer.py), before/after guide in `docs/optimizations.md`, and `tests/test_optimizer_day12.py`.
- **Day 13 Complete (Phase 7 — Codegen, VM & Full Pipeline):** Implemented register allocation with spilling and cost model in [codegen.py](codegen.py), register VM in [vm.py](vm.py), end-to-end driver in [main.py](main.py), and `tests/test_codegen_vm.py`.

## Acknowledgements

All outside tools, libraries, and AI assistance used during development are logged daily in `docs/dayXX_notes.md` for transparency and viva review.
