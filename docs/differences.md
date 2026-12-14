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

The first three are about a category source that answers badly: what `matches` raises when the
source a caller passed answers something that is not a category. A source the caller writes is
outside RFC 9485, and each port reports the fault in its own language's terms. The conformance suite
uses no such source (`conformance/cases/README.md`, What the suite does not cover); the harness's
badsource family does. The fourth is about an option.

### `bad-answer-exception-type`

The exception `matches` raises for a bad answer is the port's own:

| Port | A string that is no category | A value that is no string |
|---|---|---|
| Java | `IllegalArgumentException` | no counterpart: the Java's source answers an `int` |
| TypeScript | `RangeError` | `RangeError` |
| Python | `ValueError` | `TypeError` |

Each is the language's exception for an argument or a value of the right type and a wrong value,
and Python's for a value of the wrong type. The comparer never compares the type of an exception
between ports: a bad answer's, and with it that of an exception the source itself throws, which is
each runner's own class. It checks on its own side that the Python raised the one of its two that
the message calls for, and that the Java raised `IllegalArgumentException`. Between every pair of
ports.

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
against the `int` its runner answered (`common.java_bad_answer`). Between the Java and each other
port.

### A `MaxLength` of 0 in the Go

The Go port, which is being written, reads a `MaxLength` of 0 as one not set, and so makes a parser
of the default, 1,024 bytes. The other ports refuse to make one. A Go program states its options in
a struct, whose fields are 0 until they are set, and Go's own packages read a 0 there as the
default. The port cannot tell a 0 that was written from one that was not. A negative length is
refused, as in every port.

Two cases of the suite state a `max_length` of 0 and refuse it. The Go is held on them to the
default instead, and runs both, by the rule in `conformance/cases/README.md`, The length of a
pattern. The comparer has no allowance for this yet, since the harness does not run the Go.

## One the comparison keeps out

### The host's Unicode data

Where the caller passes no source, a port answers `\p{..}` from its host's own Unicode data, where
the host has it: the Java from `Character.getType`, the TypeScript from the JavaScript engine's
`\p{gc=..}`, the Python from `unicodedata.category`. RFC 9485 names no Unicode version, so choosing
a runtime chooses the version: Java 21 carries Unicode 15.0, Node 24.3.0 16.0 and Python 3.11 14.0,
and a newer runtime a newer version.

Where the host has none, the port carries a table of its own. Rust's standard library gives no
General_Category, so the Rust port, which is being written, carries a table of Unicode 18.0, from
`ucd/18.0.0/DerivedGeneralCategory.txt` of the hub of ltr8-unicode-identifier. There, choosing the
port's version chooses Unicode's, whatever the compiler. Such a table is a host to the suite and to
the harness, as below.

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

