"""Compares two runners' results on one corpus, case by case, and reports every disagreement,
grouped by kind, with the first few cases of each kind shown whole.

usage: compare.py CORPUS.jsonl A.jsonl B.jsonl (--ports A,B | --same) [--diff OUT.json]

``--ports`` names the two ports, of ``python``, ``typescript`` and ``java``, and the comparer allows
the deliberate differences between those two and no others. ``match_key`` and ``check_error`` judge
them, and ``ALLOWANCES`` names each by the entry of the hub's ``docs/differences.md`` that states
it. The report names the allowances for its pair, and counts the answers judged under each that
compares only the code point a message names; the exception's type is left out of every comparison
between two ports, and is not counted. With ``--same``, the two files come from one port (on two
interpreters, say) and must agree exactly. Exits 1 if any disagreement is found. The cases of each
kind are written to ``--diff`` (default ``B.jsonl.diff.json``).
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys

from common import java_bad_answer

PORTS = ("python", "typescript", "java")

BAD_STRING = "the general category source returned '"
"""How a bad string answer's message begins, in the Python and the TypeScript."""

JAVA_BAD = (
    "the general category source returned {} for U+{:04X}, which is not a Character.getType"
    " constant other than SURROGATE"
)
"""The Java's message for a bad answer: the int answered and the code point asked about."""

NAMED = re.compile(r" for U\+([0-9A-F]{4,6}), which is not ")
"""The code point a bad answer's message names, in the same words in every port."""

TYPE = "bad-answer-exception-type"
NON_STRING = "non-string-answer-message"
JAVA_MESSAGE = "java-bad-answer-message"

ALLOWANCES = {
    TYPE: {
        frozenset({"python", "typescript"}): "ValueError or TypeError in the Python, RangeError in"
        " the TypeScript; the Python's is checked against its message",
        frozenset({"python", "java"}): "ValueError or TypeError in the Python,"
        " IllegalArgumentException in the Java; the Python's is checked against its message",
        frozenset({"typescript", "java"}): "RangeError in the TypeScript,"
        " IllegalArgumentException in the Java",
    },
    NON_STRING: {
        frozenset({"python", "typescript"}): "it names the value's type in the port's own"
        " language, so only the code point it names is compared",
    },
    JAVA_MESSAGE: dict.fromkeys(
        (frozenset({"python", "java"}), frozenset({"typescript", "java"})),
        "the Java's names the int its source answered, so only the code point each names is"
        " compared, and the Java's is checked whole against its runner's answer",
    ),
}
"""What the report prints of each difference the comparer allows: its name, the heading of its
entry in the hub's docs/differences.md, and, for each pair of ports it holds between, what is
allowed. It describes; ``match_key`` and ``check_error`` judge. An allowance is added, changed or
removed only with its entry."""


def load(path: str) -> dict[int, dict]:
    with open(path) as f:
        return {r["id"]: r for r in map(json.loads, f)}


def has_no_limit(result: dict) -> bool:
    """Whether the port has no limit on a pattern's length, and read a line that states one
    without it: its answer stands for every line no length refuses."""
    return result.get("lim") is False


def is_logged(v) -> bool:
    return isinstance(v, list) and isinstance(v[0], bool)


def is_error(v) -> bool:
    return isinstance(v, list) and v[0] == "E"


def named(message: str) -> str:
    """The code point a bad answer's message names, or the whole message if it names none."""
    found = NAMED.search(message)
    return found.group(1) if found else message


def match_key(v, ports: tuple[str, str] | None, stats):
    """What must be equal between the two sides: everything when ``ports`` is None (``--same``),
    otherwise all but what the pair's allowances name."""
    if isinstance(v, bool):
        return v
    if is_logged(v):
        return ("L", v[0], tuple(v[1]))
    # ["E", class, type, message]
    if ports is None:
        return tuple(v)
    # Between two ports the type, v[2], is left out of every key: the allowance TYPE.
    if v[1] != "range":
        return ("E", v[1], v[3])
    if "java" in ports:
        stats[f"allowed: {JAVA_MESSAGE}"] += 1
        return ("E", "range", named(v[3]))
    if v[2] == "TypeError" or "a value of type" in v[3]:
        stats[f"allowed: {NON_STRING}"] += 1
        return ("E", "range", "<type message>", named(v[3]))
    return ("E", "range", v[3])


