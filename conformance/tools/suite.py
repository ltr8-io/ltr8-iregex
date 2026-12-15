"""What the suite's tools share: where things are, text values, the layout of a family's file, the
set of code points whose category every host agrees on, and the scan for category escapes.

``cases/README.md`` defines the suite; this module reads and writes it as that README says.
"""

from __future__ import annotations

import argparse
import bisect
import itertools
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFORMANCE = HERE.parent
CASES = CONFORMANCE / "cases"
DIFFERENTIAL = CONFORMANCE / "differential"
STABLE = HERE / "stable-categories.json"

# Each in the order the README lists the keys, which is the order a file writes them in.
CASE_KEYS = ("id", "pattern", "categories", "options", "refused", "accepted")
FILE_KEYS = ("family", "about", "cases")
REFUSED_KEYS = ("description", "position", "message")
OPTION_KEYS = ("min_length", "max_length")
UNBUILT = {"options": True}
"""What ``refused`` is where the options make no parser."""
ACCEPTED_KEYS = ("matches", "rejects")


RETIRED = frozenset(f"lengths.utf-8.{n}" for n in range(1, 100))
"""The ids no case takes again, each once a case's that now asks another question. The
``lengths.utf-8`` cases counted a length in bytes of UTF-8."""


PORTS = ("python", "typescript", "java")
"""The ports whose agreement writes ``corpus.json`` and the refusals of ``quamina.json``."""


def ports(value: str) -> list[str]:
    """``--ports``: some of ``PORTS``, by commas. While a change to the answers moves through the
    ports one at a time, the first to move writes the families, and the others are held to them as
    each moves."""
    named = value.split(",")
    if any(p not in PORTS for p in named):
        raise argparse.ArgumentTypeError(f"ports are some of {', '.join(PORTS)}")
    return named


def is_surrogate(c: int) -> bool:
    return 0xD800 <= c <= 0xDFFF


def text(value: str | list[int]) -> str | list[int]:
    """The text value of a string or of a list of code points: a string, or exactly when it holds
    a lone surrogate, the list of its code points."""
    cps = [ord(c) for c in value] if isinstance(value, str) else list(value)
    for a, b in itertools.pairwise(cps):
        if 0xD800 <= a <= 0xDBFF and 0xDC00 <= b <= 0xDFFF:
            raise ValueError(f"a high surrogate before a low one is no text value: {cps[:20]}")
    if any(map(is_surrogate, cps)):
        return cps
    return "".join(map(chr, cps))


def code_points(value: str | list[int]) -> list[int]:
    """The code points of a text value."""
    return [ord(c) for c in value] if isinstance(value, str) else list(value)


def dump_family(family: str, about: str, cases: list[dict]) -> str:
    """A family's file as the suite lays it out: one object, ASCII only, one case per line."""
    head = json.dumps({"family": family, "about": about}, ensure_ascii=True)[:-1]
    lines = [json.dumps(case, ensure_ascii=True) for case in cases]
    body = ",\n".join(lines)
    return f'{head}, "cases": [\n{body}\n]}}\n' if lines else f'{head}, "cases": [\n]}}\n'


def family_files(cases_dir: Path = CASES) -> list[Path]:
    """Every file of the suite, in the order of their names: each regular file of the directory
    whose name ends in ``.json``, matched case-sensitively whatever the file system's rule."""
    return sorted(p for p in cases_dir.iterdir() if p.name.endswith(".json") and is_regular(p))


def irregular_entries(cases_dir: Path = CASES) -> list[Path]:
    """The entries named as a file of the suite would be that are no regular file: each a fault."""
    return sorted(p for p in cases_dir.iterdir() if p.name.endswith(".json") and not is_regular(p))


def is_regular(path: Path) -> bool:
    # A symbolic link is refused even to a regular file: readers differ on following one.
    return path.is_file() and not path.is_symlink()


def load_suite(cases_dir: Path = CASES) -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_text(encoding="ascii"))) for p in family_files(cases_dir)]


def has_category_escape(cps: list[int]) -> bool:
    """Whether the pattern holds ``\\p`` or ``\\P``, outside or inside a class: every other
    backslash escape is two code points, so a scan that steps over each finds them exactly."""
    i = 0
    while i < len(cps):
        if cps[i] == 0x5C:
            if i + 1 < len(cps) and cps[i + 1] in (0x70, 0x50):
                return True
            i += 2
        else:
            i += 1
    return False


def load_stable(path: Path = STABLE) -> tuple[list[str], list[tuple[int, int, str]]]:
    """The hosts the stable set was derived from, and its runs: first and last code point and the
    category every host gives each code point of the run."""
    data = json.loads(path.read_text(encoding="ascii"))
    return data["hosts"], [(a, b, c) for a, b, c in data["runs"]]


def stable_lookup(runs: list[tuple[int, int, str]]):
    """A function from a code point to its agreed category, or None where the hosts disagree."""
    starts = [a for a, _, _ in runs]

    def category(cp: int) -> str | None:
        i = bisect.bisect_right(starts, cp) - 1
        if i >= 0 and runs[i][0] <= cp <= runs[i][1]:
            return runs[i][2]
        return None

    return category
