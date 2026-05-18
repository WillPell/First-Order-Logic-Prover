from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, Dict, Set, List

from formula import Formula, Term
from sequent import Sequent, reset_fresh
from lk_rules import (
    find_invertible_nonbranch,
    find_branching,
    find_quantifier_inst,
    NON_BRANCHING_APPLY,
    BRANCHING_APPLY,
    QUANTIFIER_APPLY,
)


@dataclass(frozen=True)
class ProofNode:
    sequent: Sequent
    rule: str
    children: Tuple['ProofNode', ...]
    closed: bool

    @staticmethod
    def closed_leaf(seq: Sequent) -> 'ProofNode':
        return ProofNode(seq, 'axiom', (), True)

    @staticmethod
    def open_leaf(seq: Sequent, reason: str) -> 'ProofNode':
        return ProofNode(seq, reason, (), False)

    @staticmethod
    def internal(seq: Sequent, rule: str,
                 children: List['ProofNode']) -> 'ProofNode':
        return ProofNode(
            sequent=seq,
            rule=rule,
            children=tuple(children),
            closed=all(c.closed for c in children),
        )


@dataclass
class ProofResult:
    proven: bool
    tree: ProofNode
    steps: int
    reason: str


def pretty_tree(node: ProofNode, indent: int = 0) -> str:
    pad = '  ' * indent
    mark = '✓' if node.closed else '✗'
    head = f"{pad}{mark} [{node.rule}] {node.sequent}"
    parts = [head]
    for child in node.children:
        parts.append(pretty_tree(child, indent + 1))
    return '\n'.join(parts)


UsedTerms = Dict[Formula, Set[Term]]


def _copy_used(used: UsedTerms) -> UsedTerms:
    return {k: set(v) for k, v in used.items()}


# main entry point
def prove(formula: Formula, max_steps: int = 1000) -> ProofResult:
    reset_fresh()
    initial = Sequent(ant=(), suc=(formula,))
    counter = [0]
    tree = _prove(initial, used={}, budget=max_steps, counter=counter)

    if tree.closed:
        reason = 'closed'
    elif counter[0] >= max_steps:
        reason = 'step_limit'
    else:
        reason = 'stuck'

    return ProofResult(
        proven=tree.closed,
        tree=tree,
        steps=counter[0],
        reason=reason,
    )


def _prove(seq: Sequent,
           used: UsedTerms,
           budget: int,
           counter: List[int]) -> ProofNode:
    if counter[0] >= budget:
        return ProofNode.open_leaf(seq, 'step_limit')
    counter[0] += 1

    if seq.is_axiom():
        return ProofNode.closed_leaf(seq)

    rb = find_invertible_nonbranch(seq)
    if rb is not None:
        rule, idx = rb
        new_seq = NON_BRANCHING_APPLY[rule](seq, idx)
        child = _prove(new_seq, used, budget, counter)
        return ProofNode.internal(seq, rule, [child])

    br = find_branching(seq)
    if br is not None:
        rule, idx = br
        s_left, s_right = BRANCHING_APPLY[rule](seq, idx)
        c_left  = _prove(s_left,  _copy_used(used), budget, counter)
        c_right = _prove(s_right, _copy_used(used), budget, counter)
        return ProofNode.internal(seq, rule, [c_left, c_right])

    qi = find_quantifier_inst(seq, used)
    if qi is not None:
        rule, idx, term = qi
        principal = seq.ant[idx] if rule == 'forallL' else seq.suc[idx]
        used.setdefault(principal, set()).add(term)
        new_seq = QUANTIFIER_APPLY[rule](seq, idx, term)
        child = _prove(new_seq, used, budget, counter)
        return ProofNode.internal(seq, rule, [child])

    return ProofNode.open_leaf(seq, 'stuck')
