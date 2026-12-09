"""The mutation check: whether the corpus catches defects planted in a copy of the Python port.

usage: mutation_check.py [--out DIR] [--python PY] [--jobs N] [--only NAME]...

Each mutant is a copy of the Python port's package with one deliberate defect, aimed at a shortcut
the port takes or at a rule that is easy to get subtly wrong. A mutant is caught when the copy
disagrees with the TypeScript port's answers. It needs the output of ``run.py --full`` in
``--out``: the corpora and the TypeScript results. It runs each mutant on a subset: every case of
the fixed families and every tenth of the rest, every tenth call-log case and every other
counting-source case. The copies go to ``DIR/mutants``.

Two mutants are expected to survive the plain corpus. ``negclass-flip`` is equivalent: a 0 put
before bounds that begin with 0 flips their parity as removing it does. ``closure-order`` changes
only the order of the source's questions within one step, all about one code point, which a pure
source cannot observe; the counting-source corpus (padcount) catches it.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from common import HERE, PYTHON_SRC
from harness import compare, diff_of, python_runner, run_sharded

FIXED = {
    "limits", "limits-optional", "nesting", "excerpt", "bitset", "shortcut-parse",
    "shortcut-copy", "shortcut-negclass", "shortcut-accept", "badsource", "category", "prefix",
}  # fmt: skip
"""The families the subset keeps whole."""

EQUIVALENT = {"negclass-flip"}

MUTANTS = {
    "parse-fastpath-surrogate": (
        "_parse.py",
        'elif c not in _NOT_NORMAL and not "\\ud800" <= c <= "\\udfff":\n'
        "                # The commonest",
        "elif c not in _NOT_NORMAL:\n                # The commonest",
    ),
    "class-fastloop-dash": (
        "_parse.py",
        'if next_pos < end and pattern[next_pos] == "-":\n                    break',
        "if False:\n                    break",
    ),
    "class-dash-literal": (
        "_parse.py",
        'if c == "-" and (not members or after == "]"):',
        'if c == "-" and (not members and after == "]"):',
    ),
    "category-name-cut": (
        "_parse.py",
        'shown = f"{name}..." if length > _CATEGORY_NAME_SHOWN else name',
        'shown = f"{name}..." if length >= _CATEGORY_NAME_SHOWN else name',
    ),
    "quantity-ceiling": ("_parse.py", "if value > 0x7FFF_FFFF:", "if value >= 0x7FFF_FFFF:"),
    "nesting-limit": (
        "_parse.py",
        "if len(open_levels) == MAX_NESTING:",
        "if len(open_levels) > MAX_NESTING:",
    ),
    "escape-caret": (
        "_parse.py",
        '**{meta: meta for meta in "()*+-.?[\\\\]^{|}"},',
        '**{meta: meta for meta in "()*+-.?[\\\\]{|}"},',
    ),
    "copy-guard-target": ("_nfa.py", "unit_x.insert(0, 1)", "unit_x.insert(0, 0)"),
    "copy-skip-empty-guarded": (
        "_nfa.py",
        "if count <= 0 or (end == start and not guarded):",
        "if count <= 0 or end == start:",
    ),
    "optional-stride": (
        "_nfa.py",
        "for split in range(step.mark, end, step.end - step.start + 1):",
        "for split in range(step.mark, end, step.end - step.start + 2):",
    ),
    "size-star": (
        "_nfa.py",
        "return minimum * total + total + 2",
        "return minimum * total + total + 1",
    ),
    "crossing-repeat-first": (
        "_nfa.py",
        "first = budget if node.min > 0 else budget - 1",
        "first = budget",
    ),
    "crossing-sequence": (
        "_nfa.py",
        "                    if size > budget:\n                        into = piece",
        "                    if size >= budget:\n                        into = piece",
    ),
    "crossing-bar": (
        "_nfa.py",
        "                    if i < last:\n"
        "                        if budget == 0:\n"
        "                            return node.bars[i]\n"
        "                        budget -= 1\n"
        "            case Repeat",
        "                    if i < last:\n"
        "                        if budget < 0:\n"
        "                            return node.bars[i]\n"
        "                        budget -= 1\n"
        "            case Repeat",
    ),
    "negclass-flip": (
        "_code_point_set.py",
        "bounds = bounds[1:] if bounds and bounds[0] == 0 else [0, *bounds]",
        "bounds = [0, *bounds]",
    ),
    "range-merge": ("_code_point_set.py", "if low > stop_run:", "if low > stop_run + 1:"),
    "accept-any-thread": ("_pike.py", "return seen[-1] == gen", "return bool(current)"),
    "closure-order": ("_pike.py", "            stack.reverse()\n", ""),
    "bits-gen": (
        "_pike.py",
        "follow[bit_of[pc]] = closure(pc + 1, pc + 1)",
        "follow[bit_of[pc]] = closure(pc + 1, 1)",
    ),
    "bits-surrogate": (
        "_pike.py",
        "        for ch in text:\n"
        '            if "\\ud800" <= ch <= "\\udfff":\n'
        "                return False\n"
        "            if not current:\n"
        "                return False\n"
        "            following",
        "        for ch in text:\n"
        "            if not current:\n"
        "                return False\n"
        "            following",
    ),
    "excerpt-centre": (
        "_errors.py",
        "start = max(0, min(position - _EXCERPT // 2, length - _EXCERPT))",
        "start = max(0, min(position - _EXCERPT // 2 + 1, length - _EXCERPT))",
    ),
    "show-bidi": ("_errors.py", "*range(0x2066, 0x206A),", "*range(0x2066, 0x2069),"),
    "category-message": (
        "_category.py",
        'f"U+{ord(ch):04X}, which is not a two-letter general category other than Cs"\n'
        "        )\n    raise TypeError",
        'f"U+{ord(ch):X}, which is not a two-letter general category other than Cs"\n'
        "        )\n    raise TypeError",
    ),
    "category-cs": (
        "_category.py",
        "bit = _LEAF_BITS.get(answer)",
        "bit = _LEAF_BITS.get(answer, 1 if answer == 'Cs' else None)",
    ),
}


def make(name: str, dest: Path) -> None:
    path, old, new = MUTANTS[name]
    package = dest / "ltr8" / "iregex"
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(
        PYTHON_SRC / "ltr8" / "iregex", package, ignore=shutil.ignore_patterns("__pycache__")
    )
    source = package / path
    text = source.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"{name}: the text to mutate occurs {text.count(old)} times in {path}")
    source.write_text(text.replace(old, new))


def subset(source: Path, results: Path, dest: Path, keep) -> tuple[Path, Path] | None:
    """The cases of ``source`` that ``keep`` admits, and the TypeScript results for them."""
    if not source.exists() or not results.exists():
        return None
    ids = set()
    corpus = dest / source.name
    with source.open() as f, corpus.open("w") as out:
        for i, line in enumerate(f):
            case = json.loads(line)
            if keep(i, case):
                ids.add(case["id"])
                out.write(line)
    kept = dest / f"{source.stem}.typescript.jsonl"
    with results.open() as f, kept.open("w") as out:
        out.writelines(line for line in f if json.loads(line)["id"] in ids)
    return corpus, kept


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--python", default="python3")
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--only", action="append")
    args = parser.parse_args()
    out = args.out.resolve()
    work = out / "mutants"
    work.mkdir(parents=True, exist_ok=True)
    results = out / "results"
    subsets = {
        "corpus": subset(
            out / "corpus.jsonl", results / "corpus.typescript.jsonl", work,
            lambda i, case: case["f"] in FIXED or i % 10 == 0,
        ),
        "calllog": subset(
            out / "calllog.jsonl", results / "calllog.typescript.jsonl", work,
            lambda i, case: case["id"] % 10 == 0,
        ),
        "padcount": subset(
            out / "padcount.jsonl", results / "padcount.typescript.jsonl", work,
            lambda i, case: i % 2 == 0,
        ),
    }  # fmt: skip
    if subsets["corpus"] is None:
        raise SystemExit(f"no corpus and TypeScript results in {out}: run run.py --full first")
    survivors = []
    for name in args.only or MUTANTS:
        make(name, work / name)
        counts = {}
        for tag, pair in subsets.items():
            if pair is None:
                continue
            corpus, typescript = pair
            mine = work / f"{tag}.{name}.jsonl"
            env = {"IREGEX_PYTHON_SRC": str(work / name)}
            run_sharded(python_runner(args.python), corpus, mine, args.jobs, env)
            report = work / f"{tag}.{name}.compare.txt"
            compare(corpus, mine, typescript, report, ("python", "typescript"))
            kinds = json.loads(diff_of(report).read_text())
            counts[tag] = sum(len(v) for v in kinds.values())
        caught = any(counts.values())
        if not caught:
            survivors.append(name)
        note = " (equivalent)" if name in EQUIVALENT else ""
        print(f"{name:28} {'caught' if caught else 'SURVIVED'}{note}  disagreements {counts}")
        sys.stdout.flush()
    unexpected = [name for name in survivors if name not in EQUIVALENT]
    caught = len(MUTANTS) - len(survivors)
    print(f"\n{caught} of {len(MUTANTS)} caught; unexpected survivors: {unexpected}")
    sys.exit(1 if unexpected else 0)


if __name__ == "__main__":
    main()
