# Adding a port

A port is the library in another language: it refuses the same patterns at the same position, with
the same description and message, and matches the same strings, as every other port, in its
language's idiom.

## Before any code

1. **An issue here, labelled `new port`.** It is closed when the port has released the project
   version.
2. **What the port is written to.** RFC 9485, and the conformance suite: the cases of
   [`conformance/cases/`](../conformance/cases/) and the contract of their
   [README](../conformance/cases/README.md), which state what the RFC leaves to an implementation
   and the project has settled: a pattern of at most 1,024 bytes of UTF-8 unless the caller says
   otherwise, the expansion limit of 200,000 instructions, groups nested at most 1,000 deep, the
   position and the wording of every refusal, `Cs` refused, an input holding a lone surrogate
   matching nothing. No port is the reference. The existing ports are read for how each answers in
   its idiom: their READMEs, their `CLAUDE.md` and their tests.
3. **What the host answers.** Whether the platform gives a code point's General_Category, from
   which Unicode version, and on which runtimes. The port answers `\p{..}` from its host unless the
   caller passes a source, and carries no table. The oldest runtime it admits, and its Unicode
   version, go in its `CLAUDE.md` and its README.
4. **The names**, in the language's idiom, as a column of [`surface.md`](surface.md).
5. **What will differ**, and why, as entries of [`differences.md`](differences.md): an answer
   that differs, such as the exception a bad category answer raises, needs an allowance in the
   comparer under the entry's name, in the same change.
6. **The brief**: the public surface, what differs and why, the minimum runtime, the build. The
   library and its tests are written by separate agents working from it, so that the tests are an
   independent reading of it.

## The library

- No runtime dependency, and never the host's own regular expressions to match a pattern: they are
  a laxer superset and backtrack.
- Its tests include its reader of the suite, written to `conformance/cases/README.md`, which runs
  every case and skips only what that README allows.
- A file `SUITE_PIN` naming the hub commit whose `conformance/cases/` it passes, the commit every
  other port pins, and `scripts/fetch-suite.sh`, the same script in every port, copied from a
  sibling. The hub's `CLAUDE.md`, Versions, gives the rule. `.suite/` is ignored by git, and
  nothing built carries it.

## Joining the comparison

- **A runner for the differential harness**, beside the others in
  [`conformance/differential/`](../conformance/differential/), written to the runner contract of
  its [README](../conformance/differential/README.md), and learned by the harness as that README's
  Adding a port to the harness says, with the port's pairs in each allowance that holds for it.
- **The suite from here.** With that runner, `conformance/tools/run_ports.py` runs every case
  against the port, and the hub's CI checks the port out beside the others and runs it.
- **An independent differential run** against the existing ports, by an agent that wrote neither
  the library nor its tests, with no disagreement but those `differences.md` lists.

## The repository

`ltr8-io/ltr8-iregex-<language>`, its directory `../ltr8-iregex-<language>` beside the others,
with:

- **a `CLAUDE.md`** modelled on the siblings': what the library is; that it is a port managed from
  here, naming this repository's `docs/`; its Build; Shipping a change, the checks before a pull
  request; its Releasing steps; its Conventions; its Invariants, each with the test that holds
  it; its design in its language. Which ports it was first written beside, and at which commit, is
  its history, stated as history in one place. A worker on the port reads that file, not this
  repository's.
- **a `README.md`** with the siblings' sections: Requirements, A first look, its public surface,
  Conformance to RFC 9485, Unicode general categories, the Unicode version and its runtime, Rules a
  newcomer meets, Building, Issues and contributions, Origin, Licence. It says that it is a port of
  the project and that every port refuses and matches alike.
- **a `CONTRIBUTING.md`** that points here, and a package whose issues URL is this repository's
  issues.
- **the project's `LICENSE` and a `NOTICE`**, each as the hub's `CLAUDE.md`, Conventions, says.
- **an `.editorconfig`** as the hub's `CLAUDE.md`, Conventions, says, with the line length where no
  formatter's configuration states it.
- **CI** (`.github/workflows/ci.yml`) on `ubuntu-26.04`, on the oldest runtime the package admits
  and on the newest released line, each with its own Unicode data. It runs the port's whole build,
  fetching the suite and running its reader. Each job is named by its matrix, `Python 3.11`,
  `Node 24`, `Java 21`, and those names are the checks `main` requires.
- **a release** through a trusted publisher, with no token stored anywhere
  ([`releasing.md`](releasing.md)).

The repository is created on the owner's word, with the siblings' settings: public; Apache-2.0;
the description `I-Regexp (RFC 9485) for <Language>: parse a pattern and match whole strings in
linear time`; issues, the wiki and Projects off; the creation of pull requests restricted to
collaborators; `main` protected, requiring a pull request and the CI jobs as checks, and refusing
a force push and its own deletion.

## Joining the project

1. A release candidate through the trusted publisher, approved by the owner.
2. Its row in each of `README.md`'s tables and in `CLAUDE.md`'s table of ports, its option in the
   issue form (`.github/ISSUE_TEMPLATE/report.yml`), its column in [`surface.md`](surface.md), its
   checkout in the hub's CI, and its label `port: <language>`.
3. The release that aligns it: the current project version, once it passes the suite at the hub
   commit the other ports pin ([`releasing.md`](releasing.md)).
