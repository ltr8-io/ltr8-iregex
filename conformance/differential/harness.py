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


def java_runner(java: str, classes: Path) -> list[str]:
    """``classes`` holds ``lib``, the port compiled, ``runner``, run_java.java compiled, and
    ``jars``, the jars the port depends on."""
    jars = sorted(str(j) for j in (classes / "jars").glob("*.jar"))
    classpath = os.pathsep.join([str(classes / "lib"), str(classes / "runner"), *jars])
    return [java, "-cp", classpath, "RunJava"]


def rust_runner(binary: Path) -> list[str]:
    """``binary`` is run_rust.rs compiled against the port."""
    return [str(binary)]


def go_runner(binary: Path) -> list[str]:
    """``binary`` is run_go.go built against the port."""
    return [str(binary)]


def compare(
    corpus: Path, a: Path, b: Path, report: Path, ports: tuple[str, str] | None
) -> tuple[bool, str]:
    """Runs compare.py on the results of two ports, ``ports``, or of one port twice when ``ports``
    is None. Writes its whole report to ``report`` and the cases of each kind of disagreement
    beside it (``.diff.json``), and returns whether the two agree and the report's summary: its
    allowances, its counts and its line of disagreement kinds."""
    args = [sys.executable, str(HERE / "compare.py"), str(corpus), str(a), str(b)]
    args += ["--same"] if ports is None else ["--ports", ",".join(ports)]
    args += ["--diff", str(diff_of(report))]
    done = subprocess.run(args, capture_output=True, text=True, check=False)
    report.write_text(done.stdout + done.stderr)
    if done.returncode not in (0, 1):
        raise SystemExit(f"compare.py failed:\n{done.stderr}")
    summary = done.stdout.split("\n==", 1)[0]
    return done.returncode == 0, summary


def diff_of(report: Path) -> Path:
    """Where compare.py writes the cases of each kind of disagreement, beside its report."""
    return report.with_name(report.name.removesuffix(".txt") + ".diff.json")
