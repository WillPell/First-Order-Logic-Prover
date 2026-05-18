from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from formula import And, Or, Impl, Top, Bot, Formula
from sequent import Sequent, reset_fresh
from lk_rules import (
    find_invertible_nonbranch, find_branching, find_quantifier_inst,
    NON_BRANCHING_APPLY, BRANCHING_APPLY, QUANTIFIER_APPLY,
)
from baseline import ProofNode, ProofResult, _copy_used, UsedTerms


@dataclass
class ImprovedConfig:
    branch_close_lookahead: bool = True
    memoisation: bool = True
    memo_subsumption: bool = True
    memo_subsumption_cap: int = 500
    time_budget: float = 5.0
    max_steps: int = 10000


def prove_improved(formula: Formula,
                   config: Optional[ImprovedConfig] = None) -> ProofResult:
    if config is None:
        config = ImprovedConfig()
    reset_fresh()
    start = time.perf_counter()
    initial = Sequent(ant=(), suc=(formula,))

    counter = [0]
    memo_exact: Dict[tuple, bool] = {}
    memo_sub: Dict[Tuple[int, int], List[Tuple[frozenset, frozenset]]] = {}
    memo_sub_count = [0]
    tree = _prove(initial, used={}, counter=counter, config=config,
                  start=start, memo_exact=memo_exact,
                  memo_sub=memo_sub, memo_sub_count=memo_sub_count)

    if tree.closed:
        return ProofResult(True, tree, counter[0], 'closed')
    reasons = _open_leaf_reasons(tree)
    for cand in ('time_limit', 'step_limit', 'stuck'):
        if cand in reasons:
            return ProofResult(False, tree, counter[0], cand)
    return ProofResult(False, tree, counter[0], 'stuck')


def _prove(seq: Sequent,
           used: UsedTerms,
           counter: List[int],
           config: ImprovedConfig,
           start: float,
           memo_exact: Dict[tuple, bool],
           memo_sub: Dict[Tuple[int, int], List[Tuple[frozenset, frozenset]]],
           memo_sub_count: List[int]) -> ProofNode:

    counter[0] += 1
    if counter[0] > config.max_steps:
        return ProofNode.open_leaf(seq, 'step_limit')
    # only check wall clock every 64 steps to avoid perf_counter overhead
    if (counter[0] & 63) == 0 and time.perf_counter() - start > config.time_budget:
        return ProofNode.open_leaf(seq, 'time_limit')

    memo_key: Optional[tuple] = seq.canonical_key() if config.memoisation else None
    if memo_key is not None and _memo_hit(memo_key, memo_exact, memo_sub, config):
        return ProofNode(seq, 'memo', (), True)

    if seq.is_axiom():
        return _remember(ProofNode.closed_leaf(seq),
                         memo_exact, memo_sub, memo_sub_count, memo_key, config)

    rb = find_invertible_nonbranch(seq)
    if rb is not None:
        rule, idx = rb
        new_seq = NON_BRANCHING_APPLY[rule](seq, idx)
        child = _prove(new_seq, used, counter, config, start,
                       memo_exact, memo_sub, memo_sub_count)
        return _remember(ProofNode.internal(seq, rule, [child]),
                         memo_exact, memo_sub, memo_sub_count, memo_key, config)

    br = _choose_branching(seq, config)
    if br is not None:
        rule, idx = br
        s_left, s_right = BRANCHING_APPLY[rule](seq, idx)
        c_left = _prove(s_left, _copy_used(used), counter, config, start,
                        memo_exact, memo_sub, memo_sub_count)
        c_right = _prove(s_right, _copy_used(used), counter, config, start,
                         memo_exact, memo_sub, memo_sub_count)
        return _remember(ProofNode.internal(seq, rule, [c_left, c_right]),
                         memo_exact, memo_sub, memo_sub_count, memo_key, config)

    qi = find_quantifier_inst(seq, used)
    if qi is not None:
        rule, idx, term = qi
        principal = seq.ant[idx] if rule == 'forallL' else seq.suc[idx]
        used.setdefault(principal, set()).add(term)
        new_seq = QUANTIFIER_APPLY[rule](seq, idx, term)
        child = _prove(new_seq, used, counter, config, start,
                       memo_exact, memo_sub, memo_sub_count)
        return _remember(ProofNode.internal(seq, rule, [child]),
                         memo_exact, memo_sub, memo_sub_count, memo_key, config)

    # failures aren't memoised since a stuck node may close elsewhere
    return ProofNode.open_leaf(seq, 'stuck')


