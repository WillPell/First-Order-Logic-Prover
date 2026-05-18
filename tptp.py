from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Set, Tuple, Union

from formula import (
    Formula, Term,
    Atom, Top, Bot, Neg, And, Or, Impl, Forall, Exists,
    Var, Const, Fun,
)


@dataclass(frozen=True)
class TPTPStatement:
    name: str
    role: str
    formula: Formula


class _Tok:
    __slots__ = ('kind', 'value')
    def __init__(self, kind: str, value: str = '') -> None:
        self.kind = kind
        self.value = value
    def __repr__(self) -> str:
        return f"Tok({self.kind!r}, {self.value!r})"


def _tokenize(text: str) -> List[_Tok]:
    tokens: List[_Tok] = []
    i = 0
    n = len(text)

    while i < n:
        c = text[i]

        if c in ' \t\r\n':
            i += 1
            continue

        if c == '%':
            while i < n and text[i] != '\n':
                i += 1
            continue

        if c == '/' and i + 1 < n and text[i + 1] == '*':
            i += 2
            while i + 1 < n and not (text[i] == '*' and text[i + 1] == '/'):
                i += 1
            i += 2 if i + 1 < n else 1
            continue

        # longest match first for multi-char operators
        if text.startswith('<=>', i):
            tokens.append(_Tok('IFF')); i += 3; continue
        if text.startswith('=>', i):
            tokens.append(_Tok('IMPL')); i += 2; continue
        if text.startswith('<=', i):
            tokens.append(_Tok('REV_IMPL')); i += 2; continue
        if text.startswith('!=', i):
            tokens.append(_Tok('NOT_EQUALS')); i += 2; continue
        if text.startswith('~&', i) or text.startswith('~|', i) \
                or text.startswith('<~>', i):
            raise SyntaxError(
                f"Connective {text[i:i+3] if text[i+1]=='>' else text[i:i+2]!r} "
                f"is not supported at position {i}.")

        if c == '=':
            tokens.append(_Tok('EQUALS')); i += 1; continue

        single = {
            '~': 'NOT',  '&': 'AND',  '|': 'OR',
            '!': 'FORALL', '?': 'EXISTS',
            '(': 'LPAREN', ')': 'RPAREN',
            '[': 'LBRACKET', ']': 'RBRACKET',
            ',': 'COMMA', ':': 'COLON', '.': 'DOT',
        }
        if c in single:
            tokens.append(_Tok(single[c])); i += 1; continue

        if c.isalpha() or c == '_' or c == '$':
            j = i
            while j < n and (text[j].isalnum() or text[j] in '_$'):
                j += 1
            tokens.append(_Tok('IDENT', text[i:j]))
            i = j
            continue

        if c == "'":
            j = i + 1
            while j < n and text[j] != "'":
                j += 1
            if j >= n:
                raise SyntaxError(f"Unterminated quoted atom starting at {i}")
            tokens.append(_Tok('IDENT', text[i + 1:j]))
            i = j + 1
            continue

        if c.isdigit():
            j = i
            while j < n and (text[j].isdigit() or text[j] == '.'):
                j += 1
            tokens.append(_Tok('IDENT', text[i:j]))
            i = j
            continue

        raise SyntaxError(f"Unexpected character {c!r} at position {i}")

    tokens.append(_Tok('EOF'))
    return tokens


