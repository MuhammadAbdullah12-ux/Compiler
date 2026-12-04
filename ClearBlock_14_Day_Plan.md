# ClearBlock Compiler: 14-Day Plan

Build ClearBlock in Python, one compiler phase at a time, from 5 to 18 December 2026: about 5–6 hours a day, working solo. This assumes your extended deadline is 18 December or later.

## How to work

**Tools:** Python 3, a hand-written lexer and recursive descent parser, and your own small register machine as the target. Hand-written code is easier to explain in a viva than generated code. Flex and Bison are optional under the brief.

**Pipeline and files:**

1. `lexer.py`: source text to tokens
2. `parser.py`, `ast_nodes.py`: tokens to syntax tree
3. `semantic.py`: symbol table, scopes, types
4. `tac.py`: three-address code
5. `optimizer.py`: improved three-address code
6. `codegen.py`: target instructions
7. `vm.py`: runs those instructions

Also keep `main.py`, `parsing_demos.py`, a `tests/` folder and a `docs/` folder.

**Daily routine:**

1. Learn (1.5 h): study the concept and solve one small example on paper.
2. Design (30 min): write your approach before asking AI for code.
3. Build (2.5 h): code in small pieces and run each one.
4. Explain (45 min): say aloud what each function does. Rewrite anything you cannot explain.
5. Record (15 min): commit to Git, write notes, log where AI helped.

**Useful AI prompts:**

- "Explain this concept using a ClearBlock example, then quiz me."
- "Review my code and point out bugs, but let me fix them."
- "Act as my examiner and ask five viva questions on today's file."

## Freeze the language first

Your keyword list does not yet cover everything the brief requires. Settle these additions on Day 1.

| Gap | Proposed ClearBlock rule |
| --- | --- |
| Condition keyword | Add `THEN` (your sample already uses it) |
| Logical operators | Add `AND`, `OR`, `NOT` |
| Boolean values | Add `TRUE`, `FALSE` |
| Block endings | Add `ENDFOR`, `ENDFUNC` |
| FOR range | `FOR i := 1 TO 10 STEP 1 DO … ENDFOR`; add `TO`, `STEP`; step is a positive integer |
| DO-WHILE | `DO … DOWHILE (x > 0);` A separate keyword avoids confusion with a nested `WHILE` |
| Switch | No fall-through, so `BREAK` is not needed |
| Arrays | `NUM a[3] := [1, 2, 3];` indexed from 0 |
| Comments | `// line` and `/* block */` |
| Identifiers | Letter or `_`, then letters, digits or `_`; case-sensitive |
| Types | `NUM` integer, `DEC` float, `CHAR`, `TEXT`, `FLAG` Boolean |
| Conversion | `NUM` widens to `DEC` automatically; `DEC` to `NUM` is an error |
| Overloading | `+` adds numbers and joins `TEXT`; `SHOW` accepts every type; no function overloading |
| Functions | Declared before `BEGIN`, so they are known before use |

Use this program as your main test:

```
FUNC NUM square(NUM n)
    RETURN n * n;
ENDFUNC

BEGIN ClearBlock
    NUM a[3] := [1, 2, 3];
    NUM total := 0;
    NUM i;
    FOR i := 0 TO 2 DO
        total := total + square(a[i]);
    ENDFOR

    WHEN (total >= 10 AND NOT FALSE) THEN
        SHOW "High";
    OTHERWISE
        SHOW "Low";
    ENDWHEN

    CHOOSE (total)
        OPTION 14: SHOW "Correct";
        DEFAULT: SHOW "Check again";
    ENDCHOOSE

    DO
        total := total - 1;
    DOWHILE (total > 0);
END
```

## Starter grammar (BNF)

This is a draft to test and refine on Day 2. Expressions are left-recursive on purpose, so you can show how you remove it.

