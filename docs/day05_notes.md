# Day 5 Study & Viva Notes (Full Parser & Panic-Mode Recovery)

## Key Concepts Learned
- **Complete Statement & Function Parsing:** `parser.py` now handles top-level `FUNC ... ENDFUNC` blocks before `BEGIN <name> ... END`, plus every ClearBlock statement (`Assign`, `ArrayAssign`, `CallStmt`, `WhenStmt`, `ChooseStmt`, `ForStmt`, `WhileStmt`, `DoWhileStmt`, `InputStmt`, `ShowStmt`, `ReturnStmt`).
- **Panic-Mode Error Recovery (`_synchronize`):** When a `ParseError` occurs inside a statement or function, `Parser` records the error `(line, col)`, skips tokens up to a synchronizing point (`;`, a block closer like `ENDWHEN`/`ENDFUNC`, or a safe statement starter), and resumes parsing without cascading fake errors.
- **Forward-Progress Guard:** `_parse_stmt_list()` checks `self.pos == start_pos` after synchronization so malformed tokens that also look like sync starters can never trigger an infinite loop.

## Viva Practice Check
1. **How does panic-mode error recovery work in your parser?**
   `_parse_stmt_list()` wraps each `_parse_stmt()` call in `try ... except ParseError`. On error, it appends the error to `self.errors` and calls `_synchronize(stop_tokens)` to skip tokens until `;`, a block-ending token, or the next statement starter.
2. **How do you distinguish `x := 1;`, `a[0] := 1;`, and `f(x);` when all three start with `ID`?**
   `_parse_id_stmt()` consumes `ID` once (left-factored) and checks whether the next token is `:=` (`Assign`), `[` (`ArrayAssign`), or `(` (`CallStmt`).

## AI Assistance Log (Day 5)
- Used AI assistant to extend `parser.py` with full statement/function/program parsing and `_synchronize()` panic-mode recovery, add `tests/invalid/syn_*.cb`, and write `tests/test_parser.py`.
