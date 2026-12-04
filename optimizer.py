"""
Phase 6 — Intermediate Code Optimizer (`optimizer.py`)

Role:
    Transforms Three-Address Code (`TACProgram`) into faster, cleaner TAC while
    preserving exact program behavior.

    Day 11 implements:
        - Leader detection & Basic Block construction
        - Control Flow Graph (CFG) builder with successors/predecessors
        - Local constant folding & constant propagation
        - Local copy propagation
        - Local DAG-based Common Subexpression Elimination (CSE)

    Day 12 adds:
        - Liveness analysis & dead-code elimination
        - Loop-invariant code motion & strength reduction
        - Global constant propagation & peephole optimization

Pipeline:
    TACProgram -> Optimized TACProgram
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from tac import (
    TACInstr,
    TACProgram,
    format_literal_operand,
    generate_tac_from_source,
    parse_literal_operand,
)

BINARY_OPS: frozenset[str] = frozenset(
    {"+", "-", "*", "/", "%", "<", ">", "<=", ">=", "==", "!=", "AND", "OR"}
)
PURE_EXPR_OPS: frozenset[str] = BINARY_OPS | frozenset({"NEG", "NOT"})


# ---------------------------------------------------------------------------
# Basic Blocks & Control Flow Graph (CFG)
# ---------------------------------------------------------------------------


@dataclass
class BasicBlock:
    """Straight-line sequence of TAC instructions with single entry and exit."""

    block_id: int
    label: str
    instructions: list[TACInstr]
    successors: list[int] = field(default_factory=list)
    predecessors: list[int] = field(default_factory=list)


@dataclass
class ControlFlowGraph:
    """Directed flow graph of `BasicBlock`s for a single function or main body."""

    name: str
    blocks: list[BasicBlock]

    def format(self) -> str:
        lines = [f"CFG '{self.name}' ({len(self.blocks)} block(s)):"]
        for blk in self.blocks:
            succs = ", ".join(f"B{s}" for s in blk.successors) or "(exit)"
            preds = ", ".join(f"B{p}" for p in blk.predecessors) or "(entry)"
            lines.append(f"  B{blk.block_id} [{blk.label}] preds=[{preds}] -> succs=[{succs}]")
            for ins in blk.instructions:
                lines.append(f"      {ins}")
        return "\n".join(lines)


@dataclass
class ProcedureTAC:
    """Isolated header (`FUNC_BEGIN`/`MAIN_BEGIN`), body instructions, and footer."""

    name: str
    header: TACInstr
    body: list[TACInstr]
    footer: TACInstr


def split_procedures(instructions: list[TACInstr]) -> list[ProcedureTAC]:
    """Partition flat program TAC into independent procedures (`FUNC`s and `MAIN`)."""
    procs: list[ProcedureTAC] = []
    i = 0
    while i < len(instructions):
        header = instructions[i]
        if header.op not in ("FUNC_BEGIN", "MAIN_BEGIN"):
            raise ValueError(f"Expected FUNC_BEGIN or MAIN_BEGIN, got {header.op}")
        end_op = "FUNC_END" if header.op == "FUNC_BEGIN" else "MAIN_END"
        i += 1
        body: list[TACInstr] = []
        while i < len(instructions) and instructions[i].op != end_op:
            body.append(instructions[i])
            i += 1
        if i >= len(instructions):
            raise ValueError(f"Missing {end_op} for {header.result}")
        footer = instructions[i]
        i += 1
        procs.append(ProcedureTAC(header.result or "<anon>", header, body, footer))
    return procs


def find_leaders(instructions: list[TACInstr]) -> list[int]:
    """
    Identify basic-block leader indices using the 3 standard compiler rules:
        1. First instruction (index 0) is a leader.
        2. Target of any jump (`LABEL`) is a leader.
        3. Instruction immediately following a jump or `RET` is a leader.
    """
    if not instructions:
        return []
    leaders = {0}
    for idx, instr in enumerate(instructions):
        if instr.op == "LABEL":
            leaders.add(idx)
        if instr.op in ("GOTO", "IFZ", "IFNZ", "RET") and idx + 1 < len(instructions):
            leaders.add(idx + 1)
    return sorted(leaders)


def build_cfg(name: str, instructions: list[TACInstr]) -> ControlFlowGraph:
    """Build a `ControlFlowGraph` from a procedure's body instructions."""
    leaders = find_leaders(instructions)
    if not leaders:
        return ControlFlowGraph(name, [])

    blocks: list[BasicBlock] = []
    label_to_block: dict[str, int] = {}

    for blk_id, start in enumerate(leaders):
        end = leaders[blk_id + 1] if blk_id + 1 < len(leaders) else len(instructions)
        chunk = list(instructions[start:end])
        lbl = chunk[0].result if chunk[0].op == "LABEL" and chunk[0].result else f"entry_{blk_id}"
        if chunk[0].op == "LABEL" and chunk[0].result:
            label_to_block[chunk[0].result] = blk_id
        blocks.append(BasicBlock(block_id=blk_id, label=lbl, instructions=chunk))

    for blk in blocks:
        last = blk.instructions[-1]
        if last.op == "GOTO":
            if last.result in label_to_block:
                blk.successors.append(label_to_block[last.result])
        elif last.op in ("IFZ", "IFNZ"):
            if last.result in label_to_block:
                blk.successors.append(label_to_block[last.result])
            if blk.block_id + 1 < len(blocks) and (blk.block_id + 1) not in blk.successors:
                blk.successors.append(blk.block_id + 1)
        elif last.op == "RET":
            pass
        elif blk.block_id + 1 < len(blocks):
            blk.successors.append(blk.block_id + 1)

    for blk in blocks:
        for succ in blk.successors:
            blocks[succ].predecessors.append(blk.block_id)

    return ControlFlowGraph(name, blocks)