def check_error(v, port: str, case: dict) -> str | None:
    """The kind of disagreement one side's error shows on its own, if any: the checks the other
    side cannot make, because an allowance keeps them from being compared."""
    if v[1] != "range":
        return None
    if (
        port == "python"
        and v[2] in ("ValueError", "TypeError")
        and (v[2] == "ValueError") != v[3].startswith(BAD_STRING)
    ):
        return "Python exception type for a bad answer"
    if port == "java":
        src = case.get("src")
        answer = java_bad_answer(src) if isinstance(src, dict) and "at" in src else None
        if v[2] != "IllegalArgumentException":
            return "Java exception type for a bad answer"
        if answer is None or v[3] != JAVA_BAD.format(answer, src["at"]):
            return "Java message for a bad answer"
    return None


def compare_matches(case: dict, pair: tuple[dict, dict], ports, tally) -> None:
    a, b = pair
    cid, family = case["id"], case["f"]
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
        if match_key(x, ports, stats) != match_key(y, ports, collections.Counter()):
            plain = isinstance(x0, bool) and (isinstance(y, bool) or is_logged(y))
            kinds["match " + ("verdict" if plain else "error")].append((cid, i))
        elif is_error(x) and family != "badsource":
            kinds["error from a well-behaved source (both)"].append((cid, i))
        elif is_error(x) and x[1] == "crash":
            kinds["match crash (both)"].append((cid, i))
        elif is_error(x) and ports is not None:
            for v, port in ((x, ports[0]), (y, ports[1])):
                kind = check_error(v, port, case)
                if kind:
                    kinds[kind].append((cid, i))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("corpus")
    parser.add_argument("a")
    parser.add_argument("b")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ports", help="the ports of A and B, as python,java")
    group.add_argument("--same", action="store_true")
    parser.add_argument("--diff")
    args = parser.parse_args()
    ports = None
    if args.ports:
        ports = tuple(args.ports.split(","))
        if len(ports) != 2 or len(set(ports)) != 2 or not set(ports) <= set(PORTS):
            parser.error(f"--ports names two different ports of {', '.join(PORTS)}")
    results_a, results_b = load(args.a), load(args.b)
    cases = {}
    with open(args.corpus) as f:
        for line in f:
            case = json.loads(line)
            case.pop("p")
            case.pop("in")
            cases[case["id"]] = case
    kinds: dict[str, list] = collections.defaultdict(list)
    stats: collections.Counter[str] = collections.Counter()
    for cid, case in cases.items():
        family = case["f"]
        a, b = results_a.get(cid), results_b.get(cid)
        stats["cases"] += 1
        if a is None or b is None:
            kinds["missing"].append(cid)
            continue
        if a.get("encodingProblem") or b.get("encodingProblem"):
            kinds["encoding"].append(cid)
        if (has_no_limit(a) or has_no_limit(b)) and {a["r"], b["r"]} & {"con", "opt"}:
            stats["not compared: a port has no limit on a pattern's length"] += 1
            continue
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
        elif a["r"] == "con":
            stats["refusals of a length"] += 1
            for field in ("c", "d", "msg", "po"):
                if a[field] != b[field]:
                    kinds[f"length refusal field {field}"].append(cid)
            if not a["po"] or not b["po"]:
                kinds["pattern does not round-trip"].append(cid)
        elif a["r"] == "opt":
            stats["options refused"] += 1
        else:
            stats["accepted"] += 1
            stats["inputs"] += len(a["m"])
            compare_matches(case, (a, b), ports, (kinds, stats))
    if ports is None:
        print("allowed: nothing (--same)")
    else:
        print(f"A is {ports[0]}, B is {ports[1]}; allowed, each an entry of docs/differences.md:")
        for name, pairs in ALLOWANCES.items():
            if frozenset(ports) in pairs:
                print(f"- {name}: {pairs[frozenset(ports)]}")
    print(json.dumps(stats, indent=1, sort_keys=True))
    print("disagreement kinds:", {k: len(v) for k, v in kinds.items()})
    for kind, items in kinds.items():
        print("==", kind, len(items))
        for item in items[:8]:
            cid = item if isinstance(item, int) else item[0]
            print("  ", item, cases[cid]["f"])
            print("     A:", json.dumps(results_a.get(cid))[:600])
            print("     B:", json.dumps(results_b.get(cid))[:600])
    with open(args.diff or args.b + ".diff.json", "w") as f:
        json.dump(kinds, f)
    sys.exit(1 if kinds else 0)


if __name__ == "__main__":
    main()
