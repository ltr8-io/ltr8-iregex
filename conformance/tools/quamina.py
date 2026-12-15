"""Writes ``cases/quamina.json``: the sample patterns of Quamina, at one pinned commit, as cases.

usage: quamina.py [--check] [--fetch | --source DIR] [--out DIR] [--jobs N]
                  [--python PY] [--node NODE] [--jdk DIR] [--ports PORT,...]

Quamina (https://github.com/timbray/quamina) is a Go implementation of I-Regexp. Its file
``regexp_samples_test.go`` holds samples drawn from Michael Kay's regex-syntax tests of the XSLT
4.0 test suite: a pattern, whether it is an I-Regexp, and for one that is, strings it matches and
strings it does not. Its ``regexp_validity_test.go`` names four patterns more. Both files are read
at the commit ``PIN`` names, each held to its SHA-256: from ``DIR`` (a checkout of Quamina), or
from GitHub with ``--fetch``.

Each sample becomes one case. Quamina writes the escape as ``~``, which is rewritten as ``\\``. A
pattern Quamina marks invalid is refused with the description, position and message on which the
Java, the TypeScript and the Python agree, since those are the project's wording; a pattern it marks
valid is accepted with its strings, each corrected where ``quamina-corrections.json`` lists it. The
run stops before writing anything if any port accepts a pattern Quamina marks invalid, refuses one
it marks valid, or answers a string otherwise than the case states, or if the ports word a refusal
differently.

Every correction is of the empty string, on which the samples are wrong for patterns whose
nullability they misstate. The corrections file is held to an independent answer: Python's ``re``,
given the pattern rewritten into its syntax, says whether the empty string matches. A correction it
does not side with, or a verdict on the empty string it contradicts that the file does not list,
stops the run.

A sample whose pattern holds a category escape is judged by each port's default source, so each of
its strings holding a code point outside the stable set (``stable-categories.json``) is dropped,
and the sample with them if none is left. A string that is no UTF-8 cannot be a text value and is
dropped. Each drop is named and counted on the standard error.

``--check`` writes nothing and exits 1 if the family differs from what this would write. Given no
source, it reads the family alone and holds every verdict on the empty string in it, and every
correction, to the independent answer; that needs neither Quamina's files nor a port. ``--ports``
names the ports that answer, the Java, the TypeScript and the Python by default.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from common import resolve_python_dependencies
from harness import java_runner, python_runner, run_sharded, typescript_runner
from run import java_classes, jdk_tool, typescript_library

from suite import (
    CASES,
    HERE,
    PORTS,
    code_points,
    dump_family,
    has_category_escape,
    load_stable,
    ports,
    stable_lookup,
    text,
)

PIN = "e824611948818a85e78a9098bacef2b21198dd43"
SOURCES = {
    "regexp_samples_test.go": "c66443a130b77e35f5bc0cb621148d7bdfc5a1409c4cd4b62e38c4cd5e5c7f38",
    "regexp_validity_test.go": "bf1a85c9eeaac7545ca9d9bce57e8b63c8387e9da5fcecdbaa12e4cf93f586b9",
}
"""Each file read, and the SHA-256 of its bytes at ``PIN``."""

RAW = "https://raw.githubusercontent.com/timbray/quamina/{commit}/{name}"
CORRECTIONS = HERE / "quamina-corrections.json"
FAMILY = "quamina"
ABOUT = (
    "The sample patterns of Quamina at commit e824611, drawn from Michael Kay's regex-syntax tests"
    " of the XSLT 4.0 test suite, with Quamina's verdicts, refusals worded as every port words them"
    " and the corrections in tools/quamina-corrections.json; written by tools/quamina.py."
)

NAME = re.compile(r'//\s+(?:<!--)?<test-case name="(regex-syntax-[0-9]{4}[a-z]?)">')
UNNAMED = {"x{0,}y": "issue-558"}
"""The samples whose comment names no XSLT test, by pattern, and the name each is given: the
Quamina issue its comment cites."""

VALIDITY = (
    ("validity.debug-regexp", "[~]", False, [], ['oneRegexp(t, "[~]", false)']),
    (
        "validity.sentinel-collisions",
        "a{100}",
        True,
        ["a" * 100],
        ['[{"regexp": "a{100}"}]', "for i := 0; i < 100; i++ {", 'a100 += "a"'],
    ),
    ("validity.empty-regexp", "", True, [""], ['`{"a": [{"regexp": ""}]}`', '`{"a": ""}`']),
    (
        "validity.toxic-stack",
        "(([~.~~~?~*~+~{~}~[~]~(~)~|]?)*)+",
        True,
        [".~?*+{}[]()|" * 3],
        [
            're3 := "(([~.~~~?~*~+~{~}~[~]~(~)~|]?)*)+"',
            'str := `".~?*+{}[]()|.~?*+{}[]()|.~?*+{}[]()|"`',
        ],
    ),
)
"""The four patterns ``regexp_validity_test.go`` asserts of in tests of its own, each with the
texts of that file that state it: a name from the test's, the pattern, whether it is valid, the
strings it matches."""


@dataclass
class Sample:
    name: str
    regex: str
    matches: list[bytes]
    nomatches: list[bytes]
    valid: bool


class GoError(ValueError):
    pass


# Go string literals, as the Go specification defines them: a value is bytes, which need not be
# UTF-8 when an octal or a \x escape makes them.

SIMPLE = {"a": 7, "b": 8, "f": 12, "n": 10, "r": 13, "t": 9, "v": 11, "\\": 92, '"': 34}
HEX = "0123456789abcdefABCDEF"


def go_string(s: str, i: int) -> tuple[bytes, int]:
    """The value of the Go string literal at ``s[i]``, and the index after it."""
    if s[i] == "`":
        end = s.find("`", i + 1)
        if end < 0:
            raise GoError("a raw string that does not end on its line")
        return s[i + 1 : end].replace("\r", "").encode("utf-8"), end + 1
    if s[i] != '"':
        raise GoError("no string literal")
    out = bytearray()
    i += 1
    while True:
        if i >= len(s):
            raise GoError("a string that does not end on its line")
        c = s[i]
        if c == '"':
            return bytes(out), i + 1
        if c != "\\":
            out += c.encode("utf-8")
            i += 1
            continue
        e = s[i + 1 : i + 2]
        if e in SIMPLE:
            out.append(SIMPLE[e])
            i += 2
        elif e in ("x", "u", "U"):
            width = {"x": 2, "u": 4, "U": 8}[e]
            digits = s[i + 2 : i + 2 + width]
            if len(digits) != width or any(d not in HEX for d in digits):
                raise GoError(f"a \\{e} escape without {width} hexadecimal digits")
            value = int(digits, 16)
            if e == "x":
                out.append(value)
            elif value > 0x10FFFF or 0xD800 <= value <= 0xDFFF:
                raise GoError(f"a \\{e} escape of no Unicode scalar value")
            else:
                out += chr(value).encode("utf-8")
            i += 2 + width
        elif e and e in "01234567":
            digits = s[i + 1 : i + 4]
            if len(digits) != 3 or any(d not in "01234567" for d in digits):
                raise GoError("an octal escape without three octal digits")
            value = int(digits, 8)
            if value > 255:
                raise GoError("an octal escape above 255")
            out.append(value)
            i += 4
        else:
            raise GoError(f"an escape the Go specification does not give: \\{e}")


def go_value(s: str) -> bytes | list[bytes] | bool:
    """The value of a field: a string, ``[]string{...}`` or a boolean, then a comma."""
    s = s.strip(" \t")
    if s in ("true,", "false,"):
        return s == "true,"
    if s.startswith("[]string{"):
        i = len("[]string{")
        items: list[bytes] = []
        while s[i] != "}":
            if items:
                if not s.startswith(", ", i):
                    raise GoError("strings not separated by a comma and a space")
                i += 2
            value, i = go_string(s, i)
            items.append(value)
        if s[i:] != "},":
            raise GoError("something after a list of strings")
        return items
    value, i = go_string(s, 0)
    if s[i:] != ",":
        raise GoError("something after a string")
    return value


def read_samples(go: str) -> list[Sample]:
    """Every sample of ``regexpSamples``, each with the name its comment gives."""
    lines = go.split("\n")
    start = lines.index("var regexpSamples = []regexpSample{")
    samples: list[Sample] = []
    comments: list[str] = []
    fields: dict | None = None
    for n in range(start + 2, len(lines) + 1):
        raw = lines[n - 1]
        line = raw.strip(" \t")
        try:
            if fields is None:
                if raw == "}":
                    return samples
                if line.startswith("//"):
                    comments.append(line)
                elif line == "{":
                    fields = {}
                elif line:
                    raise GoError("a line outside a sample")
            elif line == "},":
                samples.append(sample_of(fields, comments))
                comments, fields = [], None
            else:
                key, colon, rest = line.partition(":")
                if not colon or key not in ("regex", "matches", "nomatches", "valid"):
                    raise GoError("a line that is no field of a sample")
                if key in fields:
                    raise GoError(f"{key} twice in one sample")
                value = go_value(rest)
                kinds = {"regex": bytes, "matches": list, "nomatches": list, "valid": bool}
                if type(value) is not kinds[key]:
                    raise GoError(f"{key} of the wrong kind")
                fields[key] = value
        except (GoError, IndexError) as e:
            raise SystemExit(f"regexp_samples_test.go:{n} is not read ({e}): {raw!r}") from e
    raise SystemExit("regexp_samples_test.go: regexpSamples does not end")


def sample_of(fields: dict, comments: list[str]) -> Sample:
    if "regex" not in fields or "valid" not in fields:
        raise GoError("a sample without its regex or its valid")
    try:
        regex = fields["regex"].decode("utf-8")
    except UnicodeDecodeError as e:
        raise GoError("a regex that is no UTF-8") from e
    names = [m.group(1) for m in map(NAME.fullmatch, comments) if m]
    if len(names) > 1:
        raise GoError(f"a sample named more than once: {names}")
    if names:
        name = names[0]
    elif regex in UNNAMED:
        name = UNNAMED[regex]
    else:
        raise GoError(f"a sample with no name: {regex!r}")
    matches, nomatches = fields.get("matches", []), fields.get("nomatches", [])
    return Sample(name, regex, matches, nomatches, fields["valid"])


def read_validity(go: str) -> list[Sample]:
    """The four patterns of ``regexp_validity_test.go``, each held to the text that states it."""
    out = []
    for name, regex, valid, matches, texts in VALIDITY:
        for source in texts:
            if source not in go:
                raise SystemExit(f"regexp_validity_test.go does not state {name}: {source}")
        out.append(Sample(name, regex, [m.encode() for m in matches], [], valid))
    return out


def translate(quamina: str) -> str:
    """Quamina's pattern in I-Regexp's syntax. Quamina writes the escape as ``~`` and takes a bare
    backslash for the character; ``~~`` is its tilde, which an I-Regexp writes bare. Each escape
    becomes a pair, so that no character changes and a class range keeps its order; a ``~`` that
    ends the pattern becomes the ``\\`` that ends it."""
    out = []
    i = 0
    while i < len(quamina):
        c = quamina[i]
        if c == "\\":
            out.append("\\\\")
        elif c != "~":
            out.append(c)
        elif i + 1 == len(quamina):
            out.append("\\")
        else:
            i += 1
            out.append("~" if quamina[i] == "~" else "\\" + quamina[i])
        i += 1
    return "".join(out)


# The independent answer on the empty string.


def python_re(pattern: str) -> str:
    """An accepted I-Regexp as a pattern of Python's ``re`` that the empty string matches exactly
    when it matches the I-Regexp. Every character and class matches one character, so a category
    escape stands as a literal; ``^`` and ``$``, which are ordinary in an I-Regexp, are escaped."""
    out = []
    i = 0
    in_class = False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            e = pattern[i + 1]
            if e in "pP":
                end = pattern.index("}", i)
                out.append("a")
                i = end + 1
                continue
            out.append("\\" + e if e in "nrt" else re.escape(e))
            i += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
                out.append("]")
            elif c == "-" or (c == "^" and out[-1] == "["):
                out.append(c)
            else:
                out.append(re.escape(c))
        elif c == "[":
            in_class = True
            out.append("[")
        elif c in "()|*+?{}.":
            out.append(c)
        else:
            out.append(re.escape(c))
        i += 1
    return "".join(out)


def empty_matches(pattern: str) -> bool:
    try:
        return re.fullmatch(python_re(pattern), "") is not None
    except (re.error, OverflowError) as e:
        raise SystemExit(f"Python's re has no answer for {pattern!r}: {e}") from e


def load_corrections() -> dict[tuple[str, str], tuple[str, str]]:
    """The corrections, as (id, input) to the case's pattern and the side the input belongs on."""
    data = json.loads(CORRECTIONS.read_text(encoding="ascii"))
    if set(data) != {"about", "corrections"}:
        raise SystemExit(f"{CORRECTIONS.name}: not an object of about and corrections")
    out = {}
    for c in data["corrections"]:
        if set(c) != {"id", "pattern", "input", "quamina", "verdict"}:
            raise SystemExit(f"{CORRECTIONS.name}: a correction of other keys: {c}")
        if {c["quamina"], c["verdict"]} != {"matches", "rejects"}:
            raise SystemExit(f"{CORRECTIONS.name}: a correction that corrects nothing: {c}")
        if (c["id"], c["input"]) in out:
            raise SystemExit(f"{CORRECTIONS.name}: {c['id']} {c['input']!r} twice")
        out[(c["id"], c["input"])] = (c["pattern"], c["verdict"])
    return out


