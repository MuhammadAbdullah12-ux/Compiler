"""
Parsing Theory Demos (`parsing_demos.py`)

Role:
    Educational and verification tools for ClearBlock's grammar theory (Days 6–7):
        - Day 6: `FIRST` / `FOLLOW` computation, LL(1) predictive table & trace,
          and an operator-precedence shift-reduce parser for arithmetic expressions.
        - Day 7: LR(0), SLR(1), CLR(1), and LALR(1) item sets and conflict demos.
"""

from __future__ import annotations

from dataclasses import dataclass

from ast_nodes import BinaryOp, Expr, Literal, VarRef, format_ast
from lexer import Token, TokenType, tokenize

EPSILON = "ε"
END_MARKER = "$"


# ---------------------------------------------------------------------------
# Grammar Representation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Grammar:
    """Context-free grammar mapping each non-terminal to its RHS alternatives."""

    start_symbol: str
    productions: dict[str, list[tuple[str, ...]]]

    @property
    def non_terminals(self) -> list[str]:
        return list(self.productions.keys())

    @property
    def terminals(self) -> list[str]:
        seen: list[str] = []
        nt_set = set(self.productions.keys())
        for alts in self.productions.values():
            for rhs in alts:
                for sym in rhs:
                    if sym != EPSILON and sym not in nt_set and sym not in seen:
                        seen.append(sym)
        return seen


# ClearBlock's LL(1)-ready expression grammar (matches docs/grammar.md).
CLEARBLOCK_EXPR_GRAMMAR = Grammar(
    start_symbol="Expr",
    productions={
        "Expr": [("And", "Expr'")],
        "Expr'": [("OR", "And", "Expr'"), (EPSILON,)],
        "And": [("Not", "And'")],
        "And'": [("AND", "Not", "And'"), (EPSILON,)],
        "Not": [("NOT", "Not"), ("Rel",)],
        "Rel": [("Add", "Rel'")],
        "Rel'": [("relop", "Add"), (EPSILON,)],
        "Add": [("Term", "Add'")],
        "Add'": [("+", "Term", "Add'"), ("-", "Term", "Add'"), (EPSILON,)],
        "Term": [("Unary", "Term'")],
        "Term'": [
            ("*", "Unary", "Term'"),
            ("/", "Unary", "Term'"),
            ("%", "Unary", "Term'"),
            (EPSILON,),
        ],
        "Unary": [("-", "Unary"), ("Primary",)],
        "Primary": [("id",), ("intlit",), ("(", "Expr", ")")],
    },
)


# ---------------------------------------------------------------------------
# Day 6a: FIRST, FOLLOW, & LL(1) Predictive Table
# ---------------------------------------------------------------------------


def first_of_sequence(
    sequence: tuple[str, ...],
    first_sets: dict[str, set[str]],
    non_terminals: set[str],
) -> set[str]:
    """Compute FIRST(X1 X2 ... Xk) for any RHS symbol tuple."""
    if not sequence or sequence == (EPSILON,):
        return {EPSILON}

    result: set[str] = set()
    for sym in sequence:
        if sym == EPSILON:
            continue
        if sym not in non_terminals:
            result.add(sym)
            return result
        sym_first = first_sets[sym]
        result.update(sym_first - {EPSILON})
        if EPSILON not in sym_first:
            return result

    result.add(EPSILON)
    return result


def compute_first(grammar: Grammar) -> dict[str, set[str]]:
    """Compute FIRST(A) for every non-terminal A using fixed-point iteration."""
    nt_set = set(grammar.non_terminals)
    first: dict[str, set[str]] = {nt: set() for nt in grammar.non_terminals}

    changed = True
    while changed:
        changed = False
        for nt, alts in grammar.productions.items():
            for rhs in alts:
                rhs_first = first_of_sequence(rhs, first, nt_set)
                before = len(first[nt])
                first[nt].update(rhs_first)
                if len(first[nt]) != before:
                    changed = True
    return first


