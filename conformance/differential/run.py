"""Generates a corpus, runs the ports on it, and compares the answers of each pair of ports.

usage: run.py [--full] [--ports PORT,PORT[,PORT]...] [--out DIR] [--jobs N]
              [--python PY] [--also-python PY]... [--low-recursion]
              [--node NODE] [--typescript-dist]
              [--jdk DIR] [--also-jdk DIR]... [--small-stack]
              [--rustc RUSTC] [--go GO]
              [--scale S] [--fixed-stride K]

``--ports`` chooses two or more of ``python``, ``typescript``, ``java``, ``rust`` and ``go``
(default all). Without ``--full`` the corpus is small (a few thousand patterns). ``--full`` is the
full corpus, its derived corpora (calllog, padded, padcount), the Python run again with a low
recursion limit and the Java and the Rust runs again on a small stack. ``--also-python`` runs the
Python side of the corpus again on another interpreter, and ``--also-jdk`` the Java side on another
JDK, which must answer exactly as the first does. ``--jdk`` names the JDK home that compiles and
runs the Java side (default ``JAVA_HOME``, else ``javac`` and ``java`` from the PATH), ``--rustc``
the compiler of the Rust side (default ``rustc`` from the PATH), and ``--go`` the go command of the
Go side (default ``go`` from the PATH). All output goes to ``--out`` (default ``out/`` beside this
script). Exits 1 if any comparison finds a disagreement.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from common import (
    GO,
    HERE,
    JAVA,
    PORTS,
    PYTHON_SRC,
    RUST,
    SEMVER,
    SHA256,
    TYPESCRIPT,
    crates_io_crate,
    git_origin,
    ltr8_source,
    maven_jar,
    resolve_python_dependencies,
)
from harness import (
    compare,
    go_runner,
    java_runner,
    python_runner,
    run_sharded,
    rust_runner,
    typescript_runner,
)


def git_state(repo: Path) -> dict:
    def git(*args: str) -> str:
        command = ["git", "-C", str(repo), *args]
        done = subprocess.run(command, capture_output=True, text=True, check=False)
        return done.stdout.strip()

    return {
        "path": str(repo),
        "commit": git("rev-parse", "HEAD"),
        "describe": git("describe", "--tags", "--always"),
        "uncommitted changes": bool(git("status", "--porcelain")),
        "uncommitted changes under src": bool(git("status", "--porcelain", "--", "src")),
    }


def version_of(*command: str) -> str:
    done = subprocess.run([*command, "--version"], capture_output=True, text=True, check=False)
    return (done.stdout + done.stderr).strip()


def jdk_tool(home: Path | None, tool: str) -> str:
    """``tool`` from the JDK at ``home``, or from the PATH when ``home`` is None."""
    return tool if home is None else str(home / "bin" / tool)


def typescript_library(out: Path, use_dist: bool) -> Path:
    """A fresh ESM build of the TypeScript port's src/, made with the port's own esbuild into the
    output directory; or, asked for, the port's dist/index.js as it stands."""
    if use_dist:
        return TYPESCRIPT / "dist" / "index.js"
    esbuild = TYPESCRIPT / "node_modules" / ".bin" / "esbuild"
    if not esbuild.exists():
        raise SystemExit(f"{esbuild} is missing: run npm ci in the port, or pass --typescript-dist")
    library = out / "typescript" / "index.js"
    subprocess.run(
        [str(esbuild), str(TYPESCRIPT / "src" / "index.ts"), "--bundle", "--format=esm",
         "--target=es2023", f"--outfile={library}", "--log-level=warning"],
        check=True,
    )  # fmt: skip
    return library


JAVA_UNITS = re.compile(
    r'^[ \t]*implementation\("io\.ltr8:ltr8-unicode-units:([0-9A-Za-z.+-]+)"\)', re.MULTILINE
)
"""The Java port's dependency on ltr8-unicode-units in its build.gradle.kts, and its version, on a
line of its own and not commented out."""


