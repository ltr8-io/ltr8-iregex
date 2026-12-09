"""Compares two runners' results on one corpus, case by case, and reports every disagreement,
grouped by kind, with the first few cases of each kind shown whole.

usage: compare.py CORPUS.jsonl A.jsonl B.jsonl [--same]

Without ``--same``, two ports are compared and the intended differences between them are allowed
(README.md, "What it compares"): the exception type of a bad category answer, and the type name a
non-string answer's message gives. With ``--same``, the two files come from one port (on two
interpreters, say) and must agree exactly. Exits 1 if any disagreement is found. The cases of each
kind are written to ``B.jsonl.diff.json``.
"""

from __future__ import annotations

import collections
import json
import sys

BAD_STRING = "the general category source returned '"
"""How a bad string answer's message begins, in every port."""


def load(path: str) -> dict[int, dict]:
    with open(path) as f:
        return {r["id"]: r for r in map(json.loads, f)}


def is_logged(v) -> bool:
    return isinstance(v, list) and isinstance(v[0], bool)


def is_error(v) -> bool:
    return isinstance(v, list) and v[0] == "E"


def match_key(v, exact: bool):
    if isinstance(v, bool):
        return v
    if is_logged(v):
        return ("L", v[0], tuple(v[1]))
    # ["E", class, type, message]
    if exact:
        return tuple(v)
    if v[1] == "range" and (v[2] == "TypeError" or "a value of type" in v[3]):
        # A non-string answer: the type name in the message differs by language.
        return ("E", "range", "<type message>")
    return ("E", v[1], v[3])


def compare_matches(cid: int, family: str, pair: tuple[dict, dict], exact: bool, tally) -> None:
    a, b = pair
    kinds, stats = tally
    for i, (x, y) in enumerate(zip(a["m"], b["m"], strict=True)):
        x0 = x
        if is_logged(x):
            stats["source-calls"] += len(x[1])
            if is_logged(y) and x[0] == y[0] and x[1] != y[1]:
                order = " order only" if sorted(x[1]) == sorted(y[1]) else ""
                kinds["source call log" + order].append((cid, i))
                continue
            x0 = x[0]
        stats["match-true" if x0 is True else "match-false" if x0 is False else "match-error"] += 1
        if match_key(x, exact) != match_key(y, exact):
            plain = isinstance(x0, bool) and (isinstance(y, bool) or is_logged(y))
            kinds["match " + ("verdict" if plain else "error")].append((cid, i))
        elif is_error(x) and family != "badsource":
            kinds["error from a well-behaved source (both)"].append((cid, i))
        elif (
            is_error(x)
            and x[1] == "range"
            and x[2] in ("ValueError", "TypeError")
            and (x[2] == "ValueError") != x[3].startswith(BAD_STRING)
        ):
            kinds["Python exception type for a bad answer"].append((cid, i))
        elif is_error(x) and x[1] == "crash":
            kinds["match crash (both)"].append((cid, i))


def main() -> None:
    corpus_path, a_path, b_path = sys.argv[1:4]
    exact = "--same" in sys.argv[4:]
    results_a, results_b = load(a_path), load(b_path)
    families = {}
    with open(corpus_path) as f:
        for line in f:
            case = json.loads(line)
            families[case["id"]] = case["f"]
    kinds: dict[str, list] = collections.defaultdict(list)
    stats: collections.Counter[str] = collections.Counter()
    for cid, family in families.items():
        a, b = results_a.get(cid), results_b.get(cid)
        stats["cases"] += 1
        if a is None or b is None:
            kinds["missing"].append(cid)
            continue
        if a.get("encodingProblem") or b.get("encodingProblem"):
            kinds["encoding"].append(cid)
        stats[f"{family}:{a['r']}"] += 1
        if a["r"] != b["r"]:
            kinds[f"verdict {a['r']}/{b['r']}"].append(cid)
        elif a["r"] == "crash":
            kinds["crash (both)"].append(cid)
        elif a["r"] == "ref":
            stats["refusals"] += 1
            for field in ("d", "pos", "msg", "po"):
                if a[field] != b[field]:
                    kinds[f"refusal field {field}"].append(cid)
            if not a["po"] or not b["po"]:
                kinds["pattern does not round-trip"].append(cid)
        else:
            stats["accepted"] += 1
            stats["inputs"] += len(a["m"])
            compare_matches(cid, family, (a, b), exact, (kinds, stats))
    print(json.dumps(stats, indent=1, sort_keys=True))
    print("disagreement kinds:", {k: len(v) for k, v in kinds.items()})
    for kind, items in kinds.items():
        print("==", kind, len(items))
        for item in items[:8]:
            cid = item if isinstance(item, int) else item[0]
            print("  ", item, families[cid])
            print("     A:", json.dumps(results_a.get(cid))[:600])
            print("     B:", json.dumps(results_b.get(cid))[:600])
    with open(b_path + ".diff.json", "w") as f:
        json.dump(kinds, f)
    sys.exit(1 if kinds else 0)


if __name__ == "__main__":
    main()
