# Day 9 Study & Viva Notes (SDD, SDT, S-/L-Attributed, & DAGs)

## Key Concepts Learned
- **SDD vs. SDT:** SDD attaches declarative attribute rules to grammar productions; SDT embeds executable `{ action }` code inside grammar rules.
- **Synthesized vs. Inherited Attributes:**
  - *Synthesized (`↑`):* Computed bottom-up from children (`expr.type`, `expr.val`, `expr.dag_id`).
  - *Inherited (`↓ →`):* Passed from parent or left siblings (`<add'>.inh`, `<decltail>.inh_type`, `stmt.expected_return_type`).
- **S-Attributed vs. L-Attributed:** S-attributed uses only synthesized attributes (works bottom-up). L-attributed also allows inherited attributes from parent or left siblings (works in a single left-to-right top-down pass).
- **Expression DAGs:** `ExprDAG` in `semantic.py` uses value numbering `(op, left_id, right_id)` to share common subexpressions—shrinking `a + a * (b - c) + (b - c) * d` from 13 AST nodes to 9 DAG nodes.

## Viva Practice Check
1. **In `<add> -> <term> <add'>`, which attributes are inherited and which are synthesized?**
   `<add'>.inh` is **inherited** from `<term>` (its left sibling), while `<term>.node`, `<add'>.syn`, and `<add>.node` are **synthesized** bottom-up.
2. **Why is every S-attributed SDD also L-attributed?**
   Because S-attributed SDDs have no inherited attributes at all, so they automatically satisfy the L-attributed rule (no inherited attribute depends on a right sibling).

## AI Assistance Log (Day 9)
- Used AI assistant to document `docs/sdd_sdt.md` and `docs/annotated_tree.md`, add `ExprDAG` and `format_annotated_ast()` to `semantic.py` (reusing `format_ast()` in `ast_nodes.py`), and write `tests/test_dag_day9.py`.
