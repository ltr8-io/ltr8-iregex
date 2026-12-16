# Where the ports differ on purpose

A difference between two ports is a defect in one of them unless it is listed here. An entry says
what differs, why, and whether it changes an answer. One that changes an answer the differential
harness compares is named by the allowance in its comparer that admits it: the entry's heading is
the allowance's name in `compare.ALLOWANCES`
([`conformance/differential/compare.py`](../conformance/differential/compare.py)), which the
comparer prints in each report, so that a run expects that difference, between the ports the entry
names, and nothing else. An entry and its allowance are added, changed or removed in one change.

Every port refuses the same patterns at the same position, with the same description and message,
and matches the same strings. Nothing below changes a refusal, nor a match judged by a source the
caller passes that answers well; where the caller passes none, a category is the host's, or a
table's that the port carries, and its Unicode data is the one difference that changes a match (The
host's Unicode data, below).

## Ones that change an answer

The first five are about a category source that answers badly: what `matches` raises when the
source a caller passed answers something that is not a category. A source the caller writes is
outside RFC 9485, and each port reports the fault in its own language's terms. The conformance suite
uses no such source (`conformance/cases/README.md`, What the suite does not cover); the harness's
badsource family does. The sixth is about an option.

### `bad-answer-exception-type`

The exception `matches` raises for a bad answer is the port's own:

| Port | A string that is no category | A value that is no string |
|---|---|---|
| Java | `IllegalArgumentException` | no counterpart: the Java's source answers an `int` |
| TypeScript | `RangeError` | `RangeError` |
| Python | `ValueError` | `TypeError` |
| Rust | no counterpart: no such answer can be written (`bad-answer-not-written`, below) | no counterpart |
| Go | a panic with a `*CategoryError` | no counterpart: the Go's source answers a `string` |

Each is the language's exception for an argument or a value of the right type and a wrong value,
and Python's for a value of the wrong type. The comparer never compares the type of an exception
between ports: a bad answer's, and with it that of an exception the source itself throws, which is
each runner's own class. It checks on its own side that the Python raised the one of its two that
the message calls for, and that the Java raised `IllegalArgumentException`. Between every two of the
Java, the TypeScript, the Python and the Go.

### `non-string-answer-message`

For an answer that is no string, the message names the value's type in the port's own language:
`a value of type int`, `a value of type NoneType` in the Python, `a value of type number`,
`a value of type object` in the TypeScript. The rest of the message is the same in both:

```
the general category source returned a value of type int for U+00E9, which is not a two-letter general category other than Cs
```

The comparer compares only the code point the two messages name. A message for a string that is no
category is the same in both, and is compared whole. Between the Python and the TypeScript.

### `java-bad-answer-message`

The Java's source answers a `Character.getType` constant (below), so its message names the `int`
answered where the others name the string or its type:

```
the general category source returned 17 for U+00E9, which is not a Character.getType constant other than SURROGATE
```

The comparer compares only the code point each message names, and checks the Java's message whole
against the `int` its runner answered (`common.java_bad_answer`). Between the Java and each of the
TypeScript, the Python and the Go.

### `bad-answer-not-written`

The Rust's source answers a `GeneralCategory`, an enum of the 29 categories a character can have. It
has no `Cs`, no group such as `L`, and no value for a string or a number that is no category, so a
source that answers badly does not compile. A match there never reports a bad answer.

Where the harness has a source answer badly, the Rust's runner ends the match when it is asked, and
says which code point it was asked about. The comparer holds that to the code point the other port's
message names, and the other port to its own message as above. Between the Rust and each other port.

The Go's source answers a `string`, so it writes every bad answer but two kinds: a value that is no
string, and a string that holds a lone surrogate. For those alone the Go's runner does as the
Rust's, and the comparer too. Between the Go and each other port.

### `long-bad-answer-cut`

The Go's message for a bad answer shows its first 64 code points, with `...` where there are more,
so that the message has a greatest length whatever the source answers:

