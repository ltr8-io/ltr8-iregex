"""The suite's strength: how many of the defects ``../differential/mutation_check.py`` plants in a
copy of the Python port the suite alone catches.

usage: mutants.py [--cases DIR] [--out DIR] [--python PY] [--jobs N] [--only NAME]...

Each mutant is the harness's: a copy of the Python port's package with one defect. The suite runs
on each as ``run_ports.py`` runs it on the port, and a mutant is caught when it fails a case. The
port itself must pass every case first. Prints, for each mutant, whether it is caught, how many
cases catch it and the first of them; exits 1 if a mutant the harness does not hold equivalent
survives.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from common import PYTHON_SRC, resolve_python_dependencies
from harness import python_runner, run_sharded
from mutation_check import EQUIVALENT, MUTANTS, make
from run import git_state

from run_ports import corpus_of, judge
from suite import CASES, HERE, load_suite


def failures(args, src: Path, suite: tuple[Path, list[dict]], out: Path) -> list[str]:
    """The ids of the cases the Python port in ``src`` fails."""
    corpus, cases = suite
    env = {"IREGEX_PYTHON_SRC": str(src)}
    run_sharded(python_runner(args.python), corpus, out, args.jobs, env)
    with out.open() as f:
        results = {r["id"]: r for r in map(json.loads, f)}
    return [case["id"] for i, case in enumerate(cases) if judge(case, results.get(i), "python")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--python", default="python3")
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--only", action="append")
    args = parser.parse_args()
    out = args.out.resolve() / "mutants"
    out.mkdir(parents=True, exist_ok=True)
    corpus = out / "suite.jsonl"
    suite = (corpus, corpus_of(load_suite(args.cases), corpus))
    versions = {
        "python port": git_state(PYTHON_SRC.parent),
        "python dependencies": resolve_python_dependencies(),
    }
    print(json.dumps(versions, indent=1))
    base = failures(args, PYTHON_SRC, suite, out / "port.jsonl")
    if base:
        raise SystemExit(f"the port itself fails {len(base)} cases, the first {base[0]}")
    survivors = []
    for name in args.only or MUTANTS:
        make(name, out / name)
        failed = failures(args, out / name, suite, out / f"{name}.jsonl")
        if not failed:
            survivors.append(name)
        note = " (equivalent)" if name in EQUIVALENT else ""
        verdict = f"caught by {len(failed)} cases, first {failed[0]}" if failed else "SURVIVED"
        print(f"{name:28} {verdict}{note}")
        sys.stdout.flush()
    unexpected = [name for name in survivors if name not in EQUIVALENT]
    total = len(args.only or MUTANTS)
    print(f"\n{total - len(survivors)} of {total} caught; unexpected survivors: {unexpected}")
    sys.exit(1 if unexpected else 0)


if __name__ == "__main__":
    main()
