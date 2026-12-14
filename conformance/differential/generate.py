"""Generates a corpus: one case per line, patterns and inputs as arrays of code points.

A case is ``{"id", "f": family, "p": [cp...], "in": [[cp...]...], "src": spec, "o": options}``; a
case without ``src`` is judged by the shared source (``common.hash_cat``), and ``o`` holds the
lengths a pattern is read under. README.md gives the format.

usage: generate.py OUT.jsonl [--scale S] [--fixed-stride K] [--stable STABLE.json]

``--scale`` multiplies the randomly generated families (grammar, mutated, truncated, random);
``--fixed-stride`` keeps every K-th case of each fixed family. The defaults, 1 and 1, are the full
corpus. The seed is fixed, so the same arguments make the same corpus.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from common import (
    CATS29,
    DEFAULT_MAX_LENGTH,
    LONGEST,
    REGEX_CATEGORIES,
    hash_cat,
    raised,
    sanitize,
)

# fmt: off
# The tables of code points and patterns below are kept dense on purpose: one per line, they
# would bury the shape of the corpus.
R = random.Random(9485)
MAX = 200_000
META = set(map(ord, "()*+.?[\\]{|}"))
CC_EXCL = set(map(ord, "-[\\]"))
ESC_META = list(map(ord, "()*+-.?[\\]^{|}"))
SPECIALS = list(map(ord, "\\()[]{}|*+?.-^,")) + list(map(ord, "0123456789")) + [
    ord("p"), ord("P"), ord("n"), ord("}"), ord("{"),
    0xD800, 0xDBFF, 0xDC00, 0xDFFF,
    0x00, 0x09, 0x0A, 0x0D, 0x1F, 0x7F, 0x85, 0x9F,
    0x2028, 0x2029, 0x061C, 0x200E, 0x200F, 0x202A, 0x202E, 0x2066, 0x2069,
    0x10000, 0x1F600, 0x10FFFF, 0x20000, 0xFEFF, 0xFFFF, 0xE000, 0xD7FF,
]
POOL = sorted(set(
    list(range(0x20, 0x7F)) + [0x00, 0x01, 0x09, 0x0A, 0x0D, 0x1F, 0x7F, 0x80, 0x85, 0x9F, 0xA0,
    0xE9, 0xFF, 0x100, 0x3B1, 0x5D0, 0x61C, 0x660, 0x200B, 0x200E, 0x200F, 0x2028, 0x2029, 0x202A,
    0x202E, 0x2066, 0x2069, 0x3000, 0x4E00, 0xD7FF, 0xE000, 0xF8FF, 0xFEFF, 0xFFFD, 0xFFFE, 0xFFFF,
    0x10000, 0x1D11E, 0x1F600, 0x1F9FF, 0x20000, 0xE0001, 0xF0000, 0x10FFFD, 0x10FFFF]
))
NORMAL_POOL = [c for c in POOL if c not in META]
CC_POOL = [c for c in POOL if c not in CC_EXCL]
LONE = [0xD800, 0xDBFF, 0xDC00, 0xDFFF, 0xDABC]

# Code points by the explicit source's category, for drawing inputs that meet a category test.
_CANDIDATES = list(range(0x800)) + list(range(0x2000, 0x2100)) + list(range(0xFF00, 0x10000)) + \
    [R.randrange(0x800, 0xD800) for _ in range(3000)] + [R.randrange(0xE000, 0x10FFFF + 1) for _ in range(3000)] + \
    [0x10FFFF, 0x10FFFE, 0x10000, 0x1F600]
BY_CAT: dict[str, list[int]] = {c: [] for c in CATS29}
for _c in _CANDIDATES:
    if not 0xD800 <= _c <= 0xDFFF:
        BY_CAT[hash_cat(_c)].append(_c)

# fmt: on


def leaves_of(name: str) -> set[str]:
    return {c for c in CATS29 if c.startswith(name)}


# ── AST ────────────────────────────────────────────────────────────────────
# ('lit', cp) ('esc', cp) ('any',) ('cat', name, compl) ('cls', neg, members, lead, trail)
# member: ('m', cp) ('r', lo, hi) ('cat', name, compl)
# ('grp', alt) ('alt', [branch]) branch = [piece]; piece = node or ('rep', atom, min, max, qtext)


def size(n) -> int:
    k = n[0]
    if k in ("lit", "esc", "any", "cat", "cls"):
        return 1
    if k == "grp":
        return size(n[1])
    if k == "alt":
        return sum(sum(size(p) for p in b) for b in n[1]) + 2 * (len(n[1]) - 1)
    if k == "rep":
        s = size(n[1])
        return n[2] * s + (s + 2 if n[3] is None else (n[3] - n[2]) * (s + 1))
    raise ValueError(k)


def stopping(n) -> int:
    k = n[0]
    if k in ("lit", "esc", "any", "cat", "cls"):
        return 1
    if k == "grp":
        return stopping(n[1])
    if k == "alt":
        return sum(sum(stopping(p) for p in b) for b in n[1])
    if k == "rep":
        s = stopping(n[1])
        return n[2] * s + (s if n[3] is None else (n[3] - n[2]) * s)
    raise ValueError(k)


def render_cc(cp: int) -> list[int]:
    if cp in CC_EXCL or (cp in (0x0A, 0x0D, 0x09) and R.random() < 0.5):
        return [0x5C, {0x0A: ord("n"), 0x0D: ord("r"), 0x09: ord("t")}.get(cp, cp)]
    if cp in ESC_META and R.random() < 0.2:
        return [0x5C, cp]
    return [cp]


def render(n) -> list[int]:
    k = n[0]
    if k == "lit":
        cp = n[1]
        if cp in META:
            return [0x5C, cp]
        if cp in (0x0A, 0x0D, 0x09) and R.random() < 0.5:
            return [0x5C, {0x0A: ord("n"), 0x0D: ord("r"), 0x09: ord("t")}[cp]]
        if cp in ESC_META and R.random() < 0.3:
            return [0x5C, cp]
        return [cp]
    if k == "esc":
        return [0x5C, n[1]]
    if k == "any":
        return [ord(".")]
    if k == "cat":
        return [0x5C, ord("P" if n[2] else "p"), ord("{")] + list(map(ord, n[1])) + [ord("}")]
    if k == "cls":
        _, neg, members, lead, trail = n
        out = [ord("[")]
        if neg:
            out.append(ord("^"))
        if lead:
            out.append(ord("-"))
        for i, m in enumerate(members):
            if m[0] == "m":
                r = render_cc(m[1])
                if i == 0 and not neg and not lead and r == [ord("^")]:
                    r = [0x5C, ord("^")]
                out += r
            elif m[0] == "r":
                lo = render_cc(m[1])
                if i == 0 and not neg and not lead and lo == [ord("^")]:
                    lo = [0x5C, ord("^")]
                out += lo + [ord("-")] + render_cc(m[2])
            else:
                out += render(m)
        if trail:
            out.append(ord("-"))
        out.append(ord("]"))
        return out
    if k == "grp":
        return [ord("(")] + render(n[1]) + [ord(")")]
    if k == "alt":
        out = []
        for i, b in enumerate(n[1]):
            if i:
                out.append(ord("|"))
            for p in b:
                out += render(p)
        return out
    if k == "rep":
        return render(n[1]) + list(map(ord, n[4]))
    raise ValueError(k)


def cls_contains(n, cp: int) -> bool:
    _, neg, members, lead, trail = n
    hit = (lead or trail) and cp == ord("-")
    for m in members:
        if (m[0] == "m" and m[1] == cp) or (m[0] == "r" and m[1] <= cp <= m[2]):
            hit = True
        elif m[0] == "cat":
            inside = hash_cat(cp) in leaves_of(m[1])
            if inside != m[2]:
                hit = True
    return hit != neg


def pick_cat(name: str, compl: bool) -> int:
    cats = leaves_of(name)
    if compl:
        cats = set(CATS29) - cats
    return R.choice(BY_CAT[R.choice(sorted(cats))])


def sample(n) -> list[int] | None:
    k = n[0]
    if k in ("lit", "esc"):
        cp = n[1]
        if k == "esc":
            cp = {ord("n"): 0x0A, ord("r"): 0x0D, ord("t"): 0x09}.get(cp, cp)
        return [cp]
    if k == "any":
        while True:
            c = R.choice(POOL) if R.random() < 0.8 else pick_cat("C", True)
            if c not in (0x0A, 0x0D):
                return [c]
    if k == "cat":
        return [pick_cat(n[1], n[2])]
    if k == "cls":
        _, neg, members, _lead, _trail = n
        for _ in range(40):
            if not neg and members and R.random() < 0.8:
                m = R.choice(members)
                if m[0] == "m":
                    c = m[1]
                elif m[0] == "r":
                    c = R.choice([m[1], m[2], R.randint(m[1], m[2])])
                else:
                    c = pick_cat(m[1], m[2])
            else:
                c = R.choice(POOL) if R.random() < 0.7 else R.choice(BY_CAT[R.choice(CATS29)])
            if 0xD800 <= c <= 0xDFFF:
                continue
            if cls_contains(n, c):
                return [c]
        return None
    if k == "grp":
        return sample(n[1])
    if k == "alt":
        b = R.choice(n[1])
        out = []
        for p in b:
            s = sample(p)
            if s is None:
                return None
            out += s
        return out
    if k == "rep":
        lo, hi = n[2], n[3]
        top = lo + 3 if hi is None else min(hi, lo + 3)
        cnt = R.randint(lo, top)
        if cnt > 400:
            cnt = lo
        out = []
        for _ in range(cnt):
            s = sample(n[1])
            if s is None:
                return None
            out += s
            if len(out) > 2000:
                return None
        return out
    raise ValueError(k)


# ── Random valid patterns ──────────────────────────────────────────────────


def gen_quant(depth: int, inner_size: int):
    r = R.random()
    if r < 0.12:
        return 0, None, "*"
    if r < 0.24:
        return 1, None, "+"
    if r < 0.36:
        return 0, 1, "?"
    big = 4 if inner_size > 6 or depth > 1 else 6

    def num(v: int) -> str:
        s = str(v)
        if R.random() < 0.08:
            s = "0" * R.randint(1, 3) + s
        return s

    r = R.random()
    if r < 0.25:
        v = R.randint(0, big)
        return v, v, "{" + num(v) + "}"
    if r < 0.4:
        v = R.randint(0, big)
        return v, None, "{" + num(v) + ",}"
    if r < 0.5:
        return 0, 0, R.choice(["{0}", "{0,0}", "{00}", "{0,00}"])
    lo = R.randint(0, big)
    hi = R.randint(lo, lo + big)
    return lo, hi, "{" + num(lo) + "," + num(hi) + "}"


def gen_cls():
    neg = R.random() < 0.3
    lead = R.random() < 0.12
    trail = R.random() < 0.12
    members = []
    count = R.choice([0, 1, 1, 2, 3, 4, 6]) if (lead or trail) else R.choice([1, 1, 2, 3, 4, 6])
    for _ in range(count):
        r = R.random()
        if r < 0.45:
            members.append(("m", R.choice(CC_POOL + ESC_META + [0x0A, 0x0D, 0x09, ord("-")])))
        elif r < 0.75:
            a = R.choice(CC_POOL + ESC_META + [ord("-")])
            b = R.choice(CC_POOL + ESC_META + [ord("-")])
            if R.random() < 0.3:
                b = a
            lo, hi = min(a, b), max(a, b)
            members.append(("r", lo, hi))
        else:
            members.append(("cat", R.choice(REGEX_CATEGORIES), R.random() < 0.4))
    return ("cls", neg, members, lead, trail)


def gen_atom(depth: int):
    r = R.random()
    if depth > 0 and r < 0.18:
        return ("grp", gen_alt(depth - 1))
    r = R.random()
    if r < 0.40:
        return ("lit", R.choice(NORMAL_POOL + ESC_META))
    if r < 0.48:
        return ("esc", R.choice(ESC_META + list(map(ord, "nrt"))))
    if r < 0.58:
        return ("any",)
    if r < 0.75:
        return ("cat", R.choice(REGEX_CATEGORIES), R.random() < 0.4)
    return gen_cls()


def gen_piece(depth: int):
    a = gen_atom(depth)
    if R.random() < 0.35:
        lo, hi, txt = gen_quant(depth, size(a))
        return ("rep", a, lo, hi, txt)
    return a


def gen_alt(depth: int):
    nb = R.choice([1, 1, 1, 2, 2, 3, 4])
    branches = []
    for _ in range(nb):
        npieces = (
            R.choice([0, 1, 1, 2, 2, 3, 4, 5]) if nb > 1 else R.choice([0, 1, 2, 2, 3, 4, 5, 6])
        )
        branches.append([gen_piece(depth) for _ in range(npieces)])
    return ("alt", branches)


# ── Inputs ─────────────────────────────────────────────────────────────────


def alphabet_of(cps: list[int]) -> list[int]:
    a = [c for c in set(cps) if not 0xD800 <= c <= 0xDFFF]
    return a or [ord("a")]


def random_string(alpha: list[int], n: int) -> list[int]:
    return [R.choice(alpha) for _ in range(n)]


def near_misses(s: list[int], alpha: list[int]) -> list[list[int]]:
    out = []
    if s:
        i = R.randrange(len(s))
        out.append(s[:i] + s[i + 1 :])
        i = R.randrange(len(s))
        out.append(s[:i] + [R.choice(alpha + POOL)] + s[i + 1 :])
        i = R.randrange(len(s))
        out.append(s[:i] + [s[i]] + s[i:])
    out.append(s + [R.choice(alpha)])
    out.append([R.choice(alpha)] + s)
    out.append(s + [R.choice([0x0A, 0x0D])])
    return out


def inputs_for(tree, cps: list[int], heavy: bool = True) -> list[list[int]]:
    alpha = alphabet_of(cps)
    ins: list[list[int]] = [[]]
    samples = []
    for _ in range(4 if heavy else 2):
        s = sample(tree)
        if s is not None and len(s) <= 600:
            samples.append(s)
    ins += samples
    for s in samples[:2]:
        ins += near_misses(s, alpha)
    if samples:
        s = samples[0]
        positions = list(range(len(s) + 1))
        if len(positions) > 6:
            positions = R.sample(positions, 6)
        for i in positions:
            ins.append(s[:i] + [R.choice(LONE)] + s[i:])
    ins.append(random_string(alpha, R.randint(1, 6)))
    ins.append(random_string(alpha + [0x0A, 0x0D, 0x1F600, 0x10FFFF], R.randint(1, 8)))
    ins.append([R.choice([0x0A, 0x0D])])
    ins.append([R.choice([0x1F600, 0x10000, 0x10FFFF, 0x20000])])
    return dedupe(ins)


def plain_inputs(cps: list[int], extra: list[list[int]] = ()) -> list[list[int]]:
    alpha = alphabet_of(cps)
    ins = [[]] + list(extra)
    for n in (1, 2, 3, 5, 8):
        ins.append(random_string(alpha, n))
    ins.append(random_string(alpha + [0x0A, 0x0D, 0x1F600, R.choice(LONE)], 4))
    return dedupe(ins)


def dedupe(ins):
    seen = set()
    out = []
    for raw in ins:
        s = sanitize(raw)
        t = tuple(s)
        if t not in seen:
            seen.add(t)
            out.append(s)
    return out


# ── Output ─────────────────────────────────────────────────────────────────

OUT = None
NEXT_ID = 0
COUNTS: dict[str, int] = {}
SEEN: dict[str, int] = {}
RANDOM_FAMILIES = {"grammar", "mutated", "truncated", "random"}
FIXED_STRIDE = 1


def emit(
    family: str, pattern: list[int], inputs: list[list[int]] = (), src=None, options=None
) -> None:
    """Writes a case. ``options`` are the lengths its pattern is read under, ``{}`` the defaults;
    absent, the pattern is to be read whatever its length, and is given what it needs."""
    global NEXT_ID
    SEEN[family] = SEEN.get(family, 0) + 1
    if family not in RANDOM_FAMILIES and (SEEN[family] - 1) % FIXED_STRIDE:
        return
    pattern = sanitize(pattern)
    rec = {"id": NEXT_ID, "f": family, "p": pattern, "in": [sanitize(s) for s in inputs]}
    if src is not None:
        rec["src"] = src
    if options is None:
        options = raised(pattern)
    if options is not None:
        rec["o"] = options
    OUT.write(json.dumps(rec, separators=(",", ":")) + "\n")
    NEXT_ID += 1
    COUNTS[family] = COUNTS.get(family, 0) + 1


def s2c(s: str) -> list[int]:
    return [ord(c) for c in s]


# ── Families ───────────────────────────────────────────────────────────────


def fam_grammar(n: int, keep: list):
    for _ in range(n):
        depth = R.choice([0, 1, 1, 2, 2, 3, 4])
        tree = gen_alt(depth)
        if size(tree) + 1 > MAX:
            continue
        cps = render(tree)
        emit("grammar", cps, inputs_for(tree, cps))
        if len(keep) < 60000 and R.random() < 0.5:
            keep.append((tree, cps))


def mutate(cps: list[int]) -> list[int]:
    cps = list(cps)
    for _ in range(R.choice([1, 1, 1, 2, 2, 3])):
        r = R.random()
        if r < 0.22 and cps:
            del cps[R.randrange(len(cps))]
        elif r < 0.50:
            cps.insert(R.randint(0, len(cps)), R.choice(SPECIALS))
        elif r < 0.60 and cps:
            i = R.randrange(len(cps))
            cps.insert(i, cps[i])
        elif r < 0.72 and len(cps) > 1:
            i = R.randrange(len(cps) - 1)
            cps[i], cps[i + 1] = cps[i + 1], cps[i]
        elif r < 0.88 and cps:
            cps[R.randrange(len(cps))] = R.choice(SPECIALS)
        elif cps:
            cps = cps[: R.randrange(len(cps))]
    return cps


def fam_mutated(keep: list, n: int):
    for _ in range(n):
        tree, cps = R.choice(keep)
        m = mutate(cps)
        extra = []
        for _ in range(2):
            s = sample(tree)
            if s is not None and len(s) < 300:
                extra.append(s)
        emit("mutated", m, plain_inputs(m, extra))


def fam_truncate(keep: list, n: int):
    """Every prefix of some generated valid patterns (mutation by truncation)."""
    for _tree, cps in R.sample(keep, n):
        for k in range(len(cps)):
            emit("truncated", cps[:k], plain_inputs(cps[:k]))


INTRICATE = [
    r"(a|b(c|d{2,3})*|[^\p{Lu}x-z\-]+)?e{0,2}",
    r"[-a-c\p{L}\P{Nd}^\]\[\\-]{1,}\.",
    r"((\p{Lu}\p{Ll}*)|[0-9]{4}-[0-9]{2})+|\P{C}?",
    r"[^-\n\r\t]*(x|)(|y)()z{00,003}",
    r"\(\)\*\+\-\.\?\[\\\]\^\{\|\}\n\r\t",
    r"(((a?){2}|b*){1,3}|c{0,0})d{2,}",
    r"[\p{Zs}\p{Zl}\p{Zp}]|\p{Z}{3}|[^\P{Z}]",
    "\U0001f600{2}[\U0001f600-\U0001f64f]+\\u{10FFFF}?",
    r"[a\-z]|[-a]|[a-]|[--\-]|[\--\-]",
    r"(\p{L}|\p{M}|\p{N}|\p{P}|\p{S}|\p{Z}|\p{C})*",
    r"a{2147483647,2147483647}|b{0}",
    r"([^\u0000]|[\u0000-a])+",
    r"x(y(z(w)?)*)+|[^a-z0-9_]{1,5}",
    r"\p{Co}\P{Co}\p{Cn}\P{Cn}\p{Cf}[\p{Cc}-]",
    r"[\^^]^[^^][\]\[]",
    r"(a|(b|(c|(d|(e|f)))))*g",
]


# fmt: off
# The tables of code points and patterns below are kept dense on purpose: one per line, they
# would bury the shape of the corpus.
def fam_prefixes():
    pats = []
    for raw in INTRICATE:
        s = raw.replace("\\u{10FFFF}", "\U0010FFFF").replace("\\u0000", "\u0000")
        pats.append(s2c(s))
    # And with characters that matter spliced in.
    pats.append(s2c("a\u2028b\u202e[\u0000-\u001f]\U0001F600{1,2}|\u0085*"))
    pats.append(s2c("(\U00010000|[\U00010000-\U0010FFFF]){3}\\p{Lo}"))
    for cps in pats:
        for k in range(len(cps) + 1):
            emit("prefix", cps[:k], plain_inputs(cps[:k]))
            # The same prefix with each special appended (constructs cut short by something else).
            for sp in R.sample(SPECIALS, 8):
                emit("prefix", cps[:k] + [sp], plain_inputs(cps[:k]))


def fam_limits():
    """Patterns sized just under, at and over the limit in many shapes."""
    shapes = [
        ("a{%d}", 1, 0),
        ("(ab){%d}", 2, 0),
        ("(a|b){%d}", 4, 0),
        ("(a?){%d}", 2, 0),
        ("a{0,%d}", 2, 0),
        ("(ab){0,%d}", 3, 0),
        ("(a{7}){%d}", 7, 0),
        ("(|){%d}", 2, 0),
        ("(|a){%d}", 3, 0),
        ("(a*){%d}", 3, 0),
        ("(a|b?){0,%d}", 5, 0),
        ("[ab]{%d}c", 1, 1),
        ("x{5}(a|b|c){%d}", 7, 5),
        ("\\p{L}{%d}", 1, 0),
        ("(a{2,3}){%d}", 5, 0),
        ("((a?){3}){%d}", 6, 0),
        ("(a+){%d}", 3, 0),
        ("(){0,%d}", 1, 0),
        ("(a|){1,%d}", 4, 0),
    ]
    targets = [MAX - 3, MAX - 2, MAX - 1, MAX, MAX + 1, MAX + 2, MAX + 5]
    for fmt, per, base in shapes:
        # size(tree) + 1 = per * N + base + 1 (approximately; checked by both sides anyway)
        for t in targets:
            n0 = (t - 1 - base) // per
            for n in {n0 - 1, n0, n0 + 1}:
                if n < 0:
                    continue
                p = fmt % n
                emit("limits", s2c(p), [[], s2c("ab"), s2c("aaa")])
        for pad in (0, 1, 7, 100, 1000):
            n0 = (MAX - 1 - base - pad) // per
            for n in (n0, n0 + 1):
                emit("limits", s2c("z" * pad + fmt % n), [[]])
                emit("limits", s2c("(" + "z" * pad + ")" + fmt % n), [[]])
                emit("limits", s2c(fmt % n + "z" * pad), [[]])
    # Alternations where a '|' crosses: SPLIT, branch, JUMP, ...
    for n in range(MAX - 6, MAX + 2):
        emit("limits", s2c("a{%d}|b" % n), [[], s2c("b")])
        emit("limits", s2c("b|a{%d}" % n), [[], s2c("b")])
        emit("limits", s2c("a{%d}|b|c" % n), [[]])
        emit("limits", s2c("a|b{%d}|c" % (n - 3)), [[]])
        emit("limits", s2c("(a{%d}|b)" % n), [[]])
        emit("limits", s2c("x(a{%d}|)y" % (n - 2)), [[]])
        emit("limits", s2c("a{%d}||" % n), [[]])
        emit("limits", s2c("|a{%d}" % n), [[]])
        emit("limits", s2c("a{%d}(b|c)" % (n - 4)), [[]])
    for k in range(1, 12):
        # Many branches, the limit crossed at the k-th bar.
        n = MAX - 1 - 3 * k
        emit("limits", s2c("|".join(["a"] * k) + "|b{%d}" % n), [[]])
        emit("limits", s2c("|".join(["a"] * k) + "|b{%d}" % (n + 1)), [[]])
        emit("limits", s2c("b{%d}|" % (n) + "|".join(["a"] * k)), [[]])
        emit("limits", s2c("b{%d}|" % (n + 1) + "|".join(["a"] * k)), [[]])
    # Nested repeats crossing at different levels.
    for a, b in [(2, 50000), (10, 10000), (100, 1000), (1000, 100), (199, 1005)]:
        for c in range(-2, 3):
            emit("limits", s2c("((a{%d}){%d})" % (a, b + c)), [[]])
            emit("limits", s2c("((a{%d}){%d}){1}" % (a, b + c)), [[]])
            emit("limits", s2c("x((a{%d}){%d}){2}" % (a, b // 2 + c)), [[]])
            emit("limits", s2c("((a{%d}){%d}){%d,}" % (a, b // 2 + c, 1)), [[]])
            emit("limits", s2c("((a{%d}){%d}){%d,%d}" % (a, b // 4 + c, 1, 2)), [[]])
    # Empty atoms with huge quantities, and quantities at and over the ceiling.
    big = [2147483646, 2147483647, 2147483648, 2147483649, 9999999999, 21474836470]
    for q in big:
        for fmt in ["(){%d}", "(a{0}){%d}", "((){%d}){2}", "(){%d,}", "(){0,%d}", "(){%d,2147483647}",
                    "a{%d}", "a{%d,}", "a{0,%d}", "a{1,%d}", "(|){%d}", "(a{0}|){%d}", "[a]{%d}",
                    "(){1,%d}", "a{%d", "a{%d,", "a{0,%d", "(){%d}{2}", "((){0}){%d}", "(a?){0}{%d}"]:
            emit("limits", s2c(fmt % q), [[], s2c("a")])
    for z in (1, 10, 100, 1000, 5000):
        zs = "0" * z
        for body in ["5", "2147483647", "2147483648", "0", ""]:
            emit("limits", s2c("a{" + zs + body + "}"), [[], s2c("aaaaa")])
            emit("limits", s2c("a{1," + zs + body + "}"), [[], s2c("a")])
            emit("limits", s2c("a{" + zs + body + ",}"), [[], s2c("a")])
            emit("limits", s2c("a{" + zs + body + ",3}"), [[], s2c("a")])
    emit("limits", s2c("a{" + "9" * 3000 + "}"), [[]])
    emit("limits", s2c("a{1," + "9" * 3000), [[]])
    emit("limits", s2c("a{3,2" + "0" * 3000), [[]])


def fam_nesting():
    prefixes = ["", "a", "a|", "[a]", "\\p{L}", "x*", "|", "\U0001F600", "()", "(a)"]
    for d in (998, 999, 1000, 1001, 1002):
        for pre in prefixes:
            P = s2c(pre)
            emit("nesting", P + s2c("(" * d + "a" + ")" * d), [[], P + s2c("a"), s2c("a")])
            emit("nesting", P + s2c("(" * d + ")" * d), [[], P])
            emit("nesting", P + s2c("(" * d + "a" + ")" * (d - 1)), [[]])
            emit("nesting", P + s2c("(" * d + "a" + ")" * (d + 1)), [[]])
            emit("nesting", P + s2c("(" * d + ")*" * d), [[], s2c("a")])
            emit("nesting", P + s2c("(" * d + ")?" * d), [[]])
            emit("nesting", P + s2c("(a|" * d + ")" * d), [[], s2c("a"), P])
            emit("nesting", P + s2c("(" * d + "[" ), [[]])
            emit("nesting", P + s2c("(" * d + "\\"), [[]])
            emit("nesting", P + s2c("(" * d), [[]])
            emit("nesting", P + s2c("(" * (d - 2) + "()" + "(" + ")" * (d - 1)), [[]])
            emit("nesting", P + s2c("(" * d + "a{2}" + "){2}" * min(d, 16) + ")" * (d - min(d, 16))), [[]])
            emit("nesting", P + s2c("(()" * d + ")" * d), [[]])
    # Depth reached after closes.
    for d in (999, 1000, 1001):
        emit("nesting", s2c("(" * 500 + ")" * 500 + "(" * d + ")" * d), [[]])
        emit("nesting", s2c("(" * 500 + ")" * 499 + "(" * (d - 1) + ")" * d), [[]])
        emit("nesting", s2c("((" * (d // 2) + "a" + "))" * (d // 2) + ("" if d % 2 == 0 else "(a)")), [[]])


FILLERS = [
    [ord(c) for c in "abcdefghijklmnopqrstuvwxyz"],
    [ord("a"), 0x1F600, 0x10FFFF, ord("b"), 0x20000],
    [ord("x"), 0x00, 0x0A, 0x2028, 0x202E, 0x200E, 0x1F, 0x85, ord("y")],
    [ord("^"), ord("$"), ord(","), ord("-"), 0x10000, 0xD7FF, 0xE000],
]


def fam_excerpt():
    """Long patterns refused at the start, middle and end, so the excerpt logic is exercised."""
    bads = [
        s2c(")"), s2c("\\d"), s2c("*"), s2c("]"), s2c("}"), [0xD800], [0xDFFF], s2c("\\"),
        s2c("[]"), s2c("\\p{Xx}"), s2c("{3}"), s2c("[b-a]"),
    ]
    for L in list(range(60, 70)) + [94, 95, 96, 97, 98, 127, 128, 129, 130, 200]:
        for p in range(L):
            if L > 70 and p % 3 and not (p < 4 or p > L - 5 or abs(p - L // 2) < 3 or 28 <= p <= 36
                                         or L - 36 <= p <= L - 28):
                continue
            fill = R.choice(FILLERS)
            bad = R.choice(bads)
            pre = [R.choice(fill) for _ in range(p)]
            post = [R.choice(fill) for _ in range(max(0, L - p - len(bad)))]
            if R.random() < 0.25 and post:
                # Lone surrogates and astral characters after the refusal, shown escaped or whole.
                for _ in range(3):
                    post[R.randrange(len(post))] = R.choice(LONE + [0x1F600, 0x10FFFF, 0x2028, 0x7F])
            if R.random() < 0.3:
                # Escapable characters near the cut.
                for _ in range(3):
                    i = R.randint(0, len(pre))
                    pre[i:i] = [0x5C, R.choice(ESC_META)]
            emit("excerpt", pre + bad + post)
            # And refused at the end, cut short (unterminated constructs report at their start).
            tail = R.choice([s2c("["), s2c("(a"), s2c("\\p{L"), s2c("a{2"), s2c("[a-"), s2c("\\")])
            emit("excerpt", pre + tail)
            # Cut short at the start: the construct begins at p and runs to the end.
            emit("excerpt", pre + s2c("[") + post)
            emit("excerpt", pre + s2c("(") + post)
    # An unterminated group whose '(' is far from the end.
    for L in (64, 65, 100, 200):
        for p in (0, 1, 31, 32, 33, L // 2, L - 33, L - 32, L - 31, L - 2):
            fill = R.choice(FILLERS)
            pre = [R.choice(fill) for _ in range(p)]
            emit("excerpt", pre + s2c("(") + [R.choice(fill) for _ in range(L - p)])


def fam_bitset():
    """Programs on both sides of the bit-set/thread-list boundary."""
    shapes = []
    for n in list(range(28, 36)) + list(range(60, 68)) + list(range(250, 260)):
        shapes.append("a{%d}" % n)
        shapes.append("[ab]{%d}" % n)
        shapes.append("a{%d,}" % max(0, n - 1))
        shapes.append("(a|b){%d}" % (n // 2))
        shapes.append("(a?){%d}" % n)
        shapes.append("(a?b){%d}" % (n // 2))
        shapes.append("\\p{L}{%d}" % n)
        shapes.append("(a|bc|\\P{Lu}){0,%d}" % (n // 4))
    for n in range(505, 520):
        shapes.append("(a?){%d}" % n)
        shapes.append("(a?){%d}b" % n)
        shapes.append("(|){%d}a" % (n // 2))
        shapes.append("(|){%d}a{3}" % n)
        shapes.append("a{3}(()|()){%d}" % (n // 2))
        shapes.append("(a*){%d}" % (n * 2 // 3))
        shapes.append("([ab]?|c){%d}" % (n // 2))
    for s in shapes:
        cps = s2c(s)
        ins = [[], s2c("a"), s2c("b")]
        for k in (1, 2, 30, 31, 32, 33, 60, 64, 65, 200, 250, 255, 256, 257, 300, 511, 512, 513, 600):
            ins.append(s2c("a" * k))
            if k < 300:
                ins.append(s2c("ab" * (k // 2)))
                ins.append(s2c("a" * k + "b"))
                ins.append(s2c("a" * (k - 1) + "c"))
        ins.append([pick_cat("L", False) for _ in range(31)])
        ins.append([pick_cat("L", False) for _ in range(32)])
        ins.append([pick_cat("L", False) for _ in range(256)])
        ins.append(s2c("a" * 31) + [0xD800])
        emit("bitset", cps, ins)


def fam_shortcuts():
    """Cases aimed at the Python's shortcuts."""
    # Parser fast path (lone characters) and the class fast loop.
    chars = ["a", "^", "$", ",", "-", "\u0000", "\u2028", "\U0001F600", "\U0010FFFF", "\ud800", "\udfff",
             "}", "{", "]", "[", ")", "(", "|", "*", "+", "?", ".", "\\", "p", "P", "0", "\n"]
    for a in chars:
        for b in chars:
            for tmpl in ["%s%s", "[%s%s]", "[^%s%s]", "[%s-%s]", "[x%s-%s]", "[%s-%s-]", "[-%s%s]",
                         "[%s%s-]", "[%s%sz]", "%s{%s}", "[\\p{L}%s%s]", "[%s-\\%s]", "[\\%s-%s]"]:
                p = tmpl % (a, b)
                emit("shortcut-parse", s2c(p), plain_inputs(s2c(p), [s2c(a), s2c(b), s2c(a + b)]))
    for p in ["[--a]", "[a--]", "[a-\\p{L}]", "[\\p{L}-a]", "[^-a]", "[^]", "[^^]", "[]]", "[]a]", "[--]",
              "[-]", "[---]", "[a-c-]", "[\\--\\-]", "[a-]]", "[^-]", "[^--]", "[a-b-c]", "[\\p{L}-]",
              "[\\p{L}-\\p{N}]", "[-\\p{L}]", "[a\\-z]", "[a-\\-]", "[\\]-a]", "[\\[-\\]]", "[ab-", "[ab-]",
              "[a-b", "[a-\\", "[\\", "[a\\", "[^", "[", "[-", "[^-", "[a-z0-9_-]", "[\\n-\\r]", "[\\t-\\n]",
              "\\p{L", "\\p{", "\\p", "\\P{}", "\\p{}", "\\p{Lu", "\\p{Lul}", "\\p{l}", "\\p{LU}", "\\p{IsL}",
              "\\p{" + "x" * 16 + "}", "\\p{" + "x" * 17 + "}", "\\p{" + "x" * 15 + "}", "\\p{\u0000\u202e}",
              "\\p{\ud800}", "\\p{\U0001F600\U0001F600}", "\\p{" + "\U0001F600" * 17 + "}", "[\\p{" + "y" * 20,
              "\\p{L}}", "\\p{{L}}", "\\pL", "\\p L", "a{,3}", "a{3,a}", "a{3 }", "a{}", "a{", "a{3,", "a{-1}",
              "a{1,2,3}", "a{2,1}", "a{10,9}", "a{0010,009}", "a**", "a*+", "a+?", "a??", "a{2}{3}", "a{2}*",
              "()*", "()+", "(){3}", "(*)", "(|)", "(||)", "||", "|", "", "()", "(()", "())", ")(", "a)",
              "\\", "a\\", "\\a", "\\d", "\\w", "\\s", "\\b", "\\u0041", "\\x41", "\\0", "\\1", "\\,", "\\/",
              "\\$", "\\ ", "\\\u0000", "\\\U0001F600", "\\\ud800", "\\n\\r\\t", ".*", "^a$", "a$|^b"]:
        emit("shortcut-parse", s2c(p), plain_inputs(s2c(p)))
    # Batched copy: copies of atoms holding repeats, alternations, optional copies, empty atoms.
    copies = ["(a|b){%d}", "(a?){%d,%d}", "((a){2}|b){%d,%d}", "(a{0}){%d,%d}", "(|){%d,%d}", "(a*){%d}",
              "(a{2,3}){%d,%d}", "(a|b?c*){%d,%d}", "((a|b){1,2}c?){%d,%d}", "(()){%d,%d}", "(a?|){%d,%d}",
              "([ab]{0,2}|c){%d,%d}d", "((a?){2,3}){%d,%d}", "(a(b(c)?)?){%d,%d}", "((ab|a)*b?){%d,%d}"]
    for fmt in copies:
        for lo in range(5):
            for hi in range(lo, lo + 5):
                p = fmt % (lo, hi) if fmt.count("%d") == 2 else fmt % lo
                tree_like = s2c(p)
                ins = [[]]
                for k in range(14):
                    ins.append(s2c(("ab" * k)[: k]))
                    ins.append(s2c("a" * k))
                    ins.append(s2c("abc" * (k // 3) + "d"))
                    ins.append(s2c("".join(R.choice("abcd") for _ in range(k))))
                emit("shortcut-copy", tree_like, ins)
    # Negated classes with no category: the bounds flipped.
    edge = [0x00, 0x01, 0x09, 0x0A, 0x0D, 0x60, 0x61, 0x62, 0x7A, 0x7B, 0xD7FF, 0xE000, 0xFFFF, 0x10000,
            0x10FFFE, 0x10FFFF, 0x1F600]
    for raw in ["[^\\u0000]", "[^\u0000]", "[^\u0000-\U0010FFFF]", "[^\U0010FFFF]", "[^a]", "[^\u0000-a]",
              "[^a-\U0010FFFF]", "[^\u0000\U0010FFFF]", "[^\u0001-\U0010FFFE]", "[^\u0000-\ud7ff\ue000-\U0010FFFF]",
              "[^\u0000-\ud7ff]", "[^\ue000-\U0010FFFF]", "[^ab]", "[^a-b]", "[^ac]", "[^a\u0000]", "[^\u0000a]",
              "[^\u0000\u0001]", "[^\u0001]", "[^-]", "[^a\\p{L}]", "[^\u0000\\p{L}]", "[^\\P{L}]",
              "[^\u0000-\U0010FFFF\\p{L}]", "[^a-z\\P{Cn}]", "[\u0000]", "[\u0000-\U0010FFFF]", "[\U0010FFFF]",
              "[^\u0000-`b-\U0010FFFF]", "[^\u0000-`]", "[^b-\U0010FFFF]", "[^\\n\\r]", "[^\n]"]:
        p = raw.replace("\\u0000", "\u0000")
        ins = [[c] for c in edge] + [[pick_cat(c, False)] for c in ("L", "N", "C", "Cn", "Lu")] + [[], [0x61, 0x61]]
        emit("shortcut-negclass", s2c(p), ins)
        emit("shortcut-negclass", s2c(p + "*"), [[c, c] for c in edge] + [[0x00, 0x10FFFF], []])
    # Acceptance by the MATCH's generation mark, and closures from many threads at once.
    for p in ["", "a*", "(a|)", "(|a)*", "a?b?c?", "(a*)*", "((a|b)*|c)+", "(a|b|ab)*c?", "(a{0,3}){0,3}b?",
              "()", "(()|())*", "(a?){10}", "(a|ab|abc|abcd)*", "x(a?){5}y", ".*a.*", "(.|\n)*"]:
        ins = [[]] + [s2c("".join(R.choice("abcdxy\n") for _ in range(R.randint(1, 12)))) for _ in range(30)]
        emit("shortcut-accept", s2c(p), ins)
        # The same, padded to the thread-list path.
        big = p + "(z?){600}" if p else "(z?){600}"
        emit("shortcut-accept", s2c(big), ins)


def fam_categories():
    """Every category name, plain and complemented, inside and outside classes, with inputs drawn
    from the explicit source's categories."""
    for name in REGEX_CATEGORIES:
        for compl in (False, True):
            esc = ("\\P{" if compl else "\\p{") + name + "}"
            for tmpl in ["%s", "[%s]", "[^%s]", "%s+", "[a%s]", "[^a-z%s]", "(%s|x)*", "[%s\\p{Lu}]",
                         "[%s\\P{Lu}]", "[^%s\\P{Cn}]", "%s{2,3}", "[\U0001F600-\U0010FFFF%s]"]:
                p = tmpl % esc
                ins = [[]]
                for c in CATS29:
                    pool = BY_CAT[c]
                    ins.append([R.choice(pool)])
                    ins.append([R.choice(pool), R.choice(pool)])
                ins.append([ord("a")])
                ins.append([0x1F600])
                ins.append([0x10FFFF])
                emit("category", s2c(p), ins)


def fam_badsource():
    """Category sources that answer badly or throw."""
    bad_strings = ["Cs", "L", "", "lu", "LU", "Lu ", " Lu", "Xx", "\u0000", "\u202e", "\ud800", "\U0001F600",
                   "C", "Cn\n", "Lu\u2028", "\u0085", "Lu" * 40, "\u200e\u2066"]
    bad_types = ["number", "null", "object", "bool", "undefined", "array"]
    pats = ["\\p{L}", "\\P{L}", "[\\p{Lu}]", "[a-z\\p{N}]", "[^a-z\\p{N}]", "a\\p{L}", "\\p{L}*", "(\\p{L}|a)b",
            "[\\P{Cn}]{2}", "x|\\p{C}", "\\p{Lu}{40}", "(\\p{L}?){300}", "[a]", "a*", "[^a-z]"]
    target = 0x62  # 'b'
    inputs = [s2c("b"), s2c("a"), s2c("ab"), s2c("ba"), s2c("xb"), s2c("cb"), s2c("Ab"), [0xD800, 0x62],
              s2c("ccb"), [], s2c("zzzzb"), s2c("b" * 41)]
    for p in pats:
        for a in bad_strings:
            emit("badsource", s2c(p), inputs, {"kind": "badstr", "at": target, "ans": s2c(a)})
        for t in bad_types:
            emit("badsource", s2c(p), inputs, {"kind": "badtype", "at": target, "val": t})
        emit("badsource", s2c(p), inputs, {"kind": "throw", "at": target})
        emit("badsource", s2c(p), inputs, {"kind": "badstr", "at": 0x1F600, "ans": s2c("Cs")})
    # A bad answer for an astral code point and for U+10FFFF.
    for at in (0x1F600, 0x10FFFF, 0x00, 0xFFFF):
        emit("badsource", s2c("\\p{L}*"), [[at], [0x61, at], [at, 0xD800]], {"kind": "badstr", "at": at, "ans": s2c("Lx")})


# fmt: on
def fam_random(n: int):
    """Strings of code points drawn from a metacharacter-heavy alphabet: mostly refusals."""
    heavy = list(map(ord, "\\()[]{}|*+?.-^,pP0123456789")) + list(map(ord, "abLuNdC")) + SPECIALS
    for _ in range(n):
        L = R.choice([1, 2, 3, 4, 5, 6, 8, 10, 14, 20, 30])
        cps = [R.choice(heavy) if R.random() < 0.85 else R.choice(POOL) for _ in range(L)]
        emit("random", cps, plain_inputs(cps))


def fam_host(stable: list[int]):
    """Default sources (unicodedata.category / the host's), only at code points whose category is
    the same in every Unicode version the hosts here carry."""
    for name in REGEX_CATEGORIES:
        for compl in (False, True):
            esc = ("\\P{" if compl else "\\p{") + name + "}"
            for tmpl in ["%s", "[^%s]", "[a%s]+"]:
                ins = [[c] for c in R.sample(stable, 60)] + [R.sample(stable, 3), []]
                emit("host", s2c(tmpl % esc), ins, "default")


def fam_optional_limits():
    """Min-0 repeats (and others) around an atom sized at the limit: the crossing either in the
    atom or at the quantifier, as ``(a{199999})?``."""
    atoms = [
        ("a{%d}", 1, 0), ("(ab){%d}", 2, 0), ("(a|b){%d}", 4, 0), ("[ab]{%d}", 1, 0),
        ("(a?){%d}", 2, 0), ("x(a{%d})", 1, 1), ("(a{%d}|b)", 1, 3),
    ]  # fmt: skip
    wrappers = [
        "(%s)?", "(%s)*", "(%s){0,1}", "(%s){0,}", "(%s){0,2}", "(%s)?b", "c(%s)?", "(%s|c)?",
        "((%s)?)?", "(%s){1}", "(%s)+", "(%s){1,2}", "(%s){0}", "(%s){0,0}", "d{3}(%s)?",
        "(%s)?|e", "e|(%s)?",
    ]  # fmt: skip
    for fmt, per, base in atoms:
        for w in wrappers:
            for t in range(MAX - 9, MAX + 3):
                k = (t - base) // per
                if k >= 0:
                    emit("limits-optional", s2c(w % (fmt % k)), [[], s2c("ab")])


def fam_lengths():
    """Patterns at a length limit and past it, by default and set, well formed and not, and
    options no parser is made with. Those beyond ASCII stand at the limit's edges in bytes of
    UTF-8, where a count of code points or of UTF-16 units admits more."""
    low, high = DEFAULT_MAX_LENGTH, LONGEST
    for options, edge in [({}, low), ({"max_length": 1}, 1), ({"max_length": 64}, 64),
                          ({"max_length": high}, high)]:  # fmt: skip
        for n in sorted({edge - 1, edge, edge + 1, 2 * edge}):
            emit("lengths", s2c("a" * n), [s2c("a" * min(n, 600)), []], options=options)
            emit("lengths", s2c(")" + "a" * (n - 1)), options=options)
            if n > 9:
                emit("lengths", s2c("a" * (n - 9) + "a{200000}"), options=options)
                emit("lengths", s2c("(" * n), options=options)
    for n, size in [(low // 4, 4), (low + 1, 4), (low // 3, 3), (low + 1, 3)]:
        c = {3: 0x2028, 4: 0x1F600}[size]
        emit("lengths", [c] * n, [[c] * n], options={})
    emit("lengths", [0xD800] * (low + 1), options={})
    for options, edge in [({}, low), ({"max_length": 64}, 64), ({"max_length": high}, high)]:
        for c, size in [(0xE9, 2), (0x20AC, 3), (0x1F600, 4), (0xDC00, 3)]:
            for k in (edge // size, edge // size - 1):
                for n in (edge - 1, edge, edge + 1):
                    pattern = [c] * k + [0x61] * (n - k * size)
                    if n >= k * size:
                        emit("lengths", pattern, [pattern[:600]], options=options)
                        least = {"min_length": edge, "max_length": high}
                        emit("lengths", pattern, [pattern[:600]], options=least)
    for least in (0, 1, 2, 63, 64, 65, 100):
        for n in sorted({0, 1, max(least - 1, 0), least, least + 1}):
            emit("lengths", s2c("a" * n), [s2c("a" * n)], options={"min_length": least})
            emit("lengths", s2c(("\\" + "d" * n)[:n]), options={"min_length": least})
    emit("lengths", [0x1F600] * 3, options={"min_length": 13})
    for least, most in [(None, 0), (None, -1), (None, high + 1), (-1, None), (low + 1, None),
                        (2, 1), (high + 1, high), (low + 1, low + 1), (low, None), (1, 1),
                        (high, high), (0, high)]:  # fmt: skip
        options = {}
        if least is not None:
            options["min_length"] = least
        if most is not None:
            options["max_length"] = most
        emit("lengths", s2c("a"), [s2c("a")], options=options)


def main():
    global OUT, FIXED_STRIDE
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("out")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--fixed-stride", type=int, default=1)
    parser.add_argument("--stable", help="JSON list of code points for the host family")
    args = parser.parse_args()
    scale = args.scale
    FIXED_STRIDE = args.fixed_stride
    stable = json.loads(Path(args.stable).read_text()) if args.stable else []
    with open(args.out, "w") as OUT:
        keep: list = []
        fam_grammar(int(150000 * scale), keep)
        fam_mutated(keep, int(170000 * scale))
        fam_truncate(keep, int(1500 * scale))
        fam_prefixes()
        fam_limits()
        fam_nesting()
        fam_excerpt()
        fam_bitset()
        fam_shortcuts()
        fam_categories()
        fam_badsource()
        fam_random(int(60000 * scale))
        if stable:
            fam_host(stable)
        fam_optional_limits()
        fam_lengths()
    json.dump(COUNTS, sys.stderr, indent=1)
    print(file=sys.stderr)
    print("total", NEXT_ID, file=sys.stderr)


if __name__ == "__main__":
    main()
