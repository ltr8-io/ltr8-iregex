"""Compares two runners' results on one corpus, case by case, and reports every disagreement,
grouped by kind, with the first few cases of each kind shown whole.

usage: compare.py CORPUS.jsonl A.jsonl B.jsonl (--ports A,B | --same) [--diff OUT.json]

``--ports`` names the two ports, of ``python``, ``typescript``, ``java``, ``rust`` and ``go``, and
the comparer allows the deliberate differences between those two and no others. ``match_key``,
``check_error`` and ``left_out`` judge them, and ``ALLOWANCES`` names each by the entry of the hub's
``docs/differences.md`` that states it. The report names the allowances for its pair, and counts the
answers judged under each that compares only the code point a message names, and those left out; the
exception's type is left out of every comparison between two ports, and is not counted. With
``--same``, the two files come from one port (on two interpreters, say) and must agree exactly.
Exits 1 if any disagreement is found. The cases of each kind are written to ``--diff`` (default
``B.jsonl.diff.json``).
"""

from __future__ import annotations

import argparse
import collections
import itertools
import json
import re
import sys

from common import (
    ASKS_ONCE_A_PLACE,
    CUTS_LONG_ANSWER,
    HOLDS_NO_SURROGATE,
    PORTS,
    READS_ZERO_AS_UNSET,
    cannot_answer,
    holds_surrogate,
    java_bad_answer,
    read_results,
)

BAD_STRING = "the general category source returned '"
"""How a bad string answer's message begins, in the Python and the TypeScript."""

JAVA_BAD = (
    "the general category source returned {} for U+{:04X}, which is not a Character.getType"
    " constant other than SURROGATE"
)
"""The Java's message for a bad answer: the int answered and the code point asked about."""

SHOWN_ANSWER = 64
"""The code points of a bad answer that a port of ``CUTS_LONG_ANSWER`` shows."""

NAMED = re.compile(r" for U\+([0-9A-F]{4,6}), which is not ")
"""The code point a bad answer's message names, in the same words in every port."""

TYPE = "bad-answer-exception-type"
NON_STRING = "non-string-answer-message"
JAVA_MESSAGE = "java-bad-answer-message"
UNWRITTEN = "bad-answer-not-written"
CUT = "long-bad-answer-cut"
UNHELD = "lone-surrogate-not-held"
ZERO = "max-length-of-0-not-set"
ONCE = "source-asked-once-a-place"

ALLOWANCES = {
    TYPE: {
        frozenset({"python", "typescript"}): "ValueError or TypeError in the Python, RangeError in"
        " the TypeScript; the Python's is checked against its message",
        frozenset({"python", "java"}): "ValueError or TypeError in the Python,"
        " IllegalArgumentException in the Java; the Python's is checked against its message",
        frozenset({"typescript", "java"}): "RangeError in the TypeScript,"
        " IllegalArgumentException in the Java",
        frozenset({"python", "go"}): "ValueError or TypeError in the Python, a panic with a"
        " *CategoryError in the Go; the Python's is checked against its message",
        frozenset({"typescript", "go"}): "RangeError in the TypeScript, a panic with a"
        " *CategoryError in the Go",
        frozenset({"java", "go"}): "IllegalArgumentException in the Java, a panic with a"
        " *CategoryError in the Go",
    },
    NON_STRING: {
        frozenset({"python", "typescript"}): "it names the value's type in the port's own"
        " language, so only the code point it names is compared",
    },
    JAVA_MESSAGE: dict.fromkeys(
        (frozenset({port, "java"}) for port in ("python", "typescript", "go")),
        "the Java's names the int its source answered, so only the code point each names is"
        " compared, and the Java's is checked whole against its runner's answer",
    ),
    UNWRITTEN: {
        **{
            frozenset({port, "rust"}): "the Rust's source cannot answer what is no category, so"
            " only the code point it is asked about is compared"
            for port in PORTS
            if port != "rust"
        },
        **{
            frozenset({port, "go"}): "the Go's source answers a string of UTF-8, so for an answer"
            " that is none only the code point it is asked about is compared"
            for port in ("python", "typescript", "java")
        },
    },
    CUT: {
        frozenset({port, "go"}): "the Go's shows the first 64 code points of an answer, so the"
        " other's is compared with the answer cut so"
        for port in ("python", "typescript")
    },
    UNHELD: {
        frozenset({a, b}): "the strings of the Rust and the Go hold no lone surrogate, so a"
        " pattern and an input with one are left out"
        for a, b in itertools.combinations(PORTS, 2)
        if HOLDS_NO_SURROGATE & {a, b}
    },
    ZERO: {
        frozenset({port, "go"}): "the Go reads a max_length of 0 as one not set, so it must make a"
        " parser where the other makes none"
        for port in PORTS
        if port != "go"
    },
    ONCE: {
        frozenset({port, "go"}): "the Go asks its source once at a place, so the questions are"
        " compared with each run of one code point cut to one, and a match by a source that counts"
        " its questions is asked only for a verdict and for questions in the input's order"
        for port in PORTS
        if port != "go"
    },
}
"""What the report prints of each difference the comparer allows: its name, the heading of its
entry in the hub's docs/differences.md, and, for each pair of ports it holds between, what is
allowed. It describes; ``match_key``, ``check_error`` and ``left_out`` judge. An allowance is added,
changed or removed only with its entry."""