```
the general category source returned 'LuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLuLu...' for U+0062, which is not a two-letter general category other than Cs
```

The Python and the TypeScript show the answer whole. A shorter answer is shown alike in the three.
The comparer holds the Go's message to the other's with the answer cut so, whole, and each port to
its own way. Between the Go and each of the Python and the TypeScript.

### `max-length-of-0-not-set`

The Go port reads a `MaxLength` of 0 as one not set, and so makes a parser of the default, 1,024
code points. The other ports refuse to make one. A Go program states its options in a struct, whose
fields are 0 until they are set, and Go's own packages read a 0 there as the default. The port
cannot tell a 0 that was written from one that was not. A negative length is refused, as in every
port.

Two cases of the suite state a `max_length` of 0 and refuse it. The Go is held on them to the
default instead, and runs both, by the rule in `conformance/cases/README.md`, The length of a
pattern. The comparer holds the Go to making a parser of such options, and the other port to making
none. `run_ports.py` holds the Go to the rule, over a pattern of 1,024 code points and one of
1,025.
Between the Go and each other port.

## Ones the comparison keeps out

### `lone-surrogate-not-held`

A string of the Java, the TypeScript and the Python can hold a lone surrogate. Such an input matches
nothing, and such a pattern is refused. A Rust `&str` is UTF-8 and holds none. A Go `string` can
hold the three bytes a lone surrogate would have, and they are no UTF-8 (A string that is no UTF-8,
below). So neither can be put to the two ports, and nothing is left to answer.

The suite lets the Rust and the Go skip the cases that hold one (`conformance/cases/README.md`, Text
values). The harness leaves out the pattern, or the one input, and counts each. Either is a fault
where the text holds no lone surrogate, or where a port whose strings hold one says it of itself.
Between each of the Rust and the Go and every other port.

### `source-asked-once-a-place`

A port asks about the character at one place of the input, at an instruction that only its category
decides. The Java, the TypeScript, the Python and the Rust ask at each such instruction, with the
same questions in the same order. The Go asks once a place, and keeps the answer until the next. A
source that answers one character alike each time, the only kind a port's contract admits, gives the
same match in each.

The comparer compares the questions with each run of one code point cut to one, on both sides, and
no run of the Go's log may be longer than the same run of the other port's. A source that answers by
how many questions came before is one no port's contract admits and the harness alone uses. Of a
match by it the comparer compares neither the verdict nor the questions, and asks that each side
give both. Every log of the Go's has to be about the input's code points, in their order, and about
none twice at one place, as far as the two logs show: the comparer cannot see a repeat where the
other port asks as often in that run. Nor can it tell a Go that kept an answer by character and not
by place, over a run of one character. The Go's own test does:
`TestASourceIsAskedOnlyWhileMatchingAndAboutCodePoints` states the questions of one match whole, two
of them about one character at two places. Between the Go and each other port.

### The host's Unicode data

Where the caller passes no source, a port answers `\p{..}` from its host's own Unicode data, where
the host has it: the Java from `Character.getType`, the TypeScript from the JavaScript engine's
`\p{gc=..}`, the Python from `unicodedata.category`, the Go from package `unicode`. RFC 9485 names
no Unicode version, so choosing a runtime chooses the version: Java 21 carries Unicode 15.0, Node
24.3.0 16.0, Python 3.11 14.0 and Go 1.26 15.0, and a newer runtime a newer version.

Where the host has none, the port carries a table of its own. Rust's standard library gives no
General_Category, so the Rust port carries a table of Unicode 18.0, from
`ucd/18.0.0/DerivedGeneralCategory.txt` of the hub of ltr8-unicode-identifier, and its constant
`UNICODE_VERSION` says so. There, choosing the port's version chooses Unicode's, whatever the
compiler. Such a table is a host to the suite and to the harness, as below.

This changes answers: a code point a newer version assigns, or moves to another category, is
judged otherwise by a host of an older one, between two ports or between two hosts of one port. No
allowance admits it; the suite and the harness keep it out, each its own way:

