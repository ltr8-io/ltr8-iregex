"""The stable set: the code points whose General_Category every host the ports support gives alike,
which a case judged by a port's default source may depend on (``cases/README.md``).

usage: stable.py (--write | --check) [--python PY]... [--jdk HOME]... [--node NODE]
                 [--rustc RUSTC] [--go GO]

Each ``--python`` is asked for every code point's category through ``unicodedata``, each ``--jdk``
through the Java port's default source, and ``--node`` through its own ``\\p{gc=..}``. ``--rustc``
compiles the Rust port and asks for its own table, whatever the compiler, and ``--go`` builds the Go
port and asks for the tables of that Go. ``--write`` writes ``stable-categories.json``: the hosts
and the runs of code points on which all of them agree, each with its category. ``--check`` asks the
hosts named, which need not be the ones the file was written from, and exits 1 if any gives a code
point of the set another category than the file records: a newer host has moved a category the suite
may depend on.
"""

from __future__ import annotations

import argparse
import json
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from harness import go_runner, java_runner, rust_runner
from run import go_binary, java_classes, rust_binary
from stable_categories import DUMP

from suite import HERE, STABLE, load_stable


def python_categories(python: str, tmp: Path) -> tuple[str, list[str | None]]:
    path = tmp / "python.pkl"
    subprocess.run([python, "-c", DUMP, str(path)], check=True)
    with path.open("rb") as f:
        version, cats = pickle.load(f)
    full = subprocess.run(
        [python, "-c", "import sys; print(sys.version.split()[0])"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()  # fmt: skip
    return f"python {full} ({version})", [None if c == "Cs" else c for c in cats]


def java_categories(home: Path, tmp: Path) -> tuple[str, list[str | None]]:
    out = tmp / f"java-{home.name}"
    classes, _ = java_classes(out, str(home / "bin" / "javac"))
    path = out / "categories.json"
    done = subprocess.run(
        [*java_runner(str(home / "bin" / "java"), classes), "--categories", str(path)],
        check=True, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    return done.stderr.strip(), json.loads(path.read_text())


def node_categories(node: str, tmp: Path) -> tuple[str, list[str | None]]:
    path = tmp / "node.json"
    done = subprocess.run(
        [node, str(HERE / "node_categories.mjs"), str(path)],
        check=True, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    return done.stderr.strip(), json.loads(path.read_text())


def runner_categories(runner: list[str], tmp: Path) -> tuple[str, list[str | None]]:
    path = tmp / "runner.json"
    done = subprocess.run(
        [*runner, "--categories", str(path)],
        check=True, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip
    return done.stderr.strip(), json.loads(path.read_text())


def ask_hosts(pythons, jdks, node, rustc, go) -> list[tuple[str, list[str | None]]]:
    with tempfile.TemporaryDirectory() as tmp:
        hosts = [python_categories(py, Path(tmp)) for py in pythons]
        hosts += [java_categories(Path(home), Path(tmp)) for home in jdks]
        if node:
            hosts.append(node_categories(node, Path(tmp)))
        if rustc:
            runner = rust_runner(rust_binary(Path(tmp), rustc)[0])
            hosts.append(runner_categories(runner, Path(tmp)))
        if go:
            hosts.append(runner_categories(go_runner(go_binary(Path(tmp), go)), Path(tmp)))
    for name, _ in hosts:
        print(name, file=sys.stderr)
    return hosts


def agreed_runs(hosts) -> list[list]:
    runs: list[list] = []
    tables = [cats for _, cats in hosts]
    for cp in range(0x110000):
        answers = {t[cp] for t in tables}
        cat = answers.pop() if len(answers) == 1 else None
        if cat is None:
            continue
        if runs and runs[-1][1] == cp - 1 and runs[-1][2] == cat:
            runs[-1][1] = cp
        else:
            runs.append([cp, cp, cat])
    return runs


def write(hosts, path: Path = STABLE) -> None:
    runs = agreed_runs(hosts)
    head = {
        "about": "The code points whose General_Category every host named gives alike, as runs of"
        " first and last code point and that category; written by stable.py.",
        "hosts": [name for name, _ in hosts],
    }
    lines = [json.dumps(run) for run in runs]
    text = json.dumps(head, indent=1)[:-2] + ',\n "runs": [\n' + ",\n".join(lines) + "\n]}\n"
    path.write_text(text, encoding="ascii")
    count = sum(b - a + 1 for a, b, _ in runs)
    print(f"{count} code points agree, in {len(runs)} runs", file=sys.stderr)


def check(hosts, path: Path = STABLE) -> list[str]:
    """Each host's answer that differs from the category the file records, as a message."""
    _, runs = load_stable(path)
    faults = []
    for name, cats in hosts:
        wrong = [(cp, cat) for a, b, cat in runs for cp in range(a, b + 1) if cats[cp] != cat]
        for cp, cat in wrong[:8]:
            faults.append(f"{name} gives U+{cp:04X} {cats[cp]}, the stable set records {cat}")
        if len(wrong) > 8:
            faults.append(f"{name}: {len(wrong) - 8} more")
    return faults


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--python", action="append", default=[])
    parser.add_argument("--jdk", action="append", default=[])
    parser.add_argument("--node")
    parser.add_argument("--rustc")
    parser.add_argument("--go")
    args = parser.parse_args()
    hosts = ask_hosts(args.python, args.jdk, args.node, args.rustc, args.go)
    if not hosts:
        parser.error("name at least one host")
    if args.write:
        write(hosts)
        return
    faults = check(hosts)
    for fault in faults:
        print(fault)
    print(f"{len(hosts)} hosts agree with the stable set" if not faults else "STABLE SET FAULTS")
    sys.exit(1 if faults else 0)


if __name__ == "__main__":
    main()
