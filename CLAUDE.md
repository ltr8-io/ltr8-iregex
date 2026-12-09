# ltr8-iregex — the project hub

This directory is the hub of ltr8-iregex, an implementation of I-Regexp (RFC 9485) in several
languages that must behave identically: each refuses the same patterns at the same position with
the same description and message, and matches the same strings. The project is managed from here.
The hub keeps track of issues and fixes across the repositories, holds the conformance suite, and
records what each port has released. It holds no implementation. Work on any port starts here.

`README.md` is the account anyone arriving from a port reads; its table of ports is the record of
what is released. `CONTRIBUTING.md` is the rule for third parties.

The project's documentation is published at https://ltr8.io. Another agent tracks this repository
for changes and updates the website from them, so what is on the hub's `main` is the website's
source. The manager does not edit the website: what the website should say is written here.

The hub is `ltr8-io/ltr8-iregex`. The ports it manages:

| Port | Directory | Repository | Package |
|---|---|---|---|
| Java (the original) | `../ltr8-iregex-java` | `ltr8-io/ltr8-iregex-java` | `io.ltr8:ltr8-iregex`, Maven Central |
| TypeScript | `../ltr8-iregex-typescript` | `ltr8-io/ltr8-iregex-typescript` | `@ltr8/iregex`, npm |
| Python | `../ltr8-iregex-python` | `ltr8-io/ltr8-iregex-python` | `ltr8-iregex`, PyPI |

A new port's directory is `../ltr8-iregex-<language>` and its repository
`ltr8-io/ltr8-iregex-<language>`.

Each port's own `CLAUDE.md` governs work in it: its build, its conventions, its invariants and its
release. This file does not restate them. Where a port has a flow of its own, work there follows
it: the Java's code work goes through its `/shipit` skill (`.claude/skills/shipit`).

## How the manager works

The manager is a Claude session opened in this directory.

- It reads, designs, and writes one brief for each piece of work, then passes the implementation to
  a subagent running the Opus model. The brief is all the agent knows: the goal, the contract, the
  files to read, and what is ruled out.
- It reviews what comes back line by line, and verifies it by running it before reporting it.
- A library and its tests go to separate agents working from one contract, so that the tests are an
  independent reading of it.
- An independent check follows a port or a change of behaviour: a differential run against another
  port, a mutation check of the tests.
- Every commit, merge, tag, publish, and change of a repository's settings waits for the owner's
  word, each time. Approval of one is not approval of the next.
- Publishing to a registry is always the owner's own act: approving a deployment, an npm stage, a
  Central deployment. No agent takes it.

## Issues

- Issues live in the hub only. Issues are switched off on every port's repository; a report about
  any port, or about the project, is filed at https://github.com/ltr8-io/ltr8-iregex/issues.
- A hub issue is labelled with the ports it affects, and links the pull request that fixes it in
  each.
- The labels, each with its description on GitHub:

  | Label | Description |
  |---|---|
  | `port: java` | Affects the Java port |
  | `port: typescript` | Affects the TypeScript port |
  | `port: python` | Affects the Python port |
  | `all ports` | Affects every port |
  | `conformance` | The conformance suite or a disagreement between ports |
  | `hub` | The hub itself: its documents, its process |
  | `new port` | A port to another language |

- `all ports` stands in place of the per-port labels. It means every port in the README's table
  when the fix is released, a port added meanwhile included.
- There is a milestone for each project version, `X.Y.Z`.
- An issue that names ports is closed when its fix is released in every port it names, not when a
  pull request merges. A port's commits and pull request name the hub issue as
  `Refs ltr8-io/ltr8-iregex#N`, never with a closing keyword (`Closes`, `Fixes`), which would
  close it at the merge.
- An issue that names no port (`hub`, `conformance`) is closed when the change that settles it is
  on the hub's `main`. A `new port` issue is closed when the port has released the project
  version.

## A change, from issue to release

1. The hub issue: the defect or the goal, with its reproduction, labelled with the ports it
   affects, in the milestone of the project version that will ship it.