def flatten_cfg(cfg: ControlFlowGraph) -> list[TACInstr]:
    """Concatenate all basic blocks in CFG order back into linear TAC."""
    out: list[TACInstr] = []
    for blk in cfg.blocks:
        out.extend(blk.instructions)
    return out


# ---------------------------------------------------------------------------
# Operand Inspection & Rewriting Helpers
# ---------------------------------------------------------------------------


def _is_var_name(operand: str | None) -> bool:
    if not operand:
        return False
    is_lit, _, _ = parse_literal_operand(operand)
    return not is_lit


def instr_def(instr: TACInstr) -> str | None:
    """Return the variable/temp written by `instr`, or None if it writes no scalar."""
    if instr.op in BINARY_OPS or instr.op in ("ASSIGN", "NEG", "NOT", "ARRAY_LOAD", "RECV_PARAM", "INPUT"):
        return instr.result
    if instr.op == "CALL" and instr.result is not None:
        return instr.result
    return None


def instr_uses(instr: TACInstr) -> set[str]:
    """Return the set of variable/temp names read by `instr`."""
    op = instr.op
    candidates: list[str | None] = []
    if op in BINARY_OPS:
        candidates = [instr.arg1, instr.arg2]
    elif op in ("ASSIGN", "NEG", "NOT", "IFZ", "IFNZ", "PARAM", "RET", "SHOW"):
        candidates = [instr.arg1]
    elif op == "ARRAY_LOAD":
        candidates = [instr.arg2]
    elif op == "ARRAY_STORE":
        candidates = [instr.arg1, instr.arg2]
    elif op == "INPUT_ARR":
        candidates = [instr.arg1]
    return {c for c in candidates if _is_var_name(c)}


