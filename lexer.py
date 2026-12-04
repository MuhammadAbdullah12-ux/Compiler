"""
Phase 2 — Lexical Analyzer (`lexer.py`)

Role:
    Scans raw ClearBlock source text using a two-buffer sentinel reader and a
    deterministic finite-state scanner, producing a stream of typed `Token`
    objects while skipping whitespace and comments (`//`, `/* */`).

Pipeline:
    Source string (.cb) -> List[Token]
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any


class TokenType(Enum):
    """All token categories recognized by the ClearBlock lexer."""

    # Program & function keywords
    BEGIN = auto()
    END = auto()
    FUNC = auto()
    ENDFUNC = auto()
    RETURN = auto()

    # Data type keywords
    NUM = auto()
    DEC = auto()
    CHAR = auto()
    TEXT = auto()
    FLAG = auto()

    # Boolean literal keywords
    TRUE = auto()
    FALSE = auto()

    # Control-flow keywords
    WHEN = auto()
    THEN = auto()
    OTHERWISE = auto()
    ENDWHEN = auto()
    CHOOSE = auto()
    OPTION = auto()
    DEFAULT = auto()
    ENDCHOOSE = auto()
    FOR = auto()
    TO = auto()
    STEP = auto()
    DO = auto()
    ENDFOR = auto()
    WHILE = auto()
    ENDWHILE = auto()
    DOWHILE = auto()

    # I/O keywords
    INPUT = auto()
    SHOW = auto()

    # Logical operator keywords
    AND = auto()
    OR = auto()
    NOT = auto()

    # Identifiers & literals
    ID = auto()
    INTLIT = auto()
    DECLIT = auto()
    CHARLIT = auto()
    TEXTLIT = auto()

    # Assignment, arithmetic, and relational operators
    ASSIGN = auto()
    PLUS = auto()
    MINUS = auto()
    MUL = auto()
    DIV = auto()
    MOD = auto()
    LT = auto()
    GT = auto()
    LE = auto()
    GE = auto()
    EQ = auto()
    NE = auto()

    # Delimiters
    LPAREN = auto()
    RPAREN = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    COMMA = auto()
    COLON = auto()
    SEMI = auto()

    # End of input stream
    EOF = auto()


# Reserved keywords (case-sensitive, uppercase only).
# Identifiers are matched maximally first and checked against this table.
KEYWORDS: dict[str, TokenType] = {
    "BEGIN": TokenType.BEGIN,
    "END": TokenType.END,
    "FUNC": TokenType.FUNC,
    "ENDFUNC": TokenType.ENDFUNC,
    "RETURN": TokenType.RETURN,
    "NUM": TokenType.NUM,
    "DEC": TokenType.DEC,
    "CHAR": TokenType.CHAR,
    "TEXT": TokenType.TEXT,
    "FLAG": TokenType.FLAG,
    "TRUE": TokenType.TRUE,
    "FALSE": TokenType.FALSE,
    "WHEN": TokenType.WHEN,
    "THEN": TokenType.THEN,
    "OTHERWISE": TokenType.OTHERWISE,
    "ENDWHEN": TokenType.ENDWHEN,
    "CHOOSE": TokenType.CHOOSE,
    "OPTION": TokenType.OPTION,
    "DEFAULT": TokenType.DEFAULT,
    "ENDCHOOSE": TokenType.ENDCHOOSE,
    "FOR": TokenType.FOR,
    "TO": TokenType.TO,
    "STEP": TokenType.STEP,
    "DO": TokenType.DO,
    "ENDFOR": TokenType.ENDFOR,
    "WHILE": TokenType.WHILE,
    "ENDWHILE": TokenType.ENDWHILE,
    "DOWHILE": TokenType.DOWHILE,
    "INPUT": TokenType.INPUT,
    "SHOW": TokenType.SHOW,
    "AND": TokenType.AND,
    "OR": TokenType.OR,
    "NOT": TokenType.NOT,
}

# Supported escape sequences inside CHARLIT and TEXTLIT literals.
_ESCAPE_MAP: dict[str, str] = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "0": "\0",
    "'": "'",
    '"': '"',
    "\\": "\\",
}

# Single-character tokens with no two-character continuation.
_SINGLE_CHAR_TOKENS: dict[str, TokenType] = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.MUL,
    "%": TokenType.MOD,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "[": TokenType.LBRACKET,
    "]": TokenType.RBRACKET,
    ",": TokenType.COMMA,
    ";": TokenType.SEMI,
}

EOF_SENTINEL = ""


@dataclass(frozen=True)
class Token:
    """Single lexical unit produced by the ClearBlock lexer."""

    type: TokenType
    lexeme: str
    line: int
    col: int
    value: Any = None

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.lexeme!r}, line={self.line}, col={self.col})"


class LexicalError(Exception):
    """Raised when the lexer encounters an invalid character or malformed literal."""

    def __init__(self, message: str, line: int, col: int) -> None:
        self.message = message
        self.line = line
        self.col = col
        super().__init__(f"Lexical error at line {line}, col {col}: {message}")


class SentinelBuffer:
    """
    Two-buffer input reader with end-of-buffer sentinels.

    Each half-buffer holds up to `buffer_size` characters followed by
    `EOF_SENTINEL` (""). The scanner only handles buffer switching when it
    reaches a sentinel, avoiding EOF checks on every normal character.
    """

    def __init__(self, source: str, buffer_size: int = 4096) -> None:
        if buffer_size < 1:
            raise ValueError("buffer_size must be at least 1")
        self._source = source
        self._buffer_size = buffer_size
        self._next_offset = 0
        self._buffers: list[list[str]] = [[EOF_SENTINEL], [EOF_SENTINEL]]
        self._active = 0
        self._pos = 0
        self._other_ready = False

        self.line = 1
        self.col = 1

        self._load_slot(0)

    def _load_slot(self, slot: int) -> None:
        end = min(self._next_offset + self._buffer_size, len(self._source))
        chunk = list(self._source[self._next_offset : end])
        chunk.append(EOF_SENTINEL)
        self._buffers[slot] = chunk
        self._next_offset = end

    def _has_more_source(self) -> bool:
        return self._other_ready or self._next_offset < len(self._source)

    def _switch_or_eof(self) -> bool:
        """Advance across a buffer sentinel; returns True if more input was loaded."""
        if self._other_ready:
            self._active = 1 - self._active
            self._pos = 0
            self._other_ready = False
            return True
        if self._next_offset < len(self._source):
            other = 1 - self._active
            self._load_slot(other)
            self._active = other
            self._pos = 0
            return True
        return False

    def peek(self) -> str:
        """Return the current character without consuming it, or '' at EOF."""
        ch = self._buffers[self._active][self._pos]
        if ch == EOF_SENTINEL and self._switch_or_eof():
            ch = self._buffers[self._active][self._pos]
        return ch

    def peek_next(self) -> str:
        """Return one character past the current character without advancing."""
        if self.peek() == EOF_SENTINEL:
            return EOF_SENTINEL
        nxt = self._buffers[self._active][self._pos + 1]
        if nxt != EOF_SENTINEL:
            return nxt
        # Cross into the second half-buffer only if source data remains.
        if not self._other_ready and self._next_offset < len(self._source):
            self._load_slot(1 - self._active)
            self._other_ready = True
        if self._other_ready:
            return self._buffers[1 - self._active][0]
        return EOF_SENTINEL

    def is_at_end(self) -> bool:
        return self.peek() == EOF_SENTINEL

    def advance(self) -> str:
        """Consume and return the current character, updating line and column."""
        ch = self.peek()
        if ch == EOF_SENTINEL:
            return EOF_SENTINEL
        self._pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def match(self, expected: str) -> bool:
        """Consume the current character only if it matches `expected`."""
        if self.peek() != expected:
            return False
        self.advance()
        return True


class Lexer:
    """Deterministic finite-state scanner for ClearBlock source text."""

    def __init__(self, source: str, buffer_size: int = 4096) -> None:
        self.reader = SentinelBuffer(source, buffer_size=buffer_size)

    def tokenize(self) -> list[Token]:
        """Scan the entire input and return all tokens terminated by EOF."""
        tokens: list[Token] = []
        while True:
            self._skip_whitespace_and_comments()
            start_line = self.reader.line
            start_col = self.reader.col

            if self.reader.is_at_end():
                tokens.append(Token(TokenType.EOF, "", start_line, start_col))
                return tokens

            tokens.append(self._scan_token(start_line, start_col))

    def _skip_whitespace_and_comments(self) -> None:
        """Ignore spaces, tabs, newlines, `//` line comments, and `/* ... */` blocks."""
        while not self.reader.is_at_end():
            ch = self.reader.peek()
            if ch in (" ", "\t", "\r", "\n"):
                self.reader.advance()
            elif ch == "/" and self.reader.peek_next() == "/":
                self.reader.advance()
                self.reader.advance()
                while not self.reader.is_at_end() and self.reader.peek() != "\n":
                    self.reader.advance()
            elif ch == "/" and self.reader.peek_next() == "*":
                self._skip_block_comment()
            else:
                break

    def _skip_block_comment(self) -> None:
        start_line = self.reader.line
        start_col = self.reader.col
        self.reader.advance()  # '/'
        self.reader.advance()  # '*'
        while not self.reader.is_at_end():
            if self.reader.peek() == "*" and self.reader.peek_next() == "/":
                self.reader.advance()
                self.reader.advance()
                return
            self.reader.advance()
        raise LexicalError("Unterminated block comment", start_line, start_col)

    def _scan_token(self, start_line: int, start_col: int) -> Token:
        ch = self.reader.peek()

        if ch.isalpha() or ch == "_":
            return self._scan_identifier(start_line, start_col)
        if ch.isdigit():
            return self._scan_number(start_line, start_col)
        if ch == "'":
            return self._scan_char(start_line, start_col)
        if ch == '"':
            return self._scan_text(start_line, start_col)

        self.reader.advance()

        if ch in _SINGLE_CHAR_TOKENS:
            return Token(_SINGLE_CHAR_TOKENS[ch], ch, start_line, start_col)
        if ch == "/":
            return Token(TokenType.DIV, "/", start_line, start_col)
        if ch == ":":
            if self.reader.match("="):
                return Token(TokenType.ASSIGN, ":=", start_line, start_col)
            return Token(TokenType.COLON, ":", start_line, start_col)
        if ch == "<":
            if self.reader.match("="):
                return Token(TokenType.LE, "<=", start_line, start_col)
            return Token(TokenType.LT, "<", start_line, start_col)
        if ch == ">":
            if self.reader.match("="):
                return Token(TokenType.GE, ">=", start_line, start_col)
            return Token(TokenType.GT, ">", start_line, start_col)
        if ch == "=":
            if self.reader.match("="):
                return Token(TokenType.EQ, "==", start_line, start_col)
            raise LexicalError(
                "Unexpected '='; use ':=' for assignment or '==' for equality",
                start_line,
                start_col,
            )
        if ch == "!":
            if self.reader.match("="):
                return Token(TokenType.NE, "!=", start_line, start_col)
            raise LexicalError(
                "Unexpected '!'; use 'NOT' for negation or '!=' for inequality",
                start_line,
                start_col,
            )

        raise LexicalError(f"Unexpected character {ch!r}", start_line, start_col)

    def _scan_identifier(self, start_line: int, start_col: int) -> Token:
        chars: list[str] = []
        while not self.reader.is_at_end():
            ch = self.reader.peek()
            if ch.isalnum() or ch == "_":
                chars.append(self.reader.advance())
            else:
                break

        lexeme = "".join(chars)
        token_type = KEYWORDS.get(lexeme, TokenType.ID)
        value: Any = None
        if token_type == TokenType.TRUE:
            value = True
        elif token_type == TokenType.FALSE:
            value = False
        return Token(token_type, lexeme, start_line, start_col, value=value)

    def _scan_number(self, start_line: int, start_col: int) -> Token:
        chars: list[str] = []
        while not self.reader.is_at_end() and self.reader.peek().isdigit():
            chars.append(self.reader.advance())

        if self.reader.peek() == ".":
            if not self.reader.peek_next().isdigit():
                raise LexicalError(
                    "Malformed decimal literal: expected digits after '.'",
                    start_line,
                    start_col,
                )
            chars.append(self.reader.advance())  # '.'
            while not self.reader.is_at_end() and self.reader.peek().isdigit():
                chars.append(self.reader.advance())
            lexeme = "".join(chars)
            return Token(TokenType.DECLIT, lexeme, start_line, start_col, value=float(lexeme))

        lexeme = "".join(chars)
        return Token(TokenType.INTLIT, lexeme, start_line, start_col, value=int(lexeme))

    def _read_escape(self, start_line: int, start_col: int) -> tuple[str, str]:
        """Consume an escape character after '\\' and return (raw_text, decoded_char)."""
        if self.reader.is_at_end() or self.reader.peek() == "\n":
            raise LexicalError("Unterminated escape sequence", start_line, start_col)
        esc = self.reader.advance()
        if esc not in _ESCAPE_MAP:
            raise LexicalError(f"Invalid escape sequence '\\{esc}'", start_line, start_col)
        return "\\" + esc, _ESCAPE_MAP[esc]

    def _scan_char(self, start_line: int, start_col: int) -> Token:
        raw_parts = [self.reader.advance()]  # opening '\''

        ch = self.reader.peek()
        if ch in (EOF_SENTINEL, "\n"):
            raise LexicalError("Unterminated character literal", start_line, start_col)
        if ch == "'":
            raise LexicalError("Empty character literal", start_line, start_col)

        if ch == "\\":
            self.reader.advance()
            raw_esc, decoded = self._read_escape(start_line, start_col)
            raw_parts.append(raw_esc)
        else:
            decoded = self.reader.advance()
            raw_parts.append(decoded)

        if self.reader.peek() != "'":
            raise LexicalError("Unterminated or multi-character CHAR literal", start_line, start_col)
        raw_parts.append(self.reader.advance())  # closing '\''

        return Token(TokenType.CHARLIT, "".join(raw_parts), start_line, start_col, value=decoded)

    def _scan_text(self, start_line: int, start_col: int) -> Token:
        raw_parts = [self.reader.advance()]  # opening '"'
        decoded_parts: list[str] = []

        while True:
            ch = self.reader.peek()
            if ch in (EOF_SENTINEL, "\n"):
                raise LexicalError("Unterminated string literal", start_line, start_col)
            if ch == '"':
                raw_parts.append(self.reader.advance())
                break
            if ch == "\\":
                self.reader.advance()
                raw_esc, decoded = self._read_escape(start_line, start_col)
                raw_parts.append(raw_esc)
                decoded_parts.append(decoded)
            else:
                char = self.reader.advance()
                raw_parts.append(char)
                decoded_parts.append(char)

        return Token(
            TokenType.TEXTLIT,
            "".join(raw_parts),
            start_line,
            start_col,
            value="".join(decoded_parts),
        )


def tokenize(source: str, buffer_size: int = 4096) -> list[Token]:
    """Convenience helper to lex a ClearBlock source string into tokens."""
    return Lexer(source, buffer_size=buffer_size).tokenize()


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Usage: python lexer.py <source.cb>")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as handle:
        src = handle.read()

    for tok in tokenize(src):
        print(tok)