- The suite's cases without `categories` hold only code points of its stable set,
  `conformance/tools/stable-categories.json`: those on which every host the ports support gives
  one category (`conformance/cases/README.md`, Categories without a source).
- The harness's host family is drawn from the code points on which every host in the run agrees:
  `run.py` asks each of them through `stable_categories.py`, writes them to `out/stable.json`, and
  passes that to `generate.py --stable` (`conformance/differential/README.md`, The corpus).

Every other case of either uses a source that answers by arithmetic, the same everywhere. A caller
who needs two hosts to agree passes both the same source.

## Ones that change no answer

- **The category source's vocabulary.** The Java's source is an `IntUnaryOperator` from a code point
  to a `Character.getType` constant, the JDK's own vocabulary, which needs no type of either
  library's; `Cs` is `Character.SURROGATE`. The TypeScript's takes a code point number and answers
  the two-letter alias (`'Lu'`), JavaScript having no such constants. The Python's takes a
  one-character `str` and answers the alias: `unicodedata.category`'s own signature, so that it is
  the default with nothing between. The Rust's takes a `char` and answers the port's own enum,
  `GeneralCategory`, its variants the aliases, Rust having no type for a category. The Go's takes a
  `rune` and answers the alias, and its `Categories()` lists the 29. The harness's Java runner
  answers each question in the Java's vocabulary (`conformance/differential/README.md`, The Java's
  sources).
- **The default source's own layer.** The TypeScript asks the host about a code point once and
  keeps the answer, a byte for each code point of each block of 256 an input has reached, for the
  life of the module: a JavaScript host answers a category only through a regular expression, one
  test at a time. The Java asks `Character.getType`, and the Python `unicodedata.category`, each
  time, and remember nothing. The Rust searches its table each time, and the Go the
  tables of package `unicode`. The answers are the host's, or
  the table's, either way.
- **The refusal's class.** `IRegexSyntaxException` extends `IllegalArgumentException` in the Java,
  through the sealed `IRegexParserException`, so it is unchecked; `IRegexSyntaxError` extends
  `Error` in the TypeScript; `IRegexSyntaxError` is a `ValueError` in the Python, through
  `IRegexParserError`, the exception `int('x')` raises. Rust has no exceptions and no subclasses:
  its `parse` returns a `Result`, whose error is the enum `IRegexParserError`, of `Syntax`, which
  holds a `SyntaxError`, `Constraint`, which holds a `ConstraintError`, and `Limit`, which holds a
  `LimitError`. So one `?` carries any refusal, and a `match` tells them apart. The Go's `Parse`
  returns an `error` beside its `*Regexp`: a `*SyntaxError`, a `*ConstraintError` or a
  `*LimitError`, which `errors.As` tells apart. Its description, position and message are the same
  in every port, and no port's holds the pattern.
- **The limit error's class.** The three limits, an expansion past 200,000 instructions, groups
  nested past 1,000 and a quantifier's count past 2^31 - 1, are a kind of refusal of their own in
  every port, and its class is each language's own. `IRegexLimitException` extends
  `IllegalArgumentException` in the Java, through the sealed `IRegexParserException`;
  `IRegexLimitError` extends `RangeError` in the TypeScript; `IRegexLimitError` is a `ValueError`
  in the Python, through `IRegexParserError`; `LimitError` is a variant of the enum
  `IRegexParserError` in the Rust, as `IRegexParserError::Limit`; and `*LimitError` is an `error`
  of its own in the Go, which `errors.As` finds. Its limit, bound, description, position and
  message are the same in every port, and no port's holds the pattern.
- **The base of the refusals.** The Java's `IRegexParserException` and the Python's
  `IRegexParserError` are base classes of the three kinds, and a caller catches either to catch
  any. The TypeScript has no base class: the three classes share only `Error`, and
  `IRegexParserError` is the type `IRegexSyntaxError | IRegexConstraintError | IRegexLimitError`,
  which `isIRegexParserError(e)` is the guard of, in the place of catching a base. The Rust's base
  is the enum, and the Go's the interface `ParserError`, which only the three types implement. The
  Rust alone has a `Reason`, an enum of the kinds of syntax fault, which `SyntaxError::reason()`
  gives. The other ports tell a syntax fault by its description, the same text in every port, and
  the Rust has the description too. No `Reason` names a limit: a limit has its own enum, `Limit`.