def rewrite_instr_uses(instr: TACInstr, mapping: dict[str, str]) -> TACInstr:
    """Return a copy of `instr` with read operands substituted via `mapping`."""
    if not mapping:
        return instr
    op = instr.op
    if op in BINARY_OPS:
        return replace(
            instr,
            arg1=mapping.get(instr.arg1, instr.arg1) if instr.arg1 else None,
            arg2=mapping.get(instr.arg2, instr.arg2) if instr.arg2 else None,
        )
    if op in ("ASSIGN", "NEG", "NOT", "IFZ", "IFNZ", "PARAM", "RET", "SHOW"):
        return replace(instr, arg1=mapping.get(instr.arg1, instr.arg1) if instr.arg1 else None)
    if op == "ARRAY_LOAD":
        return replace(instr, arg2=mapping.get(instr.arg2, instr.arg2) if instr.arg2 else None)
    if op in ("ARRAY_STORE", "INPUT_ARR"):
        arg1 = mapping.get(instr.arg1, instr.arg1) if instr.arg1 else None
        arg2 = mapping.get(instr.arg2, instr.arg2) if (op == "ARRAY_STORE" and instr.arg2) else instr.arg2
        return replace(instr, arg1=arg1, arg2=arg2)
    return instr


# ---------------------------------------------------------------------------
# Local Optimization Passes (Per Basic Block)
# ---------------------------------------------------------------------------


def _eval_unary(op: str, operand: str) -> str | None:
    ok, val, ctype = parse_literal_operand(operand)
    if not ok:
        return None
    if op == "NEG" and ctype in ("NUM", "DEC"):
        return format_literal_operand(-val, ctype)
    if op == "NOT" and ctype == "FLAG":
        return format_literal_operand(not val, "FLAG")
    return None


def _eval_binary(op: str, left_op: str, right_op: str) -> str | None:
    ok1, v1, t1 = parse_literal_operand(left_op)
    ok2, v2, t2 = parse_literal_operand(right_op)
    if not (ok1 and ok2):
        return None

    if op == "+" and t1 == "TEXT" and t2 == "TEXT":
        return format_literal_operand(v1 + v2, "TEXT")

    if op in ("+", "-", "*", "/", "%") and t1 in ("NUM", "DEC") and t2 in ("NUM", "DEC"):
        res_type = "DEC" if "DEC" in (t1, t2) else "NUM"
        if op == "+":
            return format_literal_operand(v1 + v2, res_type)
        if op == "-":
            return format_literal_operand(v1 - v2, res_type)
        if op == "*":
            return format_literal_operand(v1 * v2, res_type)
        if op == "/":
            if v2 == 0:
                return None
            val = v1 / v2 if res_type == "DEC" else int(v1 / v2)
            return format_literal_operand(val, res_type)
        if op == "%" and t1 == "NUM" and t2 == "NUM":
            if v2 == 0:
                return None
            return format_literal_operand(v1 % v2, "NUM")

    if op in ("<", ">", "<=", ">=", "==", "!="):
        if op == "<":
            return format_literal_operand(v1 < v2, "FLAG")
        if op == ">":
            return format_literal_operand(v1 > v2, "FLAG")
        if op == "<=":
            return format_literal_operand(v1 <= v2, "FLAG")
        if op == ">=":
            return format_literal_operand(v1 >= v2, "FLAG")
        if op == "==":
            return format_literal_operand(v1 == v2, "FLAG")
        if op == "!=":
            return format_literal_operand(v1 != v2, "FLAG")

    if op in ("AND", "OR") and t1 == "FLAG" and t2 == "FLAG":
        return format_literal_operand((v1 and v2) if op == "AND" else (v1 or v2), "FLAG")

    return None


def fold_and_propagate_block(
    instructions: list[TACInstr],
    initial_consts: dict[str, str] | None = None,
) -> list[TACInstr]:
    """Local constant folding and constant propagation within one basic block."""
    consts: dict[str, str] = dict(initial_consts) if initial_consts else {}
    out: list[TACInstr] = []

    for instr in instructions:
        cur = rewrite_instr_uses(instr, consts)

        if cur.op in ("NEG", "NOT") and cur.arg1 is not None:
            folded = _eval_unary(cur.op, cur.arg1)
            if folded is not None:
                cur = TACInstr("ASSIGN", arg1=folded, result=cur.result)
        elif cur.op in BINARY_OPS and cur.arg1 is not None and cur.arg2 is not None:
            folded = _eval_binary(cur.op, cur.arg1, cur.arg2)
            if folded is not None:
                cur = TACInstr("ASSIGN", arg1=folded, result=cur.result)
        elif cur.op in ("IFZ", "IFNZ") and cur.arg1 is not None:
            ok, val, _ = parse_literal_operand(cur.arg1)
            if ok:
                truthy = bool(val)
                will_jump = (not truthy) if cur.op == "IFZ" else truthy
                if will_jump:
                    out.append(TACInstr("GOTO", result=cur.result))
                # Otherwise constant branch never fires; omit it.
                continue

        out.append(cur)

        defined = instr_def(cur)
        if defined is not None:
            if cur.op == "ASSIGN" and cur.arg1 is not None and parse_literal_operand(cur.arg1)[0]:
                consts[defined] = cur.arg1
            else:
                consts.pop(defined, None)

    return out


