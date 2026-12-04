"""
Phase 3 — Recursive Descent Parser (`parser.py`)

Role:
    Consumes the token stream from `lexer.py`, enforces ClearBlock's LL(1)
    context-free grammar, constructs an Abstract Syntax Tree (AST), and
    recovers from syntax errors using panic-mode synchronization so multiple
    errors can be reported in a single pass.

Pipeline:
    List[Token] -> Program AST (with collected ParseError diagnostics)
"""

from __future__ import annotations

from typing import Callable

from ast_nodes import (
    ArrayAccess,
    ArrayAssign,
    ArrayDecl,
    Assign,
    BinaryOp,
    CallExpr,
    CallStmt,
    ChooseOption,
    ChooseStmt,
    DoWhileStmt,
    Expr,
    ForStmt,
    FuncDecl,
    InputStmt,
    Literal,
    Param,
    Program,
    ReturnStmt,
    ShowStmt,
    Stmt,
    UnaryOp,
    VarDecl,
    VarRef,
    WhileStmt,
    WhenStmt,
    format_ast,
)
from lexer import Token, TokenType, tokenize


class ParseError(Exception):
    """Single syntax error discovered at a specific source line and column."""

    def __init__(self, message: str, line: int, col: int) -> None:
        self.message = message
        self.line = line
        self.col = col
        super().__init__(f"Syntax error at line {line}, col {col}: {message}")


class ParseErrorGroup(ParseError):
    """Aggregate syntax exception carrying all errors found via panic-mode recovery."""

    def __init__(self, errors: list[ParseError]) -> None:
        self.errors = errors
        first = errors[0]
        summary = "\n".join(str(err) for err in errors)
        Exception.__init__(self, summary)
        self.message = first.message
        self.line = first.line
        self.col = first.col


_TYPE_TOKENS: dict[TokenType, str] = {
    TokenType.NUM: "NUM",
    TokenType.DEC: "DEC",
    TokenType.CHAR: "CHAR",
    TokenType.TEXT: "TEXT",
    TokenType.FLAG: "FLAG",
}

_RELOP_TOKENS: tuple[TokenType, ...] = (
    TokenType.LT,
    TokenType.GT,
    TokenType.LE,
    TokenType.GE,
    TokenType.EQ,
    TokenType.NE,
)

_LITERAL_TYPES: dict[TokenType, str] = {
    TokenType.INTLIT: "NUM",
    TokenType.DECLIT: "DEC",
    TokenType.CHARLIT: "CHAR",
    TokenType.TEXTLIT: "TEXT",
    TokenType.TRUE: "FLAG",
    TokenType.FALSE: "FLAG",
}

# Safe synchronization points where panic-mode recovery stops discarding tokens.
_STMT_SYNC_STARTERS: frozenset[TokenType] = frozenset(
    {
        TokenType.NUM,
        TokenType.DEC,
        TokenType.CHAR,
        TokenType.TEXT,
        TokenType.FLAG,
        TokenType.WHEN,
        TokenType.CHOOSE,
        TokenType.FOR,
        TokenType.WHILE,
        TokenType.DO,
        TokenType.INPUT,
        TokenType.SHOW,
        TokenType.RETURN,
        TokenType.FUNC,
        TokenType.BEGIN,
    }
)