def java_classes(out: Path, javac: str) -> tuple[Path, list[str]]:
    """The Java port's src/main/java and run_java.java, compiled fresh into the output directory
    for Java 21, so that every JDK from 21 on runs the same classes. The port is compiled on the
    class path, without its module-info.java, which the runner does not need. A port that names
    ltr8-unicode-units in ``UNITS_PIN`` is compiled with that library's source, which the port's
    ``scripts/fetch-units.sh`` puts in its ``.units/``. Otherwise the version its build.gradle.kts
    names is taken from Maven Central, and its jar put in ``jars``, on the class path of each
    compile and of :func:`harness.java_runner`. Returns the classes, and the origin of each
    dependency (:class:`common.Dependency`)."""
    classes = out / "java"
    shutil.rmtree(classes, ignore_errors=True)
    package = JAVA / "src" / "main" / "java" / "io" / "ltr8" / "iregex"
    sources = sorted(str(p) for p in package.glob("*.java"))
    if not sources:
        raise SystemExit(f"no Java sources in {package}: set IREGEX_JAVA to the Java port")
    lib, runner, jars = classes / "lib", classes / "runner", classes / "jars"
    jars.mkdir(parents=True)
    origins = []
    if (JAVA / "UNITS_PIN").is_file():
        units = JAVA / ".units" / "src" / "main" / "java" / "io" / "ltr8" / "unicode" / "units"
        found = sorted(str(p) for p in units.glob("*.java"))
        pin = (JAVA / "UNITS_PIN").read_text().strip()
        fetched = JAVA / ".units" / "PIN"
        held = fetched.read_text().strip() if fetched.is_file() else None
        if held is None:
            raise SystemExit(f"no {fetched}: run scripts/fetch-units.sh")
        if held != pin:
            raise SystemExit(
                f"{fetched} names {held}, not UNITS_PIN's {pin}: run scripts/fetch-units.sh"
            )
        if not found:
            raise SystemExit(f"no Java sources in {units}: run scripts/fetch-units.sh")
        sources += found
        origins.append(git_origin(UNITS_JAVA, pin))
    elif named := JAVA_UNITS.search(gradle := (JAVA / "build.gradle.kts").read_text()):
        jar, origin = maven_jar("io.ltr8", "ltr8-unicode-units", named.group(1))
        shutil.copy2(jar, jars / jar.name)
        origins.append(origin)
    elif any(
        "ltr8-unicode-units" in line and not line.lstrip().startswith("//")
        for line in gradle.splitlines()
    ):
        raise SystemExit(f"{JAVA / 'build.gradle.kts'} names ltr8-unicode-units by no version read")
    path = os.pathsep.join(str(j) for j in sorted(jars.glob("*.jar")))
    common = [javac, "--release", "21", "-encoding", "UTF-8", "-nowarn"]
    subprocess.run([*common, "-cp", path, "-d", str(lib), *sources], check=True)
    subprocess.run(
        [*common, "-cp", os.pathsep.join(filter(None, [str(lib), path])), "-d", str(runner),
         str(HERE / "run_java.java")],
        check=True,
    )  # fmt: skip
    return classes, origins


UNITS_JAVA = "ltr8-unicode-units-java"
"""The repository of ltr8-unicode-units for Java, which the Java port may name in ``UNITS_PIN``."""

UNITS_RUST = "ltr8-unicode-units-rust"
"""The repository of ltr8-unicode-units' Rust crate, which the Rust port may name by git."""


GOPRIVATE = "github.com/ltr8-io/*,ltr8.io/*"
"""The modules Go fetches from their repositories and never from its proxy or checksum database."""


CRATES_IO = "registry+https://github.com/rust-lang/crates.io-index"
"""The source cargo names a crate from crates.io by."""