def copy_propagate_block(instructions: list[TACInstr]) -> list[TACInstr]:
    """Local copy propagation: replace `y` with `x` after `y := x` within one block."""
    copies: dict[str, str] = {}
    out: list[TACInstr] = []

    for instr in instructions:
        cur = rewrite_instr_uses(instr, copies)
        defined = instr_def(cur)

        if defined is not None:
            copies = {k: v for k, v in copies.items() if k != defined and v != defined}
            if cur.op == "ASSIGN" and cur.arg1 is not None and _is_var_name(cur.arg1):
                if cur.arg1 != defined:
                    copies[defined] = copies.get(cur.arg1, cur.arg1)

        # Drop redundant self-assignments produced by propagation (e.g., x := x).
        if cur.op == "ASSIGN" and cur.result == cur.arg1:
            continue
        out.append(cur)

    return out


def cse_block(instructions: list[TACInstr]) -> list[TACInstr]:
    """
    Local DAG-based Common Subexpression Elimination (value numbering).

    Reuses an earlier holder variable/temp when the exact same pure expression
    `(op, arg1, arg2)` appears again before any operand or holder is modified.
    """
    expr_to_holder: dict[tuple[str, str | None, str | None], str] = {}
    out: list[TACInstr] = []

    for instr in instructions:
        cur = instr
        if cur.op in PURE_EXPR_OPS and cur.result is not None:
            key = (cur.op, cur.arg1, cur.arg2)
            if key in expr_to_holder:
                cur = TACInstr("ASSIGN", arg1=expr_to_holder[key], result=cur.result)

        defined = instr_def(cur)
        if defined is not None:
            expr_to_holder = {
                k: holder
                for k, holder in expr_to_holder.items()
                if holder != defined and k[1] != defined and k[2] != defined
            }

        if cur.op in PURE_EXPR_OPS and cur.result is not None:
            key = (cur.op, cur.arg1, cur.arg2)
            # Only cache if result isn't also one of the inputs (e.g., i := i + 1).
            if cur.result not in (cur.arg1, cur.arg2):
                expr_to_holder[key] = cur.result

        out.append(cur)

    return out


def optimize_local_cfg(cfg: ControlFlowGraph) -> ControlFlowGraph:
    """Run local optimization passes repeatedly on each block until convergence."""
    current_cfg = cfg
    while True:
        changed = False
        for blk in current_cfg.blocks:
            before = list(blk.instructions)
            after = fold_and_propagate_block(before)
            after = copy_propagate_block(after)
            after = cse_block(after)
            after = copy_propagate_block(after)
            if after != before:
                blk.instructions = after
                changed = True
        if not changed:
            break
        # Rebuild CFG in case constant branch folding turned IFZ into GOTO/fallthrough.
        current_cfg = build_cfg(current_cfg.name, flatten_cfg(current_cfg))
    return current_cfg


def optimize_local(tac_program: TACProgram) -> TACProgram:
    """Apply Day 11 local optimizations per basic block across all procedures."""
    new_instructions: list[TACInstr] = []
    for proc in split_procedures(tac_program.instructions):
        cfg = build_cfg(proc.name, proc.body)
        opt_cfg = optimize_local_cfg(cfg)
        new_instructions.append(proc.header)
        new_instructions.extend(flatten_cfg(opt_cfg))
        new_instructions.append(proc.footer)
    return TACProgram(tac_program.name, new_instructions, tac_program.var_types)


