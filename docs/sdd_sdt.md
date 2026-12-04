# ClearBlock SDD & SDT Rules (Phase 4)

This document defines the Syntax-Directed Definition (SDD), Syntax-Directed Translation (SDT), and S-/L-attributed classification for ClearBlock.

---

## 1. SDD for ClearBlock Expressions & Declarations

### 1.1 Bottom-Up Type & AST Synthesis (S-Attributed Subset)

| Production | Semantic Rules | Attribute Kind |
| :--- | :--- | :--- |
| `<primary> -> intlit` | `<primary>.type := NUM`<br>`<primary>.node := Literal(intlit.val, NUM)` | Synthesized (`↑`) |
| `<primary> -> declit` | `<primary>.type := DEC`<br>`<primary>.node := Literal(declit.val, DEC)` | Synthesized (`↑`) |
| `<primary> -> id` | `<primary>.type := lookup(id.lexeme).type`<br>`<primary>.node := VarRef(id.lexeme)` | Synthesized (`↑`) |
| `<unary> -> "-" <unary_1>` | `check <unary_1>.type in {NUM, DEC}`<br>`<unary>.type := <unary_1>.type` | Synthesized (`↑`) |
| `<term> -> <term_1> "*" <unary>` | `<term>.type := widen(<term_1>.type, <unary>.type)` | Synthesized (`↑`) |
| `<add> -> <add_1> "+" <term>` | `if both TEXT: <add>.type := TEXT`<br>`else: <add>.type := widen(<add_1>.type, <term>.type)` | Synthesized (`↑`) |
| `<rel> -> <add_1> relop <add_2>` | `check comparable(<add_1>.type, <add_2>.type)`<br>`<rel>.type := FLAG` | Synthesized (`↑`) |

### 1.2 Top-Down / Left-to-Right Rules (L-Attributed for LL Grammar)

When left recursion is removed (`<add> -> <term> <add'>`), an **inherited** attribute `.inh` carries the left operand across to `<add'>`, and `.syn` returns the folded result:

| Production | Semantic Rules |
| :--- | :--- |
| `<add> -> <term> <add'>` | `<add'>.inh := <term>.node` *(inherited `↓` from left sibling)*<br>`<add>.node := <add'>.syn` *(synthesized `↑`)* |
| `<add'> -> "+" <term> <add'_1>` | `<add'_1>.inh := BinaryOp(<add'>.inh, "+", <term>.node)`<br>`<add'>.syn := <add'_1>.syn` |
| `<add'> -> "-" <term> <add'_1>` | `<add'_1>.inh := BinaryOp(<add'>.inh, "-", <term>.node)`<br>`<add'>.syn := <add'_1>.syn` |
| `<add'> -> ε` | `<add'>.syn := <add'>.inh` |
| `<decl> -> <type> id <decltail> ";"` | `<decltail>.inh_type := <type>.val` *(inherited `↓`)*<br>`define(id.lexeme, <decltail>.inh_type)` |

---

## 2. SDT (Embedded Actions in LL Parser)

```bnf
<add>  -> <term> { left = term.node; }
          <add'>(left) { add.node = add'.syn; }

<add'>(inh) -> "+" <term> { next_val = BinaryOp(inh, "+", term.node); }
               <add'>(next_val) { add'.syn = add'_1.syn; }
             | "-" <term> { next_val = BinaryOp(inh, "-", term.node); }
               <add'>(next_val) { add'.syn = add'_1.syn; }
             | ε { add'.syn = inh; }
```

This matches the `while` loop in `parser.py._parse_left_binary()`.

---

## 3. S-Attributed vs. L-Attributed Classification

| Attribute / Rule | Kind | S-Attributed? | L-Attributed? | Reason |
| :--- | :---: | :---: | :---: | :--- |
| `expr.type`, `expr.val`, `expr.dag_id` | Synthesized (`↑`) | Yes | Yes | Depends only on children |
| `<add'>.inh` (left operand) | Inherited (`↓ →`) | No | **Yes** | Depends only on left sibling `<term>` and parent |
| `<decltail>.inh_type` | Inherited (`↓ →`) | No | **Yes** | Depends only on left sibling `<type>` |
| `stmt.expected_return_type` | Inherited (`↓`) | No | **Yes** | Passed down from enclosing `FUNC` |
