# ClearBlock Compiler — Final Project Report

**Language:** ClearBlock (statically typed imperative language)  
**Implementation:** Python 3 (zero third-party runtime dependencies)  
**Target:** Custom 4–8 register virtual machine (`vm.py`)

---

## 1. Architecture & 7-Phase Pipeline

ClearBlock compiles `.cb` source files through seven hand-written phases, orchestrated end-to-end by [main.py](../main.py):

| Phase | Module(s) | Key Techniques Implemented | Docs & Artifacts |
| :---: | :--- | :--- | :--- |
| **1** | `docs/` | LL(1)-ready BNF (left-recursion removed, left-factored), 8-level precedence, ambiguity resolution (`ENDWHEN`, `DOWHILE`), Chomsky table | [language_spec.md](language_spec.md), [grammar.md](grammar.md), [architecture.md](architecture.md) |
| **2** | [lexer.py](../lexer.py) | Two-buffer `SentinelBuffer` with `EOF_SENTINEL`, DFA scanner, longest-match disambiguation, `KEYWORDS` table (33 keywords), line/col errors | [tokens.md](tokens.md), [lexer_design.md](lexer_design.md) |
| **3** | [parser.py](../parser.py), [ast_nodes.py](../ast_nodes.py), [parsing_demos.py](../parsing_demos.py) | LL(1) recursive descent + `_synchronize()` panic-mode recovery; `FIRST`/`FOLLOW`, LL(1) table, operator-precedence parser, LR(0)/SLR(1)/CLR(1)/LALR(1) | [ll1_and_precedence.md](ll1_and_precedence.md), [lr_parsing.md](lr_parsing.md) |
| **4** | [semantic.py](../semantic.py) | Scoped `SymbolTable` (push/pop per function), `NUM -> DEC` widening, `+` overloading, array/call/return validation, SDD/SDT & `ExprDAG` | [sdd_sdt.md](sdd_sdt.md), [annotated_tree.md](annotated_tree.md) |
| **5** | [tac.py](../tac.py) | Linear TAC lowering for all constructs (`FUNC`, arrays, `FOR`, `WHILE`, `DO-DOWHILE`, `WHEN`, `CHOOSE`, `INPUT`/`SHOW`), short-circuit `AND`/`OR`/`NOT` | [day10_notes.md](day10_notes.md) |
| **6** | [optimizer.py](../optimizer.py) | Leaders/CFG, local folding/copy/CSE, global constant propagation, liveness & DCE, dominator-based safe LICM, strength reduction, peephole | [optimizations.md](optimizations.md) |
| **7** | [codegen.py](../codegen.py), [vm.py](../vm.py) | Register allocator (`R0`–`R7`) with LRU spilling and block flushing, cost model (`1 + mem/const`), frame-based register VM | [target_isa.md](target_isa.md) |

---

## 2. Test Coverage Summary

### 2.1 Valid ClearBlock Programs (`tests/samples/`)
- [01_main_test.cb](../tests/samples/01_main_test.cb) — `FUNC square`, 0-indexed `NUM a[3]`, `FOR`, `WHEN ... OTHERWISE`, `CHOOSE ... OPTION ... DEFAULT`, `DO ... DOWHILE` → prints `High`, `Correct`
- [02_types_and_io.cb](../tests/samples/02_types_and_io.cb) — `NUM`, `DEC`, `CHAR`, `TEXT`, `FLAG`, `NUM -> DEC` widening, `TEXT + TEXT`, `INPUT`, `SHOW`
- [03_loops.cb](../tests/samples/03_loops.cb) — `FOR ... STEP`, `WHILE`, `DO ... DOWHILE` → prints `12`, `3`, `2`, `1`, `0`
- [04_conditionals.cb](../tests/samples/04_conditionals.cb) — Nested `WHEN`, `AND`/`OR`/`NOT`, `CHOOSE` → prints `Merit`, `Good`
- [05_functions_arrays.cb](../tests/samples/05_functions_arrays.cb) — Multiple functions, array element updates → prints `19`, `11.0`

### 2.2 Invalid Error-Detection Programs (`tests/invalid/`)
- **Lexical (`lex_*.cb`):** illegal `@`, bare `=`, unclosed `"..."`, unclosed `/* ...`
- **Syntax (`syn_*.cb`):** missing `;`, missing `ENDWHEN`, multi-error panic-mode recovery (`syn_multi_errors.cb` reporting 3 errors on lines 5, 7, 9)
- **Semantic (`sem_01..sem_08`):** undeclared variable, redeclared variable, `DEC -> NUM` narrowing, invalid operator operands, non-`FLAG` condition, wrong arg count, wrong `RETURN` type, out-of-bounds array index

---

## 3. Verification Commands

Run the full automated unit and CLI integration test suite, and inspect pipeline artifacts:

```powershell
python -m unittest discover -s tests -v
python main.py tests/samples/01_main_test.cb --show-tac --show-asm
python optimizer.py --compare tests/samples/01_main_test.cb
```