# ---------------------------------------------------------------------------
# Day 12: Global Dataflow, Liveness, Loops, Strength Reduction & Peephole
# ---------------------------------------------------------------------------

_NAC = "<NAC>"
_SAFE_PURE_OPS: frozenset[str] = PURE_EXPR_OPS - frozenset({"/", "%"})


def remove_unreachable_blocks(cfg: ControlFlowGraph) -> ControlFlowGraph:
    """Drop basic blocks unreachable from the procedure entry block (B0)."""
    if not cfg.blocks:
        return cfg
    reachable: set[int] = set()
    stack = [0]
    while stack:
        bid = stack.pop()
        if bid in reachable:
            continue
        reachable.add(bid)
        stack.extend(cfg.blocks[bid].successors)

    if len(reachable) == len(cfg.blocks):
        return cfg
    kept = [ins for b in cfg.blocks if b.block_id in reachable for ins in b.instructions]
    return build_cfg(cfg.name, kept)


def compute_liveness(
    cfg: ControlFlowGraph,
) -> tuple[dict[int, set[str]], dict[int, set[str]]]:
    """
    Solve backward liveness dataflow equations over `cfg`.

    Returns:
        (live_in, live_out) mapping each block_id to its live variable sets.
    """
    use_map: dict[int, set[str]] = {}
    def_map: dict[int, set[str]] = {}
    for blk in cfg.blocks:
        u_set: set[str] = set()
        d_set: set[str] = set()
        for ins in blk.instructions:
            for u in instr_uses(ins):
                if u not in d_set:
                    u_set.add(u)
            d = instr_def(ins)
            if d is not None:
                d_set.add(d)
        use_map[blk.block_id] = u_set
        def_map[blk.block_id] = d_set

    live_in: dict[int, set[str]] = {b.block_id: set() for b in cfg.blocks}
    live_out: dict[int, set[str]] = {b.block_id: set() for b in cfg.blocks}

    changed = True
    while changed:
        changed = False
        for blk in reversed(cfg.blocks):
            bid = blk.block_id
            out_set: set[str] = set()
            for succ in blk.successors:
                out_set.update(live_in[succ])
            in_set = use_map[bid] | (out_set - def_map[bid])
            if out_set != live_out[bid] or in_set != live_in[bid]:
                live_out[bid] = out_set
                live_in[bid] = in_set
                changed = True

    return live_in, live_out


def eliminate_dead_code(cfg: ControlFlowGraph) -> ControlFlowGraph:
    """Remove pure scalar assignments whose target variable is never read afterward."""
    cfg = remove_unreachable_blocks(cfg)
    if not cfg.blocks:
        return cfg

    _, live_out = compute_liveness(cfg)
    changed = False

    for blk in cfg.blocks:
        live = set(live_out[blk.block_id])
        kept_rev: list[TACInstr] = []
        for ins in reversed(blk.instructions):
            d = instr_def(ins)
            if d is not None and d not in live and ins.op in (PURE_EXPR_OPS | {"ASSIGN"}):
                changed = True
                continue
            kept_rev.append(ins)
            if d is not None:
                live.discard(d)
            live.update(instr_uses(ins))
        blk.instructions = list(reversed(kept_rev))

    if not changed:
        return cfg
    return build_cfg(cfg.name, flatten_cfg(cfg))


def _meet_const(a: str, b: str) -> str:
    if a == _NAC or b == _NAC:
        return _NAC
    return a if a == b else _NAC