def hold_to_answer(cases: list[dict], corrections) -> list[str]:
    """Every fault of the family's verdicts on the empty string, and of the corrections, against
    the independent answer."""
    faults = []
    by_id = {case["id"]: case for case in cases}
    for (cid, value), (pattern, verdict) in corrections.items():
        case = by_id.get(cid)
        if case is None or case["pattern"] != pattern or "accepted" not in case:
            faults.append(f"{cid}: no accepted case of the pattern {pattern!r}")
        elif value not in case["accepted"][verdict]:
            faults.append(f"{cid}: {value!r} is not in {verdict}")
        if value != "":
            faults.append(f"{cid}: a correction of a string other than the empty one")
    for case in cases:
        accepted = case.get("accepted")
        if accepted is None or "" not in accepted["matches"] + accepted["rejects"]:
            continue
        side = "matches" if empty_matches(case["pattern"]) else "rejects"
        other = "rejects" if side == "matches" else "matches"
        if "" in accepted[other]:
            faults.append(f"{case['id']}: Python's re puts the empty string in {side}")
    return faults


# The conversion.


def sources(args) -> dict[str, bytes] | None:
    if not args.fetch and args.source is None:
        return None
    files = {}
    for name, digest in SOURCES.items():
        if args.fetch:
            with urllib.request.urlopen(RAW.format(commit=PIN, name=name)) as response:
                data = response.read()
        else:
            data = (args.source / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"{name} is not the file of Quamina {PIN}: its SHA-256 differs")
        files[name] = data
    return files