class _Parser:
    def __init__(self, tokens: List[_Tok]) -> None:
        self._tokens = tokens
        self._pos = 0
        self._bound: Set[str] = set()

    def _peek(self) -> _Tok:
        return self._tokens[self._pos]

    def _consume(self) -> _Tok:
        t = self._tokens[self._pos]
        self._pos += 1
        return t

    def _expect(self, kind: str) -> _Tok:
        t = self._consume()
        if t.kind != kind:
            raise SyntaxError(
                f"Expected token {kind!r}, got {t.kind!r}"
                + (f" ({t.value!r})" if t.value else ""))
        return t

    def parse_file(self) -> List[TPTPStatement]:
        statements: List[TPTPStatement] = []
        while self._peek().kind != 'EOF':
            stmt = self._parse_statement()
            if stmt is not None:
                statements.append(stmt)
        return statements

    def _parse_statement(self) -> Optional[TPTPStatement]:
        kw = self._consume()
        if kw.kind != 'IDENT':
            raise SyntaxError(
                f"Expected statement keyword (fof/cnf/include), "
                f"got {kw.kind!r}")
        if kw.value == 'include':
            raise SyntaxError(
                "include() directives are not supported. Use a "
                "self-contained TPTP file or inline the included axioms.")
        if kw.value in ('cnf', 'tff', 'thf'):
            raise SyntaxError(
                f"{kw.value}() statements are not supported "
                "(only fof). Convert to fof or pick a different problem.")
        if kw.value != 'fof':
            raise SyntaxError(
                f"Unexpected statement keyword {kw.value!r}; expected 'fof'.")

        self._expect('LPAREN')
        name_tok = self._expect('IDENT')
        self._expect('COMMA')
        role_tok = self._expect('IDENT')
        self._expect('COMMA')
        formula = self._parse_formula()
        # skip optional source/annotation tail
        while self._peek().kind == 'COMMA':
            self._consume()
            self._skip_balanced()
        self._expect('RPAREN')
        self._expect('DOT')
        return TPTPStatement(name=name_tok.value, role=role_tok.value,
                             formula=formula)

    def _skip_balanced(self) -> None:
        depth = 0
        while True:
            t = self._peek()
            if t.kind == 'EOF':
                return
            if t.kind in ('LPAREN', 'LBRACKET'):
                depth += 1
            elif t.kind in ('RPAREN', 'RBRACKET'):
                if depth == 0:
                    return
                depth -= 1
            elif t.kind == 'COMMA' and depth == 0:
                return
            self._consume()

    # precedence: <=> < => < | < & < ~ < quantifier/atom
    def _parse_formula(self) -> Formula:
        return self._parse_iff()

    def _parse_iff(self) -> Formula:
        left = self._parse_impl()
        if self._peek().kind == 'IFF':
            self._consume()
            right = self._parse_iff()
            # rewrite as (A => B) & (B => A) so the rest of the pipeline never sees iff
            return And(Impl(left, right), Impl(right, left))
        return left

    def _parse_impl(self) -> Formula:
        left = self._parse_or()
        if self._peek().kind == 'IMPL':
            self._consume()
            right = self._parse_impl()
            return Impl(left, right)
        if self._peek().kind == 'REV_IMPL':
            self._consume()
            right = self._parse_impl()
            return Impl(right, left)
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
        if self._peek().kind == 'FORALL':
            return self._parse_quantifier(Forall)
        if self._peek().kind == 'EXISTS':
            return self._parse_quantifier(Exists)
        return self._parse_primary()

    def _parse_quantifier(self, cls: type) -> Formula:
        self._consume()
        self._expect('LBRACKET')
        var_names: List[str] = []
        while True:
            tok = self._expect('IDENT')
            if not tok.value or not tok.value[0].isupper():
                raise SyntaxError(
                    f"Quantified variable must start with an uppercase "
                    f"letter; got {tok.value!r}.")
            var_names.append(tok.value)
            if self._peek().kind != 'COMMA':
                break
            self._consume()
        self._expect('RBRACKET')
        self._expect('COLON')

        was_bound = [v in self._bound for v in var_names]
        for v in var_names:
            self._bound.add(v)
        body = self._parse_unary()
        for v, wb in zip(var_names, was_bound):
            if not wb:
                self._bound.discard(v)

        # ! [X, Y] : φ  →  ∀x.∀y.φ
        result = body
        for v in reversed(var_names):
            result = cls(v, result)
        return result

    def _parse_primary(self) -> Formula:
        t = self._peek()

        if t.kind == 'LPAREN':
            self._consume()
            f = self._parse_formula()
            self._expect('RPAREN')
            return f

        if t.kind == 'IDENT':
            name = t.value
            if name == '$true':
                self._consume(); return Top()
            if name == '$false':
                self._consume(); return Bot()

            # tentatively parse as atom; reinterpret as term if followed by = / !=
            self._consume()

            term_or_atom: Union[Term, Atom]
            if name[0].isupper():
                term_or_atom = Var(name)
            elif self._peek().kind == 'LPAREN':
                self._consume()
                if self._peek().kind == 'RPAREN':
                    self._consume()
                    term_or_atom = Atom(name, ())
                else:
                    args = [self._parse_term()]
                    while self._peek().kind == 'COMMA':
                        self._consume()
                        args.append(self._parse_term())
                    self._expect('RPAREN')
                    term_or_atom = Atom(name, tuple(args))
            else:
                term_or_atom = Atom(name, ())

            nxt = self._peek().kind
            if nxt in ('EQUALS', 'NOT_EQUALS'):
                self._consume()
                lhs = _as_term(term_or_atom)
                rhs = self._parse_term()
                eq = Atom('=', (lhs, rhs))
                return Neg(eq) if nxt == 'NOT_EQUALS' else eq

            if isinstance(term_or_atom, Var):
                raise SyntaxError(
                    f"Variable {name!r} cannot appear at formula position; "
                    "TPTP requires predicate names to be lowercase.")
            return term_or_atom

        raise SyntaxError(
            f"Unexpected token in formula: {t.kind!r}"
            + (f" ({t.value!r})" if t.value else ""))

    def _parse_term(self) -> Term:
        tok = self._expect('IDENT')
        name = tok.value
        if not name:
            raise SyntaxError("Empty identifier in term position")
        if name[0].isupper():
            return Var(name)
        if self._peek().kind == 'LPAREN':
            self._consume()
            if self._peek().kind == 'RPAREN':
                self._consume()
                return Fun(name, ())
            args = [self._parse_term()]
            while self._peek().kind == 'COMMA':
                self._consume()
                args.append(self._parse_term())
            self._expect('RPAREN')
            return Fun(name, tuple(args))
        return Const(name)


