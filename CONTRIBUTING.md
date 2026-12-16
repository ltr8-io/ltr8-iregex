# Contributing to ltr8-iregex

Thank you for wanting to help. ltr8-iregex is one library in several languages, and its value is
that every port answers alike. The way to contribute is to file an issue here, at
[ltr8-io/ltr8-iregex/issues](https://github.com/ltr8-io/ltr8-iregex/issues). This page says what to
file, what a report should hold, and what happens to it.

## What to file

- **A wrong answer.** A pattern and an input on which a port is wrong: it refuses a pattern
  RFC 9485 admits, admits one the RFC refuses, matches a string it should not, or misses one it
  should match.
- **A disagreement.** A pattern and an input on which two ports answer differently: one refuses and
  the other does not, they refuse at different positions or with different descriptions, or they
  match differently. You need not know which port is wrong.
- **Wrong documentation.** A place where a README, a docstring or a comment says something the
  library does not do.
- **A proposal.** Something the project should do that it does not.

Every report goes here, whichever port it concerns. The ports' own repositories take no issues.

## What a report should hold

For a wrong answer or a disagreement, the issue form asks for each of these:

- **The pattern**, exactly. Write a character that is hard to see, or that a web page would alter,
  as its code point: U+00A0, U+202E.
- **The input**, exactly, in the same way.
- **What RFC 9485 says should happen**, and where it says so if you can point to it: refused or
  admitted, matched or not.
- **What each port you tried did**: whether it refused the pattern, and the position, description
  and message if it did; whether it matched the input.
- **The versions**: of each port, and of the runtime it ran on. Where the pattern holds `\p{..}` or
  `\P{..}`, the runtime matters most, since each port but the Rust answers a category from its
  runtime's own Unicode data. The Rust has a table of its own, so there the port's version matters.
  For a port with no release, give the commit.

A smaller case is better than a larger one: the shortest pattern and input that still show it.

## What happens to it

Your report becomes an issue labelled with the ports it affects. The fix is made in every port it
affects and ships in the next project version, which every port releases together, or in a patch
of one port. Where the report is of a wrong answer or a disagreement, the conformance suite gains
the case.

## Pull requests

Pull requests are not accepted from outside the project, in this repository or in any port's, and
one opened will be closed without review.

The reason is conformance. The ports must answer alike, so a change is made by the project across
every port at once, from an issue here, and released in every port at the same `MAJOR.MINOR`. A
pull request to one port cannot do that: it changes one language and leaves the others behind. An
issue lets the project make the same change everywhere. GitHub's setting that lets only
collaborators open pull requests enforces this rule.

## Licence

ltr8-iregex is under the Apache License 2.0; see [LICENSE](LICENSE).
