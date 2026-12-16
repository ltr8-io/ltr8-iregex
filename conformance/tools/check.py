"""Checks the suite without any port: that every file and case has the shape ``cases/README.md``
gives it, and that the README's counts are the files'.

usage: check.py [--cases DIR] [--python PY]... [--jdk HOME]... [--node NODE]
                [--rustc RUSTC] [--go GO]

It checks that every entry named ``*.json`` is a regular file and that the suite holds a case; that
each file is ASCII alone, printable but for its line feeds, strict JSON, and laid out as the README
lays a file out, one case a line, its keys in the README's order and its escapes as the README
writes them; that every key is known and every value of its kind; that each file's family is its
name and each id is of the form ``FAMILY.NAME`` of that family; that ids are unique across the
suite, and none of them retired (``suite.RETIRED``); that a text value is an array exactly when it
holds a lone surrogate, and never a high surrogate directly before a low one; that each description
is one of the README's and each message what the README's rule makes of its description and
position, so that neither holds anything of the pattern; that a case is refused for a length exactly
where the README's rule refuses it, its length counted in code points, with the rule's description
and message; that a case judged by a port's default source depends on no code point outside the
stable set (``stable-categories.json``); that the hand-made families are as ``write_cases.py``
writes them; and that the README's table of families gives each file's count. With hosts named, it
also asks each for every code point's category and checks that it gives the stable set's code points
the categories the set records, as ``stable.py --check`` does. Exits 1 on any fault, naming each.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from common import DEFAULT_MAX_LENGTH, LONGEST, length

import stable
import write_cases
from suite import (
    ACCEPTED_KEYS,
    CASE_KEYS,
    CASES,
    FILE_KEYS,
    OPTION_KEYS,
    REFUSED_KEYS,
    RETIRED,
    UNBUILT,
    code_points,
    dump_family,
    family_files,
    has_category_escape,
    irregular_entries,
    is_surrogate,
    load_stable,
    stable_lookup,
)

NAME = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)*")
ROW = re.compile(r"^\| \[`([^`]+)`\]\(([^)]+)\) \| ([0-9,]+) \|")
TOTAL = re.compile(r"^\| Total \| ([0-9,]+) \|")


def no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError(f"a key appears twice: {sorted(k for k in keys if keys.count(k) > 1)}")
    return dict(pairs)


def no_constant(name):
    raise ValueError(f"{name} is no JSON number the suite admits")


def text_fault(value) -> str | None:
    """What is wrong with a text value, or None."""
    if isinstance(value, str):
        if any(is_surrogate(ord(c)) for c in value):
            return "a string holding a lone surrogate"
        return None
    if not isinstance(value, list):
        return f"a {type(value).__name__}, neither a string nor an array"
    if not all(type(c) is int and 0 <= c <= 0x10FFFF for c in value):
        return "an array holding something other than code points"
    if not any(map(is_surrogate, value)):
        return "an array holding no lone surrogate, which must be a string"
    for a, b in itertools.pairwise(value):
        if 0xD800 <= a <= 0xDBFF and 0xDC00 <= b <= 0xDFFF:
            return "an array holding a high surrogate directly before a low one"
    return None


def length_refusal(pattern: list[int], options: dict) -> dict | None:
    """What the README says the lengths do to a pattern: ``refused`` where one refuses it or no
    parser is made, None where they admit it."""
    least, most = options.get("min_length", 0), options.get("max_length", DEFAULT_MAX_LENGTH)
    if least < 0 or not 1 <= most <= LONGEST or least > most:
        return UNBUILT
    n = length(pattern)
    if least <= n <= most:
        return None
    constraint, limit = ("MIN_LENGTH", least) if n < least else ("MAX_LENGTH", most)
    return {
        "constraint": constraint,
        "description": write_cases.length_description(constraint, limit),
        "message": write_cases.length_message(constraint, limit, "".join(map(chr, pattern))),
    }


def options_fault(options) -> str | None:
    """What is wrong with the shape of a case's options, or None."""
    if not isinstance(options, dict) or not options:
        return "options is no object of one or more lengths"
    if list(options) != [k for k in OPTION_KEYS if k in options]:
        return f"options holds {list(options)}, not some of {list(OPTION_KEYS)}, in order"
    if not all(type(v) is int and -(2**31) <= v < 2**31 for v in options.values()):
        return "options holds a value that is no integer of 32 bits"
    return None


