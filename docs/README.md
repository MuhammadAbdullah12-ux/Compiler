# Documentation (`docs/`)

Holds design documents, formal specifications, diagrams, and daily study notes for the ClearBlock compiler:

- [language_spec.md](language_spec.md) — Finalized ClearBlock syntax, types, and semantic rules (Day 1)
- [tokens.md](tokens.md) — Token types, operator details, and lexical edge cases (Day 1)
- [grammar.md](grammar.md) — Final LL(1)-ready BNF grammar with left recursion removed (Day 2)
- [precedence_and_ambiguity.md](precedence_and_ambiguity.md) — 8-level precedence table and ambiguity resolution (Day 2)
- [derivations_and_chomsky.md](derivations_and_chomsky.md) — Leftmost derivations, parse trees, and Chomsky table (Day 2)
- [architecture.md](architecture.md) — 7-phase compiler architecture flowchart and module contracts (Day 2)
- [lexer_design.md](lexer_design.md) — Token regexes, DFA state diagrams, and sentinel buffering (Day 3)
- [ll1_and_precedence.md](ll1_and_precedence.md) — Hand-computed FIRST/FOLLOW, LL(1) table, and precedence matrix (Day 6)
- [lr_parsing.md](lr_parsing.md) — LR(0), SLR(1), CLR(1), and LALR(1) item sets and conflict resolution (Day 7)
- [sdd_sdt.md](sdd_sdt.md) — SDD/SDT rules and S-/L-attributed classification (Day 9)
- [annotated_tree.md](annotated_tree.md) — Annotated parse trees and AST-to-DAG comparison (Day 9)
- [optimizations.md](optimizations.md) — Before/after TAC examples for all Phase 6 optimizations (Day 12)
- [target_isa.md](target_isa.md) — Target register machine ISA, cost formula, and spilling rules (Day 13)
- `dayXX_notes.md` — Daily revision summaries ([Day 1](day01_notes.md), [Day 2](day02_notes.md), [Day 3](day03_notes.md), [Day 4](day04_notes.md), [Day 5](day05_notes.md), [Day 6](day06_notes.md), [Day 7](day07_notes.md), [Day 8](day08_notes.md), [Day 9](day09_notes.md), [Day 10](day10_notes.md), [Day 11](day11_notes.md), [Day 12](day12_notes.md), [Day 13](day13_notes.md)) and AI logs
