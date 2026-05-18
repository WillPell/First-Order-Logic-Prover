from __future__ import annotations
from dataclasses import dataclass
from typing import Union, Tuple, FrozenSet, List


@dataclass(frozen=True)
class Var:
    name: str

@dataclass(frozen=True)
class Const:
    name: str

@dataclass(frozen=True)
class Fun:
    name: str
    args: Tuple[Term, ...]

Term = Union[Var, Const, Fun]


@dataclass(frozen=True)
class Top:
    pass

@dataclass(frozen=True)
class Bot:
    pass

@dataclass(frozen=True)
class Atom:
    pred: str
    args: Tuple[Term, ...]

@dataclass(frozen=True)
class Neg:
    body: Formula

@dataclass(frozen=True)
class And:
    left: Formula
    right: Formula

@dataclass(frozen=True)
class Or:
    left: Formula
    right: Formula

@dataclass(frozen=True)
class Impl:
    left: Formula
    right: Formula

@dataclass(frozen=True)
class Forall:
    var: str
    body: Formula

@dataclass(frozen=True)
class Exists:
    var: str
    body: Formula

Formula = Union[Top, Bot, Atom, Neg, And, Or, Impl, Forall, Exists]


def free_vars(formula: Formula) -> FrozenSet[str]:
    if isinstance(formula, (Top, Bot)):
        return frozenset()
    if isinstance(formula, Atom):
        result: FrozenSet[str] = frozenset()
        for t in formula.args:
            result = result | _term_free_vars(t)
        return result
    if isinstance(formula, Neg):
        return free_vars(formula.body)
    if isinstance(formula, (And, Or, Impl)):
        return free_vars(formula.left) | free_vars(formula.right)
    if isinstance(formula, (Forall, Exists)):
        return free_vars(formula.body) - {formula.var}
    raise TypeError(f"Unknown formula type: {type(formula)}")


def _term_free_vars(term: Term) -> FrozenSet[str]:
    if isinstance(term, Var):
        return frozenset({term.name})
    if isinstance(term, Const):
        return frozenset()
    if isinstance(term, Fun):
        result: FrozenSet[str] = frozenset()
        for t in term.args:
            result = result | _term_free_vars(t)
        return result
    raise TypeError(f"Unknown term type: {type(term)}")


def substitute(formula: Formula, var: str, replacement: Term) -> Formula:
    if isinstance(formula, (Top, Bot)):
        return formula
    if isinstance(formula, Atom):
        return Atom(formula.pred,
                    tuple(_subst_term(t, var, replacement) for t in formula.args))
    if isinstance(formula, Neg):
        return Neg(substitute(formula.body, var, replacement))
    if isinstance(formula, And):
        return And(substitute(formula.left, var, replacement),
                   substitute(formula.right, var, replacement))
    if isinstance(formula, Or):
        return Or(substitute(formula.left, var, replacement),
                  substitute(formula.right, var, replacement))
    if isinstance(formula, Impl):
        return Impl(substitute(formula.left, var, replacement),
                    substitute(formula.right, var, replacement))
    if isinstance(formula, (Forall, Exists)):
        if formula.var == var:
            return formula
        new_body = substitute(formula.body, var, replacement)
        return type(formula)(formula.var, new_body)
    raise TypeError(f"Unknown formula type: {type(formula)}")


def _subst_term(term: Term, var: str, replacement: Term) -> Term:
    if isinstance(term, Var):
        return replacement if term.name == var else term
    if isinstance(term, Const):
        return term
    if isinstance(term, Fun):
        return Fun(term.name,
                   tuple(_subst_term(t, var, replacement) for t in term.args))
    raise TypeError(f"Unknown term type: {type(term)}")


def is_ground(term: Term) -> bool:
    if isinstance(term, Var):
        return False
    if isinstance(term, Const):
        return True
    if isinstance(term, Fun):
        return all(is_ground(arg) for arg in term.args)
    raise TypeError(f"Unknown term type: {type(term)}")


def collect_subterms(formula: Formula) -> List[Term]:
    seen: set = set()
    result: List[Term] = []

    def _add(t: Term) -> None:
        if t not in seen:
            seen.add(t)
            result.append(t)
        if isinstance(t, Fun):
            for arg in t.args:
                _add(arg)

    def _scan(f: Formula) -> None:
        if isinstance(f, (Top, Bot)):
            pass
        elif isinstance(f, Atom):
            for t in f.args:
                _add(t)
        elif isinstance(f, Neg):
            _scan(f.body)
        elif isinstance(f, (And, Or, Impl)):
            _scan(f.left)
            _scan(f.right)
        elif isinstance(f, (Forall, Exists)):
            _scan(f.body)

    _scan(formula)
    return result


def pretty(formula: Formula) -> str:
    if isinstance(formula, Top):
        return '⊤'
    if isinstance(formula, Bot):
        return '⊥'
    if isinstance(formula, Atom):
        if not formula.args:
            return formula.pred
        return f"{formula.pred}({', '.join(_pretty_term(t) for t in formula.args)})"
    if isinstance(formula, Neg):
        return f'¬{pretty(formula.body)}'
    if isinstance(formula, And):
        return f'({pretty(formula.left)} ∧ {pretty(formula.right)})'
    if isinstance(formula, Or):
        return f'({pretty(formula.left)} ∨ {pretty(formula.right)})'
    if isinstance(formula, Impl):
        return f'({pretty(formula.left)} → {pretty(formula.right)})'
    if isinstance(formula, Forall):
        return f'∀{formula.var}.{pretty(formula.body)}'
    if isinstance(formula, Exists):
        return f'∃{formula.var}.{pretty(formula.body)}'
    raise TypeError(f"Unknown formula type: {type(formula)}")


def _pretty_term(term: Term) -> str:
    if isinstance(term, (Var, Const)):
        return term.name
    if isinstance(term, Fun):
        return f"{term.name}({', '.join(_pretty_term(t) for t in term.args)})"
    raise TypeError(f"Unknown term type: {type(term)}")