2. Where the defect is one of behaviour, the conformance case that shows it, added to
   `conformance/cases/` as its README says, and `conformance/tools/run_ports.py` failing it on each
   port that has the defect. Where the differential harness's generator can make such cases, it
   gains them too.
3. A pull request in each port affected, each made by that port's own `CLAUDE.md` and build. Each
   names the hub issue, and the hub issue links each.
4. All ports green. Each pull request merges on the owner's word for that pull request.
5. The release of the project version in every port, each by that port's own Releasing section, on
   the owner's word for that version. A port with nothing to change releases it too.
6. The README's table names the version each port has released, and the hub is tagged `vX.Y.Z`.

The exception is a change of prose alone in a port: its README, its `CLAUDE.md`, a comment. It
follows that port's own rule, needs no hub issue, and does not move the project version; what a
registry shows of it changes with the port's next release.

A change to the hub's own documents commits to the hub's `main` on the owner's word.

## Versions

- There is one project version, `X.Y.Z`. The same `X.Y.Z` means the same behaviour in every
  language, and passing the conformance suite at that version: every case of `conformance/cases/`,
  and, where the harness has a runner for the port, a differential run with no disagreement.
- The conformance suite at project version `X.Y.Z` is the hub at the tag `vX.Y.Z`.
- Each port holds a file `SUITE_PIN` naming the hub commit whose `conformance/cases/` it passes.
  The port's `scripts/fetch-suite.sh`, the same script in every port, copies `conformance/cases/`
  at that commit into the port's `.suite/cases/` and writes the commit to `.suite/PIN`: from the
  sibling `../ltr8-iregex` when it holds the commit, else from GitHub. Git ignores `.suite/`. The
  port's reader reads that copy, and fails when it is absent or `.suite/PIN` names another commit.
  At a release every port pins the same hub commit, and the hub's tag `vX.Y.Z` holds the same
  `conformance/cases/` tree as that commit.
- Every port in the README's table has its reader and its `SUITE_PIN`, and its CI fetches the suite
  and runs the reader. `conformance/tools/run_ports.py` shows the same from the hub, for every port
  at its `main`.
- A release is cut across all ports together. A port with nothing to change still releases that
  number.
- A fix that touches only one port, its packaging or its speed, still moves the project's version,
  and every port releases it.
- A prerelease is a port's own and carries no claim of alignment. Its spelling differs by
  ecosystem: `1.0.1-rc.0` on npm, `1.0.1rc1` on PyPI, `-SNAPSHOT` in Maven.
- A new port joins at the current project version, once it passes the suite.
- Where things stand: the project version is 1.0.0, released by every port. The next project
  version is 1.0.1. `main` is at 1.0.1-SNAPSHOT in the Java, 1.0.1-rc.0 in the TypeScript and
  1.0.1.dev0 in the Python.

## Adding a port

1. A hub issue labelled `new port`.
2. Read both references, the Java and the TypeScript: their READMEs, `CLAUDE.md` and tests. The
   Python was written against both, and its `CLAUDE.md` names the commit of each (`git describe`).
3. Settle the design and write the brief: the public surface in the language's idiom, what differs
   from the references and why, the minimum runtime, the build.
4. The library and its tests by separate agents, working from that brief. The tests include the
   port's reader of the conformance suite, written to `conformance/cases/README.md`, and the port
   holds a `SUITE_PIN`.
5. An independent differential run against an existing port (`conformance/differential/`),
   through a runner written to the harness's runner contract. With that runner,
   `conformance/tools/run_ports.py` runs the suite against the port from the hub.
6. `README.md` and `CLAUDE.md` modelled on the siblings': the same sections, and in `CLAUDE.md` the
   commit of each reference and a section saying where the port differs from them.
7. The repository `ltr8-io/ltr8-iregex-<language>`, created with the siblings' settings: public,
   Apache-2.0, the description `I-Regexp (RFC 9485) for <Language>: parse a pattern and match whole
   strings in linear time`, issues off, pull requests restricted to collaborators.
8. CI on the oldest runtime the package admits and on the newest released line, each with its own
   Unicode data.
