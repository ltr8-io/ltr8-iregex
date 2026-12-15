"""Writes ``cases/corpus.json``: cases drawn from the differential harness's generator with its
fixed seed, each with the answers on which the Java, the TypeScript and the Python agree.

usage: freeze.py [--check] [--out DIR] [--jobs N] [--python PY] [--node NODE] [--jdk DIR]
                 [--ports PORT,...]

The generator makes its full corpus, its host family drawn from the stable set
(``stable-categories.json``) as ``stable_categories.py`` draws it. Of each family whose cases use
the shared source or the default one, every K-th case is kept, K the family's stride below; the
families of bad and throwing sources are left out, and the logging and counting sources are the
harness's derived corpora, which this does not draw on; the patterns about a length limit are the
suite's own, in ``lengths.json``. Each port's runner answers every case kept, and a case on which
any two ports differ, or on which one crashes, stops the run before anything is written. An accepted
case's inputs are split by verdict into matches and rejects; those holding a lone surrogate go to a
second case, its id the first's with ``.s`` after it, so that a reader that cannot hold a lone
surrogate skips only them. The same generator, stable set and strides make the same file, byte for
byte. ``--check`` writes nothing, and exits 1 if the file differs. ``--ports`` names the ports that
answer, the three by default: while a change to the answers moves through the ports one at a time,
the first to move writes the file, and the others are held to it as each moves.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from common import resolve_python_dependencies
from harness import java_runner, python_runner, run_sharded, typescript_runner
from run import java_classes, jdk_tool, typescript_library

from suite import (
    CASES,
    DIFFERENTIAL,
    PORTS,
    dump_family,
    has_category_escape,
    load_stable,
    ports,
    text,
)

STRIDES = {
    "grammar": 150,
    "mutated": 60,
    "truncated": 93,
    "random": 30,
    "prefix": 6,
    "limits": 10,
    "limits-optional": 10,
    "nesting": 10,
    "excerpt": 12,
    "bitset": 64,
    "shortcut-parse": 4,
    "shortcut-copy": 2,
    "shortcut-negclass": 1,
    "shortcut-accept": 1,
    "category": 4,
    "host": 2,
}
"""Each family drawn on, and its stride: every K-th of its cases is kept, the first included."""

ABOUT = (
    "Cases drawn with a fixed seed from the differential harness's generator, with the answers on"
    " which every port agrees; written by tools/freeze.py."
)


def host_sample() -> list[int]:
    """The code points ``stable_categories.py`` samples for the host family, from the stable
    set: 150 a category, drawn with its seed from the code points of each in order."""
    _, runs = load_stable()
    by_cat: dict[str, list[int]] = {}
    for a, b, cat in runs:
        by_cat.setdefault(cat, []).extend(range(a, b + 1))
    r = random.Random(1)
    pick: list[int] = []
    for _cat, cps in sorted(by_cat.items()):
        pick += r.sample(cps, min(len(cps), 150))
    return pick


def draw(work: Path) -> Path:
    """The generator's full corpus, and of it the cases kept, as a corpus for the runners."""
    stable = work / "stable.json"
    stable.write_text(json.dumps(host_sample()))
    full = work / "full.jsonl"
    subprocess.run(
        [sys.executable, str(DIFFERENTIAL / "generate.py"), str(full), "--stable", str(stable)],
        check=True, stderr=subprocess.DEVNULL,
    )  # fmt: skip
    kept = work / "kept.jsonl"
    seen: dict[str, int] = {}
    with full.open() as f, kept.open("w") as out:
        for line in f:
            family = json.loads(line)["f"]
            seen[family] = seen.get(family, 0) + 1
            stride = STRIDES.get(family)
            if stride is not None and (seen[family] - 1) % stride == 0:
                out.write(line)
    return kept


def same_answer(a: dict, b: dict) -> bool:
    keys = ("r", "c", "d", "pos", "msg", "m", "x")
    return all(a.get(k) == b.get(k) for k in keys)


