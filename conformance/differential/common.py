"""The shared category source, code-point helpers and the locations of the ports.

A port's location comes from an environment variable, else the hub's sibling directory:

- ``IREGEX_PYTHON_SRC``: the Python port's ``src`` (default ``<hub>/../ltr8-iregex-python/src``).
- ``IREGEX_TYPESCRIPT``: the TypeScript port (default ``<hub>/../ltr8-iregex-typescript``).
- ``IREGEX_JAVA``: the Java port (default ``<hub>/../ltr8-iregex-java``).
"""

from __future__ import annotations

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
HUB = HERE.parent.parent


def port_path(variable: str, sibling: str) -> Path:
    return Path(os.environ.get(variable) or HUB.parent / sibling).resolve()


PYTHON_SRC = port_path("IREGEX_PYTHON_SRC", "ltr8-iregex-python/src")
TYPESCRIPT = port_path("IREGEX_TYPESCRIPT", "ltr8-iregex-typescript")
JAVA = port_path("IREGEX_JAVA", "ltr8-iregex-java")

CATS29 = [
    "Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Me", "Nd", "Nl", "No",
    "Pc", "Pd", "Ps", "Pe", "Pi", "Pf", "Po", "Zs", "Zl", "Zp",
    "Sm", "Sc", "Sk", "So", "Cc", "Cf", "Cn", "Co",
]  # fmt: skip
"""The 29 two-letter categories, in the order the shared source indexes them."""

REGEX_CATEGORIES = [
    "L", "Lu", "Ll", "Lt", "Lm", "Lo", "M", "Mn", "Mc", "Me", "N", "Nd", "Nl", "No",
    "P", "Pc", "Pd", "Ps", "Pe", "Pi", "Pf", "Po", "Z", "Zs", "Zl", "Zp",
    "S", "Sm", "Sc", "Sk", "So", "C", "Cc", "Cf", "Cn", "Co",
]  # fmt: skip
"""The 36 names RFC 9485 admits in ``\\p{..}``."""


def hash_cat(cp: int) -> str:
    """The shared source, the same in every runner: ``CATS29[(cp * 7919 + cp // 13) % 29]``."""
    return CATS29[(cp * 7919 + cp // 13) % 29]


def is_high(c: int) -> bool:
    return 0xD800 <= c <= 0xDBFF


def is_low(c: int) -> bool:
    return 0xDC00 <= c <= 0xDFFF


def sanitize(cps: list[int]) -> list[int]:
    """No high surrogate directly before a low one: UTF-16 would pair them into one code point,
    so a UTF-16 host could not hold the same sequence."""
    cps = list(cps)
    for i in range(len(cps) - 2, -1, -1):
        if is_high(cps[i]) and is_low(cps[i + 1]):
            cps[i] = 0xDC01
    return cps


def to_str(cps: list[int]) -> str:
    return "".join(map(chr, cps))