@dataclass
class Counts:
    samples: int = 0
    valid: int = 0
    strings: int = 0
    corrected: int = 0
    not_utf8: int = 0
    unstable: int = 0
    unstable_samples: int = 0


def draft(samples: list[Sample], corrections, counts: Counts) -> list[dict]:
    """Each sample as a case, with a refusal still to be worded by the ports."""
    _, runs = load_stable()
    stable = stable_lookup(runs)
    used = set()
    cases = []
    for s in samples:
        counts.samples += 1
        cid = f"{FAMILY}.{s.name}"
        pattern = text(translate(s.regex))
        if not s.valid:
            cases.append({"id": cid, "pattern": pattern, "refused": None})
            continue
        counts.valid += 1
        sides: dict[str, list] = {"matches": [], "rejects": []}
        category = has_category_escape(code_points(pattern))
        given = 0
        for side, values in (("matches", s.matches), ("rejects", s.nomatches)):
            for raw in values:
                counts.strings += 1
                given += 1
                try:
                    value = raw.decode("utf-8")
                except UnicodeDecodeError:
                    counts.not_utf8 += 1
                    print(f"{cid}: dropped {raw!r}, which is no UTF-8", file=sys.stderr)
                    continue
                if category and any(stable(ord(c)) is None for c in value):
                    counts.unstable += 1
                    print(f"{cid}: dropped {value!a}, outside the stable set", file=sys.stderr)
                    continue
                verdict = side
                fix = corrections.get((cid, value))
                if fix is not None and fix[0] == pattern and fix[1] != side:
                    verdict = fix[1]
                    counts.corrected += 1
                    used.add((cid, value))
                sides[verdict].append(text(value))
        if given and not (sides["matches"] or sides["rejects"]):
            counts.unstable_samples += 1
            print(f"{cid}: dropped, no string left", file=sys.stderr)
            continue
        cases.append({"id": cid, "pattern": pattern, "accepted": sides})
    unused = set(corrections) - used
    if unused:
        raise SystemExit(f"corrections of no sample's string: {sorted(unused)}")
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise SystemExit("two samples of one name")
    return cases


