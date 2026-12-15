"""The shared category source, code-point helpers and the locations of the ports.

A port's location comes from an environment variable, else the hub's sibling directory:

- ``IREGEX_PYTHON_SRC``: the Python port's ``src`` (default ``<hub>/../ltr8-iregex-python/src``).
- ``IREGEX_TYPESCRIPT``: the TypeScript port (default ``<hub>/../ltr8-iregex-typescript``).
- ``IREGEX_JAVA``: the Java port (default ``<hub>/../ltr8-iregex-java``).
- ``IREGEX_RUST``: the Rust port (default ``<hub>/../ltr8-iregex-rust``).
- ``IREGEX_GO``: the Go port (default ``<hub>/../ltr8-iregex-go``).

A port's dependency on another ltr8 library is read from the port's own manifest: by git at a
commit, it is fetched by :func:`ltr8_source`; released, from its registry, by :func:`maven_jar`,
:func:`pypi_library` or :func:`crates_io_crate`. Each is a :class:`Dependency`, which says for the
run's report what the port was built with.

``IREGEX_PYTHON_PATH`` is set by ``run.py``, ``mutation_check.py``, ``../tools/run_ports.py`` and
``../tools/mutants.py`` for their runners: the Python port's dependencies as the run resolved them
once (:func:`python_path`).
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.request
import zipfile
from pathlib import Path
from typing import NamedTuple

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
one released by its version, or a crate by its checksum."""

MAVEN_CENTRAL = "https://repo1.maven.org/maven2"
PYPI = "https://pypi.org/pypi"
CRATES = "https://static.crates.io/crates"
CRATES_INDEX = "https://index.crates.io"


class Dependency(NamedTuple):
    """An ltr8 library a port is built with: where its tree, its jar or its unpacked wheel is, and
    what it is and where it came from, as a run reports it, such as
    ``ltr8-unicode-units 1.0.0 (PyPI, sha256 ...)``."""

    path: Path
    origin: str


def git_origin(repository: str, rev: str) -> str:
    return f"{repository} (git, rev {rev})"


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


def maven_jar(group: str, artifact: str, version: str) -> Dependency:
    """The jar of ``group:artifact:version`` from Maven Central, held to the SHA-1 Central keeps
    beside it. It is kept under ``SOURCES``, and put there by a rename, as :func:`ltr8_source` keeps
    a tree."""
    jar = SOURCES / f"{artifact}-{version}.jar"
    if jar.is_file():
        sha1 = hashlib.sha1(jar.read_bytes()).hexdigest()
        return Dependency(jar, f"{artifact} {version} (Maven Central, sha1 {sha1})")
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
    return Dependency(jar, f"{artifact} {version} (Maven Central, sha1 {sha1})")


CRATE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
"""A crate's name, as crates.io admits one."""

SEMVER = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
"""A plain semver version: a release, with no pre-release and no build metadata."""

SHA256 = re.compile(r"[0-9a-f]{64}")
"""A SHA-256 as a lock file keeps a crate's checksum."""


