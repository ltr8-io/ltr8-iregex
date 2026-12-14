"""Derives the source-question corpora from a corpus.

usage: derive.py CORPUS.jsonl OUTDIR

- ``calllog.jsonl``: each case whose pattern names a category (bar the badsource, host, limits and
  lengths families), judged by a source that logs each code point it is asked about, so that the
  runners are compared on the questions they put to the source, in order, as well as on the verdict.
- ``padded.jsonl``: a third of the grammar, mutated, shortcut-copy, shortcut-negclass and category
  cases, the pattern ``p`` rewritten ``(p)(|){600}``, whose program is too long for a bit-set
  matcher, so that every port's thread-list path judges them; with the logging source.
- ``padcount.jsonl``: every other padded case, judged by the counting source, whose answer
  depends on how many questions came before: it makes the order of the questions within a step
  observable. A pure source cannot see that order, so this is stricter than any port's contract.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from common import raised

SUFFIX = [ord(c) for c in ")(|){600}"]
PADDED = {"grammar", "mutated", "shortcut-copy", "shortcut-negclass", "category"}


def main() -> None:
    corpus, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    counts = {"calllog": 0, "padded": 0, "padcount": 0}
    with (
        corpus.open() as f,
        (outdir / "calllog.jsonl").open("w") as calllog,
        (outdir / "padded.jsonl").open("w") as padded,
        (outdir / "padcount.jsonl").open("w") as padcount,
    ):
        for line in f:
            case = json.loads(line)
            family, p = case["f"], case["p"]
            if (
                family not in ("badsource", "host")
                and not family.startswith(("limits", "lengths"))
                and 0x7B in p
                and (0x70 in p or 0x50 in p)
                and 0x5C in p
            ):
                derived = dict(case, src={"kind": "log"}, f="calllog-" + family)
                calllog.write(json.dumps(derived, separators=(",", ":")) + "\n")
                counts["calllog"] += 1
            if family in PADDED and case["id"] % 3 == 0:
                derived = dict(case, p=[ord("("), *p, *SUFFIX], src={"kind": "log"})
                # Longer than the case it is drawn from, so perhaps past the default limit.
                options = raised(derived["p"])
                if options is not None:
                    derived["o"] = options
                derived["f"] = "padded-" + family
                padded.write(json.dumps(derived, separators=(",", ":")) + "\n")
                if counts["padded"] % 2 == 0:
                    derived = dict(derived, src={"kind": "count"}, f="padcount-" + family)
                    padcount.write(json.dumps(derived, separators=(",", ":")) + "\n")
                    counts["padcount"] += 1
                counts["padded"] += 1
    print(json.dumps(counts), file=sys.stderr)


if __name__ == "__main__":
    main()
