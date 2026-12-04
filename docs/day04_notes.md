# Day 4 Study & Viva Notes (AST & Recursive Descent Expressions/Declarations)

## Key Concepts Learned
- **Recursive Descent:** Each grammar rule maps to one parser method (`parse_expr`, `_parse_add`, `_parse_term`, `parse_declaration`).
- **How Precedence Appears in Functions:**
  Low-precedence methods call high-precedence methods:
  `parse_expr` (`OR`) → `_parse_and` (`AND`) → `_parse_not` (`NOT`) → `_parse_rel` (`relop`) → `_parse_add` (`+`, `-`) → `_parse_term` (`*`, `/`, `%`) → `_parse_unary` (`-`) → `_parse_primary` (literals, `id`, `a[i]`, `f(args)`, `(expr)`).
  For `a + b * c`, `_parse_add()` finishes `_parse_term()` on `b * c` before combining with `a + ...`, forcing `*` deeper in the AST.
- **Left Associativity Without Left Recursion:** `_parse_left_binary()` uses a `while` loop (`expr = BinaryOp(expr, op, right)`), avoiding infinite recursion while keeping `10 - 3 - 2` grouped as `(10 - 3) - 2`.
- **AST vs. Parse Tree:** `ast_nodes.py` keeps meaningful structure (`BinaryOp`, `VarDecl`, `ArrayDecl`) and drops punctuation (`;`, `(`, `)`) and `<add'>` helper nodes.

## Viva Practice Check
1. **Where in `parser.py` is `*` given higher precedence than `+`?**
   In `_parse_add()`, which calls `_parse_term()` for both operands. Because `_parse_term()` consumes all `*`, `/`, `%` operations before returning, multiplication binds tighter than addition.
2. **How do you prevent `a < b < c` from parsing?**
   `_parse_rel()` uses a single `if self._match(*_RELOP_TOKENS)` instead of a `while` loop, leaving the second `<` unconsumed and triggering a `ParseError`.

## AI Assistance Log (Day 4)
- Used AI assistant to design AST dataclasses and `format_ast()` in `ast_nodes.py`, implement expression/declaration recursive descent in `parser.py`, and write `tests/test_parser_day4.py`.