def global_constant_propagate(cfg: ControlFlowGraph) -> ControlFlowGraph:
    """Propagate known constants across CFG edges via forward dataflow analysis."""
    if not cfg.blocks:
        return cfg

    in_consts: dict[int, dict[str, str]] = {b.block_id: {} for b in cfg.blocks}
    out_consts: dict[int, dict[str, str] | None] = {b.block_id: None for b in cfg.blocks}

    changed = True
    while changed:
        changed = False
        for blk in cfg.blocks:
            bid = blk.block_id
            visited_preds = [p for p in blk.predecessors if out_consts[p] is not None]
            if bid == 0 or not visited_preds:
                in_state: dict[str, str] = {}
            else:
                all_vars: set[str] = set()
                for p in visited_preds:
                    all_vars.update(out_consts[p].keys())  # type: ignore[union-attr]
                in_state = {}
                for var in all_vars:
                    vals = [out_consts[p].get(var, _NAC) for p in visited_preds]  # type: ignore[union-attr]
                    merged = vals[0]
                    for v in vals[1:]:
                        merged = _meet_const(merged, v)
                    if merged != _NAC:
                        in_state[var] = merged

            # Simulate transfer across the block using local constant folding.
            folded_block = fold_and_propagate_block(blk.instructions, initial_consts=in_state)
            state = dict(in_state)
            for ins in folded_block:
                d = instr_def(ins)
                if d is not None:
                    if ins.op == "ASSIGN" and ins.arg1 is not None and parse_literal_operand(ins.arg1)[0]:
                        state[d] = ins.arg1
                    else:
                        state[d] = _NAC

            if in_consts[bid] != in_state or out_consts[bid] != state:
                in_consts[bid] = in_state
                out_consts[bid] = state
                changed = True

    any_change = False
    for blk in cfg.blocks:
        clean_consts = {k: v for k, v in in_consts[blk.block_id].items() if v != _NAC}
        after = fold_and_propagate_block(blk.instructions, initial_consts=clean_consts)
        if after != blk.instructions:
            blk.instructions = after
            any_change = True

    return build_cfg(cfg.name, flatten_cfg(cfg)) if any_change else cfg


def compute_dominators(cfg: ControlFlowGraph) -> dict[int, set[int]]:
    """Compute dominator sets `dom[b]` for every reachable block in `cfg`."""
    all_ids = {b.block_id for b in cfg.blocks}
    dom: dict[int, set[int]] = {0: {0}}
    for bid in all_ids - {0}:
        dom[bid] = set(all_ids)

    changed = True
    while changed:
        changed = False
        for blk in cfg.blocks:
            bid = blk.block_id
            if bid == 0 or not blk.predecessors:
                continue
            inter = set.intersection(*(dom[p] for p in blk.predecessors))
            new_dom = {bid} | inter
            if new_dom != dom[bid]:
                dom[bid] = new_dom
                changed = True
    return dom


def find_natural_loops(cfg: ControlFlowGraph) -> list[tuple[int, set[int]]]:
    """Find `(header_id, loop_block_ids)` for each natural loop via back edges."""
    if not cfg.blocks:
        return []
    dom = compute_dominators(cfg)
    loops_by_header: dict[int, set[int]] = {}

    for blk in cfg.blocks:
        for succ in blk.successors:
            if succ in dom.get(blk.block_id, set()):
                body = {succ, blk.block_id}
                work = [blk.block_id] if blk.block_id != succ else []
                while work:
                    cur = work.pop()
                    for pred in cfg.blocks[cur].predecessors:
                        if pred not in body:
                            body.add(pred)
                            work.append(pred)
                loops_by_header.setdefault(succ, set()).update(body)

    return sorted(loops_by_header.items())