9. A release candidate through a trusted publisher, with no token stored anywhere, approved by the
   owner.
10. The port added to the README's table, to the table of ports above, and as a label
    `port: <language>`.
11. Then the release that aligns it: the current project version, once it passes the suite at the
    hub commit the other ports pin.

## Conformance

- Conformance is defined by a suite kept in the hub, under `conformance/`.
- `conformance/cases/` holds the suite's cases: JSON files of patterns, inputs and verdicts, one a
  family, which every port must answer as stated. Its `README.md` is the contract a port's reader
  is written to: how to find, read and judge each case, what a reader reports and what a port
  claims. It holds 15,916 cases in ten families; the 13,524 of `corpus.json` are drawn from the
  differential generator with the answers every port gives.
- `conformance/tools/` keeps the suite. `check.py` validates it without any port; `run_ports.py`
  runs every case against the three ports through the harness's runners; `write_cases.py` and
  `freeze.py` write its families; `stable.py` derives the code points whose category every host
  agrees on; `mutants.py` runs it on the harness's mutants of the Python port. The hub's CI
  (`.github/workflows/ci.yml`) runs the checker, the suite against each port's `main` and the
  harness's small run, on the oldest runtimes the ports admit and on the newest released lines.
- Each port's own reader passes every case, skipping none, at the hub commit `935ae26`, which
  every port's `SUITE_PIN` names: the Java port at commit `1151e54` (`ConformanceSuiteTest`), the
  TypeScript port at commit `7ea0a44` (`test/conformance.test.ts`) and the Python port at commit
  `14f8bce` (`tests/test_conformance_suite.py`). `run_ports.py` passes every case on the same
  commits from the hub. The suite alone catches 20 of the harness's 24 mutants; the four it misses
  are outside it, as its README says.
- Moving a port's pin is a change like any other: a hub issue, and a pull request in the port.
  Every port moves to the same commit.
- `conformance/differential/` holds a differential harness. It generates a corpus of patterns and
  inputs, runs every port on it, and compares each pair's answers. It has a runner for each port
  in the README's table. Its `README.md` says how to run it, what it compares, what it does not
  cover, and the contract a new port's runner is written to.
- `python3 conformance/differential/run.py` is the entry point. Its default run, about 7,000
  patterns, takes seconds; `--full` runs the full corpus and the derived corpora, the run reported
  below. It exits 1 if anything disagrees.
- The full run found no disagreement between any two of the Java port at commit
  `d261f982a0542e11bae45c35af86a9ed160f947f`, the TypeScript port at commit
  `fedbc933e7373bf71eb26909acea1c573ee404b4` and the Python port at commit
  `361c8e58fac09d5300d5fee83bff8eedeefdf8df`: for each pair, 498,434 patterns with 4,098,636
  inputs, and with the three derived corpora 976,532 patterns with 9,024,983 inputs. No port's
  source differs from its `v1.0.0` tag. The Java port answered alike on Java 21, 25, 26 and an
  early-access 28, and the Python port on Python 3.11, 3.13, 3.14 and 3.15. The harness's README
  gives the run's command and its counts.

## Contributions

Pull requests from third parties are not accepted, in the hub or in any port: a change is made by
the project across every port at once, from a hub issue. `CONTRIBUTING.md` says so to third
parties, and GitHub's setting that restricts pull-request creation to collaborators enforces it.

## Conventions

- **A comment says why, never what.** Present tense, current contract: no dates, no "used to", no
  "no longer". An edit deletes the comments it makes untrue.
- Plain voice: short declarative sentences, no marketing, no emoji. Prose wraps at 100 columns;
  tables and URLs may run longer.
- No literal control character in any file, nor a BOM, NEL, LS or PS: an escape where one must be
  shown.
- Every repository carries the project's copyright line, `Copyright (c) 2026, Litterat Pty Ltd.`,
  in its `NOTICE` and in its README's Licence section, where the company's name links to
  https://litterat.io.
- What is true is verified by running it before it is written down: a version from the registry
  or the build file, a link by following it, a figure from a run.
