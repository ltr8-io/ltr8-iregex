"""Runs the whole suite against the ports through the differential harness's runners, and checks
every port's answer against every case's expectation.

usage: run_ports.py [--ports PORT[,PORT]...] [--cases DIR] [--out DIR] [--jobs N]
                    [--python PY] [--also-python PY]... [--python-src DIR]
                    [--node NODE] [--typescript-dist]
                    [--jdk DIR] [--also-jdk DIR]...

Each case becomes one line of the harness's corpus (``../differential/README.md``, "The runner
contract"): its pattern, its matches then its rejects as the inputs, the shared source, or the
port's default where the case names none, and the lengths it states. Every runner the harness has
runs the whole corpus, and each answer is held to the case: a refusal's description, position and
message exactly, an acceptance's verdict on each input. A port that has no limit on a pattern's
length is not held to a case a length or an option refuses: the cases so left out are counted, and
no other is left out. ``--ports`` chooses any of ``python``, ``typescript`` and ``java`` (default
all three); ``--also-python`` and ``--also-jdk`` run the Python port again on another interpreter
and the Java port on another JDK, each held to the cases alike. ``--python-src`` runs the Python
port from another ``src`` directory, as the mutation check does.
The ports are found as the harness finds them. Exits 1 if any port fails any case, naming each.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "differential"))

from common import JAVA, PYTHON_SRC, TYPESCRIPT
from harness import java_runner, python_runner, run_sharded, typescript_runner
from run import git_state, java_classes, jdk_tool, typescript_library, version_of

from suite import CASES, HERE, code_points, load_suite

PORTS = ("python", "typescript", "java")

HOW = {
    "acc": "accepted",
    "ref": "refused as no I-Regexp",
    "con": "refused for its length",
    "opt": "refused for its options",
}
"""What each of a runner's answers, but a crash, is."""


def corpus_of(suite: list[tuple[Path, dict]], path: Path) -> list[dict]:
    """Writes the suite as a corpus for the runners, and returns its cases in corpus order."""
    cases = []
    with path.open("w", encoding="ascii") as out:
        for _, family in suite:
            for case in family["cases"]:
                expected = case.get("accepted") or {}
                inputs = expected.get("matches", []) + expected.get("rejects", [])
                line: dict = {
                    "id": len(cases),
                    "f": family["family"],
                    "p": code_points(case["pattern"]),
                    "in": [code_points(s) for s in inputs],
                }
                if case.get("categories") != "shared":
                    line["src"] = "default"
                if "options" in case or of_length(case):
                    line["o"] = case.get("options", {})
                out.write(json.dumps(line, separators=(",", ":")) + "\n")
                cases.append(case)
    return cases


def of_length(case: dict) -> bool:
    """Whether the pattern's length, or the options that state one, refuse the case."""
    return "refused" in case and "position" not in case["refused"]


def left_out(case: dict, result: dict | None) -> bool:
    """Whether the case asks a limit on a pattern's length of a port that has none. Such a port
    reads every other case without the options it states, and is held to its answer."""
    return of_length(case) and result is not None and result.get("lim") is False


def differ(got: dict, want: dict) -> str | None:
    """What of a refusal is not the case's."""
    wrong = [k for k in want if got[k] != want[k]]
    return "; ".join(f"{k} {got[k]!r}, not {want[k]!r}" for k in wrong) or None