def compute_follow(
    grammar: Grammar,
    first_sets: dict[str, set[str]] | None = None,
) -> dict[str, set[str]]:
    """Compute FOLLOW(A) for every non-terminal A using fixed-point iteration."""
    if first_sets is None:
        first_sets = compute_first(grammar)

    nt_set = set(grammar.non_terminals)
    follow: dict[str, set[str]] = {nt: set() for nt in grammar.non_terminals}
    follow[grammar.start_symbol].add(END_MARKER)

    changed = True
    while changed:
        changed = False
        for lhs, alts in grammar.productions.items():
            for rhs in alts:
                for idx, sym in enumerate(rhs):
                    if sym not in nt_set:
                        continue
                    trailer = rhs[idx + 1 :]
                    trailer_first = first_of_sequence(trailer, first_sets, nt_set)
                    before = len(follow[sym])
                    follow[sym].update(trailer_first - {EPSILON})
                    if EPSILON in trailer_first:
                        follow[sym].update(follow[lhs])
                    if len(follow[sym]) != before:
                        changed = True
    return follow


def build_ll1_table(
    grammar: Grammar,
) -> tuple[dict[tuple[str, str], list[tuple[str, ...]]], list[str]]:
    """
    Construct the LL(1) predictive parsing table.

    Returns:
        (table, conflicts) where `table[(nt, term)]` holds matching RHS rules,
        and `conflicts` lists any `(nt, term)` cell with multiple rules.
    """
    first = compute_first(grammar)
    follow = compute_follow(grammar, first)
    nt_set = set(grammar.non_terminals)

    table: dict[tuple[str, str], list[tuple[str, ...]]] = {}
    for nt, alts in grammar.productions.items():
        for rhs in alts:
            rhs_first = first_of_sequence(rhs, first, nt_set)
            for term in rhs_first - {EPSILON}:
                table.setdefault((nt, term), []).append(rhs)
            if EPSILON in rhs_first:
                for follow_sym in follow[nt]:
                    table.setdefault((nt, follow_sym), []).append(rhs)

    conflicts = [
        f"LL(1) conflict at ({nt}, {term}): {rules}"
        for (nt, term), rules in sorted(table.items())
        if len(rules) > 1
    ]
    return table, conflicts


def ll1_parse(grammar: Grammar, tokens: list[str]) -> list[tuple[str, str, str]]:
    """
    Run stack-based LL(1) predictive parsing on a token list.

    Returns a trace of `(stack_str, remaining_input_str, action)` steps.
    """
    table, conflicts = build_ll1_table(grammar)
    if conflicts:
        raise ValueError("Grammar is not LL(1):\n" + "\n".join(conflicts))

    stream = list(tokens)
    if not stream or stream[-1] != END_MARKER:
        stream.append(END_MARKER)

    stack: list[str] = [END_MARKER, grammar.start_symbol]
    nt_set = set(grammar.non_terminals)
    pos = 0
    trace: list[tuple[str, str, str]] = []

    while stack:
        top = stack[-1]
        lookahead = stream[pos]
        stack_str = " ".join(stack)
        input_str = " ".join(stream[pos:])

        if top == lookahead == END_MARKER:
            trace.append((stack_str, input_str, "ACCEPT"))
            return trace

        if top not in nt_set:
            if top == lookahead:
                stack.pop()
                pos += 1
                trace.append((stack_str, input_str, f"Match {lookahead}"))
            else:
                raise ValueError(f"Expected {top!r}, found {lookahead!r}")
            continue

        rules = table.get((top, lookahead))
        if not rules:
            raise ValueError(f"No LL(1) entry for ({top}, {lookahead!r})")

        rhs = rules[0]
        stack.pop()
        if rhs != (EPSILON,):
            for sym in reversed(rhs):
                stack.append(sym)
        rhs_text = " ".join(rhs)
        trace.append((stack_str, input_str, f"{top} -> {rhs_text}"))

    raise ValueError("Unexpected end of stack before accepting input")


# ---------------------------------------------------------------------------
# Day 6b: Operator-Precedence Parser for Arithmetic Expressions
# ---------------------------------------------------------------------------