def rust_units(build: Path, rustc: str) -> tuple[Path, str, str] | None:
    """The source of ltr8-unicode-units the Rust port names in its Cargo.toml, with that crate's
    edition and its origin (:class:`common.Dependency`); None if it names none. Named by git, it is
    the tree at the ``rev`` named there, the port's one pin. Named by a version, it is the crate of
    crates.io the port's Cargo.lock names, at its version and checksum; and where the lock names
    none, the one cargo resolves the version to, as it would for the port, in a package made for
    that in ``build``. Either must be a version the requirement admits."""
    cargo_toml = RUST / "Cargo.toml"
    dependency = tomllib.loads(cargo_toml.read_text()).get("dependencies", {})
    dependency = dependency.get("ltr8-unicode-units")
    if dependency is None:
        return None
    if isinstance(dependency, str):
        dependency = {"version": dependency}
    if "git" in dependency:
        rev = dependency.get("rev")
        if not rev:
            raise SystemExit(f"{cargo_toml} names ltr8-unicode-units without a git rev")
        tree = ltr8_source(UNITS_RUST, rev, RUST)
        edition = tomllib.loads((tree / "Cargo.toml").read_text())["package"]["edition"]
        return tree / "src" / "lib.rs", edition, git_origin(UNITS_RUST, rev)
    if "version" not in dependency or {"path", "registry", "registry-index"} & set(dependency):
        raise SystemExit(f"{cargo_toml} names ltr8-unicode-units by no git rev and no version")
    locked = units_locked(RUST / "Cargo.lock")
    if locked is None:
        locked = units_resolved(build, rustc, dependency["version"])
    if not cargo_admits(dependency["version"], locked[0]):
        raise SystemExit(
            f"ltr8-unicode-units {locked[0]} is locked, which {cargo_toml}'s requirement"
            f" {dependency['version']!r} does not admit"
        )
    tree, origin = crates_io_crate("ltr8-unicode-units", *locked)
    manifest = tomllib.loads((tree / "Cargo.toml").read_text())
    library = tree / manifest.get("lib", {}).get("path", "src/lib.rs")
    return library, manifest["package"].get("edition", "2015"), origin


def units_locked(lock: Path) -> tuple[str, str] | None:
    """The version and checksum of the ltr8-unicode-units of crates.io that the lock file ``lock``
    names; None if there is no such file or it names none."""
    if not lock.is_file():
        return None
    packages = tomllib.loads(lock.read_text()).get("package", [])
    named = [p for p in packages if p["name"] == "ltr8-unicode-units"]
    if not named:
        return None
    if len(named) != 1 or named[0].get("source") != CRATES_IO:
        raise SystemExit(f"{lock} names ltr8-unicode-units other than once from crates.io")
    (package,) = named
    version, checksum = package["version"], package.get("checksum")
    if checksum is None:
        raise SystemExit(f"{lock} keeps no checksum for ltr8-unicode-units {version}")
    if not SEMVER.fullmatch(version):
        raise SystemExit(f"{lock} locks ltr8-unicode-units at {version!r}, no plain semver version")
    if not SHA256.fullmatch(checksum):
        raise SystemExit(f"{lock} keeps {checksum!r} for ltr8-unicode-units, no SHA-256")
    return version, checksum


CARGO_CLAUSE = re.compile(r"\s*(\^|~|=|>=|>|<=|<)?\s*([0-9]+)(?:\.([0-9]+))?(?:\.([0-9]+))?\s*")
"""A clause of a cargo version requirement, against a release: no wildcard, and no pre-release."""