def check_case(case, family: str, stable_category, faults: list[str]) -> None:
    where = f"{family}: case {case.get('id', '?') if isinstance(case, dict) else '?'}"
    if not isinstance(case, dict):
        faults.append(f"{where}: not an object")
        return
    unknown = set(case) - set(CASE_KEYS)
    if unknown:
        faults.append(f"{where}: unknown keys {sorted(unknown)}")
    elif list(case) != [k for k in CASE_KEYS if k in case]:
        faults.append(f"{where}: the keys {list(case)} are not in the README's order")
    cid = case.get("id")
    prefix = family + "."
    if not (isinstance(cid, str) and cid.startswith(prefix) and NAME.fullmatch(cid[len(prefix) :])):
        faults.append(f"{where}: the id is no string of the form {family}.NAME")
    if "pattern" not in case:
        faults.append(f"{where}: no pattern")
        return
    fault = text_fault(case["pattern"])
    if fault:
        faults.append(f"{where}: the pattern is {fault}")
        return
    if "categories" in case and case["categories"] != "shared":
        faults.append(f'{where}: categories is {case["categories"]!r}, not "shared"')
    if ("refused" in case) == ("accepted" in case):
        faults.append(f"{where}: holds neither or both of refused and accepted")
        return
    pattern = code_points(case["pattern"])
    if "options" in case:
        fault = options_fault(case["options"])
        if fault:
            faults.append(f"{where}: {fault}")
            return
    expected = length_refusal(pattern, case.get("options", {}))
    refused = case.get("refused")
    stated = refused if isinstance(refused, dict) and "position" not in refused else None
    if stated != expected or (stated and list(stated) != [*expected]):
        faults.append(f"{where}: the lengths make it {expected}, in that order, not {stated}")
        return
    if expected is not None:
        return
    if "refused" in case:
        if not isinstance(refused, dict) or tuple(refused) != REFUSED_KEYS:
            faults.append(f"{where}: refused does not hold exactly {list(REFUSED_KEYS)}, in order")
            return
        d, pos, msg = refused["description"], refused["position"], refused["message"]
        if not isinstance(d, str) or not isinstance(msg, str):
            faults.append(f"{where}: a description or message that is no string")
            return
        if type(pos) is not int or not 0 <= pos < len(pattern):
            faults.append(f"{where}: the position is no index into the pattern")
            return
        if d not in write_cases.DESCRIPTIONS:
            faults.append(f"{where}: the description is none of the README's: {d!r}")
        expected = write_cases.message(d, "".join(map(chr, pattern)), pos)
        if msg != expected:
            faults.append(f"{where}: the message is not the rule's: {expected!r}")
        return
    accepted = case["accepted"]
    if not isinstance(accepted, dict) or tuple(accepted) != ACCEPTED_KEYS:
        faults.append(f"{where}: accepted does not hold exactly {list(ACCEPTED_KEYS)}, in order")
        return
    texts = []
    for key in ("matches", "rejects"):
        if not isinstance(accepted[key], list):
            faults.append(f"{where}: {key} is no array")
            return
        for i, value in enumerate(accepted[key]):
            fault = text_fault(value)
            if fault:
                faults.append(f"{where}: {key}[{i}] is {fault}")
                return
            texts.append(value)
    if "categories" not in case and has_category_escape(pattern):
        cps = {c for t in texts for c in code_points(t) if not is_surrogate(c)}
        loose = sorted(c for c in cps if stable_category(c) is None)
        if loose:
            shown = ", ".join(f"U+{c:04X}" for c in loose[:8])
            faults.append(f"{where}: judged by a default source at code points outside the"
                          f" stable set: {shown}")  # fmt: skip


def check_file(path: Path, stable_category, ids: dict, faults: list[str]) -> tuple[str, int]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        faults.append(f"{path.name}: a byte order mark")
        return path.stem, 0
    bad = [i for i, b in enumerate(raw) if not (0x20 <= b <= 0x7E or b == 0x0A)]
    if bad:
        faults.append(f"{path.name}: a byte that is not printable ASCII or a line feed at {bad[0]}")
        return path.stem, 0
    try:
        data = json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=no_constant)
    except ValueError as e:
        faults.append(f"{path.name}: not JSON the suite admits: {e}")
        return path.stem, 0
    if not isinstance(data, dict) or set(data) != set(FILE_KEYS):
        faults.append(f"{path.name}: not an object of exactly {list(FILE_KEYS)}")
        return path.stem, 0
    family, about, cases = data["family"], data["about"], data["cases"]
    if family != path.stem:
        faults.append(f"{path.name}: the family is {family!r}, not the file's name")
    if not isinstance(about, str) or not about.endswith(".") or "\n" in about:
        faults.append(f"{path.name}: about is no sentence")
    if not isinstance(cases, list):
        faults.append(f"{path.name}: cases is no array")
        return path.stem, 0
    for case in cases:
        check_case(case, path.stem, stable_category, faults)
        cid = case.get("id") if isinstance(case, dict) else None
        if isinstance(cid, str):
            if cid in ids:
                faults.append(f"{path.name}: the id {cid} is also in {ids[cid]}")
            if cid in RETIRED:
                faults.append(f"{path.name}: the id {cid} is retired")
            ids[cid] = path.name
    if isinstance(about, str) and raw.decode("ascii") != dump_family(family, about, cases):
        faults.append(f"{path.name}: not laid out as the README lays a file out")
    return path.stem, len(cases)


