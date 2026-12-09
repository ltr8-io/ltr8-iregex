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
same strings. Each is a library of its own, with no dependencies. This repository is the project's
hub: its issues, its conformance suite and its versions are kept here, for every language. The
project's documentation is published at https://ltr8.io.

## The ports

| Language | Repository | Package | Released | Minimum runtime |
|---|---|---|---|---|
| Java (the original) | [ltr8-io/ltr8-iregex-java](https://github.com/ltr8-io/ltr8-iregex-java) | [`io.ltr8:ltr8-iregex`](https://central.sonatype.com/artifact/io.ltr8/ltr8-iregex) on Maven Central | 1.0.0 | Java 21 |
| TypeScript | [ltr8-io/ltr8-iregex-typescript](https://github.com/ltr8-io/ltr8-iregex-typescript) | [`@ltr8/iregex`](https://www.npmjs.com/package/@ltr8/iregex) on npm | 1.0.0 | Node 24, or a current browser |
| Python | [ltr8-io/ltr8-iregex-python](https://github.com/ltr8-io/ltr8-iregex-python) | [`ltr8-iregex`](https://pypi.org/project/ltr8-iregex/) on PyPI | 1.0.0 | Python 3.11 |

This table is the record of what is released, and is changed with each release. Each port's
README says how to install and use it.

## Versions

There is one project version, `X.Y.Z`. The same version means the same behaviour in every language,
and passing the conformance suite at that version. A release is cut across all ports together, and
a port with nothing to change still releases that number. A prerelease is a port's own, spelled as
its ecosystem spells one, and claims no alignment with the other ports. A new port joins at the
current project version, once it passes the suite. The conformance suite at project version
`X.Y.Z` is this repository at the tag `vX.Y.Z`.

The project version is 1.0.0, released by every port. The next project version is 1.0.1.

## Conformance

The conformance suite is kept here, under [`conformance/`](conformance/). Its cases,
[`conformance/cases/`](conformance/cases/), are JSON files of patterns, inputs and verdicts that
every port must answer as stated: whether each pattern is refused, at which position and with which
description and message, and which inputs it matches. They define conformance: a port at project
version `X.Y.Z` passes every case as this repository holds them at the tag `vX.Y.Z`. Their
[README](conformance/cases/README.md) says how a port reads and judges them. There are 15,916 cases:
written from the ports' tests and RFC 9485, drawn from the differential generator, and converted
from the samples of [Quamina](https://github.com/timbray/quamina), another implementation of
I-Regexp.
[`conformance/tools/run_ports.py`](conformance/tools/run_ports.py) runs every case against the three
ports from here, and every port passes every case: the Java port at commit `d261f98`, the
TypeScript port at commit `fedbc93` and the Python port at commit `361c8e5`. Each port's own test
that reads the cases, and the commit of this repository it pins, are the remaining work of
[#1](https://github.com/ltr8-io/ltr8-iregex/issues/1).

The suite also holds a differential harness,
[`conformance/differential/`](conformance/differential/), which generates a corpus of patterns and
inputs, runs every port on it, and compares each pair's answers. Its
[README](conformance/differential/README.md) says how to run it.

Its full run found no disagreement between any two of the Java port, at commit `d261f98`, the
TypeScript port, at commit `fedbc93`, and the Python port, at commit `361c8e5`. Each pair compared
498,434 patterns with 4,098,636 inputs, and 976,532 patterns with 9,024,983 inputs counting the
three corpora derived from them. No port's source has changed since its release of 1.0.0. The Java
port answered alike on Java 21, 25, 26 and an early-access 28, and the Python port on Python 3.11,
3.13, 3.14 and 3.15.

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
