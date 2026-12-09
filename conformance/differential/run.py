"""Generates a corpus, runs the Python and TypeScript ports on it, and compares their answers.

usage: run.py [--full] [--out DIR] [--python PY] [--node NODE] [--jobs N]
              [--also-python PY]... [--low-recursion] [--typescript-dist]
              [--scale S] [--fixed-stride K]

Without ``--full`` the corpus is small (a few thousand patterns). ``--full`` is the full corpus,
its derived corpora (calllog, padded, padcount) and the Python run again with a low recursion
limit. ``--also-python`` runs the Python side of the corpus again on another interpreter, which
must answer exactly as ``--python`` does. All output goes to ``--out`` (default ``out/`` beside
this script). Exits 1 if any comparison finds a disagreement.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from common import HERE, PYTHON_SRC, TYPESCRIPT
from harness import compare, python_runner, run_sharded, typescript_runner


def git_state(repo: Path) -> dict:
    def git(*args: str) -> str:
        command = ["git", "-C", str(repo), *args]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        return done.stdout.strip()

    return {
        "path": str(repo),
        "commit": git("rev-parse", "HEAD"),
        "uncommitted changes": bool(git("status", "--porcelain")),
        "uncommitted changes under src": bool(git("status", "--porcelain", "--", "src")),
    }


def version_of(program: str) -> str:
    done = subprocess.run([program, "--version"], capture_output=True, text=True, check=False)
    return done.stdout.strip()


def typescript_library(out: Path, node: str, use_dist: bool) -> Path:
    """A fresh ESM build of the TypeScript port's src/, made with the port's own esbuild into the
    output directory; or, asked for, the port's dist/index.js as it stands."""
    if use_dist:
        return TYPESCRIPT / "dist" / "index.js"
    esbuild = TYPESCRIPT / "node_modules" / ".bin" / "esbuild"
    if not esbuild.exists():
        raise SystemExit(f"{esbuild} is missing: run npm ci in the port, or pass --typescript-dist")
    library = out / "typescript" / "index.js"
    subprocess.run(
        [str(esbuild), str(TYPESCRIPT / "src" / "index.ts"), "--bundle", "--format=esm",
         "--target=es2023", f"--outfile={library}", "--log-level=warning"],
        check=True,
    )  # fmt: skip
    return library


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--python", default="python3")
    parser.add_argument("--node", default="node")
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--also-python", action="append", default=[])
    parser.add_argument("--low-recursion", action="store_true")
    parser.add_argument("--typescript-dist", action="store_true")
    parser.add_argument("--scale", type=float)
    parser.add_argument("--fixed-stride", type=int)
    args = parser.parse_args()
    scale = args.scale if args.scale is not None else 1.0 if args.full else 0.01
    stride = args.fixed_stride if args.fixed_stride is not None else 1 if args.full else 10
    out = args.out.resolve()
    (out / "results").mkdir(parents=True, exist_ok=True)

    versions = {
        "python port": git_state(PYTHON_SRC.parent),
        "typescript port": git_state(TYPESCRIPT),
        "python": version_of(args.python),
        "node": version_of(args.node),
    }
    (out / "versions.json").write_text(json.dumps(versions, indent=1) + "\n")
    print(json.dumps(versions, indent=1))

    library = typescript_library(out, args.node, args.typescript_dist)
    stable = out / "stable.json"
    subprocess.run(
        [args.python, str(HERE / "stable_categories.py"), str(stable), "--node", args.node]
        + [arg for py in [args.python, *args.also_python] for arg in ("--python", py)],
        check=True,
    )
    corpus = out / "corpus.jsonl"
    subprocess.run(
        [args.python, str(HERE / "generate.py"), str(corpus), "--scale", str(scale),
         "--fixed-stride", str(stride), "--stable", str(stable)],
        check=True,
    )  # fmt: skip
    corpora = [corpus]
    if args.full:
        subprocess.run([args.python, str(HERE / "derive.py"), str(corpus), str(out)], check=True)
        corpora += [out / "calllog.jsonl", out / "padded.jsonl", out / "padcount.jsonl"]

    agree = True
    results = out / "results"
    for c in corpora:
        py = results / f"{c.stem}.python.jsonl"
        ts = results / f"{c.stem}.typescript.jsonl"
        run_sharded(python_runner(args.python), c, py, args.jobs)
        run_sharded(typescript_runner(args.node, library), c, ts, args.jobs)
        same, summary = compare(c, py, ts, results / f"{c.stem}.compare.txt")
        agree &= same
        print(f"\n## {c.name}: Python against TypeScript\n{summary}")

    reruns = [(py, f"python-{i}", None) for i, py in enumerate(args.also_python, 1)]
    if args.full or args.low_recursion:
        reruns.append((args.python, "python-low-recursion", {"IREGEX_LOW_RECURSION": "1"}))
    main_results = results / "corpus.python.jsonl"
    for python, tag, env in reruns:
        rerun = results / f"corpus.{tag}.jsonl"
        run_sharded(python_runner(python), corpus, rerun, args.jobs, env)
        report = results / f"corpus.{tag}.compare.txt"
        same, summary = compare(corpus, rerun, main_results, report, same=True)
        agree &= same
        print(f"\n## corpus.jsonl: {tag} ({python}) against {args.python}, exactly\n{summary}")

    print("\nall agree" if agree else f"\nDISAGREEMENTS: see the .compare.txt files in {results}")
    sys.exit(0 if agree else 1)


if __name__ == "__main__":
    main()
