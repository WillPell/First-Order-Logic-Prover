from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple, List, FrozenSet

from formula import Formula, Term, Top, Bot, collect_subterms, pretty as _pretty


_counter: List[int] = [0]


def fresh_const(prefix: str = '_c') -> 'Const':  # type: ignore[name-defined]
    from formula import Const
    name = f'{prefix}{_counter[0]}'
    _counter[0] += 1
    return Const(name)


def reset_fresh() -> None:
    _counter[0] = 0


@dataclass(frozen=True)
class Sequent:
    ant: Tuple[Formula, ...]
    suc: Tuple[Formula, ...]

    def is_axiom(self) -> bool:
        ant_set, suc_set = self.side_sets()

        for f in suc_set:
            if f in ant_set:
                return True

        for f in suc_set:
            if isinstance(f, Top):
                return True

        for f in ant_set:
            if isinstance(f, Bot):
                return True

        return False

    # cached on the instance to avoid rebuilding on every axiom check
    def side_sets(self) -> 'Tuple[FrozenSet[Formula], FrozenSet[Formula]]':
        try:
            return self._sets  # type: ignore[attr-defined]
        except AttributeError:
            sets = (frozenset(self.ant), frozenset(self.suc))
            object.__setattr__(self, '_sets', sets)
            return sets

    def canonical_key(self) -> tuple:
        return self.side_sets()

    def all_subterms(self) -> List[Term]:
        seen: set = set()
        result: List[Term] = []
        for f in self.ant + self.suc:
            for t in collect_subterms(f):
                if t not in seen:
                    seen.add(t)
                    result.append(t)
        return result

    def __repr__(self) -> str:
        ant_str = ', '.join(_pretty(f) for f in self.ant) or '(empty)'
        suc_str = ', '.join(_pretty(f) for f in self.suc) or '(empty)'
        return f'{ant_str} ⊢ {suc_str}'
