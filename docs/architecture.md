# ClearBlock 7-Phase Compiler Architecture (Phase 1)

This diagram maps the complete compilation and execution pipeline from `.cb` source code to output on ClearBlock's custom register VM.

---

## 1. Pipeline Flowchart

```mermaid
flowchart TD
    Src["ClearBlock Source (.cb)"] --> Lex["Phase 2: Lexer (lexer.py)<br/>Regular patterns / DFA"]
    Lex -->|"List[Token]"| Parse["Phase 3: Parser (parser.py + ast_nodes.py)<br/>LL(1) Recursive Descent + Panic-Mode Recovery"]
    Parse -->|"Program AST"| Sem["Phase 4: Semantic Analyzer (semantic.py)<br/>Scoped Symbol Table + Type & Signature Checks"]
    Sem -->|"Validated AST + Symbols"| TAC["Phase 5: TAC Generator (tac.py)<br/>Linear 3-Address Code + Short-Circuit Labels"]
    TAC -->|"Raw TAC"| Opt["Phase 6: Optimizer (optimizer.py)<br/>Basic Blocks, CFG, Local & Global Passes"]
    Opt -->|"Optimized TAC"| Gen["Phase 7a: Code Generator (codegen.py)<br/>Register Allocation + Cost Tracking"]
    Gen -->|"Target Assembly"| VM["Phase 7b: Virtual Machine (vm.py)<br/>Register File, Memory, Call Stack, I/O"]
    VM --> Out["Program Output"]

    Lex -.->|"Invalid char / unclosed text"| Err["Error Reporter<br/>(Line & Column)"]
    Parse -.->|"Unexpected token"| Err
    Sem -.->|"Undeclared / type mismatch"| Err
```

---

## 2. Phase-by-Phase Data Contract

| Phase | Module(s) | Input | Output | Main Errors Caught |
| :---: | :--- | :--- | :--- | :--- |
| **1** | `docs/grammar.md`, `docs/architecture.md` | Language spec | Final LL BNF, precedence, diagrams | Grammar ambiguities, left recursion |
| **2** | [lexer.py](../lexer.py) | Source string (`.cb`) | Token stream (`Token(type, lexeme, line, col)`) | Illegal symbol, bare `=`, unclosed quote/comment |
| **3** | [parser.py](../parser.py), [ast_nodes.py](../ast_nodes.py) | Token stream | Abstract Syntax Tree (AST) | Missing `;`, missing `ENDWHEN`, malformed expression |
| **4** | [semantic.py](../semantic.py) | AST | Annotated AST + Symbol Tables | Undeclared/redeclared ID, `DEC -> NUM`, bad args |
| **5** | [tac.py](../tac.py) | Annotated AST | Three-Address Code (`List[TACInstr]`) | *(Assumes valid AST)* |
| **6** | [optimizer.py](../optimizer.py) | Raw TAC | Basic blocks, CFG, Optimized TAC | *(Preserves program semantics)* |
| **7** | [codegen.py](../codegen.py), [vm.py](../vm.py) | Optimized TAC | Register instructions → execution output | Runtime divide-by-zero, out-of-bounds index |
