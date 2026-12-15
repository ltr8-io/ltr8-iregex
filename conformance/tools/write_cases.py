"""Writes the suite's hand-made families into ``cases/``, from the tables below.

usage: write_cases.py [--check]

The tables are the ports' tests, carried over pattern by pattern and verdict by verdict, and cases
written from RFC 9485's grammar and from what the ports document. Every expectation is stated here,
or computed by a function here from the rule the suite's README states (the message of a refusal,
the shared source, a category's members); none is taken from a port. ``run_ports.py`` then shows
that every port answers as stated. A case's id is ``FAMILY.GROUP.N``, ``N`` counting from 1 within
its group, so a case added at the end of a group leaves every other id as it was.

``--check`` writes nothing, and exits 1 if a file differs from what this script would write.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from common import CATS29, DEFAULT_MAX_LENGTH, LONGEST, REGEX_CATEGORIES, hash_cat, raised

from suite import CASES, UNBUILT, dump_family, load_stable, text

# The rules the suite states, as functions.

INVISIBLE = [
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x0600, 0x0605), (0x061C, 0x061C), (0x06DD, 0x06DD),
    (0x070F, 0x070F), (0x0890, 0x0891), (0x08E2, 0x08E2), (0x115F, 0x1160), (0x17B4, 0x17B5),
    (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0x3164, 0x3164),
    (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFA0, 0xFFA0), (0xFFF0, 0xFFFB), (0x110BD, 0x110BD),
    (0x110CD, 0x110CD), (0x13430, 0x1343F), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A),
    (0xE0000, 0xE0FFF),
]  # fmt: skip
"""The invisible characters ltr8-unicode-units' quotation escapes, frozen: every format character
and every other default ignorable code point of Unicode 16.0 to 18.0, and the ranges Unicode keeps
for those it has yet to assign."""

BOUND = 40
"""The code points of the pattern a message quotes at most."""


def escaped(cp: int) -> bool:
    """Whether ltr8-unicode-units' quotation writes ``cp`` as an escape: a control, ``"``, ``\\``,
    a line or paragraph separator, a surrogate, or an invisible character."""
    return (
        cp < 0x20
        or 0x7F <= cp <= 0x9F
        or cp in (0x22, 0x5C, 0x2028, 0x2029)
        or 0xD800 <= cp <= 0xDFFF
        or any(a <= cp <= b for a, b in INVISIBLE)
    )


def show(s: str) -> str:
    """``s`` as ltr8-unicode-units' quotation writes it, with no quotes and no bound: each escaped
    code point as ``\\uXXXX``, or ``\\u{XXXXX}`` beyond the Basic Multilingual Plane, in
    upper-case hexadecimal digits."""
    return "".join(
        (f"\\u{ord(c):04X}" if ord(c) <= 0xFFFF else f"\\u{{{ord(c):X}}}") if escaped(ord(c)) else c
        for c in s
    )


def backslashes(quoted: str) -> str:
    """``quoted`` with each ``\\u005C`` written as the backslash it escapes, but where a ``u``
    follows: an I-Regexp has no ``\\u`` escape, so a ``\\u`` in a message is the quotation's own."""
    return re.sub(r"\\u005C(?!u)", lambda _: "\\", quoted)


def piece(s: str) -> str:
    """A piece of the pattern a description quotes between single quotes, written as the quotation
    writes it."""
    return backslashes(show(s))


def quote(s: str) -> str:
    """ltr8-unicode-units' quotation of ``s``, its backslashes as ``backslashes`` writes them: in
    double quotes, its first 40 code points shown, and ``...`` before the closing quote where more
    follow."""
    return backslashes('"' + show(s[:BOUND]) + ("..." if len(s) > BOUND else "") + '"')