def cargo_admits(requirement: str, version: str) -> bool:
    """Whether the plain semver ``version`` meets every clause of ``requirement``, as cargo reads
    one: a bare version is a caret requirement, and a version given in part stands for every
    version it is a prefix of."""

    def bound(parts: list[int]) -> tuple[int, ...]:
        return (*parts, 0, 0)[:3]

    v = tuple(map(int, version.split(".")))
    for clause in requirement.split(","):
        found = CARGO_CLAUSE.fullmatch(clause)
        if found is None:
            raise SystemExit(f"the harness reads no version requirement {requirement!r}")
        op = found[1] or "^"
        given = [int(n) for n in found.groups()[1:] if n is not None]
        least = bound(given)
        # The least version past every one that ``given`` is a prefix of.
        past = bound([*given[:-1], given[-1] + 1])
        if op in "^~":
            # Caret: past the leftmost part that is not 0, or the last given where every one is 0.
            # Tilde: past the minor where it is given, else past the major.
            i = (
                next((i for i, n in enumerate(given) if n), len(given) - 1)
                if op == "^"
                else min(len(given), 2) - 1
            )
            met = least <= v < bound([*given[:i], given[i] + 1])
        else:
            met = {
                "=": least <= v < past,
                ">=": v >= least,
                ">": v >= past,
                "<=": v < past,
                "<": v < least,
            }[op]
        if not met:
            return False
    return True


def units_resolved(build: Path, rustc: str, version: str) -> tuple[str, str]:
    """The version and checksum of the ltr8-unicode-units that cargo, beside ``rustc`` or on the
    PATH, resolves ``version`` to on crates.io, in the lock file it writes for a package made for
    that in ``build``."""
    found = shutil.which(rustc)
    beside = Path(found).parent / "cargo" if found else None
    cargo = str(beside) if beside is not None and beside.is_file() else shutil.which("cargo")
    if cargo is None:
        raise SystemExit(f"no cargo beside {rustc} or on the PATH, to resolve ltr8-unicode-units")
    package = build / "units"
    (package / "src").mkdir(parents=True)
    (package / "src" / "lib.rs").write_text("")
    (package / "Cargo.toml").write_text(
        '[package]\nname = "units"\nversion = "0.0.0"\nedition = "2021"\n\n'
        f"[dependencies]\nltr8-unicode-units = {json.dumps(version)}\n"
    )
    subprocess.run(
        [cargo, "generate-lockfile", f"--manifest-path={package / 'Cargo.toml'}"],
        env={**os.environ, "RUSTC": found or rustc},
        check=True,
    )
    locked = units_locked(package / "Cargo.lock")
    if locked is None:
        raise SystemExit(f"cargo resolved ltr8-unicode-units {version} to no crate of crates.io")
    return locked


def rust_binary(out: Path, rustc: str) -> tuple[Path, list[str]]:
    """The Rust port's src/ and run_rust.rs, compiled fresh into the output directory. It is
    optimized, as a release is, and its arithmetic is checked as a debug build's is, so that an
    overflow is a crash the run reports and no number that has wrapped. A port that depends on
    ltr8-unicode-units is compiled against that crate, built first from the source
    :func:`rust_units` finds, as cargo would link it. Returns the binary, and the origin of each
    dependency (:class:`common.Dependency`)."""
    build = out / "rust"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    library = RUST / "src" / "lib.rs"
    if not library.is_file():
        raise SystemExit(f"no {library}: set IREGEX_RUST to the Rust port")
    checks = ["-C", "opt-level=3", "-C", "debug-assertions=on"]
    common = [rustc, "--edition", "2024", *checks]
    port, binary = build / "libltr8_iregex.rlib", build / "run_rust"
    externs: list[str] = []
    origins = []
    units = rust_units(build, rustc)
    if units is not None:
        source, edition, origin = units
        origins.append(origin)
        rlib = build / "libltr8_unicode_units.rlib"
        subprocess.run(
            [rustc, "--edition", edition, *checks, "--crate-type", "rlib",
             "--crate-name", "ltr8_unicode_units", "-o", str(rlib), str(source)],
            check=True,
        )  # fmt: skip
        externs = ["--extern", f"ltr8_unicode_units={rlib}", "-L", f"dependency={build}"]
    subprocess.run(
        [*common, "--crate-type", "rlib", "--crate-name", "ltr8_iregex", "-o", str(port),
         *externs, str(library)],
        check=True,
    )  # fmt: skip
    subprocess.run(
        [*common, "--extern", f"ltr8_iregex={port}", *externs, "-o", str(binary),
         str(HERE / "run_rust.rs")],
        check=True,
    )  # fmt: skip
    return binary, origins


