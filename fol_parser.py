from __future__ import annotations
from typing import List, Set
from formula import (
    Formula, Term,
    Var, Const, Fun,
    Atom, Top, Bot, Neg, And, Or, Impl, Forall, Exists,
)


class _Token:
    __slots__ = ('kind', 'value')

    def __init__(self, kind: str, value: str = '') -> None:
        self.kind = kind
        self.value = value

    def __repr__(self) -> str:
        return f'Token({self.kind!r}, {self.value!r})'


_TRUE_WORDS  = {'T', 'True', 'true', 'Top', 'top'}
_FALSE_WORDS = {'F', 'False', 'false', 'Bot', 'bot'}
_FORALL_WORDS = {'forall', 'all'}
_EXISTS_WORDS = {'exists', 'ex', 'some'}
_AND_WORDS    = {'and'}
_OR_WORDS     = {'or'}
_NOT_WORDS    = {'not'}


def _tokenize(text: str) -> List[_Token]:
    tokens: List[_Token] = []
    i = 0
    n = len(text)

    while i < n:
        c = text[i]

        if c in ' \t\n\r':
            i += 1
            continue

        if c == '#':
            while i < n and text[i] != '\n':
                i += 1
            continue

        two = text[i:i+2]
        if two in ('->', '=>'):
            tokens.append(_Token('IMPL')); i += 2; continue
        if two == '/\\':
            tokens.append(_Token('AND'));  i += 2; continue
        if two == '\\/':
            tokens.append(_Token('OR'));   i += 2; continue

        if c == '(':
            tokens.append(_Token('LPAREN')); i += 1; continue
        if c == ')':
            tokens.append(_Token('RPAREN')); i += 1; continue
        if c == ',':
            tokens.append(_Token('COMMA'));  i += 1; continue
        if c == '.':
            tokens.append(_Token('DOT'));    i += 1; continue
        if c in '~!':
            tokens.append(_Token('NOT'));    i += 1; continue
        if c == '&':
            tokens.append(_Token('AND'));    i += 1; continue
        if c == '|':
            tokens.append(_Token('OR'));     i += 1; continue

        if c == '¬':
            tokens.append(_Token('NOT'));    i += 1; continue
        if c == '∧':
            tokens.append(_Token('AND'));    i += 1; continue
        if c == '∨':
            tokens.append(_Token('OR'));     i += 1; continue
        if c == '→':
            tokens.append(_Token('IMPL'));   i += 1; continue
        if c == '⊤':
            tokens.append(_Token('TRUE'));   i += 1; continue
        if c == '⊥':
            tokens.append(_Token('FALSE'));  i += 1; continue
        if c == '∀':
            tokens.append(_Token('FORALL')); i += 1; continue
        if c == '∃':
            tokens.append(_Token('EXISTS')); i += 1; continue

        if c.isalpha() or c == '_':
            j = i
            while j < n and (text[j].isalnum() or text[j] == '_'):
                j += 1
            word = text[i:j]
            i = j

            if word in _FORALL_WORDS:
                tokens.append(_Token('FORALL'))
            elif word in _EXISTS_WORDS:
                tokens.append(_Token('EXISTS'))
            elif word in _AND_WORDS:
                tokens.append(_Token('AND'))
            elif word in _OR_WORDS:
                tokens.append(_Token('OR'))
            elif word in _NOT_WORDS:
                tokens.append(_Token('NOT'))
            elif word in _TRUE_WORDS and _peek_char(text, i) != '(':
                tokens.append(_Token('TRUE'))
            elif word in _FALSE_WORDS and _peek_char(text, i) != '(':
                tokens.append(_Token('FALSE'))
            else:
                tokens.append(_Token('IDENT', word))
            continue

        raise SyntaxError(f"Unexpected character {c!r} at position {i}")

    tokens.append(_Token('EOF'))
    return tokens


def _peek_char(text: str, i: int) -> str:
    while i < len(text) and text[i] in ' \t':
        i += 1
    return text[i] if i < len(text) else ''


