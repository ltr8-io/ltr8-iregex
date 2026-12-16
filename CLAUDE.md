# ltr8-iregex — the project hub

This repository is the hub of ltr8-iregex, an implementation of I-Regexp (RFC 9485) in several
languages that behave identically: each refuses the same patterns at the same position with the
same description and message, and matches the same strings. It holds what the ports share and none
of them owns, and the project is managed from here: its issues, its conformance suite and its
versions, for every port. It holds no implementation. `README.md` is the account anyone arriving
from a port reads, and its tables are the record of what is released. `CONTRIBUTING.md` is the rule
for third parties. This file is how to work here.

A session here manages the ports. It keeps them answering alike, holds what they share, keeps the
issues of every port, and gives a port's work to a worker. It writes no port's code itself. Work on
any port starts here.

The project's documentation is published at https://ltr8.io. Another agent tracks this repository
for changes and updates the website from them, so what is on `main` here is the website's source.
The manager does not edit the website: what the website should say is written here.

## The ports

The hub is `ltr8-io/ltr8-iregex`. Each port is its own repository, a sibling directory of this
one, with its own `CLAUDE.md`, build, history and release steps. Its issues are here.

| Port | Directory | Repository | Package |
|---|---|---|---|
| Java | `../ltr8-iregex-java` | `ltr8-io/ltr8-iregex-java` | `io.ltr8:ltr8-iregex`, Maven Central |
| TypeScript | `../ltr8-iregex-typescript` | `ltr8-io/ltr8-iregex-typescript` | `@ltr8/iregex`, npm |
| Python | `../ltr8-iregex-python` | `ltr8-io/ltr8-iregex-python` | `ltr8-iregex`, PyPI |
| Rust | `../ltr8-iregex-rust` | `ltr8-io/ltr8-iregex-rust` | `ltr8-iregex`, for crates.io; nothing is released |
| Go | `../ltr8-iregex-go` | `ltr8-io/ltr8-iregex-go` | the module `ltr8.io/iregex`; nothing is released |

A new port's directory is `../ltr8-iregex-<language>` and its repository
`ltr8-io/ltr8-iregex-<language>`.

A port's own `CLAUDE.md` governs work in it: its build, its conventions, its invariants, its checks
before a pull request (its section Shipping a change) and its release. This file does not restate
them.

## What is here, and what is not

| Here | In a port |
|---|---|
| `conformance/cases/` — the suite's cases, and its `README.md`, the contract a reader is written to | its reader, its `SUITE_PIN` and its `scripts/fetch-suite.sh` |
| `conformance/tools/` — the suite's checker, its writers, and `run_ports.py` | its own tests |
| `conformance/differential/` — the differential harness, a runner for each port, and the comparer's allowances | its own probes and benchmarks |
| `docs/surface.md` — each public name in each language | its public surface and its README |
| `docs/differences.md` — where the ports differ on purpose | its design, in its `CLAUDE.md` |
| `docs/adding-a-port.md` — what a new port is and holds | how its build does each |
| `docs/releasing.md` — the rules every release keeps | its release steps and its registry |
| `.claude/skills/port-work`, `.claude/skills/conformance` — the manager's flows | its `CLAUDE.md`, Shipping a change |
| the issues, for every port, with their labels and milestones | none: its repository takes no issues |
| `CONTRIBUTING.md` — the rule for third parties | a `CONTRIBUTING.md` that points here |

## The rules

- **No port is the reference; RFC 9485 is.** Two ports that differ are settled by reading the RFC,
  and the reading is quoted in the issue. Never by which port is older, or published, or in the
  majority. Where the RFC leaves a choice to an implementation, the conformance suite states the
  project's. The suite and the harness find a disagreement; they do not say who is wrong.