def crates_io_crate(name: str, version: str, checksum: str) -> Dependency:
    """The source of the crate ``name`` at ``version`` from crates.io, held to ``checksum``, the
    SHA-256 a lock file keeps for it: crates.io's index must keep the same for that version, and
    the crate it serves must have it. A crate that depends on another is refused: an ltr8 library
    depends on nothing. It is unpacked under ``SOURCES``, by its checksum, and put there by a
    rename, as :func:`ltr8_source` keeps a tree. The name, the version and the checksum are held
    to their forms before any names a path, so that a lock's strings cannot name a tree outside
    ``SOURCES``, which would be taken unverified."""
    if not (
        CRATE_NAME.fullmatch(name) and SEMVER.fullmatch(version) and SHA256.fullmatch(checksum)
    ):
        raise SystemExit(f"no crate of crates.io is {name!r} {version!r}, checksum {checksum!r}")
    tree = SOURCES / f"{name}-{version}-{checksum}"
    if not tree.resolve().is_relative_to(SOURCES.resolve()):
        raise SystemExit(f"{tree} resolves outside {SOURCES}")
    held = Dependency(tree, f"{name} {version} (crates.io, checksum {checksum})")
    if tree.is_dir():
        return held
    # The sparse index files a name of four or more characters under its first two and next two.
    with urllib.request.urlopen(f"{CRATES_INDEX}/{name[:2]}/{name[2:4]}/{name}", timeout=60) as f:
        entries = [json.loads(line) for line in f.read().decode().splitlines() if line]
    named = [e for e in entries if e["vers"] == version]
    if len(named) != 1:
        raise SystemExit(f"crates.io's index has no {name} {version}")
    (entry,) = named
    if entry["cksum"] != checksum:
        raise SystemExit(
            f"the checksum locked for {name} {version}, {checksum}, is not crates.io's,"
            f" {entry['cksum']}"
        )
    if any(d.get("kind") != "dev" for d in entry["deps"]):
        raise SystemExit(f"{name} {version} depends on another crate")
    url = f"{CRATES}/{name}/{name}-{version}.crate"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != checksum:
        raise SystemExit(f"{url} does not match its checksum {checksum}")
    SOURCES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SOURCES) as stage:
        unpacked = Path(stage) / "tree"
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            tar.extractall(unpacked, filter="data")
        try:
            # A .crate holds one directory, named for the crate and its version.
            (unpacked / f"{name}-{version}").rename(tree)
        except OSError:
            if not tree.is_dir():
                raise
    return held


GIT_DEPENDENCY = re.compile(
    r"\s*[A-Za-z0-9._-]+\s*@\s*git\+https://github\.com/ltr8-io/([A-Za-z0-9._-]+?)(?:\.git)?"
    r"@([0-9a-f]{7,40})\s*"
)
"""A dependency of the Python port on an ltr8 library by git, held to a commit."""


RELEASED_DEPENDENCY = re.compile(r"\s*(ltr8-[a-z0-9-]+)\s*([<>=!~][<>=!~0-9., ]*)")
"""A dependency of the Python port on an ltr8 library released on PyPI, by a version specifier."""

CLAUSE = re.compile(r"\s*(==|!=|~=|<=|>=|<|>)\s*([0-9]+(?:\.[0-9]+)*)\s*")
"""A clause of such a specifier, against a final release: no wildcard, and no pre-release."""


def satisfies(version: tuple[int, ...], clauses: list[tuple[str, tuple[int, ...]]]) -> bool:
    """Whether the final release ``version`` meets every clause, as PEP 440 compares releases: the
    shorter padded with zeros."""
    for op, bound in clauses:
        width = max(len(version), len(bound))
        v, b = version + (0,) * (width - len(version)), bound + (0,) * (width - len(bound))
        met = {
            "==": v == b,
            "!=": v != b,
            "<=": v <= b,
            ">=": v >= b,
            "<": v < b,
            ">": v > b,
            "~=": v >= b and v[: len(bound) - 1] == b[: len(bound) - 1],
        }[op]
        if not met:
            return False
    return True