- **How the options are given.** The Java makes a parser by a builder and the TypeScript from an
  object, since neither language has named arguments; the Python takes the options as keyword
  arguments of the call it has, and has no parser object. The Rust makes a parser by a builder too,
  and the Go from a struct, `ParserOptions`, whose zero value is the defaults. A parser reads as the
  call beside it does, with its options for the defaults.
- **The type of a length.** The Rust's lengths are `usize`, unsigned, so a negative one cannot be
  written, and the port has no error for it. The others refuse one when the parser is made. The
  suite counts the Rust right on a case that states one (`conformance/cases/README.md`, The length
  of a pattern).
- **A pattern read again from its `IRegex`.** A Python `IRegex` pickles and is read again from its
  pattern, so its pickle carries what reads a pattern longer than the default again. Its `repr` is
  the call that reads the pattern under the defaults, and shows no option, as it shows no source.
  The other ports have neither.
- **How a length is counted.** It is in code points in every port, and one answer. The Java's and
  the TypeScript's strings are UTF-16, and a Rust `&str` and a Go `string` are bytes, so each of
  those four has bounds that spare it a count (`conformance/cases/README.md`, The length of a
  pattern), and no caller of them finds a length with `length()`, `.length` or `len` but for a
  pattern of ASCII. The Python's strings are code points, so there a length is the string's own
  `len`.
- **The constraint error's class.** `IRegexConstraintException` extends `IllegalArgumentException`
  in the Java, `IRegexConstraintError` extends `RangeError` in the TypeScript, and is a `ValueError`
  in the Python: each the language's own for a value outside what is allowed. In the Rust it is
  `ConstraintError`, the other variant of `IRegexParserError` (above), and options that make no
  parser are a `BuildError`. In the Go it is `*ConstraintError`, and such options are an ordinary
  `error`. Its constraint, description and message are the same in every port, and no port's holds
  the pattern.
- **Names, methods and attributes.** Each port names things in its language's idiom: a static
  method and accessor methods in the Java, a function and read-only properties in the TypeScript,
  a function and attributes in the Python, associated functions and methods in the Rust,
  functions, methods and the fields of a struct in the Go. The Go's parsed pattern is a `Regexp`, so
  that it is not `iregex.IRegex`.
  [`surface.md`](surface.md) gives each name.
- **Equality, hashing and text.** Two Java `IRegex` are equal when their patterns are equal and
  their sources are equal, for a function the same object, every pattern parsed without a source
  sharing one; `toString()` is the pattern. A Python `IRegex` is equal to another of the same
  pattern and an equal source (for a function, the same function, `unicodedata.category` when none
  is passed), is hashable, and its `repr` is the call that parses its pattern,
  `parse_iregex('[a-z]+')`, which shows no source; it pickles, parsed again from its pattern and
  source, and a copy is the object itself. A TypeScript `IRegex` is a plain object of `pattern` and
  `matches`, with none of these: JavaScript has no equality to override. Two Rust `IRegex` are equal
  when their patterns are equal and both use the port's table, or both came of one parser or its
  clones, or of parsers built from clones of one builder; two calls of `parse_with` never give equal
  ones, even from one function, since Rust cannot tell two functions to be one. Its `Display` is the
  pattern, and its clone shares what was parsed. A Go `Regexp` cannot be compared with `==`, since
  it holds a function, and its `String()` is the pattern.
