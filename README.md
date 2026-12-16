# ltr8-iregex

I-Regexp is the interoperable regular expression format of
[RFC 9485](https://www.rfc-editor.org/rfc/rfc9485). It is a deliberately small dialect: literals,
`.`, character classes, Unicode general categories (`\p{Lu}`), grouping, alternation and
quantifiers. It has no captures, back-references, lookaround or anchors, so every pattern is a
regular language, and the one operation it defines is whether a whole string matches a pattern.

ltr8-iregex implements I-Regexp in several languages, and every implementation behaves as the
others do. Each parses a pattern against the RFC's grammar and refuses everything outside it, and
refuses the same patterns at the same position with the same description and message. Each tests
whether a whole string matches, in time linear in the input with no backtracking, and matches the
same strings. Each is a library of its own, with no dependencies.

This repository is the project's hub, and holds what the ports share and none of them owns. The
project's documentation is published at https://ltr8.io.

- **[`conformance/`](conformance/)** — the cases every port must answer as stated, and the
  differential harness that compares the ports' answers. It is what "the ports agree" means.
- **[`docs/`](docs/)** — the account across the ports: [what each name is called in each
  language](docs/surface.md), [where the ports differ on purpose](docs/differences.md), and how to
  [add a port](docs/adding-a-port.md) and [release](docs/releasing.md).
- **[The issues](https://github.com/ltr8-io/ltr8-iregex/issues)** — every report and all the
  outstanding work, for every port.

A port's code, its build, its tests, its history and its release steps are its own repository's.
Each port's README says how to install and use it.

## The ports

| Port | Repository | Package | Runs on |
|---|---|---|---|
| Java | [ltr8-iregex-java](https://github.com/ltr8-io/ltr8-iregex-java) | `io.ltr8:ltr8-iregex` | Java 21 and later |
| TypeScript | [ltr8-iregex-typescript](https://github.com/ltr8-io/ltr8-iregex-typescript) | `@ltr8/iregex` | Node 24 and later, and current browsers |
| Python | [ltr8-iregex-python](https://github.com/ltr8-io/ltr8-iregex-python) | `ltr8-iregex` | Python 3.11 and later |
| Rust | [ltr8-iregex-rust](https://github.com/ltr8-io/ltr8-iregex-rust) | `ltr8-iregex`, not yet released | Rust 1.85 and later, with `alloc` and no standard library |
| Go | [ltr8-iregex-go](https://github.com/ltr8-io/ltr8-iregex-go) | `ltr8.io/iregex`, not yet released | Go 1.26 and later |

What these pages say of every port is said of the ports in the table, which a port joins when it
passes the suite.

## Versions

The ports agree on `MAJOR.MINOR`, and the patch is each port's own. Every port at `1.0.x` has the
same surface and gives the answers of the conformance suite at `1.0`. A minor or major version is
released in every port together, and a port with nothing to change still releases the number. A
patch is one port's, and moves no other port's number. A prerelease is a port's own, spelled as its
ecosystem spells one, and claims no alignment with the other ports. A new port joins at the current
`MAJOR.MINOR`, at a patch of its own, normally `.0` and higher where its registry already holds
that number, once it passes the suite. The conformance suite at project version `MAJOR.MINOR` is
this repository at the tag `vMAJOR.MINOR.0`. The tables below record what each port has released.

The project version is 1.0, released as 1.0.0 by the Java, the TypeScript and the Python.
The Rust and the Go have released nothing. The next version has no number until the owner agrees
that it is ready to be released.

| Port | Released | On `main`, for the next version |
|---|---|---|
| Java | [`io.ltr8:ltr8-iregex:1.0.0`](https://central.sonatype.com/artifact/io.ltr8/ltr8-iregex), on Maven Central | the limit on a pattern's length; the limit kind, `IRegexLimitException`, for the expansion, nesting and quantifier limits, which were syntax errors; refusals that hold nothing of the pattern; the sealed base `IRegexParserException`; the tests read the conformance suite |
| TypeScript | [`@ltr8/iregex@1.0.0`](https://www.npmjs.com/package/@ltr8/iregex), on npm | the limit on a pattern's length; the limit kind, `IRegexLimitError`; refusals that hold nothing of the pattern; the union type `IRegexParserError` and its guard `isIRegexParserError`, in place of a base class; the tests read the conformance suite |
| Python | [`ltr8-iregex==1.0.0`](https://pypi.org/project/ltr8-iregex/), on PyPI | the limit on a pattern's length; the limit kind, `IRegexLimitError`; refusals that hold nothing of the pattern; the closed base `IRegexParserError`; the tests read the conformance suite |
| Rust | nothing | the whole library, with the limit kind, `LimitError`, refusals that hold nothing of the pattern and the closed enum `IRegexParserError` |
| Go | nothing | the whole library, with the limit kind, `*LimitError`, refusals that hold nothing of the pattern and the closed interface `ParserError` |

This table is the record of what is released, and is changed with each release.

## Conformance

The conformance suite is kept here, under [`conformance/`](conformance/). Its cases,
[`conformance/cases/`](conformance/cases/), are JSON files of patterns, inputs and verdicts that
every port must answer as stated: whether each pattern is refused, at which position and with which
description and message, and which inputs it matches. They define conformance: a port at project
version `MAJOR.MINOR` passes every case as this repository holds them at the tag
`vMAJOR.MINOR.0`. Their
[README](conformance/cases/README.md) says how a port reads and judges them. There are 16,609 cases:
written from the ports' tests and RFC 9485, drawn from the differential generator, and converted
from the samples of [Quamina](https://github.com/timbray/quamina), another implementation of
I-Regexp.
Each port's tests read the cases at the commit of this repository its file `SUITE_PIN` names. A
run of [`conformance/tools/run_ports.py`](conformance/tools/run_ports.py) from here, at this
repository's commit `bb11d10` and each port's `main`, found every port passing every case it is
held to: the Java port at commit `d7645f1`, the TypeScript port at commit `f898bcc`, the Python
port at commit `a0c91bb`, the Rust port at commit `a6d56b5` and the Go port at commit `70ec3fe`. The
Java, the TypeScript and the Python passed all 16,609 cases. A string of Rust or of Go holds no
lone surrogate, so those two skip the cases that have one, as the suite lets such a port do: 3,317
of the 16,609, and passed the other 13,292. The run used Python 3.13.15, Node 24.3.0, Java 25.0.2,
rustc 1.100.1 and Go 1.27.5.

A refusal holds nothing of the pattern, in every port, so that it is safe to log whatever the
pattern holds ([ltr8-io/ltr8-io-standards#64](https://github.com/ltr8-io/ltr8-io-standards/pull/64)).
Its message states the kind of fault and the position, as in
`invalid I-Regexp escape (at position 0)`, or, for a pattern refused for its length, the limit; no
message, field or cause holds a character of the pattern. A caller that shows the pattern quotes
it itself, with ltr8-unicode-units' quotation.

The expansion past 200,000 instructions, groups nested more than 1,000 deep and a quantifier's
count past 2^31 - 1 are syntax errors in 1.0. By the owner's ruling they are a kind of refusal of
their own, a limit, at 1.1, a minor version with a break he accepts, and every port at `main`
refuses them so. The cases keep their description and position.

The suite also holds a differential harness,
[`conformance/differential/`](conformance/differential/), which generates a corpus of patterns and
inputs, runs every port on it, and compares each pair's answers. Its
[README](conformance/differential/README.md) says how to run it.

Its full run, `conformance/differential/run.py --full`, at this repository's commit `bb11d10` and
each port's `main`, found no disagreement between any two of the Java port, at commit `d7645f1`, the
TypeScript port, at commit `f898bcc`, the Python port, at commit `a0c91bb`, the Rust port, at commit
`a6d56b5`, and the Go port, at commit `70ec3fe`. No port had uncommitted changes. Each two of the
first three compared 498,684 patterns with 4,098,727 inputs, and 976,782 patterns with 9,025,074
inputs counting the three corpora derived from them. The Rust and the Go were each compared with
them, and with one another, on what their strings can hold: 939,406 patterns, counting the same
corpora, with 7,602,819 inputs for the Rust and 7,070,440 for the Go. The run used Python 3.13.15,
Node 24.3.0, Java 25.0.2, rustc 1.100.1 and Go 1.27.5, and also ran the Python at a low recursion
limit, and the Java and the Rust on a small stack, each answering as it did without. The harness's
small run found no disagreement either, between the same five ports.

The ports differ on purpose only where [`docs/differences.md`](docs/differences.md) says. None of
those differences changes a refusal, nor a match judged by a source of categories that answers
well, but for the Unicode data each port answers a category from by default, which the suite and the
harness keep out. What a port raises when a caller's source answers badly is its language's own;
the harness allows each such difference by the name of its entry.

## No port is the reference

RFC 9485 is. A port is right where it answers as the RFC says, and where the RFC leaves a choice to
an implementation, as the conformance suite states the project's choice. Two ports that disagree
are settled by reading the RFC, never by which was written first or which is published. The suite
and the harness find a disagreement; they do not say who is wrong.

## Reporting a problem

A report about any port, or about the project, is filed at
[ltr8-io/ltr8-iregex/issues](https://github.com/ltr8-io/ltr8-iregex/issues). The ports' own
repositories take no issues.

A useful report of a wrong answer holds the pattern, the input, what RFC 9485 says should happen,
what each port you tried did, and the version of each. A pattern and an input on which two ports
disagree is a report even when you cannot tell which one is wrong. A place where the documentation
is wrong, or a proposal, is filed the same way.

## Contributing

The ports must stay in conformance, so a change is made by the project across every port at once,
from an issue here. Pull requests from third parties are not accepted, in this repository or in any
port: you contribute by filing an issue. [CONTRIBUTING.md](CONTRIBUTING.md) says what to file and
what happens to it.

## Origin

ltr8-iregex was written for [TSON](https://tson.io) (Typed Schema Object Notation), whose schemas
constrain text with I-Regexp patterns. It knows nothing of TSON and is useful without it.

## Licence

Copyright (c) 2026, [Litterat Pty Ltd](https://litterat.io).

Apache License 2.0; see [LICENSE](LICENSE).