def pypi_library(name: str, specifier: str) -> Dependency:
    """The newest final release of ``name`` on PyPI that ``specifier`` admits, and is not yanked:
    its one pure-Python wheel, held to the SHA-256 PyPI keeps for it, unpacked under ``SOURCES``
    by a rename, as :func:`ltr8_source` keeps a tree, to go on the path. A wheel that requires
    another distribution is refused: an ltr8 library depends on nothing."""
    clauses = []
    for clause in specifier.split(","):
        found = CLAUSE.fullmatch(clause)
        if found is None or (found[1] == "~=" and "." not in found[2]):
            raise SystemExit(f"the runners read no version specifier {specifier!r} of {name}")
        clauses.append((found[1], tuple(map(int, found[2].split(".")))))
    with urllib.request.urlopen(f"{PYPI}/{name}/json", timeout=60) as response:
        releases = json.load(response)["releases"]
    admitted = [
        (tuple(map(int, version.split("."))), version)
        for version, files in releases.items()
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version)
        and files
        and not any(f.get("yanked") for f in files)
        and satisfies(tuple(map(int, version.split("."))), clauses)
    ]
    if not admitted:
        raise SystemExit(f"PyPI has no release of {name} that {specifier!r} admits")
    version = max(admitted)[1]
    wheels = [
        f
        for f in releases[version]
        if f["packagetype"] == "bdist_wheel" and f["filename"].endswith("-py3-none-any.whl")
    ]
    if len(wheels) != 1:
        raise SystemExit(f"{name} {version} on PyPI has no one pure-Python wheel")
    (wheel,) = wheels
    sha256 = wheel["digests"]["sha256"]
    tree = SOURCES / f"{name}-{version}-py3-none-any"
    held = Dependency(tree, f"{name} {version} (PyPI, sha256 {sha256})")
    if tree.is_dir():
        return held
    with urllib.request.urlopen(wheel["url"], timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"{wheel['url']} does not match its SHA-256")
    SOURCES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SOURCES) as stage:
        unpacked = Path(stage) / "tree"
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(unpacked)
        for metadata in unpacked.glob("*.dist-info/METADATA"):
            for line in metadata.read_text().splitlines():
                if line.startswith("Requires-Dist:") and "extra ==" not in line:
                    raise SystemExit(f"{name} {version} requires another distribution: {line}")
        try:
            unpacked.rename(tree)
        except OSError:
            if not tree.is_dir():
                raise
    return held


PYTHON_PATH = "IREGEX_PYTHON_PATH"
"""What a run sets for its runners: the paths of :func:`python_dependencies`, as the run resolved
and reported them, joined by ``os.pathsep``."""


def python_dependencies(src: Path = PYTHON_SRC) -> list[Dependency]:
    """What the ``pyproject.toml`` of the Python port in ``src`` names, to go on the path beside
    the port's own: each ltr8 library named by git, its ``src`` at the commit named there, the
    port's one pin, and each released on PyPI, its newest release the specifier admits. A copy of
    the port's package, whose ``src`` has no ``pyproject.toml`` beside it, as the mutation tools
    make, is read by that of the port in :data:`PYTHON_SRC`."""
    project = src.parent / "pyproject.toml"
    if not project.is_file():
        project = PYTHON_SRC.parent / "pyproject.toml"
    if not project.is_file():
        return []
    dependencies = tomllib.loads(project.read_text())["project"].get("dependencies", [])
    held = []
    for dependency in dependencies:
        if found := GIT_DEPENDENCY.fullmatch(dependency):
            repository, rev = found.groups()
            tree = ltr8_source(repository, rev, src.parent)
            held.append(Dependency(tree / "src", git_origin(repository, rev)))
        elif found := RELEASED_DEPENDENCY.fullmatch(dependency):
            held.append(pypi_library(*found.groups()))
        else:
            raise SystemExit(
                f"{project}: the runners read no dependency but an ltr8 one, by git at a commit or"
                f" released on PyPI: {dependency!r}"
            )
    return held


def resolve_python_dependencies(src: Path = PYTHON_SRC) -> list[str]:
    """Resolves :func:`python_dependencies` once for a run, sets :data:`PYTHON_PATH` to them, so
    that every runner the run starts, every shard included, takes what the run reports rather than
    resolving a specifier again, and returns their origins, for the run's report."""
    dependencies = python_dependencies(src)
    os.environ[PYTHON_PATH] = os.pathsep.join(str(d.path) for d in dependencies)
    return [d.origin for d in dependencies]


def python_path() -> list[str]:
    """The Python port's dependencies, to go on the path: those of :data:`PYTHON_PATH` where a run
    set it, so that every shard runs with what the run reports, and otherwise resolved here."""
    if (paths := os.environ.get(PYTHON_PATH)) is not None:
        return paths.split(os.pathsep) if paths else []
    return [str(d.path) for d in python_dependencies()]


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