def check_readme(cases_dir: Path, counts: dict[str, int], faults: list[str]) -> None:
    readme = cases_dir / "README.md"
    if not readme.exists():
        faults.append("README.md: missing")
        return
    listed: dict[str, int] = {}
    total = None
    for line in readme.read_text(encoding="utf-8").splitlines():
        row = ROW.match(line)
        if row:
            name, link, count = row.groups()
            if link != f"{name}.json":
                faults.append(f"README.md: the row for {name} links {link}")
            listed[name] = int(count.replace(",", ""))
        found = TOTAL.match(line)
        if found:
            total = int(found.group(1).replace(",", ""))
    for name in sorted(set(counts) | set(listed)):
        if name not in listed:
            faults.append(f"README.md: no row for {name}.json")
        elif name not in counts:
            faults.append(f"README.md: a row for {name}, which has no file")
        elif listed[name] != counts[name]:
            faults.append(f"README.md: {name} has {counts[name]:,} cases, not {listed[name]:,}")
    if total != sum(counts.values()):
        faults.append(f"README.md: the total is {sum(counts.values()):,} cases, not {total}")
    check_limits(readme.read_text(encoding="utf-8"), faults)


def check_limits(text: str, faults: list[str]) -> None:
    """The README's section ``The limits`` names refusals the suite has, and its one ceiling."""
    start = text.find("\n## The limits\n")
    if start < 0:
        faults.append("README.md: no section The limits")
        return
    section = text[start:].split("\n## ", 2)[1]
    named = re.findall(r"^\| `([^`]+)` \| `pattern` \|", section, re.M)
    if len(named) != 3:
        faults.append(f"README.md: The limits names {len(named)} refusals, not 3")
    for description in named:
        if description not in write_cases.DESCRIPTIONS:
            faults.append(f"README.md: The limits names {description!r}, which is no description")
    ceiling = re.search(r"^\| `pattern` \| ([\d,]+) \| ([\d,]+) \|", section, re.M)
    if not ceiling or int(ceiling[2].replace(",", "")) != 8 * int(ceiling[1].replace(",", "")):
        faults.append("README.md: The limits gives no max_length ceiling of 8 times it")
    elif int(ceiling[1].replace(",", "")) != DEFAULT_MAX_LENGTH:
        faults.append("README.md: The limits gives a default other than the suite's")


def check_written(cases_dir: Path, faults: list[str]) -> None:
    for make in write_cases.FAMILIES:
        family = make()
        path = cases_dir / f"{family.name}.json"
        content = dump_family(family.name, family.about, family.cases)
        if not path.exists() or path.read_bytes() != content.encode("ascii"):
            faults.append(f"{path.name}: not as write_cases.py writes it")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--python", action="append", default=[])
    parser.add_argument("--jdk", action="append", default=[])
    parser.add_argument("--node")
    parser.add_argument("--rustc")
    parser.add_argument("--go")
    args = parser.parse_args()
    faults: list[str] = []
    _, runs = load_stable()
    stable_category = stable_lookup(runs)
    ids: dict[str, str] = {}
    for entry in irregular_entries(args.cases):
        faults.append(f"{entry.name}: named as a file of the suite, and no regular file")
    counts = dict(check_file(p, stable_category, ids, faults) for p in family_files(args.cases))
    if not counts:
        faults.append(f"no *.json in {args.cases}")
    elif not sum(counts.values()):
        faults.append(f"no case in any file of {args.cases}")
    check_readme(args.cases, counts, faults)
    check_written(args.cases, faults)
    hosts = args.python, args.jdk, args.node, args.rustc, args.go
    if any(hosts):
        faults += stable.check(stable.ask_hosts(*hosts))
    for fault in faults[:200]:
        print(fault)
    if len(faults) > 200:
        print(f"... and {len(faults) - 200} more")
    total = sum(counts.values())
    print(f"{len(counts)} files, {total:,} cases: " + ("no fault" if not faults else "FAULTS"))
    sys.exit(1 if faults else 0)


if __name__ == "__main__":
    main()
