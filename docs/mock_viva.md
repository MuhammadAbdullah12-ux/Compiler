# ClearBlock Mock Viva Q&A Pack (Day 14)

Use these crisp answers to explain your compiler without notes, along with exact file/function locations if asked to show code.

---

## 1. Core Viva Questions (From `ClearBlock_14_Day_Plan.md`)

1. **Why is `ENDWHEN` enough to solve the dangling else?**
   - In languages without an explicit block closer, `if A then if B then S1 else S2` has two parse trees because `else` could attach to either `if`.
   - In ClearBlock, every `WHEN` must end with `ENDWHEN`, so an `OTHERWISE` clause always belongs unambiguously to the innermost unclosed `WHEN`.
   - *Code:* `_parse_when()` in [parser.py](../parser.py) and `docs/precedence_and_ambiguity.md`.

2. **How does your lexer tell a keyword from an identifier?**
   - `_scan_identifier()` in [lexer.py](../lexer.py) scans a maximal `[A-Za-z_][A-Za-z0-9_]*` word first (longest match), then looks it up in the 33-entry `KEYWORDS` dictionary. If found, it emits the keyword token; otherwise `TokenType.ID` (so `WHILEX` is `ID`, not `WHILE` + `X`).

3. **Why can't recursive descent handle left recursion?**
   - A left-recursive rule like `<add> ::= <add> "+" <term>` causes `_parse_add()` to immediately call `_parse_add()` without consuming any token, causing infinite recursion until stack overflow.
   - We eliminate left recursion (`<add> ::= <term> <add'>`) and use an iterative `while` loop in `_parse_left_binary()` ([parser.py](../parser.py)) to keep left associativity (`(10 - 3) - 2`).

4. **How do CLR(1) and LALR(1) differ?**
   - CLR(1) keeps LR(1) states separate whenever their lookahead sets differ, producing large tables.
   - LALR(1) merges CLR(1) states that share identical LR(0) core items and unions their lookaheads (`_build_lr1_based_table(merge_cores=True)` in [parsing_demos.py](../parsing_demos.py)), shrinking the table down to LR(0)/SLR(1)'s state count while still resolving `S -> L = R`.

5. **What happens in the symbol table when a function is entered and left?**
   - When entering `FUNC` (`_check_func()` in [semantic.py](../semantic.py)), `enter_scope("func:<name>")` pushes a new child `Scope` linked to `global` and inserts parameters and local variables there.
   - When leaving `FUNC`, `exit_scope()` pops back to `global` so local names cannot leak into other functions or `BEGIN ... END`.

6. **When is it unsafe to move code out of a loop?**
   - When any operand is modified inside the loop, when the instruction has side effects (`CALL`, `SHOW`, `INPUT`, `ARRAY_STORE`) or can fault (divide-by-zero `/` or `%`), or when the destination variable is live-in at the loop header (so a 0-trip loop would see a overwritten value).
   - *Code:* `hoist_loop_invariants()` in [optimizer.py](../optimizer.py).

7. **What happens when you run out of registers?**
   - `RegisterAllocator._alloc_reg()` in [codegen.py](../codegen.py) picks the least-recently-used unpinned register (`victim`), spills it by emitting `STORE var, victim` if its `reg_dirty` flag is True, clears its descriptor, and assigns the register to the new value.

---

## 2. Quick File-by-File Code Map

- [lexer.py](../lexer.py): `SentinelBuffer` (two-buffer sentinels), `Lexer._scan_token`, `KEYWORDS`
- [ast_nodes.py](../ast_nodes.py): Dataclasses (`BinaryOp`, `VarDecl`, `WhenStmt`, `FuncDecl`, ...) and `format_ast`
- [parser.py](../parser.py): `Parser._parse_left_binary` (precedence/associativity), `_synchronize` (panic-mode recovery)
- [parsing_demos.py](../parsing_demos.py): `compute_first`, `compute_follow`, `build_ll1_table`, `operator_precedence_parse`, `build_lr0_table`..`build_lalr1_table`
- [semantic.py](../semantic.py): `SymbolTable`, `SemanticAnalyzer`, `is_assignable` (`NUM -> DEC`), `ExprDAG`
- [tac.py](../tac.py): `TACGenerator._gen_cond` (short-circuit `AND`/`OR`/`NOT`), `_gen_for`, `_gen_choose`
- [optimizer.py](../optimizer.py): `find_leaders`, `build_cfg`, `optimize_local_cfg`, `compute_liveness`, `eliminate_dead_code`, `global_constant_propagate`, `hoist_loop_invariants`, `strength_reduce_block`, `peephole_pass`
- [codegen.py](../codegen.py) & [vm.py](../vm.py): `TargetInstr.cost`, `RegisterAllocator`, `CodeGenerator`, `VirtualMachine.run`
