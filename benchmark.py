from __future__ import annotations
import argparse
import csv
import sys
import time

sys.setrecursionlimit(50000)
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from fol_parser import parse
from formula import Formula
from baseline import prove
from improved import prove_improved, ImprovedConfig
from tptp import load_tptp_problem


@dataclass
class Problem:
    line_no: int
    text: str
    expected_proven: bool
    formula: Optional[Formula] = None
    source_file: str = ""


def load_dataset_txt(path: Path) -> List[Problem]:
    problems: List[Problem] = []
    with path.open(encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            expected = True
            if line.startswith("!"):
                expected = False
                line = line[1:].strip()
            problems.append(Problem(line_no=lineno, text=line,
                                    expected_proven=expected,
                                    source_file=path.name))
    return problems


_TPTP_PROVABLE_STATUS = {
    "Theorem", "Tautology", "EquivalentToTheorem",
    "ContradictoryAxioms",
}
_TPTP_UNPROVABLE_STATUS = {
    "CounterSatisfiable", "Satisfiable", "EquivalentToCounterSatisfiable",
    "NoConsequence",
}


def load_dataset_tptp(directory: Path) -> List[Problem]:
    problems: List[Problem] = []
    paths = sorted(directory.rglob("*.p"))
    for lineno, p in enumerate(paths, 1):
        try:
            formula, status = load_tptp_problem(p)
        except (SyntaxError, ValueError) as e:
            print(f"  WARN: {p.name} could not be loaded: {e}",
                  file=sys.stderr)
            continue
        if status in _TPTP_PROVABLE_STATUS:
            expected = True
        elif status in _TPTP_UNPROVABLE_STATUS:
            expected = False
        else:
            print(f"  WARN: {p.name} has Status={status!r}; skipping.",
                  file=sys.stderr)
            continue
        problems.append(Problem(
            line_no=lineno,
            text=p.name,
            expected_proven=expected,
            formula=formula,
            source_file=p.name,
        ))
    return problems


def load_dataset(name: str) -> Tuple[List[Problem], str]:
    dir_path = Path("datasets") / name
    txt_path = Path("datasets") / f"{name}.txt"
    if dir_path.is_dir():
        return load_dataset_tptp(dir_path), 'tptp'
    if txt_path.is_file():
        return load_dataset_txt(txt_path), 'txt'
    raise FileNotFoundError(
        f"Dataset {name!r} not found at {dir_path}/ or {txt_path}")


@dataclass
class Outcome:
    problem: Problem
    proven: bool
    expected_proven: bool
    correct: bool
    steps: int
    time_ms: float
    reason: str


# median over repeats reduces gc/context-switch noise
def _run(prover: Callable[[object], object],
         formula,
         repeats: int = 1) -> Tuple[bool, int, float, str]:
    times_ms: List[float] = []
    r = None
    for _ in range(max(1, repeats)):
        t0 = time.perf_counter()
        try:
            r = prover(formula)
        except RecursionError:
            from baseline import ProofNode, ProofResult
            from sequent import Sequent
            empty = Sequent(ant=(), suc=(formula,))
            r = ProofResult(False, ProofNode.open_leaf(empty, 'recursion_error'),
                            0, 'recursion_error')
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    times_ms.sort()
    median_ms = times_ms[len(times_ms) // 2]
    return r.proven, r.steps, median_ms, r.reason


def run_method(problems: List[Problem],
               prover: Callable[[object], object],
               repeats: int = 1) -> List[Outcome]:
    outcomes: List[Outcome] = []
    for p in problems:
        if p.formula is not None:
            f = p.formula
        else:
            try:
                f = parse(p.text)
            except SyntaxError as e:
                outcomes.append(Outcome(p, False, p.expected_proven, False,
                                        0, 0.0, f"parse_error: {e}"))
                continue
        proven, steps, ms, reason = _run(prover, f, repeats=repeats)
        outcomes.append(Outcome(
            problem=p,
            proven=proven,
            expected_proven=p.expected_proven,
            correct=(proven == p.expected_proven),
            steps=steps,
            time_ms=ms,
            reason=reason,
        ))
    return outcomes


@dataclass
class Summary:
    label: str
    n_total: int
    n_correct: int
    n_proven: int
    n_expected_proven: int
    solved_correctly: int
    rejected_correctly: int
    mean_time_ms_on_solved: float
    mean_steps_on_solved: float
    median_time_ms_on_solved: float


def summarise(label: str, outcomes: List[Outcome]) -> Summary:
    solved = [o for o in outcomes if o.proven and o.expected_proven]
    rejected = [o for o in outcomes if (not o.proven) and (not o.expected_proven)]
    times = sorted(o.time_ms for o in solved)
    steps = [o.steps for o in solved]
    return Summary(
        label=label,
        n_total=len(outcomes),
        n_correct=sum(1 for o in outcomes if o.correct),
        n_proven=sum(1 for o in outcomes if o.proven),
        n_expected_proven=sum(1 for o in outcomes if o.expected_proven),
        solved_correctly=len(solved),
        rejected_correctly=len(rejected),
        mean_time_ms_on_solved=(sum(o.time_ms for o in solved) / len(solved)
                                if solved else 0.0),
        mean_steps_on_solved=(sum(steps) / len(steps)) if steps else 0.0,
        median_time_ms_on_solved=(times[len(times) // 2] if times else 0.0),
    )


def print_summary_row(s: Summary) -> None:
    pct = 100.0 * s.n_correct / max(1, s.n_total)
    print(
        f"  {s.label:<40} "
        f"correct {s.n_correct:>3}/{s.n_total:<3} ({pct:>5.1f}%)  "
        f"solved {s.solved_correctly:>3}/{s.n_expected_proven:<3}  "
        f"rejected {s.rejected_correctly:>3}/{s.n_total - s.n_expected_proven:<3}  "
        f"mean {s.mean_time_ms_on_solved:>7.2f}ms  "
        f"steps {s.mean_steps_on_solved:>6.1f}"
    )


def print_dataset_header(name: str, n_problems: int) -> None:
    print()
    print(f"=== {name.upper()}  ({n_problems} problems) ===")


def dump_csv(path: Path,
             rows: List[Tuple[str, str, Outcome]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "method", "line", "formula",
                    "expected_proven", "proven", "correct",
                    "steps", "time_ms", "reason"])
        for dataset, method, o in rows:
            w.writerow([
                dataset, method, o.problem.line_no, o.problem.text,
                o.expected_proven, o.proven, o.correct,
                o.steps, f"{o.time_ms:.3f}", o.reason,
            ])


def make_methods(max_steps: int,
                 time_budget: float,
                 ablation: bool) -> List[Tuple[str, Callable]]:
    methods: List[Tuple[str, Callable]] = [
        ("baseline (Algorithm 2)",
         lambda f: prove(f, max_steps=max_steps)),
        ("improved (both enhancements)",
         lambda f: prove_improved(f, ImprovedConfig(
             time_budget=time_budget, max_steps=max_steps))),
    ]
    if ablation:
        methods += [
            ("improved   – branch lookahead off",
             lambda f: prove_improved(f, ImprovedConfig(
                 branch_close_lookahead=False,
                 time_budget=time_budget, max_steps=max_steps))),
            ("improved   – memoisation off",
             lambda f: prove_improved(f, ImprovedConfig(
                 memoisation=False,
                 time_budget=time_budget, max_steps=max_steps))),
            ("improved   – exact memo only (no subsumption)",
             lambda f: prove_improved(f, ImprovedConfig(
                 memo_subsumption=False,
                 time_budget=time_budget, max_steps=max_steps))),
        ]
    return methods


def main() -> int:
    ap = argparse.ArgumentParser(description="benchmark baseline vs improved on a set of problems")
    ap.add_argument("--datasets", nargs="+",
                    default=["primary"])
    ap.add_argument("--max-steps", type=int, default=1000)
    ap.add_argument("--time-budget", type=float, default=5.0)
    ap.add_argument("--csv", type=Path, default=None)
    ap.add_argument("--ablation", action="store_true")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--budget-sweep", nargs="+", type=int, default=None,
                    metavar="N")
    args = ap.parse_args()

    if args.budget_sweep is not None:
        return _run_budget_sweep(args)

    methods = make_methods(args.max_steps, args.time_budget, args.ablation)
    csv_rows: List[Tuple[str, str, Outcome]] = []
    all_summaries: List[Tuple[str, Summary]] = []

    for ds_name in args.datasets:
        try:
            problems, kind = load_dataset(ds_name)
        except FileNotFoundError as e:
            print(f"WARNING: {e}, skipping", file=sys.stderr)
            continue
        print_dataset_header(f"{ds_name} [{kind}]", len(problems))

        for label, prover_fn in methods:
            outcomes = run_method(problems, prover_fn, repeats=args.repeats)
            s = summarise(label, outcomes)
            print_summary_row(s)
            all_summaries.append((ds_name, s))
            for o in outcomes:
                csv_rows.append((ds_name, label, o))

    print()
    print(f"Total methods × datasets: {len(all_summaries)}")
    if args.csv is not None:
        dump_csv(args.csv, csv_rows)
        print(f"Per-formula results written to {args.csv}")

    return 0


def _run_budget_sweep(args) -> int:
    budgets: List[int] = sorted(set(args.budget_sweep))

    for ds_name in args.datasets:
        try:
            problems, _ = load_dataset(ds_name)
        except FileNotFoundError as e:
            print(f"WARNING: {e}", file=sys.stderr)
            continue
        positives = [p for p in problems if p.expected_proven]
        total = len(positives)
        print()
        print(f"=== {ds_name.upper()}  (budget sweep, {total} tautologies) ===")
        print(f"  {'budget':<10}{'baseline':<14}{'improved':<14}{'differential'}")
        print(f"  {'-' * 50}")

        for budget in budgets:
            b_solved = 0
            i_solved = 0
            for p in positives:
                if p.formula is not None:
                    formula = p.formula
                else:
                    try:
                        formula = parse(p.text)
                    except SyntaxError:
                        continue
                rb = prove(formula, max_steps=budget)
                ri = prove_improved(formula, ImprovedConfig(
                    time_budget=args.time_budget, max_steps=budget))
                if rb.proven:
                    b_solved += 1
                if ri.proven:
                    i_solved += 1
            diff = i_solved - b_solved
            sign = "+" if diff >= 0 else ""
            print(f"  {budget:<10}{b_solved}/{total:<12}{i_solved}/{total:<12}{sign}{diff}")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
