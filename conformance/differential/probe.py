"""Robustness of the Python alone: any str to parse_iregex raises nothing but IRegexSyntaxError,
and matches never raises for any str input when the source is well behaved, with the recursion
limit about 100 frames above the caller.

usage: probe.py COUNT SEED

The port is imported from ``IREGEX_PYTHON_SRC`` (default ``<hub>/../ltr8-iregex-python/src``).
Each pattern is judged alternately by the shared source and by ``unicodedata.category``.
"""

import random
import sys
import unicodedata

from common import LONGEST, PYTHON_SRC, hash_cat, python_path

sys.path.insert(0, str(PYTHON_SRC))
sys.path.extend(python_path())
import ltr8.iregex
from ltr8.iregex import IRegexSyntaxError, parse_iregex

HEAVY = "\\()[]{}|*+?.-^,pP0123456789aLuNdC}{"


def rand_char(r: random.Random) -> str:
    x = r.random()
    if x < 0.55:
        return r.choice(HEAVY)
    if x < 0.7:
        return chr(r.randrange(0xD800, 0xE000))  # lone surrogates, and pairs Python holds as two
    if x < 0.85:
        return chr(r.randrange(0, 0x110000))
    return r.choice("\u0000\n\r\t\u2028\u202e\U0001f600\U0010ffff\ud83d\ude00")


def depth() -> int:
    n, f = 0, sys._getframe()
    while f is not None:
        n, f = n + 1, f.f_back
    return n


# The longest a probe makes is 6,000 and 1,010 groups. A port that has no limit takes no option.
LENGTHS = {"max_length": LONGEST} if hasattr(ltr8.iregex, "IRegexConstraintError") else {}


def main() -> None:
    count, seed = int(sys.argv[1]), int(sys.argv[2])
    r = random.Random(seed)
    sys.setrecursionlimit(depth() + 100)
    stats = {"patterns": 0, "accepted": 0, "refused": 0, "inputs": 0, "bad": 0}
    sources = [lambda ch: hash_cat(ord(ch)), unicodedata.category]
    for k in range(count):
        n = r.choice([0, 1, 2, 3, 5, 8, 13, 21, 40]) if k % 1000 else r.choice([1000, 3000, 6000])
        pattern = "".join(rand_char(r) for _ in range(n))
        if k % 1000 == 1:
            pattern = "(" * r.randint(990, 1010) + pattern + ")" * r.randint(990, 1010)
        stats["patterns"] += 1
        try:
            rx = parse_iregex(pattern, sources[k % 2], **LENGTHS)
        except IRegexSyntaxError:
            stats["refused"] += 1
            continue
        except BaseException as e:
            stats["bad"] += 1
            print("PARSE", type(e).__name__, e, ascii(pattern[:200]))
            continue
        stats["accepted"] += 1
        for _ in range(8):
            text = "".join(rand_char(r) for _ in range(r.choice([0, 1, 2, 4, 9, 30])))
            stats["inputs"] += 1
            try:
                v = rx.matches(text)
                if type(v) is not bool:
                    raise AssertionError(f"not a bool: {v!r}")
            except BaseException as e:
                stats["bad"] += 1
                print("MATCH", type(e).__name__, e, ascii(pattern[:200]), ascii(text))
    print(sys.version.split()[0], stats)


if __name__ == "__main__":
    main()