# convert a tentatively-parsed atom back into a term (used by equality lookahead)
def _as_term(x: Union[Term, Atom]) -> Term:
    if isinstance(x, Var):
        return x
    if isinstance(x, Atom):
        if not x.args:
            return Const(x.pred)
        return Fun(x.pred, x.args)
    raise TypeError(
        f"Cannot reinterpret {type(x).__name__} as a term — "
        "this is a parser bug.")


def parse_tptp(text: str) -> List[TPTPStatement]:
    tokens = _tokenize(text)
    parser = _Parser(tokens)
    return parser.parse_file()


_PROBLEM_ROLES = {'axiom', 'hypothesis', 'lemma', 'definition'}


# returns (formula, expected_status); the formula is (axioms => conjecture) or just conjecture
def load_tptp_problem(path: Union[str, Path]) -> Tuple[Formula, str]:
    text = Path(path).read_text(encoding='utf-8')

    # pull Status header before tokenisation strips comments
    expected = "Unknown"
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('%') and 'Status' in line:
            parts = line.split(':', 1)
            if len(parts) == 2:
                expected = parts[1].strip()
                break

    statements = parse_tptp(text)
    axioms: List[Formula] = []
    conjecture: Optional[Formula] = None
    for stmt in statements:
        if stmt.role == 'conjecture':
            if conjecture is not None:
                raise ValueError(
                    f"Multiple conjectures in {path}: combine them or split "
                    "into multiple files.")
            conjecture = stmt.formula
        elif stmt.role in _PROBLEM_ROLES:
            axioms.append(stmt.formula)
        else:
            raise ValueError(
                f"Unsupported role {stmt.role!r} in {path}. "
                f"Supported roles: conjecture, {sorted(_PROBLEM_ROLES)}.")

    if conjecture is None:
        raise ValueError(f"No conjecture statement in {path}.")

    if not axioms:
        return conjecture, expected

    body: Formula = axioms[0]
    for ax in axioms[1:]:
        body = And(body, ax)
    return Impl(body, conjecture), expected


def formula_to_tptp(formula: Formula) -> str:
    return _f_to_tptp(formula, parent_prec=0)


# higher binds tighter
_PREC = {
    'iff':   0, 'impl': 1, 'or': 2, 'and': 3, 'unary': 4,
}


def _f_to_tptp(f: Formula, parent_prec: int) -> str:
    if isinstance(f, Top):
        return '$true'
    if isinstance(f, Bot):
        return '$false'

    if isinstance(f, Atom):
        # render equality with TPTP's native infix syntax
        if f.pred == '=' and len(f.args) == 2:
            return f"{_t_to_tptp(f.args[0])} = {_t_to_tptp(f.args[1])}"
        pred = f.pred.lower()
        if not f.args:
            return pred
        return f"{pred}({', '.join(_t_to_tptp(t) for t in f.args)})"

    if isinstance(f, Neg):
        inner = f.body
        if isinstance(inner, Atom) and inner.pred == '=' and len(inner.args) == 2:
            return f"{_t_to_tptp(inner.args[0])} != {_t_to_tptp(inner.args[1])}"
        return f"~ {_f_to_tptp(f.body, _PREC['unary'])}"

    if isinstance(f, And):
        s = (f"{_f_to_tptp(f.left, _PREC['and'])} & "
             f"{_f_to_tptp(f.right, _PREC['and'])}")
        return _wrap(s, _PREC['and'], parent_prec)

    if isinstance(f, Or):
        s = (f"{_f_to_tptp(f.left, _PREC['or'])} | "
             f"{_f_to_tptp(f.right, _PREC['or'])}")
        return _wrap(s, _PREC['or'], parent_prec)

    if isinstance(f, Impl):
        s = (f"{_f_to_tptp(f.left, _PREC['impl'] + 1)} => "
             f"{_f_to_tptp(f.right, _PREC['impl'])}")
        return _wrap(s, _PREC['impl'], parent_prec)

    if isinstance(f, Forall):
        body = _f_to_tptp(f.body, _PREC['unary'])
        return f"! [{f.var.upper()}] : {body}"

    if isinstance(f, Exists):
        body = _f_to_tptp(f.body, _PREC['unary'])
        return f"? [{f.var.upper()}] : {body}"

    raise TypeError(f"Cannot render formula of type {type(f).__name__}")


def _wrap(s: str, this_prec: int, parent_prec: int) -> str:
    return f"({s})" if this_prec < parent_prec else s


def _t_to_tptp(t: Term) -> str:
    if isinstance(t, Var):
        return t.name.upper()
    if isinstance(t, Const):
        return t.name.lower()
    if isinstance(t, Fun):
        if not t.args:
            return t.name.lower()
        return f"{t.name.lower()}({', '.join(_t_to_tptp(a) for a in t.args)})"
    raise TypeError(f"Cannot render term of type {type(t).__name__}")
