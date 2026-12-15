"""The shared category source, code-point helpers and the locations of the ports.

A port's location comes from an environment variable, else the hub's sibling directory:

- ``IREGEX_PYTHON_SRC``: the Python port's ``src`` (default ``<hub>/../ltr8-iregex-python/src``).
- ``IREGEX_TYPESCRIPT``: the TypeScript port (default ``<hub>/../ltr8-iregex-typescript``).
- ``IREGEX_JAVA``: the Java port (default ``<hub>/../ltr8-iregex-java``).
- ``IREGEX_RUST``: the Rust port (default ``<hub>/../ltr8-iregex-rust``).
- ``IREGEX_GO``: the Go port (default ``<hub>/../ltr8-iregex-go``).

A port's dependency on another ltr8 library, by git at a commit before that library's release, is
read from the port's own manifest and fetched by :func:`ltr8_source`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HUB = HERE.parent.parent


def port_path(variable: str, sibling: str) -> Path:
    return Path(os.environ.get(variable) or HUB.parent / sibling).resolve()


PYTHON_SRC = port_path("IREGEX_PYTHON_SRC", "ltr8-iregex-python/src")
TYPESCRIPT = port_path("IREGEX_TYPESCRIPT", "ltr8-iregex-typescript")
JAVA = port_path("IREGEX_JAVA", "ltr8-iregex-java")
RUST = port_path("IREGEX_RUST", "ltr8-iregex-rust")
GO = port_path("IREGEX_GO", "ltr8-iregex-go")

SOURCES = HERE / "out" / "sources"
"""Where the source of an ltr8 library a port depends on is kept, once fetched, by its commit, and
the jar of one released, by its version."""

MAVEN_CENTRAL = "https://repo1.maven.org/maven2"


def ltr8_source(repository: str, rev: str, port: Path) -> Path:
    """The tree of ``ltr8-io/<repository>`` at the commit ``rev``: read from the commit in a
    checkout of it beside ``port`` when that holds it, offline, and otherwise from GitHub. It is
    kept under ``SOURCES``, and put there by a rename, so that the runners of every shard may ask
    at once."""
    tree = SOURCES / f"{repository}-{rev}"
    if tree.is_dir():
        return tree
    SOURCES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SOURCES) as stage:
        archive, unpacked = Path(stage) / "archive", Path(stage) / "tree"
        sibling = port.parent / repository
        held = subprocess.run(
            ["git", "-C", str(sibling), "cat-file", "-e", f"{rev}^{{commit}}"],
            capture_output=True,
            check=False,
        )
        if held.returncode == 0:
            subprocess.run(
                ["git", "-C", str(sibling), "archive", "--format=tar", f"--output={archive}", rev],
                check=True,
            )
        else:
            url = f"https://codeload.github.com/ltr8-io/{repository}/tar.gz/{rev}"
            with urllib.request.urlopen(url, timeout=60) as response:
                archive.write_bytes(response.read())
        unpacked.mkdir()
        with tarfile.open(archive) as tar:
            tar.extractall(unpacked, filter="data")
        if held.returncode != 0:
            # GitHub's tarball holds one directory, named for the repository and the commit.
            (unpacked,) = unpacked.iterdir()
        try:
            unpacked.rename(tree)
        except OSError:
            if not tree.is_dir():
                raise
    return tree


def maven_jar(group: str, artifact: str, version: str) -> Path:
    """The jar of ``group:artifact:version`` from Maven Central, held to the SHA-1 Central keeps
    beside it. It is kept under ``SOURCES``, and put there by a rename, as :func:`ltr8_source` keeps
    a tree."""
    jar = SOURCES / f"{artifact}-{version}.jar"
    if jar.is_file():
        return jar
    url = f"{MAVEN_CENTRAL}/{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}.jar"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    with urllib.request.urlopen(f"{url}.sha1", timeout=60) as response:
        sha1 = response.read().decode("ascii").split()[0]
    if hashlib.sha1(data).hexdigest() != sha1:
        raise SystemExit(f"{url} does not match its SHA-1 {sha1}")
    SOURCES.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=SOURCES, delete=False) as stage:
        stage.write(data)
    os.replace(stage.name, jar)
    return jar


GIT_DEPENDENCY = re.compile(
    r"\s*[A-Za-z0-9._-]+\s*@\s*git\+https://github\.com/ltr8-io/([A-Za-z0-9._-]+?)(?:\.git)?"
    r"@([0-9a-f]{7,40})\s*"
)
"""A dependency of the Python port on an ltr8 library by git, held to a commit."""


def python_path() -> list[str]:
    """The ``src`` of each ltr8 library the Python port names by git in its ``pyproject.toml``, at
    the commit it names there, the port's one pin, to go on the path beside the port's own. A port
    whose ``src`` has no ``pyproject.toml`` beside it is read by that of the port's sibling path, as
    the mutation check's copies are."""
    project = PYTHON_SRC.parent / "pyproject.toml"
    if not project.is_file():
        project = HUB.parent / "ltr8-iregex-python" / "pyproject.toml"
    if not project.is_file():
        return []
    dependencies = tomllib.loads(project.read_text())["project"].get("dependencies", [])
    path = []
    for dependency in dependencies:
        found = GIT_DEPENDENCY.fullmatch(dependency)
        if found is None:
            raise SystemExit(f"{project}: the runners read no dependency but an ltr8 one by git")
        path.append(str(ltr8_source(*found.groups(), PYTHON_SRC.parent) / "src"))
    return path


