"""Code points whose General_Category is the same for every host in a run, for the host family,
which judges ``\\p{..}`` by each port's default source rather than the shared one.

usage: stable_categories.py OUT.json [--python PY]... [--java JAVA]... [--java-classes DIR]
                            [--rust BINARY] [--go BINARY] [--node NODE]

Every host that takes part in the run is named, and only those. Each ``--python`` interpreter is
asked for every code point's category through ``unicodedata``, and each ``--java`` through the Java
port's default source (``run_java.java --categories``, whose classes are in ``--java-classes``).
``--rust`` is run_rust.rs compiled, which is asked for the port's own table, and ``--go`` run_go.go
built, which is asked for its Go's (``--categories``). The code points on which all agree are
sampled, 150 a category, and ``--node``, if given, keeps those whose category its own ``\\p{gc=..}``
confirms. With none of ``--python``, ``--java``, ``--rust`` and ``--go``, the interpreter running
this is asked.
"""

from __future__ import annotations

import argparse
import json
import pickle
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from harness import go_runner, java_runner, rust_runner

HERE = Path(__file__).resolve().parent

DUMP = (
    "import pickle, sys, unicodedata\n"
    "cats = [unicodedata.category(chr(c)) for c in range(0x110000)]\n"
    "pickle.dump(('unicode ' + unicodedata.unidata_version, cats), open(sys.argv[1], 'wb'))\n"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--python", action="append", dest="pythons", default=[])
    parser.add_argument("--java", action="append", dest="javas", default=[])
    parser.add_argument("--java-classes", type=Path)
    parser.add_argument("--rust", type=Path)
    parser.add_argument("--go", type=Path)
    parser.add_argument("--node")
    args = parser.parse_args()
    others = args.javas or args.rust or args.go
    pythons = args.pythons or ([] if others else [sys.executable])
    if args.javas and args.java_classes is None:
        parser.error("--java needs --java-classes")
    with tempfile.TemporaryDirectory() as tmp:
        dumps = []
        for i, python in enumerate(pythons):
            path = Path(tmp) / f"python{i}.pkl"
            subprocess.run([python, "-c", DUMP, str(path)], check=True)
            with path.open("rb") as f:
                dumps.append(pickle.load(f))
        dumpers = [java_runner(java, args.java_classes) for java in args.javas]
        dumpers += [rust_runner(args.rust)] if args.rust else []
        dumpers += [go_runner(args.go)] if args.go else []
        for i, runner in enumerate(dumpers):
            path = Path(tmp) / f"runner{i}.json"
            done = subprocess.run(
                [*runner, "--categories", str(path)],
                check=True, stderr=subprocess.PIPE, text=True,
            )  # fmt: skip
            dumps.append((done.stderr.strip(), json.loads(path.read_text())))
        versions = [version for version, _ in dumps]
        same = [
            c
            for c in range(0x110000)
            if not 0xD800 <= c <= 0xDFFF and len({cats[c] for _, cats in dumps}) == 1
        ]
        by_cat: dict[str, list[int]] = {}
        first = dumps[0][1]
        for c in same:
            by_cat.setdefault(first[c], []).append(c)
        r = random.Random(1)
        pick = []
        for _cat, cps in sorted(by_cat.items()):
            pick += r.sample(cps, min(len(cps), 150))
        if args.node:
            candidates = Path(tmp) / "candidates.json"
            candidates.write_text(json.dumps([[c, first[c]] for c in pick]))
            subprocess.run(
                [args.node, str(HERE / "stable_categories.mjs"), str(candidates), args.out],
                check=True,
            )
        else:
            Path(args.out).write_text(json.dumps(pick))
    print(f"{versions}: {len(same)} code points agree", file=sys.stderr)


if __name__ == "__main__":
    main()