- **A refusal holds nothing of the pattern** (ltr8-io/ltr8-io-standards#64): no message,
  description, field, accessor or cause holds a character of it or a value made from it, so a
  refusal is safe to log. A description names the kind of fault; the message adds the position, or
  a length refusal's the limit (`conformance/cases/README.md`, The tools). A caller that shows the
  pattern quotes it itself, with ltr8-unicode-units' quotation.
- **A difference is deliberate only when it is written down**: an entry of `docs/differences.md`,
  and, where it changes an answer the harness compares, an allowance in `compare.ALLOWANCES`
  (`conformance/differential/compare.py`) under the entry's name. Both in one change.
- **All work goes through a pull request**, here and in every port, prose included. Nothing is
  committed to `main` directly. A commit to a branch waits for nothing.
- **A pull request of code is assessed by an agent that did not write it**, given the project and
  the pull request and nothing else: not the writer's session, not the manager's brief or
  conclusions. A pull request of documentation alone needs no assessment.
- **The manager merges every pull request**, when its assessment is clean and its checks passed,
  with a merge commit (`gh pr merge <n> --merge`). A finding goes back to the writer, and the pull
  request is assessed again.
- **`main` is protected in every repository**: it requires a pull request and the repository's CI
  jobs as checks, and refuses a force push and its own deletion. The checks are required by the
  names the matrix gives the jobs, and move when the matrix does: here
  `Python 3.11, Node 24, Java 21` and `Python 3.15, Node 26, Java 27`; `Java 21` and `Java 27` in
  the Java; `Node 24` and `Node 26` in the TypeScript; `Python 3.11` and `Python 3.15` in the
  Python; `Rust 1.85` and `Rust stable` in the Rust; `Go 1.26` and `Go 1.27` in the Go. The
  hub's two run the Rust and the Go as well, the oldest and the newest of each, which their names do
  not say.
- **A release waits for the owner's word**: its tag, and its publishing, which is the owner's own
  act (a Central deployment published, an npm stage approved, a PyPI deployment approved). No
  agent publishes. So does a change of a repository's settings, and a new repository. Nothing
  else waits, and the word for one of these is not the word for the next.
- **A worker does not inherit a port's context from here.** A session in this directory loads this
  file, not the port's. A worker given a port's work is told, first, to read that port's
  `CLAUDE.md` in full, and is held to it. The `/port-work` skill is the brief.
- **What a port publishes is permanent.** Read `docs/releasing.md` before any step of a release.

## Issues

- Issues live here only. Issues are switched off on every port's repository; a report about any
  port, or about the project, is filed at https://github.com/ltr8-io/ltr8-iregex/issues.
- An issue is labelled with the ports it affects, and links the pull request that fixes it in
  each. The labels, each with its description on GitHub:

  | Label | Description |
  |---|---|
  | `port: java` | Affects the Java port |
  | `port: typescript` | Affects the TypeScript port |
  | `port: python` | Affects the Python port |
  | `port: go` | Affects the Go port |
  | `port: rust` | Affects the Rust port |
  | `all ports` | Affects every port |
  | `conformance` | The conformance suite or a disagreement between ports |
  | `hub` | The hub itself: its documents, its process |
  | `new port` | A port to another language |

- `all ports` stands in place of the per-port labels. It means every port in the README's table
  when the fix is released, a port added meanwhile included.
- A milestone is a minor or major version, titled `MAJOR.MINOR.0`. An issue that a patch of one
  port fixes is labelled with that port and sits in no milestone; it closes when that port
  releases the patch. A milestone made before the rule, such as `1.0.1`, keeps its name.
- The manager closes an issue, never a merge: commits and pull requests name the issue as
  `Refs ltr8-io/ltr8-iregex#N` (here, `Refs #N`), never with a closing keyword (`Closes`,
  `Fixes`), which would close it at the merge.
- An issue whose change is documentation or configuration is closed as soon as the change is on
  `main` in every repository it names, whatever its labels: a README or another document, a
  comment, a licence, a workflow, a build's metadata, a setting. It does not wait for a release.
- An issue whose change is code is closed when its fix is released in every port it names: what
  a port's library answers, or its tests, which a consumer has only once it is published. An issue
  that holds both closes as code does.
- A `new port` issue is closed when the port has released the project version.
- The outstanding work is the open issues and nothing else: no repository keeps a backlog file.

## A change, from issue to release

1. The issue here: the defect or the goal, with its reduction, labelled with the ports it affects,
   in the milestone of the project version that will ship it. A disagreement between ports quotes
   the RFC that settles it.
2. Where the defect is one of behaviour, the conformance case that shows it, added to
   `conformance/cases/` as its README says, and `conformance/tools/run_ports.py` failing it on each
   port that has the defect. Where the differential harness's generator can make such cases, it
   gains them too.
3. A branch in each port affected, made by a worker (`/port-work`) under that port's own
   `CLAUDE.md`, with the checks of its Shipping a change. A change here is a branch here, with the
   hub's checks (Working here).
4. The manager reads each diff line by line and runs it, pushes the branch and opens the pull
   request, which names the issue; the issue links each. A pull request of code is assessed; the
   manager merges each when its assessment is clean and CI passed for its head commit, and runs
   the suite and the harness again on the merged `main` branches.
5. The release of the project version in every port, each by that port's own Releasing section,
   its tag and its publishing on the owner's word for that version. A port with nothing to change
   releases it too. A patch is released by one port alone. `docs/releasing.md` is the rule.
6. `README.md`'s tables name the version each port has released, and this repository is tagged
   `vMAJOR.MINOR.0` for a minor or major version, on the owner's word.

A change of prose alone in a port, its README, its `CLAUDE.md` or a comment, goes through a pull
request like any other, needs no issue here, and does not move the project version; what a
registry shows of it changes with the port's next release.

A merged branch is deleted, on GitHub and in the local clone, in every repository, by the manager.
A branch may go as soon as its pull request has merged, and when an issue is closed every branch
merged for it is gone. Each deletion waits for a list of what `origin/main` has merged to name the
branch, so that an unmerged branch is never deleted:

```bash
git fetch --prune origin && git switch main && git pull --ff-only
B=<branch>
test -n "$(git branch -r --merged origin/main --list "origin/$B")" && git push origin --delete "$B"
test -n "$(git branch --merged origin/main --list "$B")" && git branch -d "$B"
```

`git branch -d` alone is no guard: a branch pushed with `-u` tracks its own branch on GitHub, and
`-d` deletes one merged to that upstream and not to `main`, with only a warning.

## Versions

- The ports agree on `MAJOR.MINOR`, and the patch is each port's own, by the owner's ruling of
  2026-12-16. Every port at `1.0.x` has the same surface and gives the answers of the suite at
  `1.0`: every case of `conformance/cases/` and, between every two ports, a differential run with
  no disagreement but those `docs/differences.md` lists. The project version is that
  `MAJOR.MINOR`. The suite at project version `MAJOR.MINOR` is this repository at the tag
  `vMAJOR.MINOR.0`, and the hub's patch stays 0. `docs/releasing.md` gives the rules of a release.
- A minor or major version changes what a caller sees: a feature, a member of a closed set, a new
  kind of refusal, or an answer the suite asks for. It is released in every port together, and a
  port with nothing to change still releases the number. A patch is one port's: a fix to a defect
  against the suite, to the cost or to the build, or packaging that its language alone needs and
  that breaks no dependent, such as a Cargo feature that is on by default. It changes nothing of the
  surface and no answer the suite asks for, and moves no other port's number.
- A Go port is tagged with a minor or major version only when every port is ready to release it,
  and with a patch when it is ready itself.
- A new port joins at the current `MAJOR.MINOR`, at a patch of its own, normally `.0` and higher
  where its registry already holds that number, once it passes the suite.
- Each port holds a file `SUITE_PIN` naming the hub commit whose `conformance/cases/` it passes.
  The port's `scripts/fetch-suite.sh`, the same script in every port, copies `conformance/cases/`
  at that commit into the port's `.suite/cases/` and writes the commit to `.suite/PIN`: from the
  sibling `../ltr8-iregex` when it holds the commit, else from GitHub. Git ignores `.suite/`. The
  port's reader reads that copy, and fails when it is absent or `.suite/PIN` names another commit.
- Every port in the README's table has its reader and its `SUITE_PIN`, and its CI fetches the suite
  and runs the reader. `conformance/tools/run_ports.py` shows the same from here, for every port
  at its `main`.
- Moving a port's pin is a change like any other: an issue here, and a pull request in the port.
  Every port moves to the same commit.
- Where things stand is `README.md`'s tables: the project version is 1.0, released as 1.0.0 by the
  Java, the TypeScript and the Python. The Rust and the Go have released nothing. The next has no
  number until the owner agrees that it is ready to be released. The manifests on `main` settle
  nothing: the Java's reads 1.0.1-SNAPSHOT, the TypeScript's 1.1.0-rc.0, the Python's 1.0.1.dev0 and
  the Rust's 0.0.0, and the Go has none, since its tag is its version. The `SUITE_PIN` of each
  port names a hub commit of its own: the Java's `b406dc6`, the TypeScript's and the Go's
  `046dfa9`, the Python's `805fe1c` and the Rust's `c1b6da9`. The cases are the same at each. The
  pins move together, in one pull request in each port, to the commit that is tagged `v1.1.0`,
  when the owner says that version is ready.

## Contributions

Pull requests from third parties are not accepted, here or in any port: a change is made by the
project across every port at once, from an issue here. `CONTRIBUTING.md` says so to third parties,
and GitHub's setting that restricts pull-request creation to collaborators enforces it.

## Commands

```bash
python3 conformance/tools/check.py              # the suite: shape, ids, stable set, counts
python3 conformance/tools/run_ports.py          # every case against every port
python3 conformance/tools/write_cases.py --check
python3 conformance/tools/freeze.py --check
python3 conformance/tools/quamina.py --check
python3 conformance/differential/run.py         # the harness's small run; --full for the whole
ruff check conformance && ruff format --check conformance
gh issue list --milestone X.Y.Z                 # what a project version waits on
```

The suite's tools and the harness find the ports as their working trees stand, at the sibling
directories, or where `IREGEX_PYTHON_SRC`, `IREGEX_TYPESCRIPT`, `IREGEX_JAVA`, `IREGEX_RUST` and
`IREGEX_GO` say (`conformance/differential/README.md`, Running it). `conformance/cases/README.md`,
The tools, and the harness's README give every option.

The hub's CI (`.github/workflows/ci.yml`) checks out every port at its `main` beside the hub and
runs `check.py` with the hosts named, `run_ports.py`, the three `--check`s and the harness's small
run, on the oldest runtimes the ports admit and on the newest released lines, on every pull request
and on `main`.

JDKs on the development machine are SDKMAN's, one directory a version under
`~/.sdkman/candidates/java/`; `--also-jdk` and `--jdk` take one of them.

## Working here

- **A change starts here and ends here.** The defect or the goal is an issue here; each port's
  change is that port's, through its flow, by a worker; the suite and the harness are run on the
  branches before their pull requests merge, and again on the merged `main` branches.
- **One brief a piece of work.** The manager reads and designs, and writes the brief: the goal,
  the contract, the files to read, and what is ruled out. It passes the work to a subagent running
  the Opus model, which knows nothing but the brief.
- **A new port has one writer and one reviewer who did not write it**, and the writer works from
  this repository alone (`docs/adding-a-port.md`).
- **A behaviour that is new in a port there is goes to two agents**, the library's and its tests',
  working from one contract, so that the tests are an independent reading of it.
- **What comes back from a worker is a claim.** Its diff is read line by line and its result
  verified by running it, before a pull request is opened or anything is reported to the owner.
- **An independent check follows a port or a change of behaviour**: a differential run against
  the other ports, a mutation check of the tests.
- **A change here is checked before its pull request** by `check.py`, `run_ports.py`, the three
  `--check`s, the harness's small run, and ruff over `conformance/` (Commands); the hub's CI runs
  all but ruff on the pull request. A change to the tools, the harness or the comparer is code, and
  is assessed.
- **`README.md`'s tables and its account of the suite and the harness are kept true**: a port's
  release, a pin moved and a run recorded each change them in the same change, with the commit of
  each port run.

## Conventions

- **A comment says why, never what.** Prose says what is so now: present tense, no dates, no "used
  to", no "no longer". An edit deletes what it makes untrue.
- Plain voice: short declarative sentences, no marketing, no emoji. Prose wraps at 100 columns;
  tables, URLs, the suite's lines of cases and a message quoted whole in a code block may run
  longer.
- No literal control character in any file, nor a BOM, NEL, LS or PS: an escape where one must be
  shown.
- A case is never changed to fit a port, and the hand-made families are written by
  `conformance/tools/write_cases.py`, never by hand.
- Every repository carries the same `LICENSE`: apache.org's text of the Apache License 2.0
  (https://www.apache.org/licenses/LICENSE-2.0.txt) without its leading blank line, with line 189
  reading `   Copyright 2026 Litterat Pty Ltd`. It is 11,346 bytes, its SHA-256 is
  `68ab2a613c20916578148ef8139ba4ec0641d20bca0034485414dc564b986e6b`, and it is committed
  `100644`.
- Every repository carries the project's copyright line, `Copyright (c) 2026, Litterat Pty Ltd.`,
  in its `NOTICE` and in its README's Licence section, where the company's name links to
  https://litterat.io. Every README says the documentation is published at https://ltr8.io.
- Every repository has an `.editorconfig`: UTF-8, line feeds (but the Java's `gradlew.bat`, which
  Gradle writes), a final newline, trailing whitespace trimmed but in Markdown, and an indent of
  spaces, its size by the kind of file. The Java's also states its line length, 125; the others'
  line length is their formatter's (`.prettierrc`, `pyproject.toml`) or, here, this file's.
- Every workflow of every repository runs on `ubuntu-26.04`, so that the image under a build moves
  only by a change. The wiki and Projects are off in every repository.
- What is true is verified by running it before it is written down: a version from the registry
  or the build file, a link by following it, a figure from a run.
