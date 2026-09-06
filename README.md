# First-Order Logic Prover

A first-order logic theorem prover written in Python using sequent calculus.

The prover takes first-order logic formulas, builds a proof tree using LK-style inference rules, and attempts to determine whether the given statement can be proven.

## Features

* First-order logic parser
* Formula and term representation
* Sequent calculus proof search
* Proof tree generation
* Baseline and improved provers
* TPTP FOF file support
* Benchmarking and ablation testing
* Search limits and performance measurements

## Project Structure

```text
.
├── baseline.py      # Baseline prover
├── improved.py      # Improved prover
├── formula.py       # Formula and term classes
├── fol_parser.py    # FOL parser
├── sequent.py       # Sequent representation
├── lk_rules.py      # Sequent calculus rules
├── tptp.py          # TPTP FOF parser
├── benchmark.py     # Benchmarking and ablation tests
├── datasets/        # Test problems
├── figures/         # Benchmark results
└── tools/           # Supporting scripts
```

## How It Works

Formulas are first parsed into an internal representation. The prover then applies sequent calculus rules to break the problem down into smaller sequents.

A proof is complete when all branches of the proof tree close.

The `baseline.py` implementation provides the initial proof search algorithm, while `improved.py` adds several optimisations intended to reduce unnecessary search.

## TPTP

The prover supports problems in the **TPTP FOF (First-Order Form)** format.

TPTP problems can be loaded and converted into the internal formula representation before being passed to the prover.

## Benchmarking

`benchmark.py` is used to compare the baseline and improved provers across a collection of problems.

It can measure:

* Problems solved
* Execution time
* Number of proof-search steps
* Termination reason

It also includes ablation tests for comparing individual search optimisations.

## Requirements

Python 3.x

The core prover uses only the Python standard library.