_PREC_REL: dict[tuple[str, str], str] = {}


def _init_precedence_table() -> None:
    """Populate the operator-precedence relation matrix (`<·`, `·>`, `=`)."""
    ops_all = ("id", "+", "-", "*", "/", "%", "(", ")", "$")
    add_ops = ("+", "-")
    mul_ops = ("*", "/", "%")

    for top in ops_all:
        for inc in ops_all:
            rel = ""
            if top == "$":
                rel = "ACC" if inc == "$" else ("" if inc == ")" else "<·")
            elif top == "id":
                rel = "·>" if inc in (*add_ops, *mul_ops, ")", "$") else ""
            elif top == "(":
                rel = "=" if inc == ")" else ("" if inc == "$" else "<·")
            elif top == ")":
                rel = "·>" if inc in (*add_ops, *mul_ops, ")", "$") else ""
            elif top in add_ops:
                rel = "<·" if inc in ("id", "(", *mul_ops) else "·>"
            elif top in mul_ops:
                rel = "<·" if inc in ("id", "(") else "·>"
            if rel:
                _PREC_REL[(top, inc)] = rel


_init_precedence_table()


def _token_to_prec_symbol(tok: Token) -> str:
    if tok.type in (TokenType.ID, TokenType.INTLIT, TokenType.DECLIT):
        return "id"
    if tok.type == TokenType.EOF:
        return END_MARKER
    if tok.lexeme in ("+", "-", "*", "/", "%", "(", ")"):
        return tok.lexeme
    raise ValueError(
        f"Unsupported token {tok.lexeme!r} at line {tok.line}, col {tok.col} "
        "in operator-precedence parser"
    )


def _token_to_ast_leaf(tok: Token) -> Expr:
    if tok.type == TokenType.ID:
        return VarRef(tok.lexeme, tok.line, tok.col)
    if tok.type == TokenType.INTLIT:
        return Literal(tok.value, "NUM", tok.line, tok.col)
    if tok.type == TokenType.DECLIT:
        return Literal(tok.value, "DEC", tok.line, tok.col)
    raise ValueError(f"Expected operand token, got {tok.type.name}")


def operator_precedence_parse(source: str) -> tuple[Expr, list[tuple[str, str, str]]]:
    """
    Parse an arithmetic expression using an operator-precedence shift-reduce table.

    Supports `id`, integer/decimal literals, `+`, `-`, `*`, `/`, `%`, and `( )`.
    Returns `(ast_expr, trace)` where each trace item is `(stack, input, action)`.
    """
    tokens = tokenize(source)
    stack: list[str] = [END_MARKER]
    val_stack: list[Expr] = []
    pos = 0
    trace: list[tuple[str, str, str]] = []

    def top_terminal() -> str:
        for sym in reversed(stack):
            if sym != "E":
                return sym
        return END_MARKER

    while True:
        tok = tokens[pos]
        inc = _token_to_prec_symbol(tok)
        top_t = top_terminal()
        rel = _PREC_REL.get((top_t, inc))
        stack_str = " ".join(stack)
        input_str = " ".join(t.lexeme or "$" for t in tokens[pos:])

        if rel is None:
            raise ValueError(
                f"Operator-precedence error near {tok.lexeme or '$'!r} "
                f"(top terminal {top_t!r}, line {tok.line}, col {tok.col})"
            )

        if rel == "ACC":
            if stack != [END_MARKER, "E"] or len(val_stack) != 1:
                raise ValueError("Invalid expression structure at end of input")
            trace.append((stack_str, input_str, "ACCEPT"))
            return val_stack[0], trace

        if rel == "<·":
            stack.append(inc)
            if inc == "id":
                val_stack.append(_token_to_ast_leaf(tok))
            pos += 1
            trace.append((stack_str, input_str, f"Shift {tok.lexeme}"))
            continue

        if rel == "=":
            # Must be matching '(' ... ')' around a parsed E.
            if len(stack) < 2 or stack[-2:] != ["(", "E"]:
                raise ValueError("Empty or malformed parentheses '()'")
            stack.pop()  # 'E'
            stack.pop()  # '('
            stack.append("E")
            pos += 1
            trace.append((stack_str, input_str, "Match '( E )' -> E"))
            continue

        # rel == "·>" -> reduce handle on top of stack
        if stack[-1] == "id":
            stack[-1] = "E"
            trace.append((stack_str, input_str, "Reduce id -> E"))
        elif len(stack) >= 3 and stack[-3] == "E" and stack[-1] == "E":
            op_sym = stack[-2]
            stack[-3:] = ["E"]
            right = val_stack.pop()
            left = val_stack.pop()
            val_stack.append(BinaryOp(left, op_sym, right))
            trace.append((stack_str, input_str, f"Reduce E {op_sym} E -> E"))
        else:
            raise ValueError(f"Cannot reduce stack {stack!r}")


