"""Code points whose General_Category is the same for every host in a run, for the host family,
which judges ``\\p{..}`` by each port's default source rather than the shared one.

usage: stable_categories.py OUT.json [--python PY]... [--node NODE]

Each ``--python`` interpreter (default: the one running this) is asked for every code point's
category through ``unicodedata``; the code points on which all agree are sampled, 150 a category,
and ``node`` keeps those whose category its own ``\\p{gc=..}`` confirms.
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

HERE = Path(__file__).resolve().parent

DUMP = (
    "import pickle, sys, unicodedata\n"
    "cats = [unicodedata.category(chr(c)) for c in range(0x110000)]\n"
    "pickle.dump((unicodedata.unidata_version, cats), open(sys.argv[1], 'wb'))\n"
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--python", action="append", dest="pythons")
    parser.add_argument("--node", default="node")
    args = parser.parse_args()
    pythons = args.pythons or [sys.executable]
    with tempfile.TemporaryDirectory() as tmp:
        dumps = []
        for i, python in enumerate(pythons):
            path = Path(tmp) / f"{i}.pkl"
            subprocess.run([python, "-c", DUMP, str(path)], check=True)
            with path.open("rb") as f:
                dumps.append(pickle.load(f))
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
        candidates = Path(tmp) / "candidates.json"
        candidates.write_text(json.dumps([[c, first[c]] for c in pick]))
        subprocess.run(
            [args.node, str(HERE / "stable_categories.mjs"), str(candidates), args.out], check=True
        )
    print(f"unicode versions {versions}: {len(same)} code points agree", file=sys.stderr)


if __name__ == "__main__":
    main()
