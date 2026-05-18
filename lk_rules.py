from __future__ import annotations
from typing import Optional, Tuple, Dict, Set, List

from formula import (
    Formula, Term,
    Neg, And, Or, Impl, Forall, Exists,
    substitute, is_ground,
)
from sequent import Sequent, fresh_const


def _drop(t: Tuple[Formula, ...], i: int) -> Tuple[Formula, ...]:
    return t[:i] + t[i + 1:]


def _replace(t: Tuple[Formula, ...], i: int,
             *replacements: Formula) -> Tuple[Formula, ...]:
    return t[:i] + tuple(replacements) + t[i + 1:]


def apply_andL(seq: Sequent, i: int) -> Sequent:
    f = seq.ant[i]
    assert isinstance(f, And), f"andL expects And, got {type(f).__name__}"
    return Sequent(_replace(seq.ant, i, f.left, f.right), seq.suc)


def apply_orR(seq: Sequent, i: int) -> Sequent:
    f = seq.suc[i]
    assert isinstance(f, Or), f"orR expects Or, got {type(f).__name__}"
    return Sequent(seq.ant, _replace(seq.suc, i, f.left, f.right))


def apply_implR(seq: Sequent, i: int) -> Sequent:
    f = seq.suc[i]
    assert isinstance(f, Impl), f"implR expects Impl, got {type(f).__name__}"
    return Sequent(seq.ant + (f.left,), _replace(seq.suc, i, f.right))


def apply_negL(seq: Sequent, i: int) -> Sequent:
    f = seq.ant[i]
    assert isinstance(f, Neg), f"negL expects Neg, got {type(f).__name__}"
    return Sequent(_drop(seq.ant, i), seq.suc + (f.body,))


def apply_negR(seq: Sequent, i: int) -> Sequent:
    f = seq.suc[i]
    assert isinstance(f, Neg), f"negR expects Neg, got {type(f).__name__}"
    return Sequent(seq.ant + (f.body,), _drop(seq.suc, i))


# fresh constant introduction for the eigenvariable
def apply_forallR(seq: Sequent, i: int) -> Sequent:
    f = seq.suc[i]
    assert isinstance(f, Forall), f"forallR expects Forall, got {type(f).__name__}"
    c = fresh_const()
    instantiated = substitute(f.body, f.var, c)
    return Sequent(seq.ant, _replace(seq.suc, i, instantiated))


def apply_existsL(seq: Sequent, i: int) -> Sequent:
    f = seq.ant[i]
    assert isinstance(f, Exists), f"existsL expects Exists, got {type(f).__name__}"
    c = fresh_const()
    instantiated = substitute(f.body, f.var, c)
    return Sequent(_replace(seq.ant, i, instantiated), seq.suc)


def apply_andR(seq: Sequent, i: int) -> Tuple[Sequent, Sequent]:
    f = seq.suc[i]
    assert isinstance(f, And), f"andR expects And, got {type(f).__name__}"
    rest = _drop(seq.suc, i)
    return (Sequent(seq.ant, (f.left,) + rest),
            Sequent(seq.ant, (f.right,) + rest))


def apply_orL(seq: Sequent, i: int) -> Tuple[Sequent, Sequent]:
    f = seq.ant[i]
    assert isinstance(f, Or), f"orL expects Or, got {type(f).__name__}"
    rest = _drop(seq.ant, i)
    return (Sequent(rest + (f.left,),  seq.suc),
            Sequent(rest + (f.right,), seq.suc))


def apply_implL(seq: Sequent, i: int) -> Tuple[Sequent, Sequent]:
    f = seq.ant[i]
    assert isinstance(f, Impl), f"implL expects Impl, got {type(f).__name__}"
    rest = _drop(seq.ant, i)
    return (Sequent(rest, seq.suc + (f.left,)),
            Sequent(rest + (f.right,), seq.suc))


# original is kept so the same quantifier can be re-instantiated
def apply_forallL(seq: Sequent, i: int, term: Term) -> Sequent:
    f = seq.ant[i]
    assert isinstance(f, Forall), f"forallL expects Forall, got {type(f).__name__}"
    instance = substitute(f.body, f.var, term)
    return Sequent(seq.ant + (instance,), seq.suc)


def apply_existsR(seq: Sequent, i: int, term: Term) -> Sequent:
    f = seq.suc[i]
    assert isinstance(f, Exists), f"existsR expects Exists, got {type(f).__name__}"
    instance = substitute(f.body, f.var, term)
    return Sequent(seq.ant, seq.suc + (instance,))


# priority order matches Algorithm 2
def find_invertible_nonbranch(seq: Sequent) -> Optional[Tuple[str, int]]:
    for i, f in enumerate(seq.ant):
        if isinstance(f, And):
            return ('andL', i)
    for i, f in enumerate(seq.suc):
        if isinstance(f, Or):
            return ('orR', i)
    for i, f in enumerate(seq.suc):
        if isinstance(f, Impl):
            return ('implR', i)
    for i, f in enumerate(seq.ant):
        if isinstance(f, Neg):
            return ('negL', i)
    for i, f in enumerate(seq.suc):
        if isinstance(f, Neg):
            return ('negR', i)
    for i, f in enumerate(seq.suc):
        if isinstance(f, Forall):
            return ('forallR', i)
    for i, f in enumerate(seq.ant):
        if isinstance(f, Exists):
            return ('existsL', i)
    return None


def find_branching(seq: Sequent) -> Optional[Tuple[str, int]]:
    for i, f in enumerate(seq.suc):
        if isinstance(f, And):
            return ('andR', i)
    for i, f in enumerate(seq.ant):
        if isinstance(f, Or):
            return ('orL', i)
    for i, f in enumerate(seq.ant):
        if isinstance(f, Impl):
            return ('implL', i)
    return None


# prefer existing ground terms; fall back to fresh constants
def find_quantifier_inst(
    seq: Sequent,
    used: Dict[Formula, Set[Term]],
) -> Optional[Tuple[str, int, Term]]:
    ground_terms: List[Term] = [t for t in seq.all_subterms() if is_ground(t)]

    for i, f in enumerate(seq.ant):
        if isinstance(f, Forall):
            used_for_f = used.get(f, set())
            for t in ground_terms:
                if t not in used_for_f:
                    return ('forallL', i, t)

    for i, f in enumerate(seq.suc):
        if isinstance(f, Exists):
            used_for_f = used.get(f, set())
            for t in ground_terms:
                if t not in used_for_f:
                    return ('existsR', i, t)

    for i, f in enumerate(seq.ant):
        if isinstance(f, Forall):
            return ('forallL', i, fresh_const())

    for i, f in enumerate(seq.suc):
        if isinstance(f, Exists):
            return ('existsR', i, fresh_const())

    return None


NON_BRANCHING_APPLY = {
    'andL':     apply_andL,
    'orR':      apply_orR,
    'implR':    apply_implR,
    'negL':     apply_negL,
    'negR':     apply_negR,
    'forallR':  apply_forallR,
    'existsL':  apply_existsL,
}

BRANCHING_APPLY = {
    'andR':  apply_andR,
    'orL':   apply_orL,
    'implL': apply_implL,
}

QUANTIFIER_APPLY = {
    'forallL': apply_forallL,
    'existsR': apply_existsR,
}