- **The input a port takes.** The Java's `matches` takes any `CharSequence`; the TypeScript's a
  `string`; the Python's a `str`; the Rust's a `&str`; the Go's a `string`. The Rust has
  `matches_bytes` beside it, which takes a `&[u8]`: bytes that are no UTF-8 match nothing, and the
  source is not asked. A Python `str` may hold a high surrogate followed by a low one as two code
  points, which a UTF-16 string cannot tell from the supplementary character they encode; the Python
  takes them as two lone surrogates, so such an input matches nothing and such a pattern is refused,
  as each lone surrogate is in every port. They count two code points of a pattern's length, one
  each, where the character counts one.
- **A string that is no UTF-8.** A Go string is any bytes. In the Go port an input that is no UTF-8
  matches nothing, and a pattern that is none is a syntax error at the first maximal subpart of bytes
  that are none, each such subpart one code point, its description `pattern is not valid UTF-8`
  (`conformance/cases/README.md`, A string that is no UTF-8). The Rust answers such an input alike,
  in `matches_bytes`, and no pattern can be one, since its `parse` takes a `&str`. No other port can
  be given such a byte.
- **A caller's error.** The Java refuses a `null` argument with a `NullPointerException` naming the
  argument. The Python refuses a pattern or an input that is not a `str`, a source that cannot be
  called, and a length that is not an `int`, with a `TypeError`. The TypeScript checks no argument's
  type at run time but the two lengths', since its declarations state them, and a greatest length of
  `NaN` would admit every pattern: a length that is not a number is a `TypeError`, and one that is
  no integer a `RangeError`. In the Rust and the Go none of these compiles. The Go's `Matches`
  panics on a nil `*Regexp`, so that an error of `Parse` that went unread is seen. An exception the
  source itself throws propagates from `matches` in every port, and in the Rust and the Go a panic
  of the source's does. The next match is right in each.
- **How a match is held.** The Java, the TypeScript and the Python match a program of at most 256
  stopping instructions and 1,024 in all by sets of bits, its closures taken when built, and a
  larger one by thread lists, and ask the source the same questions either way. The Rust and the Go
  match every program by thread lists, and allocate them for each match. The sets are words of 64
  bits in the Java and of 32 bits in the TypeScript, a JavaScript bitwise operation working on 32,
  each with another path past one word, and one arbitrary-precision `int` in the Python. So a match
  allocates nothing in the Java for a pattern of at most 63 character tests, needs no array in the
  TypeScript for one of at most 31, and allocates as it goes in the Python, whose `int` above 256 is
  a new object.
- **What a port is packaged as.** The Java is the JPMS module `io.ltr8.iregex`; the TypeScript is
  ESM and CommonJS builds with declarations, for Node and current browsers; the Python is the
  namespace package `ltr8.iregex`, typed, its modules but `__init__.py` private; the Rust is the
  crate `ltr8-iregex`, imported as `ltr8_iregex`, which needs `alloc` and no standard library, and
  carries Unicode's licence for its table; the Go is the module `ltr8.io/iregex`,
  whose package is `iregex`, with nothing but the standard library.

## In the ports' own tests

Each port's tests hold its invariants in its language, and some cannot be the others':

- **The stack.** The small-stack tests start a thread of a chosen stack size in the Java, use up
  the stack by recursion in the TypeScript, so that the share they leave varies by run, and lower
  the recursion limit, which is exact, in the Python. The Rust's start a thread of 96 KiB.
  A Go stack grows as it is used, so the Go's test holds the limit of 1,000 groups and no stack.
- **Allocation.** The Java's test that a match allocates nothing has no counterpart: a JavaScript
  host offers no count of what a call allocates, and the Python's bit-set path allocates. The Rust's
  test reads the size of the matcher's own lists, and holds that the program bounds them.
- **Equality and `null`.** The Java's tests of `equals`, `hashCode`, `toString` and `null` have no
  counterpart in the TypeScript. The Python's tests of its equality, hash, `repr`, pickling,
  copying and `TypeError` are its own (`test_python_contract.py`).
- **Random patterns.** The Python's and the TypeScript's tests draw their random patterns from
  mulberry32, bit for bit the same, so theirs are the same patterns; the Java's draw from
  `java.util.Random`, the Rust's from SplitMix64 and the Go's from PCG, of package `math/rand/v2`.
