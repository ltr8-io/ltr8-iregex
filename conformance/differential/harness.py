"""What run.py and mutation_check.py share: running a runner in shards and comparing results."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from common import HERE


def run_sharded(command: list[str], corpus: Path, out: Path, jobs: int, env=None) -> None:
    """Runs ``command CORPUS PART SHARD COUNT`` as ``jobs`` processes and joins their parts into
    ``out`` in shard order; every runner takes those arguments last."""
    parts = [out.with_name(f"{out.name}.part{i}") for i in range(jobs)]
    full_env = None if env is None else {**os.environ, **env}
    procs = [
        subprocess.Popen([*command, str(corpus), str(part), str(i), str(jobs)], env=full_env)
        for i, part in enumerate(parts)
    ]
    failed = [p.args for p in procs if p.wait() != 0]
    if failed:
        raise SystemExit(f"a runner failed: {failed[0]}")
    with out.open("wb") as joined:
        for part in parts:
            joined.write(part.read_bytes())
            part.unlink()


def python_runner(python: str) -> list[str]:
    return [python, str(HERE / "run_python.py")]


def typescript_runner(node: str, library: Path) -> list[str]:
    return [node, str(HERE / "run_typescript.mjs"), str(library)]


def compare(corpus: Path, a: Path, b: Path, report: Path, same: bool = False) -> tuple[bool, str]:
    """Runs compare.py, writes its whole report to ``report``, and returns whether the two agree
    and the report's summary: its counts and its line of disagreement kinds."""
    args = [sys.executable, str(HERE / "compare.py"), str(corpus), str(a), str(b)]
    if same:
        args.append("--same")
    done = subprocess.run(args, capture_output=True, text=True, check=False)
    report.write_text(done.stdout + done.stderr)
    if done.returncode not in (0, 1):
        raise SystemExit(f"compare.py failed:\n{done.stderr}")
    summary = done.stdout.split("\n==", 1)[0]
    return done.returncode == 0, summary