def judge(case: dict, result: dict | None) -> str | None:
    """What is wrong with one port's answer to one case, or None if it is the case's."""
    if result is None:
        return "no answer"
    if result.get("encodingProblem"):
        return "the runner could not hold the pattern or an input"
    if result["r"] == "crash":
        return f"crashed: {result['x']}"
    if left_out(case, result):
        return None
    if of_length(case):
        want = case["refused"]
        if "options" in want:
            return None if result["r"] == "opt" else "a parser is made of options that make none"
        if result["r"] != "con":
            return f"{HOW[result['r']]}, where a length refuses the case"
        got = {"constraint": result["c"], "description": result["d"], "message": result["msg"]}
        return differ(got, want)
    if "refused" in case:
        want = case["refused"]
        if result["r"] != "ref":
            return f"{HOW[result['r']]}, where the case is refused"
        got = {"description": result["d"], "position": result["pos"], "message": result["msg"]}
        return differ(got, want)
    if result["r"] != "acc":
        why = result.get("d", "its options")
        return f"{HOW[result['r']]} ({why!r}), where the case is accepted"
    want = case["accepted"]
    verdicts = [True] * len(want["matches"]) + [False] * len(want["rejects"])
    for i, (got, expected) in enumerate(zip(result["m"], verdicts, strict=True)):
        if got is not expected:
            kind = "matches" if expected else "rejects"
            index = i if expected else i - len(want["matches"])
            return f"{kind}[{index}]: answered {json.dumps(got)}"
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--ports", default=",".join(PORTS))
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--python", default="python3")
    parser.add_argument("--also-python", action="append", default=[])
    parser.add_argument("--python-src", type=Path)
    parser.add_argument("--node", default="node")
    parser.add_argument("--typescript-dist", action="store_true")
    parser.add_argument("--jdk", type=Path)
    parser.add_argument("--also-jdk", type=Path, action="append", default=[])
    args = parser.parse_args()
    ports = [p for p in PORTS if p in args.ports.split(",")]
    if not ports or len(ports) != len(args.ports.split(",")):
        parser.error(f"--ports names one or more of {', '.join(PORTS)}")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    suite = load_suite(args.cases)
    corpus = out / "suite.jsonl"
    cases = corpus_of(suite, corpus)
    jdk = args.jdk or (Path(os.environ["JAVA_HOME"]) if os.environ.get("JAVA_HOME") else None)

    hosts: list[tuple[str, list[str], dict | None]] = []
    versions: dict = {"cases": len(cases)}
    if "python" in ports:
        src = (args.python_src or PYTHON_SRC).resolve()
        env = {"IREGEX_PYTHON_SRC": str(src)}
        versions["python port"] = git_state(src.parent)
        for i, python in enumerate([args.python, *args.also_python]):
            tag = "python" if i == 0 else f"python-{i}"
            versions[tag] = version_of(python)
            hosts.append((tag, python_runner(python), env))
    if "typescript" in ports:
        versions["typescript port"] = git_state(TYPESCRIPT)
        versions["typescript"] = version_of(args.node)
        library = typescript_library(out, args.typescript_dist)
        hosts.append(("typescript", typescript_runner(args.node, library), None))
    if "java" in ports:
        versions["java port"] = git_state(JAVA)
        classes = java_classes(out, jdk_tool(jdk, "javac"))
        javas = [jdk_tool(jdk, "java"), *(jdk_tool(home, "java") for home in args.also_jdk)]
        for i, java in enumerate(javas):
            tag = "java" if i == 0 else f"java-{i}"
            versions[tag] = version_of(java).split("\n")[0]
            hosts.append((tag, java_runner(java, classes), None))
    (out / "versions.json").write_text(json.dumps(versions, indent=1) + "\n")
    print(json.dumps(versions, indent=1))

    failed = lacking = False
    for tag, runner, env in hosts:
        results_path = out / f"suite.{tag}.jsonl"
        start = time.monotonic()
        run_sharded(runner, corpus, results_path, args.jobs, env)
        seconds = time.monotonic() - start
        with results_path.open() as f:
            results = {r["id"]: r for r in map(json.loads, f)}
        faults = [(case["id"], judge(case, results.get(i))) for i, case in enumerate(cases)]
        faults = [(cid, why) for cid, why in faults if why is not None]
        left = sum(left_out(case, results.get(i)) for i, case in enumerate(cases))
        print(f"\n## {tag}: {len(cases) - left - len(faults)} of {len(cases)} cases pass"
              f" ({seconds:.1f} s, {args.jobs} jobs)")  # fmt: skip
        if left:
            print(f"{left} cases left out: the port has no limit on a pattern's length")
            lacking = True
        for cid, why in faults:
            print(f"FAIL {cid}: {why[:400]}")
        failed |= bool(faults)
    passed = "every port passes every case" + (" it is held to" if lacking else "")
    print(f"\n{passed}" if not failed else "\nFAILURES: see above")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