# ---------------------------------------------------------------------------
# Day 7: Bottom-Up Parsing — LR(0), SLR(1), CLR(1), & LALR(1)
# ---------------------------------------------------------------------------

# Practice grammar 1: shows an LR(0) shift-reduce conflict resolved by SLR(1).
LR_ARITH_GRAMMAR = Grammar(
    start_symbol="E",
    productions={
        "E": [("E", "+", "T"), ("T",)],
        "T": [("T", "*", "F"), ("F",)],
        "F": [("(", "E", ")"), ("id",)],
    },
)

# Practice grammar 2: shows an SLR(1) shift-reduce conflict resolved by CLR(1)/LALR(1).
LR_ASSIGN_GRAMMAR = Grammar(
    start_symbol="S",
    productions={
        "S": [("L", "=", "R"), ("R",)],
        "L": [("*", "R"), ("id",)],
        "R": [("L",)],
    },
)


@dataclass(frozen=True)
class LR0Item:
    """LR(0) item `lhs -> rhs[:dot] • rhs[dot:]`."""

    lhs: str
    rhs: tuple[str, ...]
    dot: int = 0

    @property
    def next_symbol(self) -> str | None:
        return self.rhs[self.dot] if self.dot < len(self.rhs) else None

    def advance(self) -> LR0Item:
        return LR0Item(self.lhs, self.rhs, self.dot + 1)

    def __str__(self) -> str:
        parts = list(self.rhs)
        parts.insert(self.dot, "•")
        return f"{self.lhs} -> {' '.join(parts)}"


@dataclass(frozen=True)
class LR1Item:
    """LR(1) item `[lhs -> rhs[:dot] • rhs[dot:], lookahead]`."""

    lhs: str
    rhs: tuple[str, ...]
    dot: int
    lookahead: str

    @property
    def next_symbol(self) -> str | None:
        return self.rhs[self.dot] if self.dot < len(self.rhs) else None

    def core(self) -> LR0Item:
        return LR0Item(self.lhs, self.rhs, self.dot)

    def advance(self) -> LR1Item:
        return LR1Item(self.lhs, self.rhs, self.dot + 1, self.lookahead)

    def __str__(self) -> str:
        return f"[{self.core()}, {self.lookahead}]"


@dataclass
class LRTable:
    """ACTION / GOTO tables and conflict list for an LR parser variant."""

    method: str
    aug_start: str
    states: list[frozenset]
    action: dict[tuple[int, str], list[str]]
    goto: dict[tuple[int, str], int]
    conflicts: list[str]


def _augment_grammar(grammar: Grammar) -> tuple[str, Grammar]:
    """Add an augmented start production `S' -> S` and normalize ε RHS to ()."""
    aug_start = f"{grammar.start_symbol}'"
    while aug_start in grammar.productions:
        aug_start += "'"

    prods: dict[str, list[tuple[str, ...]]] = {aug_start: [(grammar.start_symbol,)]}
    for lhs, alts in grammar.productions.items():
        prods[lhs] = [() if rhs == (EPSILON,) else rhs for rhs in alts]
    return aug_start, Grammar(aug_start, prods)


