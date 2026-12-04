"""
Phase 3 — Recursive Descent Parser (`parser.py`)

Role:
    Consumes the token stream from `lexer.py`, enforces ClearBlock's LL(1)
    context-free grammar, and constructs an Abstract Syntax Tree (AST).

    Day 4 implements:
        - Cursor & token-matching helpers (`_peek`, `_advance`, `_match`, `_expect`)
        - All 8 operator-precedence expression levels
        - Variable and 1D array declarations (`VarDecl`, `ArrayDecl`)

    Day 5 adds:
        - Full statement, function, and program parsing
        - Panic-mode error recovery across statements

Pipeline:
    List[Token] -> AST
"""

from __future__ import annotations

from typing import Callable

from ast_nodes import (
    ArrayAccess,
    ArrayDecl,
    BinaryOp,
    CallExpr,
    Expr,
    Literal,
    UnaryOp,
    VarDecl,
    VarRef,
)
from lexer import Token, TokenType, tokenize


class ParseError(Exception):
    """Raised when the token stream violates ClearBlock's grammar."""

    def __init__(self, message: str, line: int, col: int) -> None:
        self.message = message
        self.line = line
        self.col = col
        super().__init__(f"Syntax error at line {line}, col {col}: {message}")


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


class Parser:
    """Top-down LL(1) recursive descent parser for ClearBlock."""

    def __init__(self, tokens: list[Token]) -> None:
        if not tokens:
            raise ValueError("Token list must contain at least an EOF token")
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------------
    # Cursor & Token Matching Helpers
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

    # ------------------------------------------------------------------
    # Declarations (<decl>, <decltail>, <arrayinit>, <type>)
    # ------------------------------------------------------------------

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

    def _parse_primary(self) -> Expr:
        """Level 1 (highest): literals, identifiers, `a[i]`, `f(args)`, and `( expr )`."""
        tok = self._peek()

        if tok.type in _LITERAL_TYPES:
            self._advance()
            return Literal(tok.value, _LITERAL_TYPES[tok.type], tok.line, tok.col)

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
