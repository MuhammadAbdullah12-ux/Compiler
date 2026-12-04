# Annotated Parse Trees & Expression DAGs (Day 9)

---

## 1. Annotated Parse Tree (Synthesized `.val` and `.type` for `(3 + 5) * 2`)

All values and types below flow **bottom-up** (`↑` synthesized):

```mermaid
flowchart TD
    Root["&lt;term&gt; (val=16, type=NUM)"] --> L["&lt;term&gt; (val=8, type=NUM)"]
    Root --> Star["*"]
    Root --> R["&lt;unary&gt; (val=2, type=NUM)"]

    L --> P1["&lt;primary&gt; (val=8, type=NUM)"]
    P1 --> LP["("]
    P1 --> Inner["&lt;add&gt; (val=8, type=NUM)"]
    P1 --> RP[")"]

    Inner --> T3["&lt;term&gt; (val=3, type=NUM)"]
    Inner --> Plus["+"]
    Inner --> T5["&lt;unary&gt; (val=5, type=NUM)"]
    T3 --> Lit3["3"]
    T5 --> Lit5["5"]

    R --> Lit2["2"]
```

---

## 2. L-Attributed Annotated Tree for `10 - 3 - 2` (Left-Associative LL Grammar)

Shows **inherited** `.inh` (`↓`) flowing across left-to-right and **synthesized** `.syn` (`↑`) returning the final result `5` (not `9`):

```text
<add> (.syn = 5)
 ├── <term> (.val = 10)
 │    └── 10
 └── <add'> (.inh = 10, .syn = 5)        <-- inherited from <term>
      ├── "-"
      ├── <term> (.val = 3)
      └── <add'_1> (.inh = 10 - 3 = 7, .syn = 5)
           ├── "-"
           ├── <term> (.val = 2)
           └── <add'_2> (.inh = 7 - 2 = 5, .syn = 5)
                └── ε  (.syn := .inh = 5)
```

---

## 3. AST vs. DAG for `a + a * (b - c) + (b - c) * d`

- **AST (13 nodes):** duplicates leaf `a` (2×) and subtree `(b - c)` (2×).
- **DAG (9 unique nodes via value numbering in `semantic.py --dag`):**
  - `n0`: `VAR a`
  - `n1`: `VAR b`
  - `n2`: `VAR c`
  - `n3`: `BIN '-' (n1, n2)` *(shared by both branches!)*
  - `n4`: `BIN '*' (n0, n3)`
  - `n5`: `BIN '+' (n0, n4)`
  - `n6`: `VAR d`
  - `n7`: `BIN '*' (n3, n6)`
  - `n8`: `BIN '+' (n5, n7)`