def go_binary(out: Path, go: str) -> Path:
    """run_go.go built against the Go port's working tree, in a module made in the output directory.
    The ltr8 modules are private to Go, so that nothing here asks the proxy for one: it keeps the
    first copy of a module for good. The port's dependencies among them, ltr8-unicode-units by a
    pseudo-version, are fetched from their repositories."""
    if not (GO / "go.mod").is_file():
        raise SystemExit(f"no {GO / 'go.mod'}: set IREGEX_GO to the Go port")
    build = out / "go"
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    module = "ltr8.io/iregex"
    version = next(
        line for line in (GO / "go.mod").read_text().splitlines() if line.startswith("go ")
    )
    (build / "go.mod").write_text(
        f"module run_go\n\n{version}\n\nrequire {module} v0.0.0\n\n"
        f"replace {module} => {json.dumps(str(GO))}\n"
    )
    shutil.copy(HERE / "run_go.go", build / "main.go")
    binary = build / "run_go"
    env = {**os.environ, "GOPRIVATE": GOPRIVATE, "GOFLAGS": "-mod=mod", "GOWORK": "off"}
    subprocess.run([go, "build", "-o", str(binary), "."], cwd=build, env=env, check=True)
    return binary


def go_version(go: str) -> str:
    """The Go that builds the port, which its go.mod may make another than the one named."""
    done = subprocess.run([go, "version"], cwd=GO, capture_output=True, text=True, check=False)
    return (done.stdout + done.stderr).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--ports", default=",".join(PORTS))
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--python", default="python3")
    parser.add_argument("--also-python", action="append", default=[])
    parser.add_argument("--low-recursion", action="store_true")
    parser.add_argument("--node", default="node")
    parser.add_argument("--typescript-dist", action="store_true")
    parser.add_argument("--jdk", type=Path)
    parser.add_argument("--also-jdk", type=Path, action="append", default=[])
    parser.add_argument("--small-stack", action="store_true")
    parser.add_argument("--rustc", default="rustc")
    parser.add_argument("--go", default="go")
    parser.add_argument("--scale", type=float)
    parser.add_argument("--fixed-stride", type=int)
    args = parser.parse_args()
    ports = [p for p in PORTS if p in args.ports.split(",")]
    if len(ports) < 2 or len(ports) != len(args.ports.split(",")):
        parser.error(f"--ports names two or more of {', '.join(PORTS)}")
    scale = args.scale if args.scale is not None else 1.0 if args.full else 0.01
    stride = args.fixed_stride if args.fixed_stride is not None else 1 if args.full else 10
    out = args.out.resolve()
    (out / "results").mkdir(parents=True, exist_ok=True)
    # Written once the ports are built: a run that fails before then leaves no earlier run's.
    (out / "versions.json").unlink(missing_ok=True)
    jdk = args.jdk or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)
    java = jdk_tool(jdk, "java")
    also_java = [jdk_tool(home, "java") for home in args.also_jdk]

    versions: dict = {"ports": ports}
    if "python" in ports:
        versions["python port"] = git_state(PYTHON_SRC.parent)
        versions["python"] = [version_of(py) for py in [args.python, *args.also_python]]
    if "typescript" in ports:
        versions["typescript port"] = git_state(TYPESCRIPT)
        versions["node"] = version_of(args.node)
    if "java" in ports:
        versions["java port"] = git_state(JAVA)
        versions["java"] = [version_of(j).split("\n")[0] for j in [java, *also_java]]
    if "rust" in ports:
        versions["rust port"] = git_state(RUST)
        versions["rust"] = version_of(args.rustc)
    if "go" in ports:
        versions["go port"] = git_state(GO)
        versions["go"] = go_version(args.go)

    runners = {}
    if "python" in ports:
        versions["python dependencies"] = resolve_python_dependencies()
        runners["python"] = python_runner(args.python)
    if "typescript" in ports:
        runners["typescript"] = typescript_runner(
            args.node, typescript_library(out, args.typescript_dist)
        )
    stable_args = []
    if "java" in ports:
        classes, versions["java dependencies"] = java_classes(out, jdk_tool(jdk, "javac"))
        runners["java"] = java_runner(java, classes)
        stable_args += ["--java-classes", str(classes)]
        stable_args += [arg for j in [java, *also_java] for arg in ("--java", j)]
    if "python" in ports:
        stable_args += [arg for py in [args.python, *args.also_python] for arg in ("--python", py)]
    if "typescript" in ports:
        stable_args += ["--node", args.node]
    if "rust" in ports:
        binary, versions["rust dependencies"] = rust_binary(out, args.rustc)
        runners["rust"] = rust_runner(binary)
        stable_args += ["--rust", str(binary)]
    if "go" in ports:
        binary = go_binary(out, args.go)
        runners["go"] = go_runner(binary)
        stable_args += ["--go", str(binary)]
    (out / "versions.json").write_text(json.dumps(versions, indent=1) + "\n")
    print(json.dumps(versions, indent=1))

    stable = out / "stable.json"
    subprocess.run(
        [args.python, str(HERE / "stable_categories.py"), str(stable), *stable_args], check=True
    )
    corpus = out / "corpus.jsonl"
    subprocess.run(
        [args.python, str(HERE / "generate.py"), str(corpus), "--scale", str(scale),
         "--fixed-stride", str(stride), "--stable", str(stable)],
        check=True,
    )  # fmt: skip
    corpora = [corpus]
    if args.full:
        subprocess.run([args.python, str(HERE / "derive.py"), str(corpus), str(out)], check=True)
        corpora += [out / "calllog.jsonl", out / "padded.jsonl", out / "padcount.jsonl"]

    agree = True
    results = out / "results"
    for c in corpora:
        for port in ports:
            run_sharded(runners[port], c, results / f"{c.stem}.{port}.jsonl", args.jobs)
        for a, b in itertools.combinations(ports, 2):
            report = results / f"{c.stem}.{a}-{b}.compare.txt"
            pair = results / f"{c.stem}.{a}.jsonl", results / f"{c.stem}.{b}.jsonl"
            same, summary = compare(c, *pair, report, (a, b))
            agree &= same
            print(f"\n## {c.name}: {a} against {b}\n{summary}")

    reruns = []
    if "python" in ports:
        reruns += [("python", python_runner(py), f"python-{i}", py, None)
                   for i, py in enumerate(args.also_python, 1)]  # fmt: skip
        if args.full or args.low_recursion:
            env = {"IREGEX_LOW_RECURSION": "1"}
            reruns.append(("python", runners["python"], "python-low-recursion", args.python, env))
    if "java" in ports:
        reruns += [("java", java_runner(j, classes), f"java-{i}", j, None)
                   for i, j in enumerate(also_java, 1)]  # fmt: skip
    if args.full or args.small_stack:
        env = {"IREGEX_SMALL_STACK": "1"}
        reruns += [(port, runners[port], f"{port}-small-stack", runners[port][0], env)
                   for port in ("java", "rust") if port in ports]  # fmt: skip
    first = {port: runners[port][0] for port in ports}
    for port, runner, tag, program, env in reruns:
        rerun = results / f"corpus.{tag}.jsonl"
        run_sharded(runner, corpus, rerun, args.jobs, env)
        report = results / f"corpus.{tag}.compare.txt"
        same, summary = compare(corpus, rerun, results / f"corpus.{port}.jsonl", report, None)
        agree &= same
        print(f"\n## corpus.jsonl: {tag} ({program}) against {first[port]}, exactly\n{summary}")

    print("\nall agree" if agree else f"\nDISAGREEMENTS: see the .compare.txt files in {results}")
    sys.exit(0 if agree else 1)


if __name__ == "__main__":
    main()