def has_no_limit(result: dict) -> bool:
    """Whether the port has no limit on a pattern's length, and read a line that states one
    without it: its answer stands for every line no length refuses."""
    return result.get("lim") is False


def left_out(x, y, lone: bool, ports: tuple[str, str] | None) -> str | None:
    """What to make of a pattern or an input where a side says it cannot hold it, ``x`` and ``y``
    telling which do: the count it is left out under, or the kind of disagreement, where the port
    holds every string or the text has no lone surrogate."""
    sides = zip(ports or (None, None), (x, y), strict=True)
    if ports is None and x != y:
        return "held by one side alone"
    if not lone or any(says and port and port not in HOLDS_NO_SURROGATE for port, says in sides):
        return "not held, with no reason to be"
    return None


def is_logged(v) -> bool:
    return isinstance(v, list) and isinstance(v[0], bool)


def is_count(src) -> bool:
    return isinstance(src, dict) and src["kind"] == "count"


def questions(asked: list[int], ports: tuple[str, str] | None) -> tuple[int, ...]:
    """The code points a source was asked about: every one, or each run of one code point as one,
    for a pair with a port that asks once a place."""
    if ports is None or not ASKS_ONCE_A_PLACE.intersection(ports):
        return tuple(asked)
    return tuple(cp for cp, _ in itertools.groupby(asked))


def asks_once_a_place(asked: list[int], code_points: list[int]) -> bool:
    """Whether the questions are about the input's code points in their order, none asked about
    twice at one place. A port that keeps an answer by character, and so asks about fewer places,
    passes too."""
    places = iter(code_points)
    return all(cp in places for cp in asked)


def asks_more_in_a_run(asked: list[int], other: list[int]) -> bool:
    """Whether a run of one code point in ``asked`` is longer than the same run in ``other``, two
    logs alike but for the length of their runs. The port that asks once a place then asked twice
    at one, though the character comes again where nobody asks."""
    runs, others = itertools.groupby(asked), itertools.groupby(other)
    return any(len(list(a)) > len(list(b)) for (_, a), (_, b) in zip(runs, others, strict=True))


def is_error(v) -> bool:
    return isinstance(v, list) and v[0] == "E"


def named(message: str) -> str:
    """The code point a bad answer's message names, or the whole message if it names none."""
    found = NAMED.search(message)
    return found.group(1) if found else message


def match_key(v, case: dict, ports: tuple[str, str] | None, stats):
    """What must be equal between the two sides: everything when ``ports`` is None (``--same``),
    otherwise all but what the pair's allowances name."""
    if isinstance(v, bool):
        return v
    if is_logged(v):
        return ("L", v[0], questions(v[1], ports))
    # ["E", class, type, message]
    if ports is None:
        return tuple(v)
    # Between two ports the type, v[2], is left out of every key: the allowance TYPE.
    if v[1] in ("range", "unwritten") and any(cannot_answer(p, case.get("src")) for p in ports):
        stats[f"allowed: {UNWRITTEN}"] += 1
        return ("E", "range", named(v[3]))
    if v[1] != "range":
        return ("E", v[1], v[3])
    if "java" in ports:
        stats[f"allowed: {JAVA_MESSAGE}"] += 1
        return ("E", "range", named(v[3]))
    if v[2] == "TypeError" or "a value of type" in v[3]:
        stats[f"allowed: {NON_STRING}"] += 1
        return ("E", "range", "<type message>", named(v[3]))
    answer = string_answer(case)
    if CUTS_LONG_ANSWER.intersection(ports) and len(answer) > SHOWN_ANSWER:
        stats[f"allowed: {CUT}"] += 1
        return ("E", "range", v[3].replace(*shown_whole_and_cut(answer)))
    return ("E", "range", v[3])


def string_answer(case: dict) -> list[int]:
    """The string the case's source answers where it answers badly, or none."""
    src = case.get("src")
    return src.get("ans", []) if isinstance(src, dict) else []


def shown_whole_and_cut(answer: list[int]) -> tuple[str, str]:
    """A long answer as a message shows it, whole and cut. The corpus's holds no character that a
    message escapes, so it stands as it is."""
    text = "".join(map(chr, answer))
    return f"'{text}'", f"'{text[:SHOWN_ANSWER]}...'"