# precedence: -> | & ~ primary
class _Parser:
    def __init__(self, tokens: List[_Token]) -> None:
        self._tokens = tokens
        self._pos = 0
        self._bound: Set[str] = set()

    def _peek(self) -> _Token:
        return self._tokens[self._pos]

    def _consume(self) -> _Token:
        t = self._tokens[self._pos]
        self._pos += 1
        return t

    def _expect(self, kind: str) -> _Token:
        t = self._consume()
        if t.kind != kind:
            raise SyntaxError(
                f"Expected '{kind}' but got '{t.kind}'"
                + (f" ({t.value!r})" if t.value else "")
            )
        return t

    def parse_formula(self) -> Formula:
        return self._parse_impl()

    def _parse_impl(self) -> Formula:
        left = self._parse_or()
        if self._peek().kind == 'IMPL':
            self._consume()
            right = self._parse_impl()
            return Impl(left, right)
        return left

    def _parse_or(self) -> Formula:
        left = self._parse_and()
        while self._peek().kind == 'OR':
            self._consume()
            right = self._parse_and()
            left = Or(left, right)
        return left

    def _parse_and(self) -> Formula:
        left = self._parse_unary()
        while self._peek().kind == 'AND':
            self._consume()
            right = self._parse_unary()
            left = And(left, right)
        return left

    def _parse_unary(self) -> Formula:
        if self._peek().kind == 'NOT':
            self._consume()
            return Neg(self._parse_unary())
        return self._parse_primary()

    def _parse_primary(self) -> Formula:
        t = self._peek()

        if t.kind == 'TRUE':
            self._consume()
            return Top()

        if t.kind == 'FALSE':
            self._consume()
            return Bot()

        if t.kind == 'FORALL':
            self._consume()
            return self._parse_quantifier(Forall)

        if t.kind == 'EXISTS':
            self._consume()
            return self._parse_quantifier(Exists)

        if t.kind == 'LPAREN':
            self._consume()
            f = self.parse_formula()
            self._expect('RPAREN')
            return f

        if t.kind == 'IDENT':
            name = t.value
            self._consume()
            if self._peek().kind == 'LPAREN':
                self._consume()
                if self._peek().kind == 'RPAREN':
                    self._consume()
                    return Atom(name, ())
                args = self._parse_term_list()
                self._expect('RPAREN')
                return Atom(name, tuple(args))
            return Atom(name, ())

        raise SyntaxError(
            f"Unexpected token '{t.kind}'"
            + (f" ({t.value!r})" if t.value else "")
        )

    def _parse_quantifier(self, cls: type) -> Formula:
        var_tok = self._expect('IDENT')
        var = var_tok.value
        self._expect('DOT')

        # track shadowing so nested binders of the same name don't pollute scope
        was_bound = var in self._bound
        self._bound.add(var)
        body = self.parse_formula()
        if not was_bound:
            self._bound.discard(var)

        return cls(var, body)

    def _parse_term(self) -> Term:
        t = self._peek()
        if t.kind != 'IDENT':
            raise SyntaxError(f"Expected a term (identifier), got '{t.kind}'")
        name = t.value
        self._consume()
        if self._peek().kind == 'LPAREN':
            self._consume()
            if self._peek().kind == 'RPAREN':
                self._consume()
                return Fun(name, ())
            args = self._parse_term_list()
            self._expect('RPAREN')
            return Fun(name, tuple(args))
        return Var(name) if name in self._bound else Const(name)

    def _parse_term_list(self) -> List[Term]:
        terms = [self._parse_term()]
        while self._peek().kind == 'COMMA':
            self._consume()
            terms.append(self._parse_term())
        return terms


def parse(text: str) -> Formula:
    tokens = _tokenize(text.strip())
    parser = _Parser(tokens)
    formula = parser.parse_formula()
    if parser._peek().kind != 'EOF':
        tok = parser._peek()
        raise SyntaxError(
            f"Unexpected token after formula: '{tok.kind}'"
            + (f" ({tok.value!r})" if tok.value else "")
        )
    return formula


def parse_file(path: str) -> List[Formula]:
    formulae: List[Formula] = []
    with open(path, encoding='utf-8') as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            try:
                formulae.append(parse(line))
            except SyntaxError as exc:
                raise SyntaxError(f"Line {lineno}: {exc}") from exc
    return formulae