class Parser:
    """Top-down LL(1) recursive descent parser for ClearBlock."""

    def __init__(self, tokens: list[Token]) -> None:
        if not tokens:
            raise ValueError("Token list must contain at least an EOF token")
        self.tokens = tokens
        self.pos = 0
        self.errors: list[ParseError] = []

    # ------------------------------------------------------------------
    # Cursor, Error, & Panic-Mode Synchronization Helpers
    # ------------------------------------------------------------------

    def _peek(self) -> Token:
        if self.pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[self.pos]

    def _previous(self) -> Token:
        return self.tokens[max(0, self.pos - 1)]

    def _is_at_end(self) -> bool:
        return self._peek().type == TokenType.EOF

    def _advance(self) -> Token:
        if not self._is_at_end():
            self.pos += 1
        return self._previous()

    def _check(self, *types: TokenType) -> bool:
        if self._is_at_end():
            return False
        return self._peek().type in types

    def _match(self, *types: TokenType) -> bool:
        if self._check(*types):
            self._advance()
            return True
        return False

    def _error_at(self, token: Token, message: str) -> ParseError:
        return ParseError(message, token.line, token.col)

    def _expect(self, token_type: TokenType, message: str) -> Token:
        if self._peek().type == token_type:
            return self._advance()
        raise self._error_at(self._peek(), message)

    def _synchronize(self, stop_tokens: set[TokenType]) -> None:
        """
        Panic-mode recovery: discard tokens until reaching a ';' terminator,
        a block-closing stop token, or the start of the next statement.
        """
        if self.pos > 0 and self._previous().type == TokenType.SEMI:
            return

        while not self._is_at_end():
            tok_type = self._peek().type
            if tok_type in stop_tokens:
                return
            if tok_type == TokenType.SEMI:
                self._advance()
                return
            if tok_type in _STMT_SYNC_STARTERS:
                return
            self._advance()

    # ------------------------------------------------------------------
    # Program & Function Definitions (<program>, <funcs>, <func>, <params>)
    # ------------------------------------------------------------------

    def parse_program(self) -> Program:
        """Parse top-level functions followed by `BEGIN <id> <stmts> END`."""
        self.errors.clear()
        functions: list[FuncDecl] = []

        while self._check(TokenType.FUNC):
            start_pos = self.pos
            try:
                functions.append(self._parse_func())
            except ParseError as err:
                self.errors.append(err)
                self._synchronize({TokenType.FUNC, TokenType.BEGIN, TokenType.ENDFUNC})
                if self._peek().type == TokenType.ENDFUNC:
                    self._advance()
                elif self.pos == start_pos and not self._is_at_end():
                    self._advance()

        try:
            begin_tok = self._expect(TokenType.BEGIN, "Expected 'BEGIN' to start main program")
            name_tok = self._expect(TokenType.ID, "Expected program name after 'BEGIN'")
        except ParseError as err:
            self.errors.append(err)
            return Program("<invalid>", functions, [], self._peek().line, self._peek().col)

        statements = self._parse_stmt_list({TokenType.END})

        try:
            self._expect(TokenType.END, "Expected 'END' to close main program")
            self._expect(TokenType.EOF, "Unexpected tokens after 'END'")
        except ParseError as err:
            self.errors.append(err)

        return Program(name_tok.lexeme, functions, statements, begin_tok.line, begin_tok.col)

    def _parse_func(self) -> FuncDecl:
        kw = self._expect(TokenType.FUNC, "Expected 'FUNC'")
        ret_type = self.parse_type()
        name_tok = self._expect(TokenType.ID, "Expected function name after return type")
        self._expect(TokenType.LPAREN, "Expected '(' after function name")
        params = self._parse_params()
        self._expect(TokenType.RPAREN, "Expected ')' after function parameters")
        body = self._parse_stmt_list({TokenType.ENDFUNC})
        self._expect(TokenType.ENDFUNC, "Expected 'ENDFUNC' to close function body")
        return FuncDecl(ret_type, name_tok.lexeme, params, body, kw.line, kw.col)

    def _parse_params(self) -> list[Param]:
        if self._check(TokenType.RPAREN):
            return []
        params = [self._parse_param()]
        while self._match(TokenType.COMMA):
            params.append(self._parse_param())
        return params

    def _parse_param(self) -> Param:
        type_tok = self._peek()
        param_type = self.parse_type()
        name_tok = self._expect(TokenType.ID, "Expected parameter name after type")
        return Param(param_type, name_tok.lexeme, type_tok.line, type_tok.col)

    # ------------------------------------------------------------------
    # Statements (<stmts>, <stmt>, control flow, I/O, declarations)
    # ------------------------------------------------------------------

    def _parse_stmt_list(self, stop_tokens: set[TokenType]) -> list[Stmt]:
        """Parse statements until reaching a block closer or EOF, recovering on errors."""
        stmts: list[Stmt] = []
        while not self._is_at_end() and self._peek().type not in stop_tokens:
            start_pos = self.pos
            try:
                stmts.append(self._parse_stmt())
            except ParseError as err:
                self.errors.append(err)
                self._synchronize(stop_tokens)
                # Ensure forward progress if a bad token was also a sync starter.
                if (
                    self.pos == start_pos
                    and not self._is_at_end()
                    and self._peek().type not in stop_tokens
                ):
                    self._advance()
        return stmts

    def _parse_stmt(self) -> Stmt:
        if self._check(*_TYPE_TOKENS):
            return self.parse_declaration()
        if self._check(TokenType.ID):
            return self._parse_id_stmt()
        if self._match(TokenType.WHEN):
            return self._parse_when()
        if self._match(TokenType.CHOOSE):
            return self._parse_choose()
        if self._match(TokenType.FOR):
            return self._parse_for()
        if self._match(TokenType.WHILE):
            return self._parse_while()
        if self._match(TokenType.DO):
            return self._parse_do_while()
        if self._match(TokenType.INPUT):
            return self._parse_input()
        if self._match(TokenType.SHOW):
            return self._parse_show()
        if self._match(TokenType.RETURN):
            return self._parse_return()

        tok = self._peek()
        raise self._error_at(tok, f"Expected statement, found {tok.lexeme or tok.type.name!r}")

    def parse_type(self) -> str:
        """Parse a ClearBlock data type keyword (`NUM`, `DEC`, `CHAR`, `TEXT`, `FLAG`)."""
        tok = self._peek()
        if tok.type in _TYPE_TOKENS:
            self._advance()
            return _TYPE_TOKENS[tok.type]
        raise self._error_at(tok, "Expected type keyword (NUM, DEC, CHAR, TEXT, FLAG)")

    def parse_declaration(self) -> VarDecl | ArrayDecl:
        """Parse a scalar or 1D array declaration ending with `;`."""
        type_tok = self._peek()
        var_type = self.parse_type()
        name_tok = self._expect(TokenType.ID, "Expected variable identifier after type")

        if self._match(TokenType.ASSIGN):
            init_expr = self.parse_expr()
            self._expect(TokenType.SEMI, "Expected ';' after variable initializer")
            return VarDecl(var_type, name_tok.lexeme, init_expr, type_tok.line, type_tok.col)

        if self._match(TokenType.LBRACKET):
            size_tok = self._expect(TokenType.INTLIT, "Expected integer array size inside '[' ']'")
            self._expect(TokenType.RBRACKET, "Expected ']' after array size")
            initializers: list[Expr] | None = None
            if self._match(TokenType.ASSIGN):
                self._expect(TokenType.LBRACKET, "Expected '[' to start array initializer list")
                initializers = self._parse_expr_list()
                self._expect(TokenType.RBRACKET, "Expected ']' after array initializer list")
            self._expect(TokenType.SEMI, "Expected ';' after array declaration")
            return ArrayDecl(
                var_type,
                name_tok.lexeme,
                int(size_tok.value),
                initializers,
                type_tok.line,
                type_tok.col,
            )

        self._expect(TokenType.SEMI, "Expected ';' after variable declaration")
        return VarDecl(var_type, name_tok.lexeme, None, type_tok.line, type_tok.col)

    def _parse_id_stmt(self) -> Assign | ArrayAssign | CallStmt:
        name_tok = self._expect(TokenType.ID, "Expected identifier")

        if self._match(TokenType.ASSIGN):
            value = self.parse_expr()
            self._expect(TokenType.SEMI, "Expected ';' after assignment")
            return Assign(name_tok.lexeme, value, name_tok.line, name_tok.col)

        if self._match(TokenType.LBRACKET):
            index = self.parse_expr()
            self._expect(TokenType.RBRACKET, "Expected ']' after array index")
            self._expect(TokenType.ASSIGN, "Expected ':=' after array element")
            value = self.parse_expr()
            self._expect(TokenType.SEMI, "Expected ';' after array assignment")
            return ArrayAssign(name_tok.lexeme, index, value, name_tok.line, name_tok.col)

        if self._match(TokenType.LPAREN):
            args = self._parse_args()
            self._expect(TokenType.RPAREN, "Expected ')' after call arguments")
            self._expect(TokenType.SEMI, "Expected ';' after function call")
            return CallStmt(name_tok.lexeme, args, name_tok.line, name_tok.col)

        raise self._error_at(
            self._peek(),
            f"Expected ':=', '[', or '(' after identifier '{name_tok.lexeme}'",
        )

    def _parse_when(self) -> WhenStmt:
        kw = self._previous()
        self._expect(TokenType.LPAREN, "Expected '(' after 'WHEN'")
        cond = self.parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after WHEN condition")
        self._expect(TokenType.THEN, "Expected 'THEN' after WHEN condition")

        then_body = self._parse_stmt_list({TokenType.OTHERWISE, TokenType.ENDWHEN})
        else_body: list[Stmt] | None = None
        if self._match(TokenType.OTHERWISE):
            else_body = self._parse_stmt_list({TokenType.ENDWHEN})

        self._expect(TokenType.ENDWHEN, "Expected 'ENDWHEN' to close WHEN block")
        return WhenStmt(cond, then_body, else_body, kw.line, kw.col)

    def _parse_choose(self) -> ChooseStmt:
        kw = self._previous()
        self._expect(TokenType.LPAREN, "Expected '(' after 'CHOOSE'")
        expr = self.parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after CHOOSE expression")

        self._expect(TokenType.OPTION, "Expected at least one 'OPTION' inside CHOOSE")
        options: list[ChooseOption] = []
        while True:
            opt_tok = self._previous()
            lit = self._parse_literal()
            self._expect(TokenType.COLON, "Expected ':' after OPTION literal")
            body = self._parse_stmt_list(
                {TokenType.OPTION, TokenType.DEFAULT, TokenType.ENDCHOOSE}
            )
            options.append(ChooseOption(lit, body, opt_tok.line, opt_tok.col))
            if not self._match(TokenType.OPTION):
                break

        default_body: list[Stmt] | None = None
        if self._match(TokenType.DEFAULT):
            self._expect(TokenType.COLON, "Expected ':' after 'DEFAULT'")
            default_body = self._parse_stmt_list({TokenType.ENDCHOOSE})

        self._expect(TokenType.ENDCHOOSE, "Expected 'ENDCHOOSE' to close CHOOSE block")
        return ChooseStmt(expr, options, default_body, kw.line, kw.col)

    def _parse_for(self) -> ForStmt:
        kw = self._previous()
        var_tok = self._expect(TokenType.ID, "Expected loop variable after 'FOR'")
        self._expect(TokenType.ASSIGN, "Expected ':=' after FOR loop variable")
        start = self.parse_expr()
        self._expect(TokenType.TO, "Expected 'TO' in FOR loop")
        end = self.parse_expr()

        step = 1
        if self._match(TokenType.STEP):
            step_tok = self._expect(TokenType.INTLIT, "Expected positive integer literal after 'STEP'")
            step = int(step_tok.value)

        self._expect(TokenType.DO, "Expected 'DO' in FOR loop")
        body = self._parse_stmt_list({TokenType.ENDFOR})
        self._expect(TokenType.ENDFOR, "Expected 'ENDFOR' to close FOR loop")
        return ForStmt(var_tok.lexeme, start, end, step, body, kw.line, kw.col)

    def _parse_while(self) -> WhileStmt:
        kw = self._previous()
        self._expect(TokenType.LPAREN, "Expected '(' after 'WHILE'")
        cond = self.parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after WHILE condition")
        self._expect(TokenType.DO, "Expected 'DO' after WHILE condition")
        body = self._parse_stmt_list({TokenType.ENDWHILE})
        self._expect(TokenType.ENDWHILE, "Expected 'ENDWHILE' to close WHILE loop")
        return WhileStmt(cond, body, kw.line, kw.col)

    def _parse_do_while(self) -> DoWhileStmt:
        kw = self._previous()
        body = self._parse_stmt_list({TokenType.DOWHILE})
        self._expect(TokenType.DOWHILE, "Expected 'DOWHILE' to close DO block")
        self._expect(TokenType.LPAREN, "Expected '(' after 'DOWHILE'")
        cond = self.parse_expr()
        self._expect(TokenType.RPAREN, "Expected ')' after DOWHILE condition")
        self._expect(TokenType.SEMI, "Expected ';' after DOWHILE condition")
        return DoWhileStmt(body, cond, kw.line, kw.col)

    def _parse_input(self) -> InputStmt:
        kw = self._previous()
        name_tok = self._expect(TokenType.ID, "Expected identifier after 'INPUT'")
        index: Expr | None = None
        if self._match(TokenType.LBRACKET):
            index = self.parse_expr()
            self._expect(TokenType.RBRACKET, "Expected ']' after INPUT array index")
        self._expect(TokenType.SEMI, "Expected ';' after INPUT statement")
        return InputStmt(name_tok.lexeme, index, kw.line, kw.col)

    def _parse_show(self) -> ShowStmt:
        kw = self._previous()
        expr = self.parse_expr()
        self._expect(TokenType.SEMI, "Expected ';' after SHOW expression")
        return ShowStmt(expr, kw.line, kw.col)

    def _parse_return(self) -> ReturnStmt:
        kw = self._previous()
        expr = self.parse_expr()
        self._expect(TokenType.SEMI, "Expected ';' after RETURN expression")
        return ReturnStmt(expr, kw.line, kw.col)

    # ------------------------------------------------------------------
    # Expressions (Lowest Precedence -> Highest Precedence)
    # ------------------------------------------------------------------

    def _parse_left_binary(
        self,
        next_level: Callable[[], Expr],
        operators: tuple[TokenType, ...],
    ) -> Expr:
        """
        Iterative helper for left-associative binary operators.

        Replaces left recursion (`A -> A op B | B`) with a loop that folds
        left-to-right so `10 - 3 - 2` produces `(10 - 3) - 2`.
        """
        expr = next_level()
        while self._match(*operators):
            op_tok = self._previous()
            right = next_level()
            expr = BinaryOp(expr, op_tok.lexeme, right, op_tok.line, op_tok.col)
        return expr

    def parse_expr(self) -> Expr:
        """Level 8 (lowest): logical `OR` (left-associative)."""
        return self._parse_left_binary(self._parse_and, (TokenType.OR,))

    def _parse_and(self) -> Expr:
        """Level 7: logical `AND` (left-associative)."""
        return self._parse_left_binary(self._parse_not, (TokenType.AND,))

    def _parse_not(self) -> Expr:
        """Level 6: logical `NOT` (right-associative)."""
        if self._match(TokenType.NOT):
            op_tok = self._previous()
            return UnaryOp("NOT", self._parse_not(), op_tok.line, op_tok.col)
        return self._parse_rel()

    def _parse_rel(self) -> Expr:
        """Level 5: relational comparisons (`<`, `>`, `<=`, `>=`, `==`, `!=`), non-associative."""
        left = self._parse_add()
        if self._match(*_RELOP_TOKENS):
            op_tok = self._previous()
            right = self._parse_add()
            return BinaryOp(left, op_tok.lexeme, right, op_tok.line, op_tok.col)
        return left

    def _parse_add(self) -> Expr:
        """Level 4: `+` and `-` (left-associative)."""
        return self._parse_left_binary(self._parse_term, (TokenType.PLUS, TokenType.MINUS))

    def _parse_term(self) -> Expr:
        """Level 3: `*`, `/`, and `%` (left-associative)."""
        return self._parse_left_binary(
            self._parse_unary, (TokenType.MUL, TokenType.DIV, TokenType.MOD)
        )

    def _parse_unary(self) -> Expr:
        """Level 2: unary `-` (right-associative)."""
        if self._match(TokenType.MINUS):
            op_tok = self._previous()
            return UnaryOp("-", self._parse_unary(), op_tok.line, op_tok.col)
        return self._parse_primary()

    def _parse_literal(self) -> Literal:
        tok = self._peek()
        if tok.type in _LITERAL_TYPES:
            self._advance()
            return Literal(tok.value, _LITERAL_TYPES[tok.type], tok.line, tok.col)
        raise self._error_at(tok, f"Expected literal, found {tok.lexeme or tok.type.name!r}")

    def _parse_primary(self) -> Expr:
        """Level 1 (highest): literals, identifiers, `a[i]`, `f(args)`, and `( expr )`."""
        tok = self._peek()

        if tok.type in _LITERAL_TYPES:
            return self._parse_literal()

        if self._match(TokenType.ID):
            if self._match(TokenType.LBRACKET):
                index_expr = self.parse_expr()
                self._expect(TokenType.RBRACKET, "Expected ']' after array index")
                return ArrayAccess(tok.lexeme, index_expr, tok.line, tok.col)
            if self._match(TokenType.LPAREN):
                args = self._parse_args()
                self._expect(TokenType.RPAREN, "Expected ')' after function arguments")
                return CallExpr(tok.lexeme, args, tok.line, tok.col)
            return VarRef(tok.lexeme, tok.line, tok.col)

        if self._match(TokenType.LPAREN):
            expr = self.parse_expr()
            self._expect(TokenType.RPAREN, "Expected ')' after parenthesized expression")
            return expr

        raise self._error_at(tok, f"Expected expression, found {tok.lexeme or tok.type.name!r}")

    def _parse_expr_list(self) -> list[Expr]:
        """Parse one or more comma-separated expressions."""
        items = [self.parse_expr()]
        while self._match(TokenType.COMMA):
            items.append(self.parse_expr())
        return items

    def _parse_args(self) -> list[Expr]:
        """Parse zero or more comma-separated call arguments."""
        if self._check(TokenType.RPAREN):
            return []
        return self._parse_expr_list()


def parse_expression(source: str) -> Expr:
    """Lex and parse a standalone ClearBlock expression."""
    parser = Parser(tokenize(source))
    expr = parser.parse_expr()
    parser._expect(TokenType.EOF, "Unexpected trailing tokens after expression")
    return expr


def parse_declaration(source: str) -> VarDecl | ArrayDecl:
    """Lex and parse a standalone ClearBlock declaration."""
    parser = Parser(tokenize(source))
    decl = parser.parse_declaration()
    parser._expect(TokenType.EOF, "Unexpected trailing tokens after declaration")
    return decl


def parse_source(source: str) -> Program:
    """Lex and parse a complete ClearBlock program; raises ParseErrorGroup on errors."""
    parser = Parser(tokenize(source))
    program = parser.parse_program()
    if parser.errors:
        raise ParseErrorGroup(parser.errors)
    return program


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python parser.py <source.cb>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as handle:
        src = handle.read()

    try:
        prog = parse_source(src)
    except ParseErrorGroup as err_group:
        for err in err_group.errors:
            print(err, file=sys.stderr)
        sys.exit(1)

    print(format_ast(prog))
