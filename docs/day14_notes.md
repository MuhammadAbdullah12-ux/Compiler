# Day 14 Study & Viva Notes (Final Review & Submission Check)

## Key Takeaways
- Verified the complete 7-phase ClearBlock compiler end-to-end from `.cb` source files through `vm.py` execution.
- Consolidated documentation into `docs/report.md`, `docs/acknowledgements.md`, `docs/mock_viva.md`, and the upgraded root `README.md`.
- Added subprocess CLI integration tests (`tests/test_end_to_end_cli.py`) exercising every module CLI and invalid-program diagnostics.

## Submission Checklist Review
- [x] Language specification and BNF grammar (`docs/language_spec.md`, `docs/grammar.md`)
- [x] Source code for all seven phases (`lexer.py`, `ast_nodes.py`, `parser.py`, `semantic.py`, `tac.py`, `optimizer.py`, `codegen.py`, `vm.py`, `main.py`)
- [x] Parsing tables, SDD/SDT and diagrams (`parsing_demos.py`, `docs/ll1_and_precedence.md`, `docs/lr_parsing.md`, `docs/sdd_sdt.md`, `docs/annotated_tree.md`, `docs/architecture.md`, `docs/lexer_design.md`)
- [x] Original and optimized TAC, with each improvement explained (`docs/optimizations.md`, `optimizer.py --compare`)
- [x] Test programs, both valid and invalid, with outputs (`tests/samples/`, `tests/invalid/`, `tests/test_*.py`)
- [x] README with run instructions (`README.md`)
- [x] Acknowledgement of AI tools, libraries and outside code (`docs/acknowledgements.md`)
- [x] Written record of the teacher's changes (`docs/acknowledgements.md`)

## AI Assistance Log (Day 14)
- Used AI assistant to assemble `docs/report.md`, `docs/acknowledgements.md`, `docs/mock_viva.md`, `README.md`, and `tests/test_end_to_end_cli.py`.