def message(description: str, pattern: str, position: int) -> str:
    """A refusal's message: the description, the position, and the quotation of the pattern from
    the window's start, which the quotation cuts at 40 code points; ``...`` after the opening quote
    where the window starts after the pattern's."""
    start = max(0, min(position - BOUND // 2, len(pattern) - BOUND))
    quoted = quote(pattern[start:])
    if start > 0:
        quoted = '"...' + quoted[1:]
    return f"{description} (at position {position} in {quoted})"


def length_description(constraint: str, limit: int) -> str:
    if constraint == "MIN_LENGTH":
        return f"pattern is shorter than the minimum length of {limit} in code points"
    return f"pattern is longer than the maximum length of {limit} in code points"


def length_message(constraint: str, limit: int, pattern: str) -> str:
    """The message of a refusal for a length: the description and the quotation of the pattern from
    its start. It has no position."""
    return f"{length_description(constraint, limit)} (in {quote(pattern)})"


def in_category(name: str, leaf: str) -> bool:
    """Whether a code point of the two-letter category ``leaf`` is in the category ``name``."""
    return leaf.startswith(name)


# Descriptions, each worded as every port words it.
CLOSE = "unexpected ')'"
NESTED = "groups are nested too deeply"
OPEN = "expected ')'"
TRAILING = "trailing '\\' escape"
LBRACE = "expected '{'"
RBRACE = "expected '}'"
UNTERMINATED = "unterminated character class"
EMPTY = "empty character class"
CLASS_TRAILING = "trailing '\\' in character class"
DECIMAL = "expected a decimal quantity"
TOO_LARGE = "quantifier is too large"
EXPANDS = "pattern expands to too many states to compile"


def unexpected(c: str) -> str:
    return f"unexpected '{piece(c)}' where an atom was expected"


def bad_escape(c: str) -> str:
    return f"'{piece(chr(92) + c)}' is not a valid I-Regexp escape"


def bad_category(letter: str, name: str) -> str:
    shown = name[:16] + "..." if len(name) > 16 else name
    return f"'\\{letter}{{{piece(shown)}}}' is not a valid I-Regexp Unicode category"


def not_in_class(c: str) -> str:
    return f"'{piece(c)}' is not valid inside a character class"


def out_of_order_range(low: str, high: str) -> str:
    return f"character range '{piece(low)}-{piece(high)}' is out of order"


def out_of_order_quantifier(low: int, high: int) -> str:
    return f"quantifier {{{low},{high}}} is out of order"


# Cases.


class Family:
    def __init__(self, name: str, about: str) -> None:
        self.name = name
        self.about = about
        self.cases: list[dict] = []
        self.counts: dict[str, int] = {}

    def _add(self, group: str, pattern: str, outcome: dict, shared=False, options=None) -> None:
        """``shared`` and ``options`` are the keywords every method below passes on. ``options``
        are the lengths the pattern is read under, ``{}`` the defaults; absent, the pattern is to
        be read whatever its length, and is given what it needs."""
        self.counts[group] = self.counts.get(group, 0) + 1
        case: dict = {"id": f"{self.name}.{group}.{self.counts[group]}", "pattern": text(pattern)}
        if shared:
            case["categories"] = "shared"
        if options is None:
            options = raised([ord(c) for c in pattern])
        if options:
            case["options"] = options
        case.update(outcome)
        self.cases.append(case)

    def acc(self, group, pattern, matches=(), rejects=(), **how) -> None:
        accepted = {"matches": [text(s) for s in matches], "rejects": [text(s) for s in rejects]}
        self._add(group, pattern, {"accepted": accepted}, **how)

    def ref(self, group, pattern, description, position, **how) -> None:
        refused = {
            "description": description,
            "position": position,
            "message": message(description, pattern, position),
        }
        self._add(group, pattern, {"refused": refused}, **how)

    def length(self, group, pattern, constraint, options, **how) -> None:
        """A pattern refused for its length, by the option's value or its default."""
        limit = options.get(constraint.lower(), DEFAULT_MAX_LENGTH)
        refused = {
            "constraint": constraint,
            "description": length_description(constraint, limit),
            "message": length_message(constraint, limit, pattern),
        }
        self._add(group, pattern, {"refused": refused}, options=options, **how)

    def past(self, group, pattern) -> None:
        """A pattern longer than any port reads, refused under the greatest limit there is."""
        self.length(group, pattern, "MAX_LENGTH", {"max_length": LONGEST})

    def table(self, group, rows) -> None:
        """Rows of ``(pattern, text, verdict)``, as the ports' match tests state them, gathered
        into one case a pattern, in the order each pattern first appears."""
        by_pattern: dict[str, tuple[list, list]] = {}
        for pattern, s, verdict in rows:
            m, r = by_pattern.setdefault(pattern, ([], []))
            (m if verdict else r).append(s)
        for pattern, (m, r) in by_pattern.items():
            self.acc(group, pattern, m, r)


SMILE = "\U0001f600"
WIDE = ["\u00e9", "\u20ac", SMILE]
"""Characters of two, three and four bytes of UTF-8: each one code point."""
SAMPLES = {
    "Lu": 0x0041, "Ll": 0x0061, "Lt": 0x01C5, "Lm": 0x02B0, "Lo": 0x05D0,
    "Mn": 0x0300, "Mc": 0x0903, "Me": 0x20DD,
    "Nd": 0x0030, "Nl": 0x2160, "No": 0x00B2,
    "Pc": 0x005F, "Pd": 0x002D, "Ps": 0x0028, "Pe": 0x0029, "Pi": 0x00AB, "Pf": 0x00BB,
    "Po": 0x0021,
    "Zs": 0x0020, "Zl": 0x2028, "Zp": 0x2029,
    "Sm": 0x002B, "Sc": 0x0024, "Sk": 0x005E, "So": 0x00A9,
    "Cc": 0x0007, "Cf": 0x00AD, "Cn": 0xFFFF, "Co": 0xE000,
}  # fmt: skip
"""One code point of each two-letter category, the same in every Unicode version the ports' hosts
carry: the ports' own samples."""

METAS = "()*+-.?[\\]^{|}"
"""The characters a ``SingleCharEsc`` escapes to themselves."""


def grammar() -> Family:
    f = Family("grammar", "Every production of RFC 9485 section 3, its accepted forms and inputs.")
    # The ports' list of patterns in the interoperable subset, each with inputs written here.
    valid = [
        ("", [""], ["a"]),
        ("abc", ["abc"], ["ab", "abcd"]),
        ("a|b|c", ["a", "b", "c"], ["", "ab", "d"]),
        ("(a|b)c", ["ac", "bc"], ["c", "abc"]),
        ("colou?r", ["color", "colour"], ["colouur"]),
        ("a*", ["", "a", "aaa"], ["b"]),
        ("a+", ["a", "aa"], ["", "b"]),
        ("b?", ["", "b"], ["bb"]),
        ("(ab)+", ["ab", "abab"], ["", "aba"]),
        ("a{3}", ["aaa"], ["aa", "aaaa"]),
        ("a{2,4}", ["aa", "aaa", "aaaa"], ["a", "aaaaa"]),
        ("a{2,}", ["aa", "aaaaaa"], ["a"]),
        ("[a-z]", ["a", "m", "z"], ["A", "`", "{", ""]),
        ("[A-Za-z0-9]", ["A", "z", "5"], ["_", "-"]),
        ("[^0-9]", ["a", "-"], ["0", "9", ""]),
        ("[abc]", ["a", "c"], ["d", "ab"]),
        ("[-a]", ["-", "a"], ["b"]),
        ("[a-]", ["-", "a"], ["b"]),
        ("[a.]", ["a", "."], ["b"]),
        (".", ["a", SMILE], ["\n", "\r", "", "ab"]),
        ("\\.", ["."], ["a"]),
        ("\\(", ["("], ["\\("]),
        ("\\\\", ["\\"], ["\\\\"]),
        ("\\?", ["?"], ["", "a"]),
        ("\\p{L}", ["a", "A", "\u05d0"], ["1", "-"]),
        ("\\P{Nd}", ["a", "-"], ["0", "\u0665"]),
        ("\\p{Lu}\\p{Ll}*", ["Hello", "H"], ["hello", "HE"]),
        ("[\\p{L}\\p{Nd}_]", ["a", "5", "_"], ["-", " "]),
        ("192\\.168\\.0\\.1", ["192.168.0.1"], ["192x168x0x1"]),
        ("caf\u00e9", ["caf\u00e9"], ["cafe"]),
        (SMILE + "+", [SMILE, SMILE * 2], ["", SMILE + "x"]),
    ]
    for pattern, m, r in valid:
        f.acc("valid", pattern, m, r)
    # The ports' match tests, verdict by verdict.
    f.table("whole", [("abc", "abc", True), ("abc", "abcd", False), ("abc", "ab", False),
                      ("abc", "xabc", False)])  # fmt: skip
    f.table("alternation", [
        ("a|b|c", "b", True), ("a|b|c", "d", False), ("(ab)+", "abab", True),
        ("(ab)+", "aba", False), ("(a|b)*c", "aabbc", True), ("(a|b)*c", "c", True),
        ("(a|b)*c", "aab", False),
    ])  # fmt: skip
    f.table("anchors", [("^a$", "^a$", True), ("^a$", "a", False), ("", "", True),
                        ("", "x", False)])  # fmt: skip
    f.table("empty", [
        ("|", "", True), ("|", "a", False), ("()", "", True), ("()", "a", False),
        ("(a*)*", "", True), ("(a*)*", "aaa", True), ("(a*)*", "ab", False),
        ("(a{0})*", "", True), ("(a{0})*", "a", False), ("(a|)*", "", True),
        ("(a|)*", "aa", True), ("(a|)*", "b", False),
    ])  # fmt: skip
    f.table("reuse", [("a{2,4}b", "aaab", True), ("a{2,4}b", "ab", False),
                      ("a{2,4}b", "aaaab", True), ("a{2,4}b", "aaaaab", False)])  # fmt: skip
    # The Java's match on a CharSequence and again on the same instance, as strings.
    f.table("again", [("(ab)+", "abab", True), ("(ab)+", "aba", False), ("(ab)+", "ab", True),
                      ("(ab)+", "ababab", True)])  # fmt: skip
    # A pattern that hangs a backtracking engine: the Python's 2,000 characters and the Java's 40.
    f.acc("linear", "(a+)+b", ["a" * 2000 + "b", "a" * 40 + "b"], ["a" * 2000, "a" * 40])
    # The Java's patterns that match without allocating, each with its input.
    for pattern, s in [("abc", "abc"), ("[a-z0-9_]{1,32}", "order_id"),
                       ("[0-9]{4}-[0-9]{2}-[0-9]{2}", "2026-12-07"), ("\\p{Lu}\\p{Ll}+", "Regexp"),
                       ("(GET|PUT|POST|HEAD)", "POST")]:  # fmt: skip
        f.acc("small", pattern, [s])
    # The ports' READMEs and surface tests.
    f.acc("readme", "[A-Z]{3}-[0-9]{4}", ["ABC-1234"], ["ABC-1234 ", "ref ABC-1234"])
    f.acc("readme", "[a-z]+(\\p{Nd})?", ["abc1", "abc"], ["abc12", "1"])
    f.acc("readme", "[a-z]+", ["abc"], ["", "abc1"])
    # i-regexp = branch *( "|" branch ), branch = *piece: empty branches anywhere.
    branches = [
        ("a|", ["a", ""], ["b", "a|"]),
        ("|a", ["a", ""], ["b"]),
        ("a||b", ["a", "", "b"], ["ab"]),
        ("||", [""], ["|", "a"]),
        ("(|)", [""], ["a"]),
        ("(a|)", ["a", ""], ["aa"]),
        ("(|a)b", ["b", "ab"], ["a"]),
        ("a(|b|)c", ["ac", "abc"], ["abbc"]),
        ("ab|cd|", ["ab", "cd", ""], ["a", "abcd"]),
    ]
    for pattern, m, r in branches:
        f.acc("branch", pattern, m, r)
    # atom = "(" i-regexp ")": groups nested and side by side.
    groups = [
        ("(a)", ["a"], ["", "(a)"]),
        ("((a))", ["a"], ["aa"]),
        ("(a)(b)", ["ab"], ["a", "ba"]),
        ("(())", [""], ["a"]),
        ("(a(b)c)", ["abc"], ["ac"]),
        ("((a|b)(c|d))", ["ac", "bd"], ["ab", "cd"]),
        ("(((((a)))))", ["a"], [""]),
    ]
    for pattern, m, r in groups:
        f.acc("group", pattern, m, r)
    # NormalChar and CCchar run to the surrogates and resume after them; each edge is an ordinary
    # character, alone and in a class (the ports' table).
    edges = [0x00, 0x27, 0x2C, 0x2F, 0x3E, 0x40, 0x5A, 0x5E, 0x7A, 0x7E, 0xD7FF, 0xE000, 0x10FFFF]
    for cp in edges:
        c = chr(cp)
        f.acc("edges", c, [c], ["", c + c])
        f.acc("edges", f"[a{c}]", [c, "a"], ["b" if cp != 0x62 else "c"])
    # NormalChar: characters with no meaning outside a class, controls and separators included.
    for c in [",", "-", "^", "$", " ", "~", "/", ">", "@", "`", "\u007f", "\u0085", "\u2028",
              "\ufeff", "\uffff", "\U00010000", "\U000e0001", "\t", "\n", "\r"]:  # fmt: skip
        f.acc("normal-char", c, [c], ["", "a", c + c])
    # SingleCharEsc: each escaped character, alone, in a class, and against another character
    # (the ports' table of metacharacters, and n, r and t).
    for meta in METAS:
        f.acc("metacharacter", "\\" + meta, [meta], ["a", "\\" + meta])
        f.acc("metacharacter", "[\\" + meta + "]", [meta], ["a"])
    for letter, c in [("n", "\n"), ("r", "\r"), ("t", "\t")]:
        f.acc("single-escape", "\\" + letter, [c], [letter, "\\" + letter])
        f.acc("single-escape", "[\\" + letter + "]", [c], [letter])
    f.table("control-escape", [
        ("a\\nb\\rc\\td", "a\nb\rc\td", True), ("\\n", "n", False),
        ("[\\t\\n]+", "\t\n\t", True),
    ])  # fmt: skip
    # The whole pattern is matched against the whole input, never searched for within it.
    f.acc("not-searched", "a.c", ["abc", "a c", "a\u2028c"], ["a\nc", "a\rc", "abcd", "xabc", "ac"])
    f.acc("not-searched", "b", ["b"], ["ab", "ba", "bb", ""])
    return f


def refusals() -> Family:
    f = Family(
        "refusals",
        "Every description a refusal can give, at each place it can arise, with its exact"
        " position and message.",
    )
    # The ports' table of refusals, each at the first code point of the construct refused.
    position = [
        ("a)", CLOSE, 1),
        ("*abc", unexpected("*"), 0),
        ("a**", unexpected("*"), 2),
        ("a\\", TRAILING, 1),
        ("\\d", bad_escape("d"), 0),
        ("ab\\d", bad_escape("d"), 2),
        ("[\\d]", bad_escape("d"), 1),
        ("\\&", bad_escape("&"), 0),
        ("[\\~]", bad_escape("~"), 1),
        ("\\pL", LBRACE, 0),
        ("\\p{L", RBRACE, 0),
        ("\\p{", RBRACE, 0),
        ("\\P{L", RBRACE, 0),
        ("[\\p{L]", RBRACE, 1),
        ("\\p{IsGreek}", bad_category("p", "IsGreek"), 0),
        ("[a\\p{Foo}]", bad_category("p", "Foo"), 2),
        ("\\P{Foo}", bad_category("P", "Foo"), 0),
        ("[a\\P{Foo}]", bad_category("P", "Foo"), 2),
        ("[a", UNTERMINATED, 0),
        ("[", UNTERMINATED, 0),
        ("x[a-", UNTERMINATED, 1),
        ("[--", UNTERMINATED, 0),
        ("[^-", UNTERMINATED, 0),
        ("[a-b-", UNTERMINATED, 0),
        ("[\\p{L}-", UNTERMINATED, 0),
        ("[a-\\", CLASS_TRAILING, 3),
        ("[\\p", LBRACE, 1),
        ("[\\p{", RBRACE, 1),
        ("[a--]", not_in_class("-"), 3),
        ("[]", EMPTY, 0),
        ("[^]", EMPTY, 0),
        ("x[z-a]", out_of_order_range("z", "a"), 2),
        ("[\\--!]", out_of_order_range("-", "!"), 1),
        ("[\\", CLASS_TRAILING, 1),
        ("[a[]", not_in_class("["), 2),
        ("a{2,1}", out_of_order_quantifier(2, 1), 1),
        ("a{", DECIMAL, 1),
        ("a{,3}", DECIMAL, 1),
        ("a{2,x}", DECIMAL, 1),
        ("a{2,", DECIMAL, 1),
        ("a{2147483648}", TOO_LARGE, 1),
        ("a{2", RBRACE, 1),
        ("a{2,3", RBRACE, 1),
        ("(a", OPEN, 0),
        ("a(b(c)", OPEN, 1),
        ("((a)", OPEN, 0),
        (SMILE + "\\d", bad_escape("d"), 1),
        ("a{200000}", EXPANDS, 1),
    ]
    for pattern, description, at in position:
        f.ref("position", pattern, description, at)
    # The ports' list of constructs outside the interoperable subset, with what each refusal says.
    invalid = [
        ("\\d", bad_escape("d"), 0),
        ("\\w", bad_escape("w"), 0),
        ("\\s", bad_escape("s"), 0),
        ("\\D", bad_escape("D"), 0),
        ("a**", unexpected("*"), 2),
        ("a*?", unexpected("?"), 2),
        ("*abc", unexpected("*"), 0),
        ("(?:a)", unexpected("?"), 1),
        ("(?=a)", unexpected("?"), 1),
        ("\\1", bad_escape("1"), 0),
        ("\\b", bad_escape("b"), 0),
        ("[a-z-[aeiou]]", not_in_class("-"), 4),
        ("[]", EMPTY, 0),
        ("[^]", EMPTY, 0),
        ("\\p{IsBasicLatin}", bad_category("p", "IsBasicLatin"), 0),
        ("\\p{Foo}", bad_category("p", "Foo"), 0),
        ("\\p{ll}", bad_category("p", "ll"), 0),
        ("\\pL", LBRACE, 0),
        ("a{2,1}", out_of_order_quantifier(2, 1), 1),
        ("a{", DECIMAL, 1),
        ("(", OPEN, 0),
        ("a)", CLOSE, 1),
        ("[a", UNTERMINATED, 0),
        ("\\", TRAILING, 0),
        ("\\p{L", RBRACE, 0),
    ]
    for pattern, description, at in invalid:
        f.ref("invalid", pattern, description, at)
    # Category names: the ports' three, then names of every length about the 16 a description
    # quotes, case, and characters a description must show escaped.
    for name in ["Cs", "LC", "Greek"]:
        f.ref("outside-36", f"\\p{{{name}}}", bad_category("p", name), 0)
    names = [
        ("p", ""), ("P", ""), ("p", "X"), ("p", "Lx"),
        ("p", "Lul"), ("p", "l"), ("p", "LU"), ("p", "lu"), ("P", "IsL"), ("p", " L"),
        ("p", "L "), ("p", "Zx"), ("p", "Cs "), ("P", "Cs"), ("p", "x" * 15), ("p", "x" * 16),
        ("p", "x" * 17), ("P", "y" * 20), ("p", SMILE * 16), ("p", SMILE * 17),
        ("p", "\u0000\u202e"), ("p", "L\r"), ("p", "\u2029" * 17), ("p", "{L"),
        ("p", "\u0000" * 16), ("P", "\u0085" * 17), ("p", "x" * 15 + SMILE),
    ]  # fmt: skip
    for letter, name in names:
        f.ref("category-name", f"\\{letter}{{{name}}}", bad_category(letter, name), 0)
    f.ref("category-name", "[a\\P{" + "y" * 20 + "}]", bad_category("P", "y" * 20), 2)
    f.ref("category-name", "\\p{\ud800}", bad_category("p", "\ud800"), 0)
    f.ref("category-name", "\\p{L]}", bad_category("p", "L]"), 0)
    f.ref("category-name", "\\p{L}}", unexpected("}"), 5)
    f.ref("category-name", "\\p{L" + "x" * 20, RBRACE, 0)
    f.ref("category-name", "\\p{Fo(o)}", bad_category("p", "Fo(o)"), 0)
    # The ports' table of messages: what a message quotes of the pattern cannot break or forge a
    # line, and printable characters outside ASCII are shown as they are.
    messages = [
        ("ok\n[INFO] forged log line\n\\d", bad_escape("d"), 26),
        ("\ud800", unexpected("\ud800"), 0),
        ("a\udc00", unexpected("\udc00"), 1),
        ("[\ud800]", not_in_class("\ud800"), 1),
        ("\\\u2028", bad_escape("\u2028"), 0),
        ("[\\t-\u0001]", out_of_order_range("\t", "\u0001"), 1),
        ("\\p{L\r}", bad_category("p", "L\r"), 0),
        ("\\p{" + "X" * 1000 + "}", bad_category("p", "X" * 1000), 0),
        ("\u202e\\d", bad_escape("d"), 1),
        ("\u00e9\u00a0" + SMILE + "\\d", bad_escape("d"), 3),
    ]
    for pattern, description, at in messages:
        f.ref("messages", pattern, description, at)
    # Each code point that can end or forge a line of a log, then each with the Bidi_Control
    # property, then those beside the bidirectional controls, each shown as the quotation shows it:
    # in the pattern and in the description alike (the ports' tables).
    breakers = [0x00, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x1B, 0x1F, 0x7F, 0x80, 0x85, 0x9F, 0x2028,
                0x2029]  # fmt: skip
    bidi = [0x061C, 0x200E, 0x200F, 0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068,
            0x2069]  # fmt: skip
    beside = [0x061B, 0x061D, 0x200D, 0x2010, 0x202F, 0x2065, 0x206A]
    for group, cps in [("line-breakers", breakers), ("bidi", bidi), ("beside-bidi", beside)]:
        for cp in cps:
            c = chr(cp)
            f.ref(group, f"{c}\\{c}", bad_escape(c), 1)
    # Every other code point the message escapes, at the ends of each range.
    for cp in [0x01, 0x1E, 0x81, 0x9E]:
        c = chr(cp)
        f.ref("shown", f"{c}\\{c}", bad_escape(c), 1)
    for cp in [0x2069, 0x2066, 0x202E, 0x202A]:
        f.ref("shown", f"x{chr(cp)})", CLOSE, 2)
    for cp in [0xD800, 0xDBFF, 0xDC00, 0xDFFF]:
        f.ref("shown", f"x{chr(cp)}", unexpected(chr(cp)), 1)
    # Code points beside the ranges the message escapes, shown as they are.
    for cp in [0x20, 0x7E, 0xA0, 0x2027, 0x202A - 1, 0x2030, 0xD7FF, 0xE000]:
        c = chr(cp)
        f.ref("not-shown", f"{c}\\{c}", bad_escape(c), 1)
    # The ports' long patterns: a pattern longer than 40 code points is shown as the 40 about the
    # position, a cut end marked. The ports' 1,000,000 code points before the escape are as many as
    # a pattern may hold, which the message shows alike, and 100,000 of them are past that.
    long_patterns = [
        ("a" * 62 + "\\d", 62),
        ("a" * 63 + "\\d", 63),
        ("\\d" + "b" * 100, 0),
        ("a" * 100 + "\\d" + "b" * 100, 100),
        (SMILE * 100 + "\\d", 100),
    ]
    for pattern, at in long_patterns:
        f.ref("long", pattern, bad_escape("d"), at)
    f.past("long", "a" * 100_000 + "\\d")
    f.ref("long", "x" * 70 + "a{200000}", EXPANDS, 71)
    f.ref("long", "a" * (LONGEST - 2) + "\\d", bad_escape("d"), LONGEST - 2)
    # Lengths about 64, and positions about the centre and the ends of an excerpt of 64.
    filler = "abcdefghijklmnopqrstuvwxyz0123456789"
    for length in [63, 64, 65, 66, 96, 97, 128]:
        for at in sorted({0, 1, 31, 32, 33, length // 2, length - 34, length - 33, length - 32,
                          length - 3, length - 2}):  # fmt: skip
            body = (filler * 4)[: length - 2]
            f.ref("excerpt", body[:at] + "\\d" + body[at:], bad_escape("d"), at)
    # What the excerpt holds is shown escaped, but cut by code points of the pattern: an astral
    # character, a control and a lone surrogate each count as one.
    f.ref("excerpt-shown", "\\d" + "\ud800" * 80, bad_escape("d"), 0)
    f.ref("excerpt-shown", "\\d" + "\n" * 80, bad_escape("d"), 0)
    f.ref("excerpt-shown", "\u2028" * 80 + "\\d", bad_escape("d"), 80)
    f.ref("excerpt-shown", SMILE * 40 + "\\d" + "\udfff" * 40, bad_escape("d"), 40)
    f.ref("excerpt-shown", "\u202e" * 31 + "a" * 9 + "\\d" + "\u0085" * 40, bad_escape("d"), 40)
    f.ref("excerpt-shown", "a" * 40 + "\\" + "\u0000" + "b" * 40, bad_escape("\u0000"), 40)
    # Lengths about 40, the most a message quotes, and positions about the window's centre and ends.
    for length in [39, 40, 41, 42, 60, 61, 80]:
        for at in sorted({0, 1, 19, 20, 21, length // 2, length - 22, length - 21, length - 20,
                          length - 3, length - 2}):  # fmt: skip
            if at >= 0:
                body = (filler * 3)[: length - 2]
                f.ref("window", body[:at] + "\\d" + body[at:], bad_escape("d"), at)
    # The code points the quotation escapes besides controls, separators and surrogates: ``"`` and
    # ``\\``, and invisible characters, the Hangul fillers among them, and one past the Basic
    # Multilingual Plane; then code points beside them, shown as they are.
    for cp in [0x22, 0x00AD, 0x115F, 0x200B, 0x2060, 0x3164, 0xFEFF, 0xFFA0, 0x1D173, 0xE0001]:
        c = chr(cp)
        f.ref("quoted", f"{c}\\{c}", bad_escape(c), 1)
    f.ref("quoted", "\\\\[a-\\\\]", out_of_order_range("a", "\\"), 3)
    # A backslash is written as itself, but before a u, where it is the quotation's escape: an
    # I-Regexp has no \u, so every \u of a message is an escape. Then a u the quotation cuts off,
    # and a backslash before a u in a category's name.
    f.ref("quoted", "\\u0041", bad_escape("u"), 0)
    f.ref("quoted", "\\\\u\\d", bad_escape("d"), 3)
    f.ref("quoted", "\\d" + "a" * 37 + "\\u", bad_escape("d"), 0)
    f.ref("quoted", "\\p{a\\ub}", bad_category("p", "a\\ub"), 0)
    for cp in [0x00AC, 0x00AE, 0x200A, 0x3163, 0xFFA1, 0x1D172, 0xE1000]:
        c = chr(cp)
        f.ref("quoted", f"{c}\\{c}", bad_escape(c), 1)
    # Each atom that cannot begin a piece, at the start, after a bar, after an open group and after
    # a piece already quantified.
    for c in ["*", "+", "?", "{", "}", "]"]:
        f.ref("atom", c, unexpected(c), 0)
        f.ref("atom", "a|" + c, unexpected(c), 2)
        f.ref("atom", "(" + c + ")", unexpected(c), 1)
        if c in "}]":
            f.ref("atom", SMILE + c, unexpected(c), 1)
    for pattern, at in [("a**", 2), ("a*+", 2), ("a+?", 2), ("a??", 2), ("a{2}*", 4),
                        ("a{2}{3}", 4), ("a{2,}?", 5), ("(a)*+", 4)]:  # fmt: skip
        f.ref("atom", pattern, unexpected(pattern[at]), at)
    # Each description in more than one place, a supplementary character before it counting as
    # one code point.
    each = [
        (")", CLOSE, 0), ("(a))", CLOSE, 3), ("a|)", CLOSE, 2), ("[a])", CLOSE, 3),
        (SMILE + ")", CLOSE, 1), ("a{2})", CLOSE, 4),
        ("x(|", OPEN, 1), ("(()", OPEN, 0), ("(" + SMILE, OPEN, 0), ("a(b|c", OPEN, 1),
        ("((a)(b)", OPEN, 0), ("()(", OPEN, 2),
        ("(\\", TRAILING, 1), ("a|\\", TRAILING, 2), (SMILE + "\\", TRAILING, 1),
        ("\\p", LBRACE, 0), ("\\P", LBRACE, 0), ("\\PL", LBRACE, 0), ("\\p}", LBRACE, 0),
        ("[\\pL]", LBRACE, 1), ("a\\p", LBRACE, 1),
        ("\\p{Lu", RBRACE, 0), ("a{2x}", RBRACE, 1), ("a{2,3x}", RBRACE, 1),
        ("a{1,2,3}", RBRACE, 1), ("a{3 }", RBRACE, 1), (SMILE + "a{2", RBRACE, 2),
        ("[^", UNTERMINATED, 0), ("[-", UNTERMINATED, 0), ("[a-b", UNTERMINATED, 0),
        ("[\\p{L}", UNTERMINATED, 0), ("x[ab", UNTERMINATED, 1), ("[\\]", UNTERMINATED, 0),
        ("(" + SMILE + "[a-", UNTERMINATED, 2),
        ("a[]", EMPTY, 1), ("([])", EMPTY, 1), ("[^]]", EMPTY, 0),
        ("[^\\", CLASS_TRAILING, 2), ("[a\\", CLASS_TRAILING, 2),
        ("\\x41", bad_escape("x"), 0), ("\\u0041", bad_escape("u"), 0), ("\\0", bad_escape("0"), 0),
        ("\\/", bad_escape("/"), 0), ("\\,", bad_escape(","), 0), ("\\$", bad_escape("$"), 0),
        ("\\ ", bad_escape(" "), 0), ("\\a", bad_escape("a"), 0), ("\\e", bad_escape("e"), 0),
        ("\\f", bad_escape("f"), 0), ("\\v", bad_escape("v"), 0), ("\\W", bad_escape("W"), 0),
        ("\\S", bad_escape("S"), 0), ("\\B", bad_escape("B"), 0), ("\\N", bad_escape("N"), 0),
        ("\\" + SMILE, bad_escape(SMILE), 0), ("[\\w]", bad_escape("w"), 1),
        ("[a-\\d]", bad_escape("d"), 3), ("(\\d)", bad_escape("d"), 1),
        ("[b-a]", out_of_order_range("b", "a"), 1),
        ("[\\n-\\t]", out_of_order_range("\n", "\t"), 1),
        ("[a-\\-]", out_of_order_range("a", "-"), 1),
        ("[\U0001f601-\U0001f600]", out_of_order_range("\U0001f601", SMILE), 1),
        ("[xb-a]", out_of_order_range("b", "a"), 2),
        ("[--a]", not_in_class("-"), 2), ("[---]", not_in_class("-"), 2),
        ("[a-c-e]", not_in_class("-"), 4), ("[!--]", not_in_class("-"), 3),
        ("[[]", not_in_class("["), 1), ("[a-[]", not_in_class("["), 3),
        ("[a-b-c]", not_in_class("-"), 4),
        ("a{10,9}", out_of_order_quantifier(10, 9), 1),
        ("a{0010,009}", out_of_order_quantifier(10, 9), 1),
        ("(a{3,2})", out_of_order_quantifier(3, 2), 2),
        ("a{x}", DECIMAL, 1), ("a{}", DECIMAL, 1), ("a{-1}", DECIMAL, 1), ("a{ 1}", DECIMAL, 1),
        ("a{3,a}", DECIMAL, 1), ("(a){,}", DECIMAL, 3),
        ("a{1,2147483648}", TOO_LARGE, 1), ("a{9999999999}", TOO_LARGE, 1),
    ]  # fmt: skip
    for pattern, description, at in each:
        f.ref("each", pattern, description, at)
    # Which refusal comes first where a pattern holds two.
    precedence = [
        ("[b-a", out_of_order_range("b", "a"), 1),
        ("(a{2,1}", out_of_order_quantifier(2, 1), 2),
        ("a{2147483648,1}", TOO_LARGE, 1),
        ("a{2147483647,1}", out_of_order_quantifier(2147483647, 1), 1),
        ("[\\d", bad_escape("d"), 1),
        ("(\\d", bad_escape("d"), 1),
        ("a)(", CLOSE, 1),
        ("\\d)", bad_escape("d"), 0),
        ("[]]", EMPTY, 0),
        ("[a-z-[", not_in_class("-"), 4),
        ("(" * 1001 + "\\d", NESTED, 1000),
        # The expansion limit is judged once the whole pattern has parsed.
        ("a{200000}\\d", bad_escape("d"), 9),
        ("a{200000}(", OPEN, 9),
        ("a{200000})", CLOSE, 9),
        ("\\p{Foo", RBRACE, 0),
        # The end of a range is a character, so a category escape there is no escape, whatever
        # follows its letter.
        ("[a-\\p{L}]", bad_escape("p"), 3),
        ("[a-\\P{L}]", bad_escape("P"), 3),
        ("[^a-\\p{L}]", bad_escape("p"), 4),
        ("[a-\\p{Foo}]", bad_escape("p"), 3),
        ("[a-\\p", bad_escape("p"), 3),
        ("[\\n-\\p{L}]", bad_escape("p"), 4),
        # A quantifier's bounds are compared as soon as the second is read, before its '}'.
        ("a{4,0", out_of_order_quantifier(4, 0), 1),
        ("a{4,0x}", out_of_order_quantifier(4, 0), 1),
        ("a{4,03", out_of_order_quantifier(4, 3), 1),
        ("a{0010,009", out_of_order_quantifier(10, 9), 1),
        ("a{2147483647,1", out_of_order_quantifier(2147483647, 1), 1),
        ("a{4,4", RBRACE, 1),
        # A quantity past the ceiling is refused before anything after it is read.
        ("a{2147483648", TOO_LARGE, 1),
        ("a{2147483648x}", TOO_LARGE, 1),
        ("a{2147483648,0", TOO_LARGE, 1),
        ("a{1,2147483648x}", TOO_LARGE, 1),
        ("a{4294967296}", TOO_LARGE, 1),
        ("a{18446744073709551617,0}", TOO_LARGE, 1),
        ("a{2147483647", RBRACE, 1),
        ("a{2147483647x}", RBRACE, 1),
        ("a{2147483647,", DECIMAL, 1),
    ]
    for pattern, description, at in precedence:
        f.ref("precedence", pattern, description, at)
    # The ports' READMEs.
    f.ref("readme", "\\d{4}", bad_escape("d"), 0)
    f.ref("readme", "ok\n\\d", bad_escape("d"), 3)
    return f


def classes() -> Family:
    f = Family(
        "classes", "Character classes: ranges, negation, a '-' at each place, escapes and members."
    )
    # The ports' tables.
    f.table("hyphen", [
        ("[--]", "-", True), ("[--]", "a", False), ("[--]", "--", False), ("[^-]", "a", True),
        ("[^-]", "-", False), ("[\\p{L}-]", "-", True), ("[\\p{L}-]", "x", True),
        ("[\\p{L}-]", "1", False),
    ])  # fmt: skip
    f.table("members", [
        ("[a_]+", "a_a", True), ("[a_]", "b", False), ("[\\p{L}_]+", "Ab_", True),
        ("[\\p{L}_]", "1", False), ("[\\]\\-\\\\]+", "]-\\", True), ("[\\]\\-\\\\]", "a", False),
        ("[^\\p{Nd}a]", "b", True), ("[^\\p{Nd}a]", "7", False),
    ])  # fmt: skip
    f.table("class-and-dot", [
        ("[a-z]+", "abc", True), ("[a-z]+", "abc1", False), ("[a-z]+", "", False),
        ("[^0-9]", "a", True), ("[^0-9]", "5", False), ("a.c", "abc", True), ("a.c", "a c", True),
        ("a.c", "a\nc", False), (".", "\n", False), (".", "\r", False), (".", "", False),
    ])  # fmt: skip
    f.table("class-chars", [
        ("[.]", ".", True), ("[\\P{L}]+", "1 !", True), ("[\\P{L}]", "a", False),
        ("[\ud7ff-\ue000]", "\ue000", True),
    ])  # fmt: skip
    # A '-' is a literal first, last, or both, and escaped anywhere; anywhere else it begins a
    # range or is refused (refusals.json).
    hyphens = [
        ("[-a-]", ["-", "a"], ["b", ""]),
        ("[^-a-]", ["b"], ["-", "a"]),
        ("[a-c-]", ["a", "b", "c", "-"], ["d"]),
        ("[-a-c]", ["a", "b", "c", "-"], ["d"]),
        ("[-]", ["-"], ["a", ""]),
        ("[^--]", ["a", ","], ["-"]),
        ("[\\-]", ["-"], ["\\"]),
        ("[a\\-z]", ["a", "-", "z"], ["b", "y"]),
        ("[\\--\\-]", ["-"], [",", "."]),
        ("[!-\\-]", ["!", "+", "-"], [" ", "."]),
        ("[-^]", ["-", "^"], ["a"]),
        ("[-\\p{L}]", ["-", "a"], ["1"]),
        ("[a-z0-9_-]", ["a", "5", "_", "-"], [".", "A"]),
    ]
    for pattern, m, r in hyphens:
        f.acc("hyphen-places", pattern, m, r)
    f.ref("hyphen-places", "[a-]]", unexpected("]"), 4)
    # After a category escape a '-' can only be the last member: no range ends at an escape.
    f.ref("hyphen-places", "[\\p{L}-\\p{N}]", not_in_class("-"), 6)
    f.ref("hyphen-places", "[\\p{L}-a]", not_in_class("-"), 6)
    # A caret negates only first.
    carets = [
        ("[^^]", ["a"], ["^"]),
        ("[\\^^]", ["^"], ["a"]),
        ("[a^]", ["a", "^"], ["b"]),
        ("[\\^]", ["^"], ["\\"]),
        ("[^\\^]", ["a"], ["^"]),
    ]
    for pattern, m, r in carets:
        f.acc("caret", pattern, m, r)
    ranges = [
        ("[a-c]", ["a", "b", "c"], ["`", "d", ""]),
        ("[a-a]", ["a"], ["b", "`"]),
        ("[\u0000-\U0010ffff]", ["a", "\u0000", "\U0010ffff", SMILE, "\n"], ["", "ab"]),
        ("[^\u0000-\U0010ffff]", [], ["a", "\u0000", "\U0010ffff", ""]),
        ("[\U0001f600-\U0001f64f]", [SMILE, "\U0001f64f"], ["\U0001f650", "\U0001f5ff", "a"]),
        ("[a-cd-f]", ["c", "d", "f"], ["g", "`"]),
        ("[a-mf-z]", ["a", "m", "n", "z"], ["{"]),
        ("[a-zc-d]", ["a", "z"], ["A"]),
        ("[x-za-c]", ["a", "y"], ["d", "w"]),
        ("[\\t-\\r]", ["\t", "\n", "\u000b", "\u000c", "\r"], ["\u0008", "\u000e"]),
        ("[\\n-\\r]", ["\n", "\r"], ["\t"]),
        ("[\ud7ff-\ue000]", ["\ud7ff", "\ue000"], ["\ud7fe", "\ue001"]),
        ("[\\(-\\+]", ["(", ")", "*", "+"], [","]),
        ("[\\[-\\^]", ["[", "\\", "]", "^"], ["Z", "_"]),
        ("[\\{-\\}]", ["{", "|", "}"], ["z", "~"]),
        ("[ab-bc]", ["a", "b", "c"], ["d"]),
        ("[a-bb-cc-d]", ["a", "d"], ["e"]),
        ("[\u00e0-\u00ff]", ["\u00e0", "\u00ff", "\u00e9"], ["\u00df", "\u0100"]),
    ]
    for pattern, m, r in ranges:
        f.acc("ranges", pattern, m, r)
    negations = [
        ("[^a]", ["b", SMILE, "\n"], ["a", "", "bb"]),
        ("[^ab]", ["c"], ["a", "b"]),
        ("[^a-c]", ["d", "`"], ["a", "b", "c"]),
        ("[^\u0000]", ["\u0001", "a", "\U0010ffff"], ["\u0000"]),
        ("[^\U0010ffff]", ["\u0000", "\U0010fffe"], ["\U0010ffff"]),
        ("[^\u0000\U0010ffff]", ["a"], ["\u0000", "\U0010ffff"]),
        ("[^\u0001-\U0010fffe]", ["\u0000", "\U0010ffff"], ["\u0001", "\U0010fffe", "a"]),
        ("[^\\n\\r]", ["a", "\t"], ["\n", "\r"]),
        ("[^\u0000-`b-\U0010ffff]", ["a"], ["`", "b", "\u0000"]),
        ("[^\u0000-\ud7ff\ue000-\U0010ffff]", [], ["a", "\ud7ff", "\ue000", ""]),
        ("[^\ue000-\U0010ffff]", ["a", "\ud7ff"], ["\ue000", SMILE]),
        ("[^a]*", ["", "bcd", SMILE * 3], ["bad"]),
    ]
    for pattern, m, r in negations:
        f.acc("negation", pattern, m, r)
    # Metacharacters outside a class are plain inside one, but for '\', ']', '[' and '-'.
    for c in ".*+?(){}|$":
        f.acc("plain-inside", f"[{c}]", [c], ["a"])
        f.acc("plain-inside", f"[a{c}]", [c, "a"], ["b"])
    # The code point set test: a class repeated by a quantifier, the same class in each copy.
    members = "".join(chr(0x20000 + i) for i in range(1000))
    f.acc("compiled-once", f"([{members}]?){{99999}}", [chr(0x20000) * 3 + chr(0x203E7), ""],
          [chr(0x203E8), "a"])  # fmt: skip
    # The ports' class of a million members, at 10,000 members, which no port reads, and at 2,000,
    # every other code point from U+10000: the members and the code points between them, at the
    # ends and the middle.
    body = "".join(chr(0x10000 + 2 * i) for i in range(10_000))
    f.past("many-members", f"[{body}]")
    f.past("many-members", f"[^{body}]")
    body = body[:2_000]
    probes = [0x10000, 0x10000 + 2 * 1_000, 0x10000 + 2 * 1_999]
    f.acc("many-members", f"[{body}]", [chr(cp) for cp in probes],
          [chr(cp + 1) for cp in probes] + ["a", chr(0xFFFF)])  # fmt: skip
    f.acc("many-members", f"[^{body}]", [chr(cp + 1) for cp in probes] + ["a", chr(0xFFFF)],
          [chr(cp) for cp in probes])  # fmt: skip
    return f


def quantifiers() -> Family:
    f = Family(
        "quantifiers",
        "Every quantifier form, leading zeros, the ceiling of 2,147,483,647, and runs on each side"
        " of the counts a matcher may treat apart.",
    )
    f.table("forms", [
        ("a*", "", True), ("a*", "aaa", True), ("a+", "", False), ("a+", "aaa", True),
        ("colou?r", "color", True), ("colou?r", "colour", True), ("colou?r", "colouur", False),
        ("a{2,3}", "aa", True), ("a{2,3}", "aaa", True), ("a{2,3}", "a", False),
        ("a{2,3}", "aaaa", False), ("a{2,}", "aaaaa", True), ("a{3}", "aaa", True),
    ])  # fmt: skip
    counted = [
        ("a{0}", [""], ["a"]),
        ("a{00}", [""], ["a"]),
        ("a{0,0}", [""], ["a"]),
        ("a{0,00}", [""], ["a"]),
        ("a{1}", ["a"], ["", "aa"]),
        ("a{01}", ["a"], ["", "aa"]),
        ("a{001,002}", ["a", "aa"], ["", "aaa"]),
        ("a{2,2}", ["aa"], ["a", "aaa"]),
        ("a{0,}", ["", "a", "aaaa"], ["b"]),
        ("a{1,}", ["a", "aaaa"], [""]),
        ("a{0,1}", ["", "a"], ["aa"]),
        ("a{000,}", ["", "aaa"], ["b"]),
        ("a{3,5}", ["aaa", "aaaa", "aaaaa"], ["aa", "aaaaaa"]),
        ("a{10}", ["a" * 10], ["a" * 9, "a" * 11]),
        ("a{0010}", ["a" * 10], ["a" * 9]),
        ("(ab){2}", ["abab"], ["ab", "ababab", "aabb"]),
        ("(a|b){2,3}", ["ab", "bab", "aaa"], ["a", "abab"]),
        ("[ab]{2}", ["ab", "ba", "aa"], ["a", "abc"]),
        (".{2}", ["ab", SMILE * 2, "\u0000\u0085"], ["a", "a\n", SMILE]),
        ("(){5}", [""], ["a"]),
        ("(){0}", [""], ["a"]),
        ("(a?){3}", ["", "a", "aaa"], ["aaaa"]),
        ("(a*)+", ["", "aaa"], ["b"]),
        ("(a+)?", ["", "a", "aa"], ["b"]),
        ("(a{2}){3}", ["a" * 6], ["a" * 5, "a" * 7]),
        ("((a{2}){2}){2}", ["a" * 8], ["a" * 7, "a" * 9]),
        ("(a{1,2}){2}", ["aa", "aaa", "aaaa"], ["a", "aaaaa"]),
        ("(a{0,2}){0,2}", ["", "a", "aaaa"], ["aaaaa"]),
        ("(a|bc){2,}", ["aa", "abc", "bcbca"], ["a", "bc", "b"]),
        ("x{0}y", ["y"], ["xy"]),
        ("(x{0}|y)+", ["", "y", "yy"], ["x"]),
        (SMILE + "{2}", [SMILE * 2], [SMILE, SMILE * 3]),
        ("[" + SMILE + "a]{2,3}", ["a" + SMILE, SMILE * 3], [SMILE, "a" * 4]),
    ]
    for pattern, m, r in counted:
        f.acc("counted", pattern, m, r)
    # The quantity's ceiling, 2,147,483,647, whatever its leading zeros. An empty atom may be
    # required that often, since its required copies compile to nothing, where an atom that
    # compiles to something may not. Any atom may be repeated without bound, an empty one at the
    # cost of its loop's two instructions. Each optional copy costs a choice (below).
    f.acc("ceiling", "(){2147483647}", [""], ["a"])
    f.acc("ceiling", "(){02147483647}", [""], ["a"])
    f.acc("ceiling", "(){2147483647,}", [""], ["a"])
    f.acc("ceiling", "(){2147483647,2147483647}", [""], ["a"])
    f.acc("ceiling", "(){2147483646,2147483647}", [""], ["a"])
    f.acc("ceiling", "(a{0}){2147483647}", [""], ["a"])
    f.acc("ceiling", "a{" + "0" * 1000 + "5}", ["aaaaa"], ["aaaa"])
    f.acc("ceiling", "(){" + "0" * 5000 + "2147483647}", [""], ["a"])
    f.ref("ceiling", "(){2147483648}", TOO_LARGE, 2)
    f.ref("ceiling", "(){0002147483648}", TOO_LARGE, 2)
    f.ref("ceiling", "(){1,2147483648}", TOO_LARGE, 2)
    f.ref("ceiling", "(){21474836470}", TOO_LARGE, 2)
    f.ref("ceiling", "a{2147483647}", EXPANDS, 1)
    f.ref("ceiling", "a{0,2147483647}", EXPANDS, 1)
    # An optional copy of an atom holds the choice to skip it, even where the atom compiles to
    # nothing: (){0,m} is m choices and the final instruction.
    f.ref("ceiling", "(){0,2147483647}", EXPANDS, 2)
    f.acc("ceiling", "(){0,199999}", [""], ["a"])
    f.ref("ceiling", "(){0,200000}", EXPANDS, 2)
    f.acc("ceiling", "(){7,199999}", [""], ["a"])
    f.ref("ceiling", "(){1,200001}", EXPANDS, 2)
    f.ref("ceiling", "a{" + "9" * 3000 + "}", TOO_LARGE, 1)
    f.ref("ceiling", "a{1," + "9" * 3000, TOO_LARGE, 1)
    f.ref("ceiling", "a{3,2" + "0" * 3000, TOO_LARGE, 1)
    f.ref("ceiling", "a{" + "0" * 5000 + "2147483648}", TOO_LARGE, 1)
    # The ports' runs of one character, on each side of the counts a matcher may hold in machine
    # words (Java's and the TypeScript's tables together).
    for count in [1, 30, 31, 32, 33, 62, 63, 64, 65, 127, 128, 254, 255, 256, 257]:
        f.acc("run", f"a{{{count}}}", ["a" * count],
              ["a" * (count - 1), "a" * (count + 1), "a" * (count - 1) + "b"])  # fmt: skip
    # And their optional tails, every length allowed.
    for count in [30, 31, 32, 62, 63, 64, 126, 127, 254, 255, 256]:
        f.acc("optional-tail", f"b[a-c]{{0,{count}}}",
              ["b" + "c" * length for length in range(count + 1)],
              ["", "b" + "c" * (count + 1)])  # fmt: skip
    # The ports' closures as deep as a program of choices.
    for choices in [1, 2, 1000, 199_999]:
        f.acc("closure", f"(()?){{{choices}}}", [""], ["a"])
    return f


def limits() -> Family:
    f = Family(
        "limits",
        "The limits of 200,000 instructions and of groups nested 1,000 deep, at each and one past,"
        " in the shapes the ports' tests of them use.",
    )
    # Each exactly at the limit of 200,000 instructions, the final accepting one included.
    for pattern in ["a{199999}", "a{1,100000}", "(a{199997})*", "(a{1000}){199}a{999}",
                    "a{199996}|b", "[a-z]{199999}"]:  # fmt: skip
        f.acc("at-limit", pattern, [], ["bbb"])
    # One past, refused at the construct that crosses.
    for pattern, at in [("a{200000}", 1), ("a{2,100001}", 1), ("(a{199998})*", 11),
                        ("(a{1000}){199}a{1000}", 15), ("a{199997}|b", 10), ("a{199999}b", 9),
                        ("a{199999}.", 9), ("a{199999}\\p{L}", 9), ("a{199999}[bc]", 9),
                        ("[a-z]{200000}", 5)]:  # fmt: skip
        f.ref("one-past", pattern, EXPANDS, at)
    for pattern, at in [("(a{1000}){1000}", 9), ("(a{300000}){2}", 2), ("a{0,1000000}", 1),
                        ("x((ab){1000}){1000}", 13), ("a{199998}|b", 9), ("(a{199998}|b)", 10),
                        ("a{199997}|b|c", 11), ("a{199999}(b)?", 12), ("a{199998}(bc)?", 10),
                        ("((a{2147483647}){2147483647}){2147483647}", 3)]:  # fmt: skip
        f.ref("crossing", pattern, EXPANDS, at)
    f.acc("zero-repeat", "x(a{1000000}){0}((a{1000}){1000}){0}", ["x"], ["xa"])
    for pattern in ["(){2147483647}", "((){2147483647}){2147483647}", "x(a{0}){2147483647}",
                    "(()|){99999}"]:  # fmt: skip
        s = "x" if pattern.startswith("x") else ""
        f.acc("nothing-repeated", pattern, [s], ["a"])
    f.past("copy-cost", f"({'()' * 100_000}a){{199998}}")
    f.acc("copy-cost", f"({'()' * 4_000}a){{199998}}", ["a" * 199_998], ["a" * 199_997])
    f.acc("matched-at-limit", "a{1,100000}", ["a", "a" * 100_000], ["a" * 100_001, ""])
    # An optional atom whose copy crosses: the choice comes before the atom, so the atom crosses;
    # a quantifier with a minimum crosses after its atoms.
    for pattern, at in [("(a{199999})?", 2), ("(a{199999})*", 2), ("(a{199999}){0,1}", 2),
                        ("(a{199999}){0,2}", 2), ("(a{199999}){0,}", 2), ("((a{199999})?)?", 3),
                        ("(a{199999})+", 11), ("(a{199999}){1,2}", 11), ("c(a{199998})?", 3),
                        ("(a{199998})?b", 12), ("(a{199998}|c)?", 2)]:  # fmt: skip
        f.ref("optional", pattern, EXPANDS, at)
    for pattern, m in [("(a{199998})?", [""]), ("(a{199999}){1}", []),
                       ("(a{199998}){0,1}", [""]), ("(a{199999}){0}", [""]),
                       ("(a{199997})?b", ["b"]), ("((a{199997})?)?", [""])]:  # fmt: skip
        f.acc("optional", pattern, m, ["b" * 3])
    # An alternation's choice and jump for each branch but the last stand at the '|' after it:
    # the limit crossed at each instruction in turn.
    for n, at in [(199998, 9), (199997, 11), (199996, 10), (199995, 11), (199994, 12)]:
        f.ref("bar", f"b{{{n}}}|a|a", EXPANDS, at)
    f.acc("bar", "b{199993}|a|a", ["a"], ["b", "aa"])
    for k in [1, 2, 5, 11]:
        n = 199999 - 3 * k
        f.acc("bar", "a|" * k + f"b{{{n}}}", ["a"], ["", "b"])
        f.ref("bar", "a|" * k + f"b{{{n + 1}}}", EXPANDS, 2 * k + 1)
    # A guarded copy of an atom that compiles to nothing still holds its choice.
    f.ref("bar", "(()()){0,200000}", EXPANDS, 6)
    f.ref("bar", "(a{0}){0,200000}", EXPANDS, 6)
    f.acc("bar", "(a{0}){0,199999}", [""], ["a"])
    # Nested to the limit, with a quantifier, a branch or a sequence on every level.
    d = 1000
    nested = [
        ("(" * d + "a" + ")*" * d, "aa"),
        ("(" * d + "a" + ")?" * d, "a"),
        ("(" * d + "a" + "){1}" * d, "a"),
        ("(" * d + "a" + "){0,1}" * d, ""),
        ("(b" * d + "a" + "|c)*" * d, "bbc"),
        ("(" * d + "a" + "b)*" * d, "bb"),
        ("(" * d + "a" + ")" * d, "a"),
    ]
    for pattern, s in nested:
        f.acc("nested-to-limit", pattern, [s], ["x"])
    for prefix in ["", "a", "x|", "[a](b)"]:
        pattern = prefix + "(" * (d + 1) + "a" + ")" * (d + 1)
        f.ref("nested-one-past", pattern, NESTED, len(prefix) + d)
    for siblings in [1, 2, 3]:
        f.acc("open-groups", ("(" * d + "a" + ")" * d) * siblings, ["a" * siblings],
              ["a" * (siblings + 1)])  # fmt: skip
    f.ref("deep-nest", "(" * (d + 1) + "a" + ")" * (d + 1), NESTED, d)
    f.past("deep-nest", "(" * 100_000 + "a" + ")" * 100_000)
    f.ref("deep-nest", "(" * 4_000 + "a" + ")" * 4_000, NESTED, d)
    # Depth counts open groups: closing some frees as many levels.
    f.acc("closed-groups", "(" * 500 + ")" * 500 + "(" * d + ")" * d, [""], ["a"])
    f.ref("closed-groups", "(" * 500 + ")" * 499 + "(" * d + ")" * (d + 1), NESTED, 999 + 999)
    # Many of one construct side by side, each within the expansion limit, and an input it
    # matches: 10,000, which no port reads, and as many as a pattern may hold.
    n = 10_000
    for pattern in ["|" * (n - 1), "a" * n, "(a)" * n, "()" * n, "a?" * (n - 1), "\\." * n,
                    "\\p{L}" * n, "[" + "\\p{Nd}" * n + "a]", "[" + "b-c" * n + "a]"]:  # fmt: skip
        f.past("long-run", pattern)
    n = LONGEST
    runs = [
        ("|" * n, ""),
        ("a" * n, "a" * n),
        ("(a)" * (n // 3), "a" * (n // 3)),
        ("()" * (n // 2), ""),
        ("a?" * (n // 2), "a"),
        ("\\." * (n // 2), "." * (n // 2)),
        ("\\p{L}" * (n // 5), "a" * (n // 5)),
        ("[" + "\\p{Nd}" * ((n - 3) // 6) + "a]", "a"),
        ("[" + "b-c" * ((n - 3) // 3) + "a]", "a"),
    ]
    for pattern, s in runs:
        f.acc("long-run", pattern, [s])
    # What each construct costs, and in what order. Each row is a construct and its instructions in
    # the order they are counted, each as the index in the construct of what it is charged to. With
    # a{n} before it, the construct fits the limit exactly, and then crosses it at each of its
    # instructions in turn, the last first.
    programs: list[tuple[str, list[int]]] = [
        ("\\n", [0]), ("\\p{Lu}", [0]), ("[^b\\-\\p{Lu}]", [0]),
        ("((()))", []), ("((b))", [2]), ("(bc)", [1, 2]),
        # A quantifier on one character.
        ("b{0}", []), ("b{0,0}", []), ("b{1}", [0]), ("b{1,1}", [0]), ("b{3}", [0, 1, 1]),
        ("b?", [1, 0]), ("b{0,1}", [1, 0]), ("b{0,3}", [1, 0, 1, 1, 1, 1]),
        ("b{1,2}", [0, 1, 1]), ("b{2,4}", [0, 1, 1, 1, 1, 1]),
        ("b*", [1, 0, 1]), ("b{0,}", [1, 0, 1]),
        ("b+", [0, 1, 1, 1]), ("b{1,}", [0, 1, 1, 1]), ("b{2,}", [0, 1, 1, 1, 1]),
        # On an atom that costs nothing.
        ("(){3}", []), ("()?", [2]), ("(){0,3}", [2, 2, 2]), ("(){2,4}", [2, 2]),
        ("()*", [2, 2]), ("()+", [2, 2]), ("(){3,}", [2, 2]),
        ("(b{0})*", [6, 6]), ("((b{9}c){0}){0,2}", [12, 12]), ("((b|c){0,0}){7}", []),
        # An alternation: a choice before each branch but the last, and a jump after it.
        ("(|)", [1, 1]), ("(||)", [1, 1, 2, 2]), ("(|b)", [1, 1, 2]), ("(b|)", [2, 1, 2]),
        ("(b|c)", [2, 1, 2, 3]), ("(b|b)", [2, 1, 2, 3]),
        ("([b-d]|\\.|\\p{L}|.)", [6, 1, 6, 9, 7, 9, 15, 10, 15, 16]),
        ("((b|c)|d)", [6, 3, 2, 3, 4, 6, 7]), ("(b|(c|d))", [2, 1, 2, 5, 4, 5, 6]),
        ("(b{0}|c)", [5, 5, 6]), ("(b?|c+)", [3, 2, 1, 3, 4, 5, 5, 5]),
        # A quantifier on an alternation, and on a quantifier.
        ("(b|c){2}", [2, 1, 2, 3, 5, 5, 5, 5]), ("(b|c)?", [5, 2, 1, 2, 3]),
        ("(b|c)*", [5, 2, 1, 2, 3, 5]), ("(b|c)+", [2, 1, 2, 3, 5, 5, 5, 5, 5, 5]),
        ("(b|c){1,2}", [2, 1, 2, 3, 5, 5, 5, 5, 5]), ("(|){2,3}", [1, 1, 3, 3, 3, 3, 3]),
        ("(b?)?", [4, 2, 1]), ("((b?)?)?", [7, 5, 3, 2]), ("(b?){2}", [2, 1, 4, 4]),
        ("(b?){0,2}", [4, 2, 1, 4, 4, 4]), ("(b*)*", [4, 2, 1, 2, 4]),
        ("(b*)+", [2, 1, 2, 4, 4, 4, 4, 4]), ("(b+)*", [4, 1, 2, 2, 2, 4]),
        ("(b+)+", [1, 2, 2, 2, 4, 4, 4, 4, 4, 4]), ("(b{2}){2,3}", [1, 2, 6, 6, 6, 6, 6]),
        ("((b?){2}|c)*", [11, 8, 3, 2, 5, 5, 8, 9, 11]),
        ("((b|c)?d)?", [9, 6, 3, 2, 3, 4, 7]),
    ]  # fmt: skip
    for construct, charged in programs:
        f.acc("program", f"a{{{199_999 - len(charged)}}}{construct}", [], ["a"])
        for before, at in reversed(list(enumerate(charged))):
            f.ref("program", f"a{{{199_999 - before}}}{construct}", EXPANDS, 9 + at)
    # The same in branches of the whole pattern, the long one first, in the middle and last.
    for pattern, n, crossings in [
        ("a{#}||", 199_995, [10, 10, 9, 1]),
        ("b|a{#}|c", 199_993, [12, 11, 3]),
        ("b?|c*|a{#}", 199_990, [7]),
    ]:
        f.acc("program", pattern.replace("#", str(n)), [], ["x"])
        for past, at in enumerate(crossings, 1):
            f.ref("program", pattern.replace("#", str(n + past)), EXPANDS, at)
    # Constructs repeated, and quantifiers nested, to the greatest count that fits and one more.
    # The comment is what the pattern costs, the accepting instruction left out: 199,999 fits.
    repeated: list[tuple[str, int, int, list[str]]] = [
        ("(b?){#}", 99_999, 4, [""]),  # 2n
        ("(b*){#}", 66_666, 4, [""]),  # 3n
        ("(b+){#}", 49_999, 4, []),  # 4n
        ("(b|c){#}", 49_999, 5, []),  # 4n
        ("(|){#}", 99_999, 3, [""]),  # 2n
        ("(b|c|d){0,#}", 24_999, 7, [""]),  # 8n
        ("(b?){0,#}", 66_666, 4, [""]),  # 3n
        ("(b*){0,#}", 49_999, 4, [""]),  # 4n
        ("(b|c){2,#}", 40_000, 5, ["bc"]),  # 4 * 2 + 5(n - 2)
        ("(b|c){#,}", 49_998, 5, []),  # 4n + 4 + 2
        ("(b?){#,}", 99_997, 4, [""]),  # 2n + 2 + 2
        ("(b{2,4}){#}", 33_333, 8, []),  # 6n
        ("((b|c){3,5}){#}", 9_090, 12, []),  # 22n
        ("((b{2}){3}){#}", 33_333, 11, []),  # 6n
        ("(((b|c)*)+){#}", 14_285, 11, [""]),  # 14n
        ("((b?)?){#}", 66_666, 7, [""]),  # 3n
        ("((b?){3}|c){#}", 22_222, 11, [""]),  # 9n
        ("((){0,3}){#}", 66_666, 9, [""]),  # 3n
        ("(b{#}){0,2}", 99_998, 10, [""]),  # 2(n + 1)
        ("(b{#})+", 99_998, 10, []),  # n + n + 2
        ("(b{#}){2,}", 66_665, 10, []),  # 2n + n + 2
        ("(b{#}){2,3}", 66_666, 10, []),  # 2n + n + 1
        ("(b{0,#}){2}", 49_999, 12, [""]),  # 4n
        ("(b{#,}){2}", 99_996, 11, []),  # 2(n + 1 + 2)
    ]
    for pattern, n, at, matches in repeated:
        f.acc("repeated", pattern.replace("#", str(n)), matches, ["x"])
        f.ref("repeated", pattern.replace("#", str(n + 1)), EXPANDS, at)
    # Costs that 32 bits, signed or not, or 64 cannot hold: several wrap round to 0 or to a few.
    for pattern, at in [
        ("(a{2}){2147483647}", 6),  # 2^32 - 2
        ("(a{65536}){65536}", 10),  # 2^32
        ("(a{0,65536}){32768}", 12),  # 2^32
        ("(a{4}){1073741825}", 6),  # 2^32 + 4
        ("(a?){2147483647,}", 4),  # 2^32 + 2
        ("(a?){0,1431655766}", 4),  # 2^32 + 2
        ("(((a{4}){1073741824}){1073741824}){4}", 8),  # 2^64
    ]:
        f.ref("product", pattern, EXPANDS, at)
    f.acc("product", "((a{65536}){65536}){0}b", ["b"], ["", "ab"])
    return f


def lengths() -> Family:
    f = Family(
        "lengths",
        "The least and the greatest length of a pattern, by default and set, at each edge and one"
        " past it, before anything else is asked of the pattern; and the options no parser is made"
        " with.",
    )
    default, most = DEFAULT_MAX_LENGTH, LONGEST

    def edges(group, limit, options) -> None:
        for n in [limit - 1, limit]:
            f.acc(group, "a" * n, ["a" * n], ["a" * (n + 1)], options=options)
        f.length(group, "a" * (limit + 1), "MAX_LENGTH", options)

    # The default, and how far past it makes no difference.
    edges("default", default, {})
    for n in [2 * default, most, most + 1]:
        f.length("default", "a" * n, "MAX_LENGTH", {})
    # Set higher, to the upper bound, and lower. The empty pattern is an I-Regexp, so a limit of 1
    # admits two patterns of no test more than one.
    for limit in [default + 1, 2 * default, most - 1, most, default - 1, 100, 2, 1]:
        edges("set", limit, {"max_length": limit})
    f.acc("set", "a" * default, ["a" * default], ["a"], options={"max_length": default})
    # The least length. 0 is no limit, and the empty pattern is refused under any other.
    f.acc("least", "", [""], ["a"], options={"min_length": 0})
    f.length("least", "", "MIN_LENGTH", {"min_length": 1})
    f.acc("least", "a", ["a"], [""], options={"min_length": 1})
    for least in [2, 100, default]:
        f.length("least", "a" * (least - 1), "MIN_LENGTH", {"min_length": least})
        for n in sorted({least, min(least + 1, default)}):
            f.acc("least", "a" * n, ["a" * n], ["a"], options={"min_length": least})
    f.length("least", "a" * (default + 1), "MAX_LENGTH", {"min_length": default})
    for n in [5, default + 1, most]:
        exactly = {"min_length": n, "max_length": n}
        f.length("exactly", "a" * (n - 1), "MIN_LENGTH", exactly)
        f.acc("exactly", "a" * n, ["a" * n], ["a"], options=exactly)
        f.length("exactly", "a" * (n + 1), "MAX_LENGTH", exactly)
    # A pattern of a refused length is refused for that, whatever else is wrong with it: no
    # I-Regexp, past the expansion limit, nested too deeply. At the limit it is refused for what is
    # wrong.
    faults = [
        ("\\d", "", bad_escape("d"), 0),
        ("", "\\d", bad_escape("d"), None),
        ("", "(", OPEN, None),
        ("a{200000}", "", EXPANDS, 1),
        ("", "a{200000}", EXPANDS, None),
        ("(" * 1001, "", NESTED, 1000),
    ]
    for before, after, description, at in faults:
        n = default - len(before) - len(after)
        # A fault at the end stands where its filler stops, and a quantifier one after its atom.
        place = at if at is not None else n + (description == EXPANDS)
        f.ref("judged-first", before + "a" * n + after, description, place, options={})
        longer = before + "a" * (n + 1) + after
        f.length("judged-first", longer, "MAX_LENGTH", {})
    for pattern, description, at in [(")", CLOSE, 0), ("\\d", bad_escape("d"), 0), ("(", OPEN, 0)]:
        n = len(pattern)
        f.length("judged-first", pattern, "MIN_LENGTH", {"min_length": n + 1})
        f.ref("judged-first", pattern, description, at, options={"min_length": n})
    # The limit on what a pattern expands to is another, and is not raised with this one.
    f.acc("expansion", "a{199999}", [], ["a"], options={"max_length": 9})
    f.ref("expansion", "a{200000}", EXPANDS, 1, options={"max_length": most})
    # An option beside a category source.
    f.acc("categories", "\\p{Lu}", [chr(next_of("Lu"))], [chr(next_of("Ll"))], shared=True,
          options={"max_length": 6})  # fmt: skip
    f.length("categories", "\\p{Lu}", "MAX_LENGTH", {"max_length": 5}, shared=True)
    f.length("categories", "\\p{Lu}", "MIN_LENGTH", {"min_length": 7}, shared=True)
    # Patterns beyond ASCII past a limit, or within it, however they are counted.
    f.acc("beyond-ascii", SMILE * (default // 4), [SMILE * (default // 4)], [SMILE], options={})
    f.length("beyond-ascii", SMILE * (default + 1), "MAX_LENGTH", {})
    f.length("beyond-ascii", SMILE * 2, "MIN_LENGTH", {"min_length": 9})
    f.acc("beyond-ascii", SMILE * 9, [SMILE * 9], [SMILE], options={"min_length": 9})
    # The message quotes 40 code points at most, from the pattern's start, escaped as every message
    # quotes them.
    for n in [63, 64, 65, 99]:
        f.length("message", "a" * (n - 1) + "b", "MIN_LENGTH", {"min_length": 100})
    starts = [
        '"',
        "\\",
        "\n\u0085",
        "\u2028\u202e",
        "\ud800",
        SMILE * 64 + "a",
        "b" * 63 + "\u0000",
    ]
    for start in starts:
        pattern = start + "a" * (default + 1 - len(start))
        f.length("message", pattern, "MAX_LENGTH", {})
    for start in [SMILE * 40 + "a", "b" * 39 + "\u0000", "\u00ad\ufeff"]:
        pattern = start + "a" * (default + 1 - len(start))
        f.length("message", pattern, "MAX_LENGTH", {})
    # Options that admit no pattern, or that state no length the library reads.
    for least, limit in [
        (None, 0), (None, -1), (None, most + 1), (None, 2**31 - 1), (None, -(2**31)),
        (-1, None), (-(2**31), None), (default + 1, None), (2**31 - 1, None),
        (2, 1), (most + 1, most), (most + 1, most + 1), (default + 1, default), (0, 0), (-1, -1),
    ]:  # fmt: skip
        options = {"min_length": least, "max_length": limit}
        options = {key: value for key, value in options.items() if value is not None}
        f._add("no-parser", "a", {"refused": dict(UNBUILT)}, options=options)
    # The length is in code points, however many bytes of UTF-8 or units of UTF-16 each takes. At
    # each edge of a limit and one past it, patterns of characters of two, three and four bytes of
    # UTF-8, filled out with a letter of ASCII, and alone, where the last character crosses it.
    for limit, options in [(default, {}), (most, {"max_length": most}), (100, {"max_length": 100})]:
        for c in WIDE:
            for n in [limit - 1, limit]:
                pattern = c * (n - 1) + "a"
                f.acc("utf-8", pattern, [pattern], [c], options=options)
            f.length("utf-8", c * limit + "a", "MAX_LENGTH", options)
            f.length("utf-8", c * (limit + 1), "MAX_LENGTH", options)
    for least in [9, 100]:
        for c in WIDE:
            f.length("utf-8", c * (least - 1), "MIN_LENGTH", {"min_length": least})
            pattern = c * (least - 2) + "a"
            f.length("utf-8", pattern, "MIN_LENGTH", {"min_length": least})
            for enough in [pattern + "a", c * least]:
                f.acc("utf-8", enough, [enough], ["a"], options={"min_length": least})
    # One character of each width under the least limits that admit and refuse it.
    for c in WIDE:
        f.acc("utf-8", c, [c], ["a"], options={"min_length": 1, "max_length": 1})
        f.length("utf-8", c * 2, "MAX_LENGTH", {"max_length": 1})
        f.length("utf-8", c, "MIN_LENGTH", {"min_length": 2})
    # The first and the last code point of each width of UTF-8.
    widest = [(0x00, 0x7F), (0x80, 0x7FF), (0x800, 0xFFFF), (0x10000, 0x10FFFF)]
    for ends in widest:
        for c in map(chr, ends):
            f.length("utf-8", c * 10, "MAX_LENGTH", {"max_length": 9})
            f.ref("utf-8", c * 10 + ")", CLOSE, 10, options={"max_length": 11})
    # A lone surrogate counts one. One within the limit is refused as no character of a pattern.
    for c in ["\ud800", "\udfff"]:
        pattern = c * (default - 1)
        f.ref("utf-8", pattern + "a", unexpected(c), 0, options={})
        f.length("utf-8", pattern + "aa", "MAX_LENGTH", {})
        f.length("utf-8", c * 2, "MAX_LENGTH", {"max_length": 1})
        f.ref("utf-8", c, unexpected(c), 0, options={"min_length": 1, "max_length": 1})
        f.length("utf-8", c, "MIN_LENGTH", {"min_length": 2})
    # Characters of every width together.
    mixed = "a\u00e9\u20ac" + SMILE
    f.acc("utf-8", mixed * 100 + "a" * 624, [mixed * 100 + "a" * 624], [mixed], options={})
    f.length("utf-8", mixed * 100 + "a" * 625, "MAX_LENGTH", {})
    # What is wrong with a pattern past the limit is not reached, beyond ASCII as in it.
    f.ref("utf-8", "\u00e9" * 1022 + "\\d", bad_escape("d"), 1022, options={})
    f.length("utf-8", "\u00e9" * 1023 + "\\d", "MAX_LENGTH", {})
    return f


def next_of(leaf: str) -> int:
    """The first code point the shared source gives the category ``leaf``."""
    return next(cp for cp in range(0x110000) if hash_cat(cp) == leaf)


def shared_samples() -> dict[str, list[int]]:
    """For each two-letter category, two code points the shared source gives it: the first in the
    Basic Multilingual Plane from U+0100, and the first above U+4234D, where ``cp * 7919`` no
    longer fits 31 bits."""
    out: dict[str, list[int]] = {}
    for leaf in CATS29:
        low = next(cp for cp in range(0x100, 0xD800) if hash_cat(cp) == leaf)
        high = next(cp for cp in range(0x4234E, 0x110000) if hash_cat(cp) == leaf)
        out[leaf] = [low, high]
    return out


def categories_shared() -> Family:
    f = Family(
        "categories-shared",
        "All 36 category names and their complements, alone and in classes, judged by the shared"
        " source.",
    )
    samples = shared_samples()
    probes = [(leaf, cp) for leaf in CATS29 for cp in samples[leaf]]
    wide = [0x10FFFF, 0x10000, 0x4234D, 0x4234E, 0x7FFFF, 0xFFFFF]
    probes += [(hash_cat(cp), cp) for cp in wide]
    templates = [
        ("%s", lambda inside: inside),
        ("[%s]", lambda inside: inside),
        ("[^%s]", lambda inside: not inside),
        ("[%sa]", lambda inside: inside),
    ]
    for name in REGEX_CATEGORIES:
        for letter, complement in (("p", False), ("P", True)):
            esc = f"\\{letter}{{{name}}}"
            for template, verdict in templates:
                m, r = [], []
                for leaf, cp in probes:
                    if cp == 0x61:
                        continue
                    inside = in_category(name, leaf) != complement
                    (m if verdict(inside) else r).append(chr(cp))
                r += ["", chr(samples["Lu"][0]) * 2]
                f.acc("each", template % esc, m, r, shared=True)
    # Two escapes in one class, and a category beside a range and negated with it.
    lu, cn = samples["Lu"][0], samples["Cn"][0]
    for name in REGEX_CATEGORIES:
        m, r = [], []
        for leaf, cp in probes:
            inside = in_category(name, leaf) or leaf == "Lu"
            (m if inside else r).append(chr(cp))
        f.acc("union", f"[\\p{{{name}}}\\p{{Lu}}]", m, r, shared=True)
        m, r = [], []
        for leaf, cp in probes:
            inside = in_category(name, leaf) or leaf != "Cn"
            (r if inside else m).append(chr(cp))
        f.acc("negated-union", f"[^\\p{{{name}}}\\P{{Cn}}]", m, r, shared=True)
    # A category beside an astral range: the range's own members match whatever the source says.
    astral = [cp for _, cp in probes if cp >= 0x1F600]
    f.acc("with-range", "[\U0001f600-\U0010ffff\\p{Lu}]", [chr(cp) for cp in astral] + [chr(lu)],
          [chr(cn)], shared=True)  # fmt: skip
    # Sequences and repeats of category escapes, each code point judged alone.
    lu2, ll = samples["Lu"][1], samples["Ll"][0]
    f.acc("sequence", "\\p{Lu}\\p{Ll}*", [chr(lu), chr(lu2) + chr(ll) * 3],
          [chr(ll), chr(lu) * 2, ""], shared=True)  # fmt: skip
    f.acc("sequence", "(\\p{L}|\\p{N})+", [chr(lu) + chr(samples["Nd"][1])],
          [chr(samples["Zs"][0])], shared=True)  # fmt: skip
    return f


def categories_default() -> Family:
    f = Family(
        "categories-default",
        "Category escapes judged by each port's default source, at code points whose category is"
        " the same on every host the ports support.",
    )
    # The ports' samples: each name against one code point of every two-letter category.
    for name in REGEX_CATEGORIES:
        for letter, complement in (("p", False), ("P", True)):
            m, r = [], []
            for leaf, cp in SAMPLES.items():
                (m if in_category(name, leaf) != complement else r).append(chr(cp))
            f.acc("samples", f"\\{letter}{{{name}}}", m, r)
    # The first and the last code point, and code points beyond the first plane.
    for cp, leaf in [(0x0, "Cc"), (0x10FFFF, "Cn"), (0x1F600, "So"), (0x10400, "Lu"),
                     (0xF0000, "Co")]:  # fmt: skip
        f.acc("edges", f"\\p{{{leaf}}}", [chr(cp)], [])
        f.acc("edges", f"\\P{{{leaf}}}", [], [chr(cp)])
    # What a pattern is judged by when its caller passes no source: each of these code points
    # against each of these categories, alone and complemented in a class.
    judged = {0x41: "Lu", 0x61: "Ll", 0x30: "Nd", 0x5D0: "Lo", 0x2160: "Nl", 0x20: "Zs",
              0x1F600: "So", 0xE000: "Co", 0x378: "Cn"}  # fmt: skip
    for name in ["Lu", "L", "Nd", "N", "So", "Co", "Cn", "C"]:
        inside = [chr(cp) for cp, leaf in judged.items() if in_category(name, leaf)]
        outside = [chr(cp) for cp, leaf in judged.items() if not in_category(name, leaf)]
        f.acc("judged", f"\\p{{{name}}}", inside, outside)
        f.acc("judged", f"[\\P{{{name}}}]", outside, inside)
    f.table("match", [
        ("\\p{Nd}+", "2026", True), ("\\p{Nd}", "\u0665", True), ("\\p{Nd}+", "12a", False),
        ("\\p{Lu}\\p{Ll}*", "Hello", True), ("\\p{Lu}\\p{Ll}*", "hello", False),
        ("\\P{Nd}", "a", True), ("\\P{Nd}", "5", False),
    ])  # fmt: skip
    # LATIN SMALL LETTER DOTLESS J, a lowercase letter since Unicode 4.1.
    f.acc("dotless-j", "\\p{L}", ["\u0237"], [])
    f.acc("dotless-j", "\\p{Cn}", [], ["\u0237"])
    # A wider sample of the stable set: for each two-letter category, five code points drawn with
    # a fixed seed from those every host gives it.
    _, runs = load_stable()
    by_leaf: dict[str, list[tuple[int, int]]] = {}
    for a, b, leaf in runs:
        by_leaf.setdefault(leaf, []).append((a, b))
    rnd = random.Random(9485)
    drawn: list[tuple[str, int]] = []
    for leaf in CATS29:
        spans = by_leaf[leaf]
        for _ in range(5):
            a, b = spans[rnd.randrange(len(spans))]
            drawn.append((leaf, rnd.randint(a, b)))
    for name in REGEX_CATEGORIES:
        for letter, complement in (("p", False), ("P", True)):
            m, r = [], []
            for leaf, cp in drawn:
                (m if in_category(name, leaf) != complement else r).append(chr(cp))
            f.acc("stable", f"\\{letter}{{{name}}}", m, r)
    return f


def code_points() -> Family:
    f = Family(
        "code-points",
        "Matching by code point: supplementary characters, '.' against line terminators, and lone"
        " surrogates in patterns and inputs.",
    )
    f.table("astral", [
        ("caf\u00e9", "caf\u00e9", True), (SMILE + "+", SMILE * 2, True),
        (SMILE + "+", SMILE + "x", False), (".", SMILE, True),
    ])  # fmt: skip
    f.table("pair", [(".", SMILE, True), ("\\p{So}", SMILE, True), ("..", SMILE, False)])
    astral = [
        ("\U00010000", ["\U00010000"], ["a"]),
        ("[\U0010ffff]", ["\U0010ffff"], ["\U0010fffe"]),
        ("\U0010ffff{2}", ["\U0010ffff" * 2], ["\U0010ffff"]),
        ("." * 3, [SMILE * 3, "a" + SMILE + "b"], [SMILE * 2, SMILE * 4]),
        ("[^a]", [SMILE], [SMILE * 2]),
        ("a" + SMILE + "b", ["a" + SMILE + "b"], ["ab", "a" + SMILE]),
        ("(" + SMILE + "|\U0001f601)+", [SMILE + "\U0001f601"], ["\U0001f602"]),
    ]
    for pattern, m, r in astral:
        f.acc("supplementary", pattern, m, r)
    # '.' is any character but a line feed and a carriage return: other line terminators match.
    others = ["\u0085", "\u2028", "\u2029", "\t", "\u000b", "\u000c", "\u0000", "\U0010ffff",
              "\uffff", "\ufeff", " "]  # fmt: skip
    f.acc("dot", ".", others, ["\n", "\r", "", "\r\n"])
    f.acc("dot", ".*", ["", "abc", "a\u2028b"], ["a\nb", "a\rb", "\n"])
    f.acc("dot", "(.|\n)*", ["a\nb", "\n\n"], ["a\rb"])
    f.acc("dot", "[\\n\\r.]", ["\n", "\r", "."], ["a"])
    # The ports' lone surrogates in an input: none matches any pattern, however permissive.
    permissive = [".", ".*", "\\p{C}", "\\P{L}", "[^a]", "[\\p{C}a]*", ".*a", "a?.?"]
    lone = ["\ud800", "\udfff", "a\ud800", "\udc00a", "\udc00\ud83d", "a\ud83d", "\ud83d\ud83d"]
    for pattern in permissive:
        f.acc("lone-input", pattern, [], lone)
    f.acc("lone-input", "\\p{L}*\\p{C}*", [], ["ab\ud800c", "\udc00"])
    f.acc("lone-input", "\\p{L}*\\p{C}*", ["ab"], [])
    for pattern in permissive:
        f.acc("lone-input-shared", pattern, [], lone, shared=True)
    f.acc("lone-input-shared", "[^\u0000-\U0010ffff]*", [""], ["\ud800"])
    f.acc("lone-input-shared", "[\ud7ff-\ue000]", ["\ue000"], ["\udbff"])
    # A lone surrogate in a pattern is refused, wherever it stands.
    lone_patterns = [
        ("\udfff", unexpected("\udfff"), 0),
        ("(\udc00)", unexpected("\udc00"), 1),
        ("a|\udbff", unexpected("\udbff"), 2),
        ("\\\ud800", bad_escape("\ud800"), 0),
        ("[\ud800-a]", not_in_class("\ud800"), 1),
        ("[a-\udfff]", not_in_class("\udfff"), 3),
        ("[^\udc00]", not_in_class("\udc00"), 2),
        ("a{\ud800}", DECIMAL, 1),
        (SMILE + "\ud800", unexpected("\ud800"), 1),
        ("\ud83d" + "x", unexpected("\ud83d"), 0),
        ("x" + "\ude00", unexpected("\ude00"), 1),
    ]
    for pattern, description, at in lone_patterns:
        f.ref("lone-pattern", pattern, description, at)
    return f


FROM_PORTS = {
    "grammar": {"valid", "whole", "alternation", "anchors", "empty", "reuse", "again", "linear",
                "small", "readme", "edges", "metacharacter", "control-escape"},
    "refusals": {"position", "invalid", "outside-36", "messages", "line-breakers", "bidi",
                 "beside-bidi", "long", "readme"},
    "classes": {"hyphen", "members", "class-and-dot", "class-chars", "compiled-once",
                "many-members"},
    "quantifiers": {"forms", "run", "optional-tail", "closure"},
    "limits": {"at-limit", "one-past", "crossing", "zero-repeat", "nothing-repeated", "copy-cost",
               "matched-at-limit", "nested-to-limit", "nested-one-past", "open-groups",
               "deep-nest", "long-run"},
    "categories-default": {"samples", "edges", "judged", "match", "dotless-j"},
    "code-points": {"astral", "pair", "lone-input"},
}  # fmt: skip
"""The groups carried from the ports' tests and READMEs, by family; the others are the suite's."""

FAMILIES = [grammar, refusals, classes, quantifiers, limits, lengths, categories_shared,
            categories_default, code_points]  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    differ = []
    for make in FAMILIES:
        family = make()
        path = CASES / f"{family.name}.json"
        content = dump_family(family.name, family.about, family.cases)
        if args.check:
            if not path.exists() or path.read_text(encoding="ascii") != content:
                differ.append(path.name)
        else:
            path.write_text(content, encoding="ascii")
        print(f"{family.name}: {len(family.cases)} cases", file=sys.stderr)
    if differ:
        print(f"differs from what write_cases.py writes: {', '.join(differ)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