def hoist_loop_invariants(cfg: ControlFlowGraph) -> ControlFlowGraph:
    """
    Safely hoist loop-invariant pure computations to the loop preheader.

    Refuses to hoist instructions with side effects, potential division by zero,
    operands modified in the loop, or destinations live-in at the loop header.
    """
    if not cfg.blocks:
        return cfg
    live_in, _ = compute_liveness(cfg)
    loops = find_natural_loops(cfg)
    if not loops:
        return cfg

    hoisted_any = False
    for header_id, loop_ids in loops:
        header_blk = cfg.blocks[header_id]
        non_loop_preds = [p for p in header_blk.predecessors if p not in loop_ids]
        # Require a single fall-through preheader right before the header block.
        if (
            len(non_loop_preds) != 1
            or non_loop_preds[0] != header_id - 1
            or cfg.blocks[header_id - 1].successors != [header_id]
            or (
                cfg.blocks[header_id - 1].instructions
                and cfg.blocks[header_id - 1].instructions[-1].op in ("GOTO", "IFZ", "IFNZ")
            )
        ):
            continue

        preheader = cfg.blocks[header_id - 1]
        def_counts: dict[str, int] = {}
        for bid in loop_ids:
            for ins in cfg.blocks[bid].instructions:
                d = instr_def(ins)
                if d is not None:
                    def_counts[d] = def_counts.get(d, 0) + 1
        loop_defs = set(def_counts.keys())

        for bid in sorted(loop_ids):
            blk = cfg.blocks[bid]
            kept: list[TACInstr] = []
            for ins in blk.instructions:
                d = instr_def(ins)
                uses = instr_uses(ins)
                if (
                    ins.op in _SAFE_PURE_OPS
                    and d is not None
                    and def_counts.get(d, 0) == 1
                    and d not in live_in[header_id]
                    and uses.isdisjoint(loop_defs)
                ):
                    preheader.instructions.append(ins)
                    loop_defs.add(d)
                    hoisted_any = True
                else:
                    kept.append(ins)
            blk.instructions = kept

    return build_cfg(cfg.name, flatten_cfg(cfg)) if hoisted_any else cfg


def strength_reduce_block(instructions: list[TACInstr]) -> list[TACInstr]:
    """Replace expensive operations with cheaper equivalent TAC instructions."""
    out: list[TACInstr] = []
    for ins in instructions:
        if ins.op == "*" and ins.arg1 is not None and ins.arg2 is not None:
            ok1, v1, t1 = parse_literal_operand(ins.arg1)
            ok2, v2, t2 = parse_literal_operand(ins.arg2)
            if ok2 and t2 == "NUM" and v2 == 2:
                out.append(TACInstr("+", ins.arg1, ins.arg1, ins.result))
                continue
            if ok1 and t1 == "NUM" and v1 == 2:
                out.append(TACInstr("+", ins.arg2, ins.arg2, ins.result))
                continue
            if ok2 and v2 == 1:
                out.append(TACInstr("ASSIGN", ins.arg1, None, ins.result))
                continue
            if ok1 and v1 == 1:
                out.append(TACInstr("ASSIGN", ins.arg2, None, ins.result))
                continue
            if ok2 and v2 == 0:
                out.append(TACInstr("ASSIGN", format_literal_operand(0, t2), None, ins.result))
                continue
            if ok1 and v1 == 0:
                out.append(TACInstr("ASSIGN", format_literal_operand(0, t1), None, ins.result))
                continue

        if ins.op == "+" and ins.arg1 is not None and ins.arg2 is not None:
            ok1, v1, t1 = parse_literal_operand(ins.arg1)
            ok2, v2, t2 = parse_literal_operand(ins.arg2)
            if ok2 and t2 in ("NUM", "DEC") and v2 == 0:
                out.append(TACInstr("ASSIGN", ins.arg1, None, ins.result))
                continue
            if ok1 and t1 in ("NUM", "DEC") and v1 == 0:
                out.append(TACInstr("ASSIGN", ins.arg2, None, ins.result))
                continue

        if ins.op in ("-", "/") and ins.arg1 is not None and ins.arg2 is not None:
            ok2, v2, t2 = parse_literal_operand(ins.arg2)
            identity = 0 if ins.op == "-" else 1
            if ok2 and t2 in ("NUM", "DEC") and v2 == identity:
                out.append(TACInstr("ASSIGN", ins.arg1, None, ins.result))
                continue

        out.append(ins)
    return out