- **The category source's vocabulary.** The Java's source is an `IntUnaryOperator` from a code
  point to a `Character.getType` constant, the JDK's own vocabulary, which needs no type of either
  library's; `Cs` is `Character.SURROGATE`. The TypeScript's takes a code point number and answers
  the two-letter alias (`'Lu'`), JavaScript having no such constants. The Python's takes a
  one-character `str` and answers the alias: `unicodedata.category`'s own signature, so that it is
  the default with nothing between. The harness's Java runner answers each question in the Java's
  vocabulary (`conformance/differential/README.md`, The Java's sources).
- **How often a source is asked.** A port asks about the character at one place of the input, at an
  instruction that only its category decides. The Java, the TypeScript and the Python ask at each
  such instruction, with the same questions in the same order. The Go and the Rust ports are being
  written. The Rust asks as often, about the same characters, but visits the instructions of one
  place in another order. The Go asks once a place, and keeps the answer until the next. With the
  repeats at a place removed, every port asks the same questions. A source that answers one
  character alike each time, the only kind a port's contract admits, gives the same match in each.
- **The default source's own layer.** The TypeScript asks the host about a code point once and
  keeps the answer, a byte for each code point of each block of 256 an input has reached, for the
  life of the module: a JavaScript host answers a category only through a regular expression, one
  test at a time. The Java asks `Character.getType`, and the Python `unicodedata.category`, each
  time, and remember nothing. The answers are the host's either way.
- **The refusal's class.** `IRegexSyntaxException` extends `RuntimeException` in the Java, so it is
  unchecked; `IRegexSyntaxError` extends `Error` in the TypeScript; `IRegexSyntaxError` is a
  `ValueError` in the Python, the exception `int('x')` raises. Its description, position, message
  and pattern are the same in all three.
- **How the options are given.** The Java makes a parser by a builder and the TypeScript from an
  object, since neither language has named arguments; the Python takes the options as keyword
  arguments of the call it has, and has no parser object. A parser reads as the call beside it does,
  with its options for the defaults.
- **A pattern read again from its `IRegex`.** A Python `IRegex` pickles and is read again from its
  pattern, so its pickle carries what reads a pattern longer than the default again. Its `repr` is
  the call that reads the pattern under the defaults, and shows no option, as it shows no source.
  The Java and the TypeScript have neither.
- **How a length is counted.** It is in bytes of UTF-8 in every port, and one answer. The Java's and
  the TypeScript's strings are UTF-16 and the Python's are code points, so each has its own bounds
  that spare it a count (`conformance/cases/README.md`, The length of a pattern), and no caller
  finds a length with `length()`, `.length` or `len` but for a pattern of ASCII.
- **The constraint error's class.** `IRegexConstraintException` extends `IllegalArgumentException`
  in the Java, `IRegexConstraintError` extends `RangeError` in the TypeScript, and is a `ValueError`
  in the Python: each the language's own for a value outside what is allowed. Its constraint,
  description, message and pattern are the same in all three.
- **Names, methods and attributes.** Each port names things in its language's idiom: a static
  method and accessor methods in the Java, a function and read-only properties in the TypeScript,
  a function and attributes in the Python. [`surface.md`](surface.md) gives each name.
- **Equality, hashing and text.** Two Java `IRegex` are equal when their patterns are equal and
  their sources are equal, for a function the same object, every pattern parsed without a source
  sharing one; `toString()` is the pattern. A Python `IRegex` is equal to another of the same
  pattern and an equal source (for a function, the same function, `unicodedata.category` when none
  is passed), is hashable, and its `repr` is the call that parses its pattern,
  `parse_iregex('[a-z]+')`, which shows no source; it pickles, parsed again from its pattern and
  source, and a copy is the object itself. A TypeScript `IRegex` is a plain object of `pattern` and
  `matches`, with none of these: JavaScript has no equality to override.
- **The input a port takes.** The Java's `matches` takes any `CharSequence`; the TypeScript's a
  `string`; the Python's a `str`. A Python `str` may hold a high surrogate followed by a low one as
  two code points, which a UTF-16 string cannot tell from the supplementary character they encode;
  the Python takes them as two lone surrogates, so such an input matches nothing and such a pattern
  is refused, as each lone surrogate is in every port. They count six bytes of a pattern's length,
  three each, where the character counts four.
- **A string that is no UTF-8.** A Go string is any bytes. In the Go port, which is being written,
  an input that is no UTF-8 matches nothing, and a pattern that is none is a syntax error at the
  first byte that is none, its description `pattern is not valid UTF-8`, each such byte shown in the
  message as `\xNN` (`conformance/cases/README.md`, A string that is no UTF-8). No other port's
  string can hold such a byte, so no two ports are asked the same text and answer otherwise.
- **A caller's error.** The Java refuses a `null` argument with a `NullPointerException` naming the
  argument. The Python refuses a pattern or an input that is not a `str`, a source that cannot be
  called, and a length that is not an `int`, with a `TypeError`. The TypeScript checks no
  argument's type at run time but the two lengths', since its declarations state them, and a
  greatest length of `NaN` would admit every pattern: a length that is not a number is a
  `TypeError`, and one that is no integer a `RangeError`. An exception the source itself throws
  propagates from `matches` in every port.
- **How a match is held.** Every port matches a program of at most 256 stopping instructions and
  1,024 in all by sets of bits, its closures taken when built, and a larger one by thread lists,
  and asks its source the same questions either way. The sets are words of 64 bits in
  the Java and of 32 bits in the TypeScript, a JavaScript bitwise operation working on 32, each
  with another path past one word, and one arbitrary-precision `int` in the Python. So a match
  allocates nothing in the Java for a pattern of at most 63 character tests, needs no array in the
  TypeScript for one of at most 31, and allocates as it goes in the Python, whose `int` above 256
  is a new object.
- **What a port is packaged as.** The Java is the JPMS module `io.ltr8.iregex`; the TypeScript is
  ESM and CommonJS builds with declarations, for Node and current browsers; the Python is the
  namespace package `ltr8.iregex`, typed, its modules but `__init__.py` private.

## In the ports' own tests

Each port's tests hold its invariants in its language, and some cannot be the others':

- **The stack.** The small-stack tests start a thread of a chosen stack size in the Java, use up
  the stack by recursion in the TypeScript, so that the share they leave varies by run, and lower
  the recursion limit, which is exact, in the Python.
- **Allocation.** The Java's test that a match allocates nothing has no counterpart: a JavaScript
  host offers no count of what a call allocates, and the Python's bit-set path allocates.
- **Equality and `null`.** The Java's tests of `equals`, `hashCode`, `toString` and `null` have no
  counterpart in the TypeScript. The Python's tests of its equality, hash, `repr`, pickling,
  copying and `TypeError` are its own (`test_python_contract.py`).
- **Random patterns.** The Python's and the TypeScript's tests draw their random patterns from
  mulberry32, bit for bit the same, so theirs are the same patterns; the Java's draw from
  `java.util.Random`.