def _memo_hit(memo_key: tuple,
              memo_exact: Dict[tuple, bool],
              memo_sub: Dict[Tuple[int, int], List[Tuple[frozenset, frozenset]]],
              config: ImprovedConfig) -> bool:
    if memo_key in memo_exact:
        return True
    if not config.memo_subsumption:
        return False
    ant_S, suc_S = memo_key
    len_a, len_s = len(ant_S), len(suc_S)
    # only scan buckets that could possibly subsume the query
    for (sz_a, sz_s), entries in memo_sub.items():
        if sz_a > len_a or sz_s > len_s:
            continue
        for ant_P, suc_P in entries:
            if ant_P <= ant_S and suc_P <= suc_S:
                return True
    return False


def _remember(node: ProofNode,
              memo_exact: Dict[tuple, bool],
              memo_sub: Dict[Tuple[int, int], List[Tuple[frozenset, frozenset]]],
              memo_sub_count: List[int],
              key: Optional[tuple],
              config: ImprovedConfig) -> ProofNode:
    if key is None or not node.closed:
        return node
    memo_exact[key] = True
    if (config.memo_subsumption
            and memo_sub_count[0] < config.memo_subsumption_cap):
        ant_P, suc_P = key
        memo_sub.setdefault((len(ant_P), len(suc_P)), []).append(key)
        memo_sub_count[0] += 1
    return node


def _axiom_closes(ant_set: frozenset, suc_set: frozenset) -> bool:
    if not ant_set.isdisjoint(suc_set):
        return True
    for f in suc_set:
        if isinstance(f, Top):
            return True
    for f in ant_set:
        if isinstance(f, Bot):
            return True
    return False


# pick a branching rule, preferring one whose children close immediately
def _choose_branching(seq: Sequent,
                      config: ImprovedConfig
                      ) -> Optional[Tuple[str, int]]:
    if not config.branch_close_lookahead:
        return find_branching(seq)

    candidates = _all_branching_candidates(seq)
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]

    ant_set, suc_set = seq.side_sets()
    best_partial: Optional[Tuple[str, int]] = None

    for rule, idx in candidates:
        if rule == 'andR':
            principal = seq.suc[idx]
            base_suc = suc_set - {principal}
            left_closes = _axiom_closes(ant_set, base_suc | {principal.left})
            right_closes = _axiom_closes(ant_set, base_suc | {principal.right})
        elif rule == 'orL':
            principal = seq.ant[idx]
            base_ant = ant_set - {principal}
            left_closes = _axiom_closes(base_ant | {principal.left}, suc_set)
            right_closes = _axiom_closes(base_ant | {principal.right}, suc_set)
        else:
            principal = seq.ant[idx]
            base_ant = ant_set - {principal}
            left_closes = _axiom_closes(base_ant, suc_set | {principal.left})
            right_closes = _axiom_closes(base_ant | {principal.right}, suc_set)

        if left_closes and right_closes:
            return (rule, idx)
        if (left_closes or right_closes) and best_partial is None:
            best_partial = (rule, idx)

    if best_partial is not None:
        return best_partial
    return candidates[0]


def _all_branching_candidates(seq: Sequent) -> List[Tuple[str, int]]:
    out: List[Tuple[str, int]] = []
    for i, f in enumerate(seq.suc):
        if isinstance(f, And):
            out.append(('andR', i))
    for i, f in enumerate(seq.ant):
        if isinstance(f, Or):
            out.append(('orL', i))
        if isinstance(f, Impl):
            out.append(('implL', i))
    return out


def _open_leaf_reasons(node: ProofNode) -> Set[str]:
    if not node.children:
        return set() if node.rule == 'axiom' else {node.rule}
    out: Set[str] = set()
    for c in node.children:
        out |= _open_leaf_reasons(c)
    return out