PORTS = ("python", "typescript", "java", "rust", "go")

HOLDS_NO_SURROGATE = frozenset({"rust", "go"})
"""The ports whose strings hold no lone surrogate, so that a pattern or an input with one cannot be
put to them."""

READS_ZERO_AS_UNSET = frozenset({"go"})
"""The ports that read a ``max_length`` of 0 as one not set, where every other makes no parser."""

ASKS_ONCE_A_PLACE = frozenset({"go"})
"""The ports that ask a source once at a place of the input, where every other asks at each
instruction that a category decides."""

CUTS_LONG_ANSWER = frozenset({"go"})
"""The ports whose message for a bad answer shows no more than its first 64 code points."""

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


BAD_TYPES = ["number", "null", "object", "bool", "undefined", "array"]
"""The values that are no string a ``badtype`` source answers, in the contract's order."""

JAVA_SURROGATE = 19
"""``Character.SURROGATE``: the Java's ``Cs``, which no scalar value has and the port refuses."""

JAVA_NOT_A_TYPE = [17, -1, 31, -(2**31), 2**31 - 1]
"""Ints that are no ``Character.getType`` constant: the Java runner's answer where another port's
source answers a string that is no category or a value that is no string. The constants fill 0 to
30 but for 17."""


def java_bad_answer(spec: dict) -> int | None:
    """The int the Java runner's ``badstr`` or ``badtype`` source answers at ``spec["at"]``, or
    None where that answer is a category the Java admits (README.md, "The Java's sources")."""
    if spec["kind"] == "badtype":
        return JAVA_NOT_A_TYPE[BAD_TYPES.index(spec["val"]) % len(JAVA_NOT_A_TYPE)]
    alias = to_str(spec["ans"])
    if alias in CATS29:
        return None
    if alias == "Cs":
        return JAVA_SURROGATE
    return JAVA_NOT_A_TYPE[sum(spec["ans"]) % len(JAVA_NOT_A_TYPE)]


def hash_cat(cp: int) -> str:
    """The shared source, the same in every runner: ``CATS29[(cp * 7919 + cp // 13) % 29]``."""
    return CATS29[(cp * 7919 + cp // 13) % 29]


DEFAULT_MAX_LENGTH = 1024
"""The longest pattern a port reads where its caller names no other."""

LONGEST = 8192
"""The greatest ``max_length`` a caller may name."""


def length(cps: list[int]) -> int:
    """The length of a text in code points, a lone surrogate counting one: what a limit on a
    pattern's length counts (``cases/README.md``, The length of a pattern)."""
    return len(cps)


def raised(cps: list[int]) -> dict | None:
    """The options under which every port reads a pattern whatever its length: none for one the
    default admits, else the greatest ``max_length``. A pattern past that is refused by
    every port, so a corpus that means to ask anything else of it is at fault."""
    n = length(cps)
    if n > LONGEST:
        raise ValueError(f"a pattern of {n} code points is past {LONGEST}, and no port reads it")
    return {"max_length": LONGEST} if n > DEFAULT_MAX_LENGTH else None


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


def holds_surrogate(code_points: list[int]) -> bool:
    return any(0xD800 <= cp <= 0xDFFF for cp in code_points)


def cannot_answer(port: str, src) -> bool:
    """Whether the port's source has no way to give the bad answer ``src`` asks of it. The Rust's
    answers a type of the 29 categories alone, and the Go's a string, which holds no lone
    surrogate."""
    if not isinstance(src, dict) or src["kind"] not in ("badstr", "badtype"):
        return False
    if port == "go":
        return src["kind"] == "badtype" or holds_surrogate(src["ans"])
    return port == "rust"


def read_results(path: str | Path) -> tuple[dict[int, dict], list[int]]:
    """A runner's results by the id of their case, and the ids it wrote more than one row for."""
    results: dict[int, dict] = {}
    repeated = []
    with open(path) as f:
        for row in map(json.loads, f):
            if row["id"] in results:
                repeated.append(row["id"])
            results[row["id"]] = row
    return results, repeated