def check_error(v, port: str, case: dict) -> str | None:
    """The kind of disagreement one side's error shows on its own, if any: the checks the other
    side cannot make, because an allowance keeps them from being compared."""
    if v[1] not in ("range", "unwritten"):
        return None
    if (v[1] == "unwritten") != cannot_answer(port, case.get("src")):
        return "bad answer from a port that cannot write it, or none from one that can"
    if (
        port == "python"
        and v[2] in ("ValueError", "TypeError")
        and (v[2] == "ValueError") != v[3].startswith(BAD_STRING)
    ):
        return "Python exception type for a bad answer"
    answer = string_answer(case)
    if v[1] == "range" and port != "java" and len(answer) > SHOWN_ANSWER:
        whole, cut = shown_whole_and_cut(answer)
        if (cut if port in CUTS_LONG_ANSWER else whole) not in v[3]:
            return "how much of a long bad answer is shown"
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
    asks_less = ports is not None and bool(ASKS_ONCE_A_PLACE.intersection(ports))
    by_count = asks_less and is_count(case.get("src"))
    for i, (x, y) in enumerate(zip(a["m"], b["m"], strict=True)):
        if x is None or y is None:
            kind = left_out(x is None, y is None, i in case["lone inputs"], ports)
            if kind:
                kinds[f"input {kind}"].append((cid, i))
            else:
                stats[f"allowed: {UNHELD}, inputs"] += 1
            continue
        if asks_less:
            once = [v for v, port in ((x, ports[0]), (y, ports[1])) if port in ASKS_ONCE_A_PLACE]
            if not all(asks_once_a_place(v[1], case["in"][i]) for v in once if is_logged(v)):
                kinds["asked otherwise than once a place"].append((cid, i))
        if by_count:
            if is_logged(x) and is_logged(y):
                stats[f"allowed: {ONCE}, inputs"] += 1
            else:
                kinds["no verdict by the counting source"].append((cid, i))
            continue
        stats["inputs"] += 1
        x0 = x
        if is_logged(x):
            stats["source-calls"] += len(x[1])
            if is_logged(y) and x[0] == y[0] and questions(x[1], ports) != questions(y[1], ports):
                order = " order only" if sorted(x[1]) == sorted(y[1]) else ""
                kinds["source call log" + order].append((cid, i))
                continue
            if asks_less and is_logged(y) and x[0] == y[0]:
                once, other = (x, y) if ports[0] in ASKS_ONCE_A_PLACE else (y, x)
                if asks_more_in_a_run(once[1], other[1]):
                    kinds["asked more often than the other port in a run"].append((cid, i))
            x0 = x[0]
        stats["match-true" if x0 is True else "match-false" if x0 is False else "match-error"] += 1
        if match_key(x, case, ports, stats) != match_key(y, case, ports, collections.Counter()):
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
    (results_a, repeated_a), (results_b, repeated_b) = read_results(args.a), read_results(args.b)
    cases = {}
    with open(args.corpus) as f:
        for line in f:
            case = json.loads(line)
            case.setdefault("o", {})
            case["lone pattern"] = holds_surrogate(case.pop("p"))
            case["lone inputs"] = {i for i, cps in enumerate(case["in"]) if holds_surrogate(cps)}
            cases[case["id"]] = case
    kinds: dict[str, list] = collections.defaultdict(list)
    stats: collections.Counter[str] = collections.Counter()
    if repeated_a or repeated_b:
        kinds["a case answered twice"] = repeated_a + repeated_b
    strays = sorted((results_a.keys() | results_b.keys()) - cases.keys())
    if strays:
        kinds["an answer to no case"] = strays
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
        if "unheld" in (a["r"], b["r"]):
            sides = a["r"] == "unheld", b["r"] == "unheld"
            kind = left_out(*sides, case["lone pattern"], ports)
            if kind:
                kinds[f"pattern {kind}"].append(cid)
            else:
                stats[f"allowed: {UNHELD}, patterns"] += 1
            continue
        if ports and READS_ZERO_AS_UNSET.intersection(ports) and case["o"].get("max_length") == 0:
            for result, port in ((a, ports[0]), (b, ports[1])):
                read = {"acc", "ref", "con"} if port in READS_ZERO_AS_UNSET else {"opt"}
                if result["r"] not in read:
                    kinds["a max_length of 0"].append(cid)
            stats[f"allowed: {ZERO}"] += 1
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
            print("  ", item, cases.get(cid, {}).get("f"))
            print("     A:", json.dumps(results_a.get(cid))[:600])
            print("     B:", json.dumps(results_b.get(cid))[:600])
    with open(args.diff or args.b + ".diff.json", "w") as f:
        json.dump(kinds, f)
    sys.exit(1 if kinds else 0)


if __name__ == "__main__":
    main()