def closure_lr0(items: list[LR0Item] | set[LR0Item], aug: Grammar) -> frozenset[LR0Item]:
    """Compute LR(0) closure by expanding non-terminals immediately after `•`."""
    nt_set = set(aug.non_terminals)
    result = set(items)
    worklist = list(items)

    while worklist:
        item = worklist.pop()
        nxt = item.next_symbol
        if nxt is not None and nxt in nt_set:
            for rhs in aug.productions[nxt]:
                cand = LR0Item(nxt, rhs, 0)
                if cand not in result:
                    result.add(cand)
                    worklist.append(cand)
    return frozenset(result)


def closure_lr1(
    items: list[LR1Item] | set[LR1Item],
    aug: Grammar,
    first_sets: dict[str, set[str]],
) -> frozenset[LR1Item]:
    """Compute LR(1) closure propagating exact 1-token lookaheads."""
    nt_set = set(aug.non_terminals)
    result = set(items)
    worklist = list(items)

    while worklist:
        item = worklist.pop()
        nxt = item.next_symbol
        if nxt is not None and nxt in nt_set:
            beta_a = item.rhs[item.dot + 1 :] + (item.lookahead,)
            lookaheads = first_of_sequence(beta_a, first_sets, nt_set) - {EPSILON}
            for rhs in aug.productions[nxt]:
                for la in lookaheads:
                    cand = LR1Item(nxt, rhs, 0, la)
                    if cand not in result:
                        result.add(cand)
                        worklist.append(cand)
    return frozenset(result)


def _build_automaton(initial_state: frozenset, closure_fn) -> tuple[list[frozenset], dict[tuple[int, str], int]]:
    """Canonical collection BFS shared by LR(0) and CLR(1) automata."""
    states: list[frozenset] = [initial_state]
    state_idx: dict[frozenset, int] = {initial_state: 0}
    transitions: dict[tuple[int, str], int] = {}

    i = 0
    while i < len(states):
        grouped: dict[str, list] = {}
        for item in states[i]:
            nxt = item.next_symbol
            if nxt is not None:
                grouped.setdefault(nxt, []).append(item.advance())

        for sym, seed_items in grouped.items():
            target = closure_fn(seed_items)
            if target not in state_idx:
                state_idx[target] = len(states)
                states.append(target)
            transitions[(i, sym)] = state_idx[target]
        i += 1
    return states, transitions


def _record_action(action: dict[tuple[int, str], list[str]], state: int, sym: str, act: str) -> None:
    bucket = action.setdefault((state, sym), [])
    if act not in bucket:
        bucket.append(act)


def _collect_lr_conflicts(method: str, action: dict[tuple[int, str], list[str]]) -> list[str]:
    return [
        f"{method} conflict at state {state} on {sym!r}: {' | '.join(acts)}"
        for (state, sym), acts in sorted(action.items())
        if len(acts) > 1
    ]


def _build_lr0_based_table(grammar: Grammar, use_follow: bool) -> LRTable:
    aug_start, aug = _augment_grammar(grammar)
    method = "SLR(1)" if use_follow else "LR(0)"
    start_item = LR0Item(aug_start, (grammar.start_symbol,), 0)
    states, transitions = _build_automaton(
        closure_lr0([start_item], aug),
        lambda items: closure_lr0(items, aug),
    )

    nt_set = set(aug.non_terminals)
    terminals = aug.terminals + [END_MARKER]
    follow = compute_follow(aug) if use_follow else {}

    action: dict[tuple[int, str], list[str]] = {}
    goto: dict[tuple[int, str], int] = {}

    for (src, sym), dst in transitions.items():
        if sym in nt_set:
            goto[(src, sym)] = dst
        else:
            _record_action(action, src, sym, f"shift {dst}")

    for idx, state in enumerate(states):
        for item in state:
            if item.next_symbol is not None:
                continue
            if item.lhs == aug_start:
                _record_action(action, idx, END_MARKER, "accept")
                continue
            rhs_text = " ".join(item.rhs) if item.rhs else EPSILON
            act = f"reduce {item.lhs} -> {rhs_text}"
            targets = sorted(follow[item.lhs]) if use_follow else terminals
            for term in targets:
                _record_action(action, idx, term, act)

    return LRTable(method, aug_start, states, action, goto, _collect_lr_conflicts(method, action))