def cases_of(corpus: Path, answers: dict[str, dict[int, dict]]) -> list[dict]:
    """Each case kept with the answer all the ports gave it; stops at any disagreement."""
    ports = list(answers)
    faults = []
    out: list[dict] = []
    with corpus.open() as f:
        for line in f:
            c = json.loads(line)
            given = [answers[port].get(c["id"]) for port in ports]
            if any(g is None or g["r"] == "crash" or g.get("encodingProblem") for g in given):
                faults.append(f"{c['f']} {c['id']}: a crash or no answer")
                continue
            first = given[0]
            if not all(same_answer(first, g) for g in given[1:]):
                faults.append(f"{c['f']} {c['id']}: the ports disagree")
                continue
            out.extend(to_cases(c, first))
    if faults:
        for fault in faults[:50]:
            print(fault)
        raise SystemExit(f"{len(faults)} cases on which the ports do not agree: nothing written")
    return out


def to_cases(c: dict, answer: dict) -> list[dict]:
    cid = f"corpus.{c['f']}.{c['id']}"
    pattern = text(c["p"])
    options = {"options": c["o"]} if "o" in c else {}
    if answer["r"] == "ref":
        refused = {"description": answer["d"], "position": answer["pos"], "message": answer["msg"]}
        return [{"id": cid, "pattern": pattern, **options, "refused": refused}]
    if answer["r"] != "acc":
        raise SystemExit(f"{cid}: refused for its length, which no family drawn on means to ask")
    shared = c.get("src") is None and has_category_escape(c["p"])
    plain: tuple[list, list] = ([], [])
    lone: tuple[list, list] = ([], [])
    for cps, verdict in zip(c["in"], answer["m"], strict=True):
        value = text(cps)
        side = lone if isinstance(value, list) else plain
        side[0 if verdict is True else 1].append(value)
    out = []
    for suffix, (m, r) in (("", plain), (".s", lone)):
        if suffix and not (m or r):
            continue
        case: dict = {"id": cid + suffix, "pattern": pattern}
        if shared:
            case["categories"] = "shared"
        case.update(options)
        case["accepted"] = {"matches": m, "rejects": r}
        out.append(case)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--python", default="python3")
    parser.add_argument("--node", default="node")
    parser.add_argument("--jdk", type=Path)
    parser.add_argument("--ports", type=ports, default=list(PORTS))
    args = parser.parse_args()
    jdk = args.jdk or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
    with tempfile.TemporaryDirectory() as tmp:
        work = (args.out or Path(tmp)).resolve()
        work.mkdir(parents=True, exist_ok=True)
        kept = draw(work)
        if "python" in args.ports:
            dependencies = {"python dependencies": resolve_python_dependencies()}
            print(json.dumps(dependencies, indent=1), file=sys.stderr)
        runners = {
            "python": lambda: python_runner(args.python),
            "typescript": lambda: typescript_runner(args.node, typescript_library(work, False)),
            "java": lambda: java_runner(
                jdk_tool(jdk, "java"), java_classes(work, jdk_tool(jdk, "javac"))[0]
            ),
        }
        answers = {}
        for port in args.ports:
            result = work / f"kept.{port}.jsonl"
            run_sharded(runners[port](), kept, result, args.jobs)
            with result.open() as f:
                answers[port] = {r["id"]: r for r in map(json.loads, f)}
        cases = cases_of(kept, answers)
    content = dump_family("corpus", ABOUT, cases)
    path = CASES / "corpus.json"
    print(f"{len(cases)} cases, {len(content):,} bytes", file=sys.stderr)
    if args.check:
        same = path.exists() and path.read_text(encoding="ascii") == content
        print("corpus.json is as freeze.py writes it" if same else "corpus.json DIFFERS")
        sys.exit(0 if same else 1)
    path.write_text(content, encoding="ascii")


if __name__ == "__main__":
    main()