```
<program>    ::= <funcs> "BEGIN" id <stmts> "END"
<funcs>      ::= <func> <funcs> | ε
<func>       ::= "FUNC" <type> id "(" <params> ")" <stmts> "ENDFUNC"
<params>     ::= <param> <paramtail> | ε
<paramtail>  ::= "," <param> <paramtail> | ε
<param>      ::= <type> id
<type>       ::= "NUM" | "DEC" | "CHAR" | "TEXT" | "FLAG"

<stmts>      ::= <stmt> <stmts> | ε
<stmt>       ::= <decl> | <idstmt> | <when> | <choose> | <for>
               | <while> | <dowhile> | <input> | <show> | <return>
<decl>       ::= <type> id <decltail> ";"
<decltail>   ::= ":=" <expr> | "[" intlit "]" <arrayinit> | ε
<arrayinit>  ::= ":=" "[" <expr> <argtail> "]" | ε
<idstmt>     ::= id <idrest> ";"
<idrest>     ::= ":=" <expr> | "[" <expr> "]" ":=" <expr> | "(" <args> ")"
<when>       ::= "WHEN" "(" <expr> ")" "THEN" <stmts> <else> "ENDWHEN"
<else>       ::= "OTHERWISE" <stmts> | ε
<choose>     ::= "CHOOSE" "(" <expr> ")" <option> <options> <default> "ENDCHOOSE"
<option>     ::= "OPTION" <literal> ":" <stmts>
<options>    ::= <option> <options> | ε
<default>    ::= "DEFAULT" ":" <stmts> | ε
<for>        ::= "FOR" id ":=" <expr> "TO" <expr> <step> "DO" <stmts> "ENDFOR"
<step>       ::= "STEP" intlit | ε
<while>      ::= "WHILE" "(" <expr> ")" "DO" <stmts> "ENDWHILE"
<dowhile>    ::= "DO" <stmts> "DOWHILE" "(" <expr> ")" ";"
<input>      ::= "INPUT" id <index> ";"
<show>       ::= "SHOW" <expr> ";"
<return>     ::= "RETURN" <expr> ";"

<expr>       ::= <expr> "OR" <and> | <and>
<and>        ::= <and> "AND" <not> | <not>
<not>        ::= "NOT" <not> | <rel>
<rel>        ::= <add> relop <add> | <add>
<add>        ::= <add> "+" <term> | <add> "-" <term> | <term>
<term>       ::= <term> "*" <unary> | <term> "/" <unary>
               | <term> "%" <unary> | <unary>
<unary>      ::= "-" <unary> | <primary>
<primary>    ::= <literal> | id <suffix> | "(" <expr> ")"
<suffix>     ::= "[" <expr> "]" | "(" <args> ")" | ε
<index>      ::= "[" <expr> "]" | ε
<args>       ::= <expr> <argtail> | ε
<argtail>    ::= "," <expr> <argtail> | ε
<literal>    ::= intlit | declit | charlit | textlit | "TRUE" | "FALSE"
```

| Precedence (high to low) | Associativity |
| --- | --- |
| `( )`, index, call | Left |
| unary `-` | Right |
| `*` `/` `%` | Left |
| `+` `-` | Left |
| `<` `>` `<=` `>=` `==` `!=` | None (no chaining) |
| `NOT` | Right |
| `AND` | Left |
| `OR` | Left |

- **Left recursion:** `<add> ::= <term> <add'>` and `<add'> ::= "+" <term> <add'> | "-" <term> <add'> | ε`. Apply the same pattern to `<expr>`, `<and>` and `<term>`.
- **Left factoring:** `<rel> ::= <add> <rel'>` and `<rel'> ::= relop <add> | ε`.
- **Dangling else:** `ENDWHEN` closes every `WHEN`, so an `OTHERWISE` has only one possible owner.
- **Chomsky class:** the syntax grammar is Type 2 (context-free) and token patterns are Type 3 (regular). Rules such as declare-before-use are checked by semantic analysis.

## Day-by-day schedule

Finish each day's check before moving on.