def build_lr0_table(grammar: Grammar) -> LRTable:
    """Construct the LR(0) parsing table (reduces on all terminals)."""
    return _build_lr0_based_table(grammar, use_follow=False)


def build_slr1_table(grammar: Grammar) -> LRTable:
    """Construct the SLR(1) parsing table (reduces only on FOLLOW(LHS))."""
    return _build_lr0_based_table(grammar, use_follow=True)


def _build_lr1_based_table(grammar: Grammar, merge_cores: bool) -> LRTable:
    aug_start, aug = _augment_grammar(grammar)
    method = "LALR(1)" if merge_cores else "CLR(1)"
    first_sets = compute_first(aug)
    start_item = LR1Item(aug_start, (grammar.start_symbol,), 0, END_MARKER)

    states, transitions = _build_automaton(
        closure_lr1([start_item], aug, first_sets),
        lambda items: closure_lr1(items, aug, first_sets),
    )

    if merge_cores:
        core_to_new: dict[frozenset[LR0Item], int] = {}
        old_to_new: dict[int, int] = {}
        merged_sets: list[set[LR1Item]] = []
        for old_idx, st in enumerate(states):
            core_key = frozenset(it.core() for it in st)
            if core_key not in core_to_new:
                core_to_new[core_key] = len(merged_sets)
                merged_sets.append(set())
            new_idx = core_to_new[core_key]
            old_to_new[old_idx] = new_idx
            merged_sets[new_idx].update(st)
        states = [frozenset(s) for s in merged_sets]
        transitions = {(old_to_new[src], sym): old_to_new[dst] for (src, sym), dst in transitions.items()}

    nt_set = set(aug.non_terminals)
    action: dict[tuple[int, str], list[str]] = {}
    goto: dict[tuple[int, str], int] = {}

    for (src, sym), dst in transitions.items():
        if sym in nt_set:
            goto[(src, sym)] = dst
        else:
            _record_action(action, src, sym, f"shift {dst}")

    for idx, state in enumerate(states):
        for item in state:
            if item.next_symbol is not None:
                continue
            if item.lhs == aug_start and item.lookahead == END_MARKER:
                _record_action(action, idx, END_MARKER, "accept")
                continue
            rhs_text = " ".join(item.rhs) if item.rhs else EPSILON
            _record_action(action, idx, item.lookahead, f"reduce {item.lhs} -> {rhs_text}")

    return LRTable(method, aug_start, states, action, goto, _collect_lr_conflicts(method, action))


def build_clr1_table(grammar: Grammar) -> LRTable:
    """Construct the Canonical LR(1) parsing table."""
    return _build_lr1_based_table(grammar, merge_cores=False)


def build_lalr1_table(grammar: Grammar) -> LRTable:
    """Construct the LALR(1) parsing table by merging CLR(1) states with identical cores."""
    return _build_lr1_based_table(grammar, merge_cores=True)


def lr_parse(table: LRTable, tokens: list[str]) -> list[tuple[str, str, str]]:
    """Run shift-reduce parsing using a conflict-free LR table and return trace steps."""
    if table.conflicts:
        raise ValueError(f"Cannot parse with {table.method} conflicts:\n" + "\n".join(table.conflicts))

    stream = list(tokens)
    if not stream or stream[-1] != END_MARKER:
        stream.append(END_MARKER)

    state_stack: list[int] = [0]
    sym_stack: list[str] = []
    pos = 0
    trace: list[tuple[str, str, str]] = []

    while True:
        state = state_stack[-1]
        lookahead = stream[pos]
        acts = table.action.get((state, lookahead))
        stack_str = " ".join(str(s) for s in state_stack)
        input_str = " ".join(stream[pos:])

        if not acts:
            raise ValueError(f"{table.method} syntax error in state {state} on {lookahead!r}")

        act = acts[0]
        trace.append((stack_str, input_str, act))

        if act == "accept":
            return trace
        if act.startswith("shift "):
            next_state = int(act.split()[1])
            sym_stack.append(lookahead)
            state_stack.append(next_state)
            pos += 1
        elif act.startswith("reduce "):
            prod = act[len("reduce ") :]
            lhs, rhs_str = prod.split(" -> ", 1)
            pop_count = 0 if rhs_str == EPSILON else len(rhs_str.split())
            for _ in range(pop_count):
                sym_stack.pop()
                state_stack.pop()
            sym_stack.append(lhs)
            next_state = table.goto.get((state_stack[-1], lhs))
            if next_state is None:
                raise ValueError(f"Missing GOTO({state_stack[-1]}, {lhs})")
            state_stack.append(next_state)


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------