def answer(cases: list[dict], work: Path, args) -> dict[str, list[dict]]:
    """Each port's answer to each case, in the order of the cases."""
    corpus = work / "quamina.jsonl"
    with corpus.open("w", encoding="ascii") as out:
        for i, case in enumerate(cases):
            accepted = case.get("accepted") or {"matches": [], "rejects": []}
            inputs = accepted["matches"] + accepted["rejects"]
            line = {
                "id": i,
                "f": FAMILY,
                "p": code_points(case["pattern"]),
                "in": [code_points(v) for v in inputs],
                "src": "default",
            }
            out.write(json.dumps(line, separators=(",", ":")) + "\n")
    jdk = args.jdk or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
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
        result = work / f"quamina.{port}.jsonl"
        run_sharded(runners[port](), corpus, result, args.jobs)
        with result.open() as f:
            by_id = {r["id"]: r for r in map(json.loads, f)}
        answers[port] = [by_id.get(i) for i in range(len(cases))]
    return answers


def word(cases: list[dict], answers: dict[str, list[dict]]) -> list[str]:
    """Words each refusal as the ports agree, and returns every disagreement with a case."""
    faults = []
    for i, case in enumerate(cases):
        given = {port: a[i] for port, a in answers.items()}
        where = f"{case['id']} {json.dumps(case['pattern'])}"
        if any(g is None or g["r"] == "crash" or g.get("encodingProblem") for g in given.values()):
            faults.append(f"{where}: a crash or no answer: {given}")
            continue
        if case.get("refused", 0) is None:
            accepting = [p for p, g in given.items() if g["r"] != "ref"]
            if accepting:
                faults.append(f"{where}: Quamina marks it invalid; accepted by {accepting}")
                continue
            worded = {(g["d"], g["pos"], g["msg"]) for g in given.values()}
            if len(worded) != 1:
                faults.append(f"{where}: the ports word the refusal differently: {given}")
                continue
            d, pos, msg = worded.pop()
            case["refused"] = {"description": d, "position": pos, "message": msg}
            continue
        accepted = case["accepted"]
        inputs = accepted["matches"] + accepted["rejects"]
        verdicts = [True] * len(accepted["matches"]) + [False] * len(accepted["rejects"])
        for port, g in given.items():
            if g["r"] != "acc":
                faults.append(f"{where}: Quamina marks it valid; {port} refuses it: {g['msg']}")
                continue
            for value, got, want in zip(inputs, g["m"], verdicts, strict=True):
                if got is not want:
                    side = "matches" if want else "rejects"
                    faults.append(f"{where}: {port} answers {got} to {json.dumps(value)} in {side}")
    return faults


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true")
    given = parser.add_mutually_exclusive_group()
    given.add_argument("--fetch", action="store_true")
    given.add_argument("--source", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--python", default="python3")
    parser.add_argument("--node", default="node")
    parser.add_argument("--jdk", type=Path)
    parser.add_argument("--ports", type=ports, default=list(PORTS))
    args = parser.parse_args()
    path = CASES / f"{FAMILY}.json"
    corrections = load_corrections()
    files = sources(args)
    if files is None:
        if not args.check:
            parser.error("give --source DIR or --fetch, or --check alone")
        family = json.loads(path.read_text(encoding="ascii"))
        faults = hold_to_answer(family["cases"], corrections)
        for fault in faults:
            print(fault)
        print(f"{path.name}: {len(corrections)} corrections, every verdict on the empty string"
              f" held to Python's re: " + ("no fault" if not faults else "FAULTS"))  # fmt: skip
        sys.exit(1 if faults else 0)

    samples = read_samples(files["regexp_samples_test.go"].decode("utf-8"))
    samples += read_validity(files["regexp_validity_test.go"].decode("utf-8"))
    counts = Counts()
    cases = draft(samples, corrections, counts)
    faults = hold_to_answer(cases, corrections)
    with tempfile.TemporaryDirectory() as tmp:
        work = (args.out or Path(tmp)).resolve()
        work.mkdir(parents=True, exist_ok=True)
        faults += word(cases, answer(cases, work, args))
    if faults:
        for fault in faults:
            print(fault)
        raise SystemExit(f"{len(faults)} faults: nothing written")
    content = dump_family(FAMILY, ABOUT, cases)
    refused = sum("refused" in c for c in cases)
    print(f"samples {counts.samples}, valid {counts.valid}, strings {counts.strings},"
          f" corrected {counts.corrected}, dropped as no UTF-8 {counts.not_utf8}, dropped outside"
          f" the stable set {counts.unstable} (samples left with none {counts.unstable_samples});"
          f" cases {len(cases)}, refused {refused}, accepted {len(cases) - refused}",
          file=sys.stderr)  # fmt: skip
    if args.check:
        same = path.exists() and path.read_text(encoding="ascii") == content
        print(f"{path.name} is as quamina.py writes it" if same else f"{path.name} DIFFERS")
        sys.exit(0 if same else 1)
    path.write_text(content, encoding="ascii")


if __name__ == "__main__":
    main()
