# ClearBlock Compiler

A complete 7-phase compiler and register-based virtual machine for the **ClearBlock** programming language, written in pure Python 3 (zero external libraries required).

---

## Quick Start

### Option 1: ClearBlock Studio (Browser IDE — Best for Live Demos)

Launch the interactive ClearBlock web playground (write code, supply `INPUT`, see live outputs or line/column errors, and inspect Tokens, AST, TAC, and Target Assembly):

```powershell
python studio.py
```

*(Opens `http://127.0.0.1:8000` in your browser automatically.)*

### Option 2: Command Line

Run the main ClearBlock test program end-to-end (prints `High` and `Correct`):

```powershell
python main.py tests/samples/01_main_test.cb
```

Show optimized TAC and target assembly with instruction cost:

```powershell
python main.py tests/samples/01_main_test.cb --show-tac --show-asm
```

Run the full automated test suite:

```powershell
python -m unittest discover -s tests -v
```

---

## Compilation Pipeline

| Phase | Module(s) | Responsibility |
| :---: | :--- | :--- |
| **1** | [docs/](docs/README.md) | Frozen spec, LL(1) BNF grammar, precedence, Chomsky table, architecture diagram |
| **2** | [lexer.py](lexer.py) | Sentinel two-buffer scanner, DFA tokenizer, lexical error reporting |
| **3** | [parser.py](parser.py), [ast_nodes.py](ast_nodes.py) | LL(1) recursive descent parser, AST, panic-mode error recovery |
| **3 (Theory)** | [parsing_demos.py](parsing_demos.py) | `FIRST`/`FOLLOW`, LL(1) table, operator precedence, LR(0)/SLR(1)/CLR(1)/LALR(1) |
| **4** | [semantic.py](semantic.py) | Scoped `SymbolTable`, `NUM -> DEC` widening, `+` overloading, SDD/SDT & `ExprDAG` |
| **5** | [tac.py](tac.py) | Linear Three-Address Code with labels and short-circuit `AND`/`OR`/`NOT` |
| **6** | [optimizer.py](optimizer.py) | Basic blocks, CFG, local folding/copy/CSE, global constants, liveness/DCE, LICM, strength reduction, peephole |
| **7** | [codegen.py](codegen.py), [vm.py](vm.py) | Register allocator (`R0`–`R7`) with LRU spilling, cost model, register VM |
| **Driver** | [main.py](main.py) | CLI entry point executing all 7 phases end-to-end |

---

## Phase-by-Phase CLI Commands

```powershell
# Phase 2: Lexer tokens
python lexer.py tests/samples/01_main_test.cb

# Phase 3: AST & panic-mode syntax recovery
python parser.py tests/samples/01_main_test.cb
python parser.py tests/invalid/syn_multi_errors.cb

# Phase 3 Theory: LL(1), Operator Precedence, and LR(0)/SLR(1)/CLR(1)/LALR(1)
python parsing_demos.py --ll1
python parsing_demos.py --prec "a + b * c"
python parsing_demos.py --lr

# Phase 4: Semantic check, type-annotated AST, and Expression DAG
python semantic.py tests/samples/01_main_test.cb
python semantic.py --annotate tests/samples/01_main_test.cb
python semantic.py --dag "a + a * (b - c) + (b - c) * d"

# Phase 5: Three-Address Code (TAC)
python tac.py tests/samples/01_main_test.cb

# Phase 6: CFG, local optimization, and before/after comparison
python optimizer.py --cfg tests/samples/01_main_test.cb
python optimizer.py --compare tests/samples/01_main_test.cb

# Phase 7: Target assembly & cost, plus VM execution
python codegen.py tests/samples/01_main_test.cb
python main.py tests/samples/01_main_test.cb --regs 4
```

---

## Documentation & Submission Artifacts

- **Project Report:** [docs/report.md](docs/report.md)
- **Language Spec & Grammar:** [docs/language_spec.md](docs/language_spec.md), [docs/tokens.md](docs/tokens.md), [docs/grammar.md](docs/grammar.md)
- **Optimizations & Target ISA:** [docs/optimizations.md](docs/optimizations.md), [docs/target_isa.md](docs/target_isa.md)
- **Mock Viva & Study Logs:** [docs/mock_viva.md](docs/mock_viva.md), [docs/README.md](docs/README.md)
- **Acknowledgements & Teacher Updates:** [docs/acknowledgements.md](docs/acknowledgements.md)
- **Test Programs:** Valid samples in [tests/samples/](tests/samples/README.md), error tests in [tests/invalid/](tests/invalid/README.md)
