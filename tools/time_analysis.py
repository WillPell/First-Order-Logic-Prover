from __future__ import annotations
import argparse
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

sys.setrecursionlimit(50000)
from tptp import load_tptp_problem
from fol_parser import parse
from baseline import prove
from improved import prove_improved, ImprovedConfig


def _load_dataset(name: str):
    dir_path = ROOT / "datasets" / name
    txt_path = ROOT / "datasets" / f"{name}.txt"
    out = []
    if dir_path.is_dir():
        for p in sorted(dir_path.rglob("*.p")):
            try:
                formula, status = load_tptp_problem(p)
            except (SyntaxError, ValueError):
                continue
            out.append((p.name, formula, status))
        return out
    if txt_path.is_file():
        with txt_path.open(encoding="utf-8") as fh:
            for lineno, raw in enumerate(fh, 1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                expected = True
                if line.startswith("!"):
                    expected = False
                    line = line[1:].strip()
                try:
                    f = parse(line)
                except SyntaxError:
                    continue
                status = "Theorem" if expected else "CounterSatisfiable"
                out.append((f"{name}.txt:L{lineno}", f, status))
        return out
    raise FileNotFoundError(name)


def main() -> int:
    ap = argparse.ArgumentParser(description="fair time comparison on the both-solved subset")
    ap.add_argument("--datasets", nargs="+", required=True)
    ap.add_argument("--max-steps", type=int, default=2000)
    ap.add_argument("--time-budget", type=float, default=5.0)
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()

    for ds_name in args.datasets:
        try:
            problems = _load_dataset(ds_name)
        except FileNotFoundError as e:
            print(f"WARN: dataset {e} not found", file=sys.stderr)
            continue

        b_times: dict = {}
        i_times: dict = {}
        b_steps: dict = {}
        i_steps: dict = {}
        b_proved: dict = {}
        i_proved: dict = {}

        for name, formula, status in problems:
            tlist = []
            r = None
            for _ in range(args.repeats):
                t0 = time.perf_counter()
                try:
                    r = prove(formula, max_steps=args.max_steps)
                except RecursionError:
                    r = None
                tlist.append((time.perf_counter() - t0) * 1000.0)
            tlist.sort()
            b_times[name] = tlist[len(tlist) // 2]
            b_steps[name] = r.steps if r is not None else 0
            b_proved[name] = r is not None and r.proven

            tlist = []
            r = None
            for _ in range(args.repeats):
                t0 = time.perf_counter()
                try:
                    r = prove_improved(formula, ImprovedConfig(
                        time_budget=args.time_budget,
                        max_steps=args.max_steps))
                except RecursionError:
                    r = None
                tlist.append((time.perf_counter() - t0) * 1000.0)
            tlist.sort()
            i_times[name] = tlist[len(tlist) // 2]
            i_steps[name] = r.steps if r is not None else 0
            i_proved[name] = r is not None and r.proven

        all_names = list(b_times.keys())
        both_solved = [n for n in all_names if b_proved[n] and i_proved[n]]
        improved_only = [n for n in all_names if i_proved[n] and not b_proved[n]]
        baseline_only = [n for n in all_names if b_proved[n] and not i_proved[n]]
        neither = [n for n in all_names
                   if not b_proved[n] and not i_proved[n]]

        print()
        print(f"=== {ds_name.upper()} — {len(all_names)} problems "
              f"(repeats={args.repeats}) ===")
        print(f"  Both solved:     {len(both_solved):>4}")
        print(f"  Improved only:   {len(improved_only):>4}")
        print(f"  Baseline only:   {len(baseline_only):>4}")
        print(f"  Neither:         {len(neither):>4}")
        print()

        if both_solved:
            bt = [b_times[n] for n in both_solved]
            it = [i_times[n] for n in both_solved]
            bs = [b_steps[n] for n in both_solved]
            iss = [i_steps[n] for n in both_solved]
            print("Time on the SAME problems (both solved):")
            print(f"  baseline mean    {statistics.mean(bt):>7.2f} ms   "
                  f"median {statistics.median(bt):>7.2f} ms   "
                  f"sum {sum(bt):>9.1f} ms")
            print(f"  improved mean    {statistics.mean(it):>7.2f} ms   "
                  f"median {statistics.median(it):>7.2f} ms   "
                  f"sum {sum(it):>9.1f} ms")
            print(f"  speedup (mean)   {statistics.mean(bt)/max(statistics.mean(it),1e-9):>7.2f}x")
            print(f"  speedup (median) {statistics.median(bt)/max(statistics.median(it),1e-9):>7.2f}x")
            print(f"  speedup (total)  {sum(bt)/max(sum(it),1e-9):>7.2f}x")
            print()
            print("Steps on the SAME problems (both solved):")
            print(f"  baseline mean steps {statistics.mean(bs):>6.1f}   "
                  f"median {statistics.median(bs):>5.0f}")
            print(f"  improved mean steps {statistics.mean(iss):>6.1f}   "
                  f"median {statistics.median(iss):>5.0f}")
            print(f"  step reduction      "
                  f"{100*(1-statistics.mean(iss)/max(statistics.mean(bs),1e-9)):>5.1f}%")
            print()

        if improved_only:
            it = [i_times[n] for n in improved_only]
            print(f"Improved-only wins: improved averaged {statistics.mean(it):.1f} ms "
                  f"(baseline timed out at {args.max_steps} steps)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