def _print_ll1_report() -> None:
    first = compute_first(CLEARBLOCK_EXPR_GRAMMAR)
    follow = compute_follow(CLEARBLOCK_EXPR_GRAMMAR, first)
    _, conflicts = build_ll1_table(CLEARBLOCK_EXPR_GRAMMAR)

    print("=== FIRST Sets (ClearBlock Expression Grammar) ===")
    for nt in CLEARBLOCK_EXPR_GRAMMAR.non_terminals:
        print(f"  FIRST({nt:<7}) = {{ {', '.join(sorted(first[nt]))} }}")

    print("\n=== FOLLOW Sets ===")
    for nt in CLEARBLOCK_EXPR_GRAMMAR.non_terminals:
        print(f"  FOLLOW({nt:<7}) = {{ {', '.join(sorted(follow[nt]))} }}")

    print(f"\nLL(1) Conflicts: {len(conflicts)}")
    print("\n=== LL(1) Trace for: id + id * id ===")
    for stk, inp, act in ll1_parse(CLEARBLOCK_EXPR_GRAMMAR, ["id", "+", "id", "*", "id"]):
        print(f"  {stk:<32} | {inp:<18} | {act}")


def _print_precedence_report(expr_text: str) -> None:
    ast_expr, trace = operator_precedence_parse(expr_text)
    print(f"=== Operator-Precedence Trace for: {expr_text} ===")
    for stk, inp, act in trace:
        print(f"  {stk:<20} | {inp:<18} | {act}")
    print("\n=== Resulting AST ===")
    print(format_ast(ast_expr))


def _print_lr_report() -> None:
    print("=== Grammar 1 (E -> E+T | T, T -> T*F | F, F -> (E) | id) ===")
    for builder in (build_lr0_table, build_slr1_table):
        tbl = builder(LR_ARITH_GRAMMAR)
        print(f"  {tbl.method:<7}: states={len(tbl.states)}, conflicts={len(tbl.conflicts)}")
        for c in tbl.conflicts:
            print(f"    - {c}")

    print("\n=== Grammar 2 (S -> L=R | R, L -> *R | id, R -> L) ===")
    for builder in (build_slr1_table, build_clr1_table, build_lalr1_table):
        tbl = builder(LR_ASSIGN_GRAMMAR)
        print(f"  {tbl.method:<7}: states={len(tbl.states)}, conflicts={len(tbl.conflicts)}")
        for c in tbl.conflicts:
            print(f"    - {c}")

    lalr = build_lalr1_table(LR_ASSIGN_GRAMMAR)
    print("\n=== LALR(1) Trace for: * id = id ===")
    for stk, inp, act in lr_parse(lalr, ["*", "id", "=", "id"]):
        print(f"  {stk:<16} | {inp:<16} | {act}")


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = sys.argv[1:]
    if not args or args[0] == "--ll1":
        _print_ll1_report()
    elif args[0] == "--prec" and len(args) == 2:
        _print_precedence_report(args[1])
    elif args[0] == "--lr":
        _print_lr_report()
    else:
        print("Usage:")
        print("  python parsing_demos.py --ll1")
        print('  python parsing_demos.py --prec "a + b * c"')
        print("  python parsing_demos.py --lr")
        sys.exit(1)