def peephole_pass(instructions: list[TACInstr]) -> list[TACInstr]:
    """Slide a small window to remove jump-to-next-label, redundant swaps, and dead labels."""
    # Pass 1: drop unreachable instructions after GOTO/RET until the next LABEL.
    reachable: list[TACInstr] = []
    dead_zone = False
    for ins in instructions:
        if ins.op == "LABEL":
            dead_zone = False
            reachable.append(ins)
        elif not dead_zone:
            reachable.append(ins)
            if ins.op in ("GOTO", "RET"):
                dead_zone = True

    # Pass 2: 2-instruction window patterns.
    windowed: list[TACInstr] = []
    i = 0
    while i < len(reachable):
        cur = reachable[i]
        nxt = reachable[i + 1] if i + 1 < len(reachable) else None
        if cur.op == "ASSIGN" and cur.result == cur.arg1:
            i += 1
            continue
        if cur.op == "GOTO" and nxt is not None and nxt.op == "LABEL" and cur.result == nxt.result:
            i += 1
            continue
        if (
            cur.op == "ASSIGN"
            and nxt is not None
            and nxt.op == "ASSIGN"
            and cur.result == nxt.arg1
            and cur.arg1 == nxt.result
        ):
            windowed.append(cur)
            i += 2
            continue
        windowed.append(cur)
        i += 1

    # Pass 3: drop unreferenced labels.
    used_labels = {
        ins.result for ins in windowed if ins.op in ("GOTO", "IFZ", "IFNZ") and ins.result
    }
    return [ins for ins in windowed if ins.op != "LABEL" or ins.result in used_labels]


def optimize_procedure(proc: ProcedureTAC) -> list[TACInstr]:
    """Run the full Day 11 + Day 12 optimization pipeline on one procedure."""
    cfg = build_cfg(proc.name, proc.body)
    for _ in range(5):
        before = flatten_cfg(cfg)
        cfg = remove_unreachable_blocks(cfg)
        cfg = global_constant_propagate(cfg)
        cfg = optimize_local_cfg(cfg)
        for blk in cfg.blocks:
            blk.instructions = strength_reduce_block(blk.instructions)
        cfg = build_cfg(cfg.name, flatten_cfg(cfg))
        cfg = hoist_loop_invariants(cfg)
        cfg = eliminate_dead_code(cfg)
        cleaned = peephole_pass(flatten_cfg(cfg))
        cfg = build_cfg(cfg.name, cleaned)
        if flatten_cfg(cfg) == before:
            break
    return flatten_cfg(cfg)


def optimize_tac(tac_program: TACProgram) -> TACProgram:
    """Apply all local and global Phase 6 optimizations across `tac_program`."""
    new_instructions: list[TACInstr] = []
    for proc in split_procedures(tac_program.instructions):
        new_instructions.append(proc.header)
        new_instructions.extend(optimize_procedure(proc))
        new_instructions.append(proc.footer)
    return TACProgram(tac_program.name, new_instructions, tac_program.var_types)


if __name__ == "__main__":
    import sys

    args = sys.argv[1:]
    if len(args) != 2 or args[0] not in ("--cfg", "--local", "--opt", "--compare"):
        print("Usage:")
        print("  python optimizer.py --cfg <source.cb>")
        print("  python optimizer.py --local <source.cb>")
        print("  python optimizer.py --opt <source.cb>")
        print("  python optimizer.py --compare <source.cb>")
        sys.exit(1)

    with open(args[1], "r", encoding="utf-8") as handle:
        src = handle.read()

    tac_prog = generate_tac_from_source(src)
    mode = args[0]
    if mode == "--cfg":
        for proc in split_procedures(tac_prog.instructions):
            print(build_cfg(proc.name, proc.body).format())
            print()
    elif mode == "--local":
        opt_prog = optimize_local(tac_prog)
        print(f"=== Local Optimization: {len(tac_prog.instructions)} -> {len(opt_prog.instructions)} instructions ===")
        print(opt_prog.format())
    elif mode == "--opt":
        opt_prog = optimize_tac(tac_prog)
        print(f"=== Full Optimization: {len(tac_prog.instructions)} -> {len(opt_prog.instructions)} instructions ===")
        print(opt_prog.format())
    else:
        opt_prog = optimize_tac(tac_prog)
        print(f"=== BEFORE ({len(tac_prog.instructions)} instructions) ===")
        print(tac_prog.format())
        print(f"\n=== AFTER ({len(opt_prog.instructions)} instructions) ===")
        print(opt_prog.format())
