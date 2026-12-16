"""The Python runner: reads a corpus, writes one result line per case (README.md, "The runner
contract").

usage: run_python.py CORPUS.jsonl OUT.jsonl [SHARD COUNT]

The port is imported from ``IREGEX_PYTHON_SRC`` (default ``<hub>/../ltr8-iregex-python/src``).
With ``IREGEX_LOW_RECURSION`` set, the recursion limit is set about 100 frames above the frame
that calls ``parse_iregex`` and ``matches``, so a port that recursed over the pattern would fail.
With ``SHARD COUNT``, only the cases whose line index is ``SHARD`` modulo ``COUNT`` are run.
"""

from __future__ import annotations

import json
import os
import sys
import unicodedata

from common import CATS29, PYTHON_SRC, hash_cat, python_path, to_str

sys.path.insert(0, str(PYTHON_SRC))
sys.path.extend(python_path())

import ltr8.iregex
from ltr8.iregex import IRegexSyntaxError, parse_iregex

IRegexConstraintError = getattr(ltr8.iregex, "IRegexConstraintError", None)
"""The refusal of a pattern's length, or None in a port that has no limit on one."""

IRegexLimitError = getattr(ltr8.iregex, "IRegexLimitError", None)
"""The refusal of a pattern past a limit, or None in a port that has none."""

LOG: list[int] = []
"""The code points the logging and counting sources were asked about, for the current input."""

BAD_TYPES: dict[str, object] = {
    "number": 7, "null": None, "object": {}, "bool": True, "undefined": None, "array": [],
}  # fmt: skip


class Boom(Exception):
    """What the throwing source raises: an exception of the caller's own."""


def hash_source(ch: str) -> str:
    return hash_cat(ord(ch))


def make_source(spec):
    if spec is None:
        return hash_source
    if spec == "default":
        return unicodedata.category
    kind = spec["kind"]
    if kind == "log":

        def logging_source(ch: str) -> str:
            LOG.append(ord(ch))
            return hash_cat(ord(ch))

        return logging_source
    if kind == "count":

        def counting_source(ch: str) -> str:
            LOG.append(ord(ch))
            return CATS29[(ord(ch) * 7919 + ord(ch) // 13 + len(LOG)) % 29]

        return counting_source
    at = spec["at"]
    if kind == "badstr":
        answer = to_str(spec["ans"])
        return lambda ch: answer if ord(ch) == at else hash_cat(ord(ch))
    if kind == "badtype":
        value = BAD_TYPES[spec["val"]]
        return lambda ch: value if ord(ch) == at else hash_cat(ord(ch))
    if kind == "throw":

        def throwing_source(ch: str) -> str:
            if ord(ch) == at:
                raise Boom(f"boom U+{ord(ch):04X}")
            return hash_cat(ord(ch))

        return throwing_source
    raise ValueError(f"no source {kind!r}")


def run_case(case: dict) -> dict:
    pattern = to_str(case["p"])
    out: dict = {"id": case["id"]}
    src = case.get("src")
    options = case.get("o") or {}
    if "o" in case and IRegexConstraintError is None:
        out["lim"] = False
        options = {}
    try:
        rx = parse_iregex(pattern, make_source(src), **options)
    except IRegexSyntaxError as e:
        out.update(r="ref", d=e.description, pos=e.position, msg=str(e))
        return out
    except BaseException as e:
        if IRegexLimitError is not None and isinstance(e, IRegexLimitError):
            out.update(r="ref", d=e.description, pos=e.position, msg=str(e))
            return out
        if IRegexConstraintError is not None and isinstance(e, IRegexConstraintError):
            out.update(r="con", c=e.constraint, d=e.description, msg=str(e))
            return out
        # The port reads a pattern under no options it refuses, so this one is of the options.
        if options and type(e) is ValueError:
            out["r"] = "opt"
            return out
        out.update(r="crash", x=f"{type(e).__name__}: {e}"[:500])
        return out
    logged = isinstance(src, dict) and src["kind"] in ("log", "count")
    out["r"] = "acc"
    results = []
    for text in case["in"]:
        try:
            LOG.clear()
            verdict = rx.matches(to_str(text))
            results.append([verdict, list(LOG)] if logged else verdict)
        except (ValueError, TypeError) as e:
            results.append(["E", "range", type(e).__name__, str(e)])
        except Boom as e:
            results.append(["E", "boom", "Boom", str(e)])
        except BaseException as e:
            results.append(["E", "crash", type(e).__name__, str(e)[:500]])
    out["m"] = results
    return out


def main() -> None:
    if os.environ.get("IREGEX_LOW_RECURSION"):
        depth = 0
        frame = sys._getframe()
        while frame is not None:
            depth += 1
            frame = frame.f_back
        # run_case adds one frame; the port gets about 100 above its caller.
        sys.setrecursionlimit(depth + 1 + 100)
        print(f"recursion limit {sys.getrecursionlimit()} at depth {depth}", file=sys.stderr)
    corpus, out_path = sys.argv[1], sys.argv[2]
    shard, count = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 1)
    with open(corpus) as f, open(out_path, "w") as out:
        for i, line in enumerate(f):
            if i % count == shard:
                out.write(json.dumps(run_case(json.loads(line)), ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main()