| Day (Dec) | Learn | Build | Done when you can |
| --- | --- | --- | --- |
| 1, Sat 5 | Syntax vs semantics, tokens | Language spec, 5 sample programs, folders, Git | Write a ClearBlock program from memory |
| 2, Sun 6 | BNF, derivations, ambiguity, Chomsky | Final grammar, precedence table, architecture diagram (Phase 1) | Draw a parse tree for `a + b * c` |
| 3, Mon 7 | Regex, NFA/DFA, two-buffer input with sentinels | `lexer.py`, token regexes, state diagrams, lexical errors (Phase 2) | Trace `x := 10;` character by character |
| 4, Tue 8 | Recursive descent, syntax trees | AST classes; parse declarations and expressions | Explain how precedence appears in your functions |
| 5, Wed 9 | Panic-mode error recovery | Parse all statements, arrays, functions; report errors with line numbers | Parse the main test program |
| 6, Thu 10 | FIRST, FOLLOW, LL(1), operator precedence | FIRST/FOLLOW script, LL(1) table, precedence parser for expressions | Compute FIRST and FOLLOW by hand |
| 7, Fri 11 | Shift-reduce, LR(0), SLR(1), CLR(1), LALR(1) | Item sets and tables for small grammars; optional Bison file (Phase 3) | Explain a conflict and which method removes it |
| 8, Sat 12 | Symbol tables, scope, type equivalence | `semantic.py`: undeclared, redeclared, type, argument and return checks | Show 8 bad programs giving clear errors |
| 9, Sun 13 | SDD, SDT, S- and L-attributed, DAGs | Written rules, annotated tree, DAG printer (Phase 4) | Say which attributes are inherited or synthesized |
| 10, Mon 14 | Three-address code, labels, short-circuit logic | `tac.py` for every construct (Phase 5) | Hand-translate a `FOR` loop to TAC |
| 11, Tue 15 | Basic blocks, flow graphs, local optimization | Blocks, CFG, constant folding and propagation, copy propagation, DAG-based common subexpressions | Mark leaders on your own TAC |
| 12, Wed 16 | Liveness, loop and global optimization | Dead-code removal, loop-invariant motion, strength reduction, global constants, peephole (Phase 6) | Show before and after for each technique |
| 13, Thu 17 | Instruction cost, register allocation, DAG code generation | Instruction set, `codegen.py`, `vm.py` (Phase 7) | Run the main test from source to output |
| 14, Fri 18 | Review all phases | Full tests, README, report, AI and library acknowledgements, mock viva | Demonstrate everything without notes |

**Parsing practice grammars for Day 7:**

- `E → E+T | T`, `T → T*F | F`, `F → (E) | id`: shows an LR(0) conflict that SLR(1) resolves.
- `S → L=R | R`, `L → *R | id`, `R → L`: shows an SLR(1) conflict that LALR(1) and CLR(1) resolve.

**Small target machine for Day 13:** `LOAD`, `STORE`, `MOV`, `ADD`, `SUB`, `MUL`, `DIV`, `MOD`, `CMP` variants, `AND`, `OR`, `NOT`, `JMP`, `JZ`, `PARAM`, `CALL`, `RET`, `IN`, `OUT`, `HALT`. Start with 4–8 registers. Count cost as 1 per instruction plus 1 for each memory or constant operand.

## Viva, submission and fallback

The brief gives 70% to the individual viva, so understanding matters more than extra features. Confirm whether that split changed along with the group rule.

**Questions to practise:**

- Why is `ENDWHEN` enough to solve the dangling else?
- How does your lexer tell a keyword from an identifier?
- Why can't recursive descent handle left recursion?
- How do CLR(1) and LALR(1) differ?
- What happens in the symbol table when a function is entered and left?
- When is it unsafe to move code out of a loop?
- What happens when you run out of registers?

**Submission checklist:**

- [ ] Language specification and BNF grammar
- [ ] Source code for all seven phases
- [ ] Parsing tables, SDD/SDT and diagrams
- [ ] Original and optimized TAC, with each improvement explained
- [ ] Test programs, both valid and invalid, with outputs
- [ ] README with run instructions
- [ ] Acknowledgement of AI tools, libraries and outside code
- [ ] Written record of the teacher's changes: solo work, new deadline, AI use

**If you fall behind:** keep one complete path working from source to VM output. Drop optional Bison, visual output and extra language features first. Do not drop anything the brief marks as required. If your deadline is later than 18 December, keep the extra days for testing and viva practice.
