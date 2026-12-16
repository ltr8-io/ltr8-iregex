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
   and the project has settled: a pattern of at most 1,024 code points unless the caller says
   otherwise, the expansion limit of 200,000 instructions and how they are counted, groups nested at
   most 1,000 deep, the position and the wording of every refusal, `Cs` refused, an input holding a
   lone surrogate matching nothing. No port is the reference, and no answer is taken from another
   port's code. A question that this repository does not answer is an issue here, and is answered
   here for every port.
3. **What the host answers.** Whether the platform gives a code point's General_Category, from which
   Unicode version, and on which runtimes. Where the caller passes no source, the port answers
   `\p{..}` from its host where the host has the data, and carries no table. Where the language's
   standard library has none, the port carries a table of its own, made from the
   `DerivedGeneralCategory.txt` that the hub of ltr8-unicode-identifier keeps under
   [`ucd/`](https://github.com/ltr8-io/ltr8-unicode-identifier/tree/main/ucd), and its `NOTICE`
   gives Unicode's terms. The Rust's is one, of Unicode 18.0, from `ucd/18.0.0/`. The oldest runtime
   the port admits, and the Unicode version of its host or of its table, go in its `CLAUDE.md` and
   its README.
4. **What a string holds**: code points, UTF-16 or bytes, and whether it can hold a lone surrogate,
   or be no UTF-8. `conformance/cases/README.md`, Text values, says what a port answers for each,
   and which cases a reader skips.
5. **The names**, in the language's idiom, as a column of [`surface.md`](surface.md).
6. **What will differ**, and why, as entries of [`differences.md`](differences.md): an answer
   that differs, such as the exception a bad category answer raises, needs an allowance in the
   comparer under the entry's name, in the same change.
7. **The brief**: the public surface, what differs and why, the minimum runtime, the build.

## Who writes it, and who reviews it

- **One writer** writes the library and its tests, from this repository alone. The writer does not
  read another port's library or tests. What every port carries alike, such as
  `scripts/fetch-suite.sh`, the `LICENSE` and the sections of the documents, is copied from one.
- **One reviewer**, who did not write it, reads the port against this repository and RFC 9485.
- **A third agent**, who did neither, makes the differential run (Joining the comparison, below).

## The library

- No runtime dependency, and never the host's own regular expressions to match a pattern: they are
  a laxer superset and backtrack.
- Its tests include its reader of the suite, written to `conformance/cases/README.md`, which runs
  every case and skips only what that README allows. It asserts the number of files and, by family,
  the number of cases run and of cases skipped, as they are at the commit `SUITE_PIN` names, and
  that the cases run are those that passed and those that failed. It counts a case where it judges
  it. So a case taken from the suite, a file of no case, a file removed and a reader that passes
  over some cases each fail. The counts move with the pin. A test plants wrong answers in cases of
  the suite, a wrong verdict, description, position, message, constraint and match among them, and
  requires that the reader fails each: no count shows a reader that finds no difference.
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
- **An independent differential run** against the other ports, by an agent that neither wrote the
  port nor reviewed it, with no disagreement but those `differences.md` lists.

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
  and on the newest released line, each with its own Unicode data where the port answers from its
  host. It runs the port's whole build, fetching the suite and running its reader. Each job is named
  by its matrix, `Python 3.11`, `Node 24`, `Java 21`, and those names are the checks `main`
  requires.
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
3. The release that aligns it: the current `MAJOR.MINOR`, at a patch of its own, once it passes the
   suite at the hub commit the other ports pin ([`releasing.md`](releasing.md)).
