# The conformance suite

This directory is the conformance suite of ltr8-iregex: cases of patterns, inputs and verdicts, in
JSON, that every port must answer as stated. The suite is the definition of conformance. A port at
project version `X.Y.Z` conforms when it passes every case of this directory as the hub holds it at
the tag `vX.Y.Z`.

Each port has one test, its reader, that reads every file here and checks every case against the
library. This README is everything a reader's author needs. Its first sections are the contract;
the later ones describe the families, the tools that keep the suite and how strong it is.

## Discovery

The suite is every regular file in this directory whose name ends in `.json`, the name matched
case-sensitively, and nothing in its subdirectories. There is no manifest and no order: a reader
lists the directory, reads each such file, and runs every case in it. A file of another name, this
README among them, is no part of the suite. The suite holds no symbolic link. Each of these is a
fault: an entry whose name ends in `.json` that is not a regular file, such as a directory; a suite
of no file; a suite whose files hold no case.

A port reads the suite at the hub commit its file `SUITE_PIN` names. The port's
`scripts/fetch-suite.sh` copies this directory at that commit into the port's `.suite/cases/` and
writes the commit to `.suite/PIN`. Its reader reads that copy, and fails when `.suite/` is absent
or `.suite/PIN` names another commit. The hub's `CLAUDE.md` (Versions) gives the whole rule.

## A file

A file is ASCII alone: every byte is a printable ASCII character (0x20 to 0x7E) or a line feed
(0x0A), and there is no byte order mark. A reader reports any other byte as a fault.

A file is strict JSON (RFC 8259): no object holds a key twice, no number is `NaN` or `Infinity`,
and nothing follows the object but its final line feed. The checker holds the suite to this. A
reader whose JSON parser can tell reports a breach as a fault; a reader need not write a parser to
find a repeated key.

A file is one JSON object with exactly these keys:

- `family`: a string equal to the file's name without `.json`. Otherwise a fault.
- `about`: a string, one sentence saying what the family aims at.
- `cases`: an array of cases, possibly empty.

The layout of a file is fixed, and the checker holds every file to it: a port's test may read a
file, write it back as text of its own, and compare the two. A file is these lines, each ended by
a line feed:

- `{"family": F, "about": A, "cases": [`, where `F` and `A` are the two strings;
- each case, one a line, each line but the last ended by `,` before its line feed;
- `]}`.

Within a line, `, ` separates the members of an object or an array, `: ` follows a key, and there
is no other space outside a string. The keys of an object are in the order this README lists them:
`family`, `about`, `cases`; `id`, `pattern`, `categories`, `options`, then `refused` or `accepted`;
`min_length`, `max_length`; `description`, `position`, `message`, or `constraint`, `description`,
`message`; `matches`, `rejects`. A number is an integer, written in decimal digits with no leading
zero, no fraction and no exponent, and with no sign but the `-` of a negative option. In a string,
`"` and `\` are written `\"` and `\\`; backspace, form feed, line feed, carriage return and tab
are written `\b`, `\f`, `\n`, `\r` and `\t`; every other character below U+0020 or above U+007E
is written `\uXXXX`, in four lower-case hexadecimal digits, a supplementary character as the two
escapes of its UTF-16 surrogate pair, high then low; every other character, `/` among them, is
written as itself. This is what Python's `json.dumps` writes with `ensure_ascii=True` and its
default separators, and what `suite.dump_family` in `../tools/` writes. A reader's JSON parser
decodes every escape alike, and judging a case needs none of this layout.

## A case

A case is a JSON object with these keys:

- `id`: a string of the form `FAMILY.NAME`, where `FAMILY` is the family of its file and `NAME`
  matches `[a-z0-9-]+(\.[a-z0-9-]+)*`. Otherwise a fault. An id is unique in the whole suite, and
  never reused for another case. A reader reports a failure by it.
- `pattern`: the pattern, a text value (below).
- `categories`: absent, or the string `"shared"`; `null` and every other value are a fault. Absent,
  the pattern is parsed with the port's default category source: the call a caller makes passing
  none. `"shared"`, it is parsed with the suite's shared source ("The shared source", below). On a
  refused case, `"shared"` means the shared source is passed to the parse, which refuses the
  pattern without asking it.
- `options`: absent, or an object of one or both of the keys `min_length` and `max_length`, each an
  integer from -2^31 to 2^31 - 1. Absent, the pattern is parsed by the call a caller makes stating
  no length. Present, it is parsed by the parser, or the call, made with these options and, where
  `categories` is `"shared"`, the shared source, and with no other option ("The length of a
  pattern", below).
- Exactly one of `refused` and `accepted`:
  - `refused`: an object of one of three forms, told apart by its keys:
    - exactly the keys `description`, a string, `position`, an integer of zero or more written as a
      JSON integer, with no fraction and no exponent, and `message`, a string. Parsing the pattern
      must refuse it with the port's syntax error, whose description, position and message are
      these, or, where the description is one of the three limits' ("The limits", below), with the
      port's limit error, whose description, position and message are these. The checker holds
      every position so. A reader treats a number that is no integer as a value of the wrong kind;
      it need not tell a negative position from a failing case.
    - exactly the keys `constraint`, the string `"MIN_LENGTH"` or `"MAX_LENGTH"`, `description`, a
      string, and `message`, a string. Parsing the pattern must refuse it with the port's
      constraint error, whose constraint, description and message are these. It has no position.
    - exactly the key `options`, whose value is `true`. The case holds `options`, and they make no
      parser.
  - `accepted`: an object with exactly the keys `matches` and `rejects`, each an array of text
    values, either possibly empty. Parsing the pattern must succeed; each text of `matches` must
    match the pattern and each text of `rejects` must not.

## Text values

A text value is a sequence of Unicode code points, written in one of two ways:

- a JSON string, whose escapes the reader's JSON parser decodes. A string never holds a lone
  surrogate, escaped or not; a surrogate pair's escapes denote the one supplementary code point
  they encode.
- exactly when the text holds a lone surrogate (a code point from U+D800 to U+DFFF), a JSON array
  of its code points, each an integer from 0 to 0x10FFFF. An array never holds a high surrogate
  (U+D800 to U+DBFF) directly followed by a low one (U+DC00 to U+DFFF), so a UTF-16 string built
  from it, one code point at a time, holds the same code points.

"Exactly when" holds both ways. An array that holds no lone surrogate, the empty array among them,
is a fault, and so is a string that holds a lone surrogate.

A port whose string type, or whose JSON parser, cannot hold a lone surrogate skips each case whose
pattern or any of whose inputs is an array, and reports how many cases it skipped. Every other case
it runs. No other case may be skipped. A port whose strings hold a lone surrogate skips nothing,
and reports 0 skipped.

### A string that is no UTF-8

A string of some languages, such as Go's, is any bytes, and may be no UTF-8. A text value is code
points, so no case holds such a string. A port that can be given one answers as follows, and holds
each answer by a test of its own.

A string is read from its start. Where no well-formed UTF-8 sequence begins, the bytes that are no
UTF-8 are the maximal subpart there (Unicode, section 3.9): the longest start of a well-formed
sequence that the bytes hold, or the one byte where none starts. It counts one, as the one U+FFFD a
decoder writes for it, and reading goes on after it. So a sequence cut short is one, as `E2 82`
before an `a` is, and each byte of an overlong form, of an encoded surrogate and of a value past
U+10FFFF is one on its own: `C0 80` is two, and `ED A0 80` three. U+FFFD written as its own three
bytes is an ordinary code point.

- **An input** that holds such bytes matches nothing, as one that holds a lone surrogate does.
- **A pattern** that holds them is refused with the syntax error, at the first maximal subpart,
  whatever else in it is no I-Regexp. Its description is `pattern is not valid UTF-8`, and its
  position counts the code points before that subpart. The pattern's length is judged first, as
  every pattern's is, in code points, each maximal subpart one.
- **A message** holds nothing of the pattern, as every message does (The tools): the bytes
  `61 C3 A9 FF 28` are refused with `pattern is not valid UTF-8 (at position 2)`.

A lone surrogate has no UTF-8, so the reader of a port whose strings are UTF-8 skips each case that
holds an array.

## The length of a pattern

RFC 9485 gives a pattern no greatest length. The limit is this library's, and these are its rules.
**A length is the pattern's in code points, in every language**, so that every port refuses the
same patterns.

| Option | Admits | Default |
|---|---|---|
| `min_length` | a pattern of at least this many code points, 0 or more | 0, which is every length |
| `max_length` | a pattern of at most this many code points, 1 to 8,192 | 1,024 |

The options make no parser where `min_length` is below 0, where `max_length` is below 1 or above
8,192, or where `min_length` is above `max_length`, set or by default: a `min_length` of 1,025 takes
a `max_length` too. No value says that there is no limit. The refusal of the options is a caller's
error, raised before any pattern is read. A read with no option takes the defaults, so that a port
has no read without a limit.

A port whose entry in [`docs/differences.md`](../../docs/differences.md) says that a `max_length` of
0 is one not set makes a parser of the default from it. Two cases state that option and refuse it,
`lengths.no-parser.1` and `lengths.no-parser.14`. On each, such a port is held to this in place of
the refusal: the parser is made, and it refuses a pattern of 1,025 code points for `max_length` and
not one of 1,024. The two are run and not skipped.

A port whose options are of an unsigned type cannot be given a negative one. Five cases state one,
and say that the options make no parser: `lengths.no-parser.2`, `.5`, `.6`, `.7` and `.15`. There
the type has refused them, and the port's reader counts each of the five, and no other case, as run
and passed without asking the port.

A pattern is then judged in this order, and is refused for the first that refuses it:

1. Its length against `min_length`, then against `max_length`, before any of it is parsed. A pattern
   of a refused length is refused for that whatever it holds: `)` under a `min_length` of 2, and
   1,025 of them by default, are refused for their length.
2. The grammar, with the nesting limit of 1,000, from the left, as a syntax error, and a nesting
   past the limit as a limit error ("What is read before what", below).
3. The limit of 200,000 instructions on what the pattern expands to, as a limit error. It is the
   same whatever the lengths, and no option raises it: `a{200000}` is nine characters, and refused.
   "The size of a pattern", below, says how they are counted.

Every code point counts one, however many bytes of UTF-8 or units of UTF-16 it takes, and a lone
surrogate counts one. A string that is no UTF-8 counts one for each maximal subpart of its bytes
that is none (A string that is no UTF-8). 1,024 times U+1F600 is within the default, as 1,024 times
`a` is, read with no option and with a `max_length` of 1,024 (`lengths.code-points.100` and `.101`);
with an `a` after it, or once more, it is past (`.11`, `.12` and `.103`). 8,192 times U+1F600 is
within a `max_length` of 8,192 (`.102`), and once more past it (`.24`). A position is in code points
too.

A port whose strings are not code points counts only where it has to. `n` UTF-16 code units are from
`n / 2` to `n` code points, and `n` bytes of UTF-8 from `n / 4` to `n`. So the length in units alone
admits a pattern whose greatest count is within `max_length` and whose least is not below
`min_length`, and refuses one whose least is past `max_length`. Only a pattern between is counted,
and no further than the answer needs: a limit of `n` code points reads at most `2n` UTF-16 units or
`4n` bytes.

A pattern refused for its length is not malformed: the library declines it. Its error is the port's
constraint error, which is neither a subclass nor a superclass of the syntax error, and carries:

- `constraint`: `MIN_LENGTH` or `MAX_LENGTH`, the option that refused it;
- `description`: `pattern is shorter than the minimum length of N in code points`, or `pattern is
  longer than the maximum length of N in code points`, where `N` is the option's value, or its
  default, in decimal digits with no separator;
- `message`: the description alone, which holds nothing of the pattern (The tools, below).

It has no position, since no character is at fault.

An input has no limit: matching takes time linear in it, and it is the caller's. `matches` raises
neither error.

### A port that has no limit

Every port has the two options, and a new one has them from its first release. A reader skips no
case for want of them.

`run_ports.py` and the differential harness can still run a port as it was at 1.0.0, before it had
the limit. Its runner says that it has none. Such a port reads every pattern, and is held to each
case that states `options` and is not refused for them, the options left out. `run_ports.py` leaves
out the other cases, those a length or the options refuse, and prints how many.

## The size of a pattern

A pattern may expand to at most 200,000 instructions. An instruction is a unit of this count, taken
from the program the pattern compiles to, where a quantifier copies what it repeats. A port need not
build such a program, but refuses the patterns that one would, at the positions one would. The
pattern is counted as it is written. Nothing is simplified: `(b?)?` costs more than `b?`, and
`(b|b)` more than `b`.

The instruction that accepts is counted first, so 199,999 are left for the pattern. They are charged
from the left, in the order this table gives, each to a place in the pattern. `x` is an atom that
costs `c`.

| Construct | Cost | In order, and the place each is charged to |
|---|---|---|
| A character, an escape, `.`, a category escape, a class | 1 | Its first code point |
| A group | What it holds | What it holds; its parentheses cost nothing |
| A sequence | The sum of its pieces | Each piece from the left; an empty one costs nothing |
| An alternation of `k` branches | The sum of its branches, and `2(k - 1)` | For each branch but the last: 1 to the `\|` after it, the branch, and 1 to that `\|` again. Then the last branch |
| `x{n}`, `x{n,n}` | `n * c` | `n` copies of `x` |
| `x{n,m}`, with `n < m` | `n * c + (m - n)(c + 1)` | `n` copies of `x`, then `m - n` times: 1 to the quantifier, and a copy of `x` |
| `x{n,}` | `n * c + c + 2` | `n` copies of `x`, 1 to the quantifier, one more copy of `x`, and 1 to the quantifier |

`x?` is `x{0,1}`, `x*` is `x{0,}` and `x+` is `x{1,}`, so they cost `c + 1`, `c + 2` and `2c + 2`. A
quantifier's place is its first code point: the `{`, `?`, `*` or `+`.

**The first copy of an atom is charged inside it**, each instruction to its own place, by this same
table. Every later copy is charged whole to the quantifier. The first copy is the first in the order
above, and so in `x?` and `x*` it comes after the quantifier's 1.

**A pattern past the limit is refused** with the limit error
`pattern expands to too many states to compile`, at the place the first instruction past the limit
is charged to. This is judged once the whole pattern has parsed, so `a{200000}(` is refused for its
group.

So `(b|c)?` costs 5, charged to the `?`, the `|`, the `b`, the `|` and the `c`:

| Pattern | Answer |
|---|---|
| `a{199994}(b\|c)?` | Accepted: exactly 200,000 with the accepting instruction |
| `a{199995}(b\|c)?` | Refused at 12, the `c` |
| `a{199996}(b\|c)?` | Refused at 11, the `\|` |
| `a{199997}(b\|c)?` | Refused at 10, the `b` |
| `a{199998}(b\|c)?` | Refused at 11, the `\|` |
| `a{199999}(b\|c)?` | Refused at 14, the `?` |
| `a{200000}(b\|c)?` | Refused at 1, the first quantifier |

What the table gives at its edges:

- `x{0}` and `x{0,0}` cost nothing, whatever `x` costs: `(a{1000000}){0}` is accepted.
- An empty group costs nothing, and neither does `(){n}`, up to `(){2147483647}`. The quantifier's
  own instructions still count: `()?` costs 1, `()*` and `()+` cost 2, and `(){n,m}` costs `m - n`.
- `(|)` costs 2.
- A cost can pass what 64 bits hold: `(((a{4}){1073741824}){1073741824}){4}` costs 2^64. A port may
  hold the cost of any construct at 200,000 once it is past that, and gives the same answers.

Groups nest at most 1,000 deep. That is another limit, judged with the grammar, and depth costs no
instruction.

## What is read before what

A pattern is read from the left, and is refused for the first thing that cannot be read. Three
places leave a choice of what comes first, and are settled so:

- **The end of a range is a character.** A category escape there is refused as an escape, at its
  backslash, whatever follows its letter: `[a-\p{L}]` is refused at 3 with
  `invalid I-Regexp escape`.
- **A quantifier's bounds are compared as soon as the second is read**, before its `}`: `a{4,0` is
  refused at 1 with `quantifier bounds are out of order`, and `a{4,4` with `expected a closing
  brace`.
- **A quantity past 2,147,483,647 is refused at once**, before anything after it is read:
  `a{2147483648,0` and `a{1,2147483648x}` are refused with `quantifier is too large`. Leading zeros
  do not count. The position is 1, the quantifier's, as in every refusal of one.

## The limits

A limit is a refusal that no option moves, by the owner's rule of 2026-12-16
(ltr8-io-standards `docs/limits.md`): its receiver must store the value another way, or use
another reader. A case refused for a limit states its refusal as any other, and a reader maps
this list onto its port's kind of refusal. This suite's syntax errors have a description and a
position and no reason code, so each limit is named here by its description.

| Refusal | Reads | What it holds | Bound |
|---|---|---|---|
| `pattern expands to too many states to compile` | `pattern` | what a pattern expands to | 200,000 instructions |
| `groups are nested too deeply` | `pattern` | groups open at once | 1,000 |
| `quantifier is too large` | `pattern` | a quantifier's count | 2^31 - 1 |

`quantifier bounds are out of order` is syntax and no limit. These three are refused as a limit, of
the limit kind, in every port: it is the contract a reader is written to. A case whose `refused`
holds one of these descriptions is refused with the port's limit error and with no other, and a
case whose `refused` holds any other description of this suite's syntax errors is refused with the
port's syntax error, whose class is no limit. A reader takes the three descriptions from the table
above and maps each onto its port's limit: `EXPANSION`, `NESTING` and `QUANTITY`. The limit error
holds the description and the position the case states, its message is the description and the
position as a syntax error's is, and its bound is the figure of the table: 200,000, 1,000 and
2,147,483,647. The bound is the library's, and nothing of the pattern. No case changes: each keeps
its description, position and message, and states no kind, so the table is how a reader knows it.

`max_length` is a constraint, which a caller raises up to its ceiling. A pattern over a
`max_length` at its ceiling can be moved no further.

| `max_length` of | Default | Ceiling |
|---|---:|---:|
| `pattern` | 1,024 | 8,192 |

## The shared source

The shared source answers a code point's General_Category by arithmetic, the same on every host and
in every Unicode version, so that the cases that use it judge category escapes alike everywhere.
For a code point `cp`, it answers

```
CATS29[(cp * 7919 + floor(cp / 13)) % 29]
```

where `CATS29` is, from index 0: `Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Zs Zl Zp Sm
Sc Sk So Cc Cf Cn Co`. `cp * 7919` reaches 2^31 from U+4234E and 2^32 from U+8469B, so it is
computed exactly in integer arithmetic of more than 32 bits: 64-bit integers, or a double, which
holds every integer below 2^53 exactly. U+10FFFF gives `(8822645009 + 85700) % 29`, which is 12, so
the shared source gives it `Pd`.

Every port asks its source only while matching, and never about a surrogate, and the differential
harness compares that; the suite does not require a reader to enforce it. A reader may make its
shared source refuse a question asked outside a match, about a surrogate, or about anything that
is no single code point. Such a refusal fails the case.

A port may ask about the character at one place of the input once or many times, and no case can
tell.

A port whose source answers in another vocabulary gives the same category in its own terms. The
Java port's source answers a `Character.getType` constant:

| Alias | Unicode name | `Character` constant |
|---|---|---|
| `Lu` | Uppercase_Letter | `UPPERCASE_LETTER` (1) |
| `Ll` | Lowercase_Letter | `LOWERCASE_LETTER` (2) |
| `Lt` | Titlecase_Letter | `TITLECASE_LETTER` (3) |
| `Lm` | Modifier_Letter | `MODIFIER_LETTER` (4) |
| `Lo` | Other_Letter | `OTHER_LETTER` (5) |
| `Mn` | Nonspacing_Mark | `NON_SPACING_MARK` (6) |
| `Mc` | Spacing_Mark | `COMBINING_SPACING_MARK` (8) |
| `Me` | Enclosing_Mark | `ENCLOSING_MARK` (7) |
| `Nd` | Decimal_Number | `DECIMAL_DIGIT_NUMBER` (9) |
| `Nl` | Letter_Number | `LETTER_NUMBER` (10) |
| `No` | Other_Number | `OTHER_NUMBER` (11) |
| `Pc` | Connector_Punctuation | `CONNECTOR_PUNCTUATION` (23) |
| `Pd` | Dash_Punctuation | `DASH_PUNCTUATION` (20) |
| `Ps` | Open_Punctuation | `START_PUNCTUATION` (21) |
| `Pe` | Close_Punctuation | `END_PUNCTUATION` (22) |
| `Pi` | Initial_Punctuation | `INITIAL_QUOTE_PUNCTUATION` (29) |
| `Pf` | Final_Punctuation | `FINAL_QUOTE_PUNCTUATION` (30) |
| `Po` | Other_Punctuation | `OTHER_PUNCTUATION` (24) |
| `Zs` | Space_Separator | `SPACE_SEPARATOR` (12) |
| `Zl` | Line_Separator | `LINE_SEPARATOR` (13) |
| `Zp` | Paragraph_Separator | `PARAGRAPH_SEPARATOR` (14) |
| `Sm` | Math_Symbol | `MATH_SYMBOL` (25) |
| `Sc` | Currency_Symbol | `CURRENCY_SYMBOL` (26) |
| `Sk` | Modifier_Symbol | `MODIFIER_SYMBOL` (27) |
| `So` | Other_Symbol | `OTHER_SYMBOL` (28) |
| `Cc` | Control | `CONTROL` (15) |
| `Cf` | Format | `FORMAT` (16) |
| `Cn` | Unassigned | `UNASSIGNED` (0) |
| `Co` | Private_Use | `PRIVATE_USE` (18) |

## The work of a match

Matching is linear in the input, and a character of it costs at most a visit to each instruction of
the pattern. **The work of one instruction does not grow with the categories its class names.** The
port reads them once, as one set, when it reads the pattern, and an instruction asks the source at
most one question. The characters and ranges of a class are searched and not walked, so the work
grows at most as the logarithm of their number.

So `([^\p{Cn}]?){99999}` takes as long for each character of its input when its class names `\p{Cn}`
165 times. That pattern is 1,003 code points, and is read by default. A port that tries a class's
members one by one lets such a pattern cost a hundred times the work or more. No case holds this,
since no case states a time. A port holds it by a test of its own, which compares the two.

## Judging a case

To judge a case, a reader makes the pattern and each input from its text value, parses the pattern
with the source and the options the case names, and holds the outcome to the case:

- **Refused, the options.** Making the parser, or the call where the port's options are its
  arguments, raises the port's error for a wrong value, and not the constraint error nor the syntax
  error. It is a verdict alone: what the error says is each port's.
- **Refused, a length.** Parsing raises the port's constraint error, and nothing else. Its
  constraint, its description and its message are each equal to the case's, compared exactly.
- **Refused, for a limit.** The case's description is one of the three of "The limits", and parsing
  raises the port's limit error, of the limit that description names, and nothing else. Its
  description, its position and its message are each equal to the case's, compared as those of a
  syntax error are, and its bound is the table's figure.
- **Refused, as no I-Regexp.** Parsing raises the port's syntax error, or a subclass of it, and
  nothing else. Its description, its position and its message are each equal to the case's, compared
  exactly as strings and as an integer. The description is the error's description alone. The
  position is a code-point index into the pattern, a lone surrogate counting as one code point and a
  supplementary character as one. The message is the whole text the error's message accessor gives
  (`str(error)` in Python, `error.message` in TypeScript, `getMessage()` in Java,
  `error.to_string()` in Rust, `err.Error()` in Go), with no
  exception type before it.
- **Accepted.** Parsing returns without raising. Each text of `matches` matches the pattern, and
  each text of `rejects` does not, where a text matches when the whole text is in the pattern's
  language: the port's match of a whole string (`matches` in every port so far) returns the
  language's boolean true, not a value that merely tests true. A match is never a search within the
  text.

Raising is any abnormal end: an exception of any kind, a stack overflow among them, from the
library or the source, in a parse that should succeed or in a match. It fails the case. On a
refused case, only the error its form names, or a subclass of it, is right.

A case passes when all of this holds, and fails otherwise. A case of the shared source is judged
with a source that answers exactly as above.

## When the suite and a reader disagree

A reader fails, as a fault of the suite and not as a case, on anything this README does not
describe. The faults are:

- in the directory: an entry whose name ends in `.json` that is not a regular file; no file; no
  case in any file;
- in a file: a byte that is neither printable ASCII nor a line feed, or a byte order mark; a breach
  of strict JSON, where the reader's parser can tell; a `family` that is not the file's name;
- a key this README does not name, in a file, a case, `options`, `refused` or `accepted`; a key it
  names that is missing; a case holding both or neither of `refused` and `accepted`; an `options`
  holding no key; a `refused` of none of the three forms;
- a value of the wrong kind, a number that is no integer among them; a `categories` other than
  `"shared"`, `null` included; a `constraint` other than the two; a string holding a lone
  surrogate, or an array holding none;
- an id not of the form `FAMILY.NAME` of its file's family; an id that appears twice.

Such a fault means the suite and the reader have diverged, and a reader that ignored it could pass
a suite it does not understand. A fault in a file fails the reader. Whether it goes on to judge
that file's well-formed cases is its own choice; it judges every other file. The suite's checker
(`../tools/check.py`) keeps the suite free of each of these.

## What a reader reports

A reader reports how many files it read, how many cases it ran, how many passed, how many it
skipped by the rule for arrays (0 for a port whose strings hold a lone surrogate), each fault with
its file, and, for each case that failed, its id and what differed: the expected and the actual
constraint, description, position or message, or the input whose verdict was wrong. It passes only
when no case failed and the suite held no fault.

## A conformance claim

A port conforms to the suite at a hub commit when its reader, run on this directory at that commit,
reports no failure and no fault, and skips nothing but the cases holding an array, and those only
because its string type cannot hold a lone surrogate. A port at project version `X.Y.Z` claims
conformance at the commit the hub's tag `vX.Y.Z` names. The claim says what the port's reader
skipped.

## What the suite does not cover

- A category source that answers badly or throws. What a port raises then differs by language by
  design (its type and its message), so no case uses such a source. The differential harness
  compares those errors between ports (`../differential/README.md`).
- How often and in what order a source is asked: the suite's sources are pure, and see neither.
- Each port's internals: the shape of its syntax tree, which way it matches a program, the stack it
  takes, what it allocates, how long it takes. A case may sit on either side of a boundary a port
  draws, and states only the verdict.
- Each language's own surface: equality and hashing of a parsed pattern, its text, pickling, thread
  safety, the error for an argument of the wrong type or a null, and the pattern an error carries.
- The categories a default source gives outside the stable set ("Categories without a source").
- A string that is no UTF-8 ("A string that is no UTF-8"), which few languages have.

## Categories without a source

A case without `categories` whose answer depends on a code point's General_Category depends only on
code points whose category is the same on every host the ports support: the Java from 21, Node from
24, Python from 3.11 and Go from 1.26, through the newest released. A table that a port carries of
its own, where its language gives no category, is such a host, as the Rust's is, of Unicode 18.0.
The checker takes a case without `categories` to depend on categories when it is accepted and its
pattern holds `\p` or `\P`, and holds every code point of every input of such a case, but a
surrogate, to the stable set.

The stable set is [`../tools/stable-categories.json`](../tools/stable-categories.json): the runs of
code points on which every host named in it gives one category, with that category. It was derived
by `../tools/stable.py` from Python 3.11.18, 3.13.15, 3.14.10 and 3.15.2 (Unicode 14.0, 15.1, 16.0
and 17.0), Java 21.0.12, 23.0.2, 24, 25.0.2 and 26, the early-access Java 28-ea+27, and Node
24.3.0 (Unicode 16.0), and holds 1,083,951 code points in 4,005 runs. Unicode 18.0's
`DerivedGeneralCategory.txt` gives each of them the same category. The checker holds every case
to it with no host installed. `check.py` or `stable.py --check`, given hosts, asks each of them and
fails if any gives a code point of the set another category; the hub's CI does so on the hosts it
runs.

## The families

| Family | Cases | What it aims at |
|---|---:|---|
| [`categories-default`](categories-default.json) | 176 | Category escapes by each port's default source, at stable code points |
| [`categories-shared`](categories-shared.json) | 363 | All 36 category names and their complements, alone and in classes, by the shared source |
| [`classes`](classes.json) | 94 | Ranges, negation, `-` and `^` at each place, escapes, many members |
| [`code-points`](code-points.json) | 48 | Supplementary characters, `.` and line terminators, lone surrogates |
| [`corpus`](corpus.json) | 13,524 | The differential generator's families, frozen with the answers every port gives |
| [`grammar`](grammar.json) | 154 | Each production of RFC 9485 section 3, accepted, with inputs |
| [`lengths`](lengths.json) | 211 | The least and the greatest length of a pattern, at each edge and one past it, and the options that make no parser |
| [`limits`](limits.json) | 465 | 200,000 instructions, at each instruction of each construct, and groups nested 1,000 deep, at each and one past |
| [`quantifiers`](quantifiers.json) | 92 | Every quantifier form, leading zeros, the ceiling 2,147,483,647, runs |
| [`quamina`](quamina.json) | 997 | Quamina's sample patterns, from Michael Kay's XSLT regex-syntax tests, at a pinned commit |
| [`refusals`](refusals.json) | 485 | Every description, in each place, with its position and exact message |
| Total | 16,609 | |

The hand-made families are written by `../tools/write_cases.py` from tables in it: the ports'
tests, carried pattern by pattern and verdict by verdict, and cases written from RFC 9485 and from
what the ports document. Every expectation there is stated by hand or computed from a rule this
README states (the shared source, a category's members, a pattern's size, a refusal's message),
never taken from a port. Of their 2,084 cases, 487 carry the tables of the ports' tests and READMEs;
the other 1,597 are written for the suite.

A case whose pattern is longer than 1,024 code points, and which asks something other than the
limit, states a `max_length` of 8,192, the upper bound. A pattern longer than that, which a port's
tests may have held before there was a limit, is here as one its length refuses.

- **grammar.** The ports' list of patterns in the interoperable subset, each given inputs; the
  ports' match tests, row by row; empty branches and groups; the edges of RFC 9485's character
  ranges, alone and in a class; characters that are ordinary outside a class, controls and
  separators among them; each `SingleCharEsc`, alone and in a class.
- **refusals.** The ports' table of refusals and their list of constructs outside the subset, each
  with its description, position and message; category names of every length; the ports' table of
  messages; patterns holding code points that could break, forge, hide in or reorder a line of a
  log (controls, U+2028, U+2029, `"`, lone surrogates, the invisible characters, beyond the first
  plane among them) and those beside them, and backslashes before a `u` and before anything else,
  none of which a message holds; long patterns refused at each place; every description in more
  than one place; which refusal comes first where a
  pattern holds two, the expansion limit being judged once the whole pattern has parsed, a range
  that ends in a category escape, and bounds out of order or too large with the quantifier cut
  short.
- **classes.** The ports' class tests; `-` first, last, both and escaped, and refused after a
  category escape; `^` first and elsewhere; ranges at their ends, adjacent, overlapping and astral;
  negation at U+0000 and U+10FFFF; metacharacters that are plain inside a class; a class of 1,000
  members repeated 99,999 times, and one of 2,000 members (the ports' test holds a million, and
  10,000 are refused for their length).
- **quantifiers.** The ports' quantifier tests; every form with and without leading zeros; the
  ceiling, at it and past it, with 5,000 leading zeros; the expansion of an optional copy of an
  atom that compiles to nothing; the ports' runs of one character and optional tails about 32, 64,
  128 and 256; closures as deep as the program.
- **limits.** The ports' expansion-limit tests: patterns at the limit, one past it, and crossing it
  at each kind of construct; optional atoms and alternations crossing at each instruction; 59
  constructs, quantifiers and alternations nested in each other among them, each at the limit and
  then with the limit crossed at each of its instructions in turn; constructs repeated, and nested
  quantifiers, to the greatest count that fits and one more; costs past what 32 and 64 bits hold;
  the ports' nesting tests, nested to the limit with a quantifier, a branch or a sequence on every
  level, and one past it; runs of one construct as long as a pattern may be, 8,192 characters, and
  of 10,000, refused for their length (the ports' tests hold 100,000, for the stack they take, which
  is outside the suite).
- **lengths.** Patterns of 1,023, 1,024 and 1,025 characters by default; at each edge of a
  `max_length` set higher, to 8,192, and lower, to 1; at each edge of a `min_length`, alone and
  equal to the `max_length`; the empty pattern; a pattern wrong in another way too, at a limit and
  one past it, in the grammar, in its nesting and in its expansion; an option beside the shared
  source; that a message holds nothing of a pattern; options that make no parser. Beyond ASCII,
  characters of two, three and four bytes of UTF-8, each one code point, at each edge of the
  default, of 8,192 and of limits set lower, one past it, and across it; the first and the last code
  point of each width; lone surrogates, one each.
- **categories-shared.** Each of the 36 names, as `\p` and `\P`, alone, in a class, negated in a
  class and beside a literal, against two code points of each two-letter category, one of them above
  U+4234D; two escapes in one class, negated or not; a category beside an astral range.
- **categories-default.** The ports' samples, one code point of each two-letter category against
  each name; U+0000, U+10FFFF and code points beyond the first plane; what a pattern is judged by
  when its caller passes no source; five code points of each category drawn from the stable set.
- **code-points.** Supplementary characters as one code point; `.` against every line terminator;
  the ports' lone surrogates in an input, against permissive patterns by both sources; lone
  surrogates in a pattern, refused wherever they stand.
- **corpus.** `../tools/freeze.py` runs the differential harness's generator (`generate.py`, seed
  9485) for its full corpus, its host family drawn from the stable set, and keeps every K-th case of
  each family that uses the shared or the default source: grammar (every 150th), mutated (60th),
  truncated (93rd), random (30th), prefix (6th), excerpt (12th), shortcut-parse (4th), category
  (4th), limits and limits-optional (10th), nesting (10th), bitset (64th), shortcut-copy and host
  (2nd), shortcut-negclass and shortcut-accept (all). Those 11,426 patterns are answered by the
  Java, the TypeScript and the Python, and are written only if the three agree on every one. An
  accepted pattern's inputs holding a lone surrogate are a case of their own, its id ending `.s`.
  The id `corpus.FAMILY.N` names the family and the case's index in the generator's corpus. The
  families of bad and throwing sources are left out, and the logging and counting sources are the
  harness's alone.

The corpus is kept under 5 MB. The generator gives each pattern many inputs, about 400 bytes of
text a pattern, so the strides above keep 11,426 patterns.

The `quamina` family is the sample patterns of [Quamina](https://github.com/timbray/quamina), a Go
implementation of I-Regexp by one of RFC 9485's authors, converted once by `../tools/quamina.py`
from Quamina's commit `e824611948818a85e78a9098bacef2b21198dd43`, its files held to their SHA-256.
They are the 993 samples of its `regexp_samples_test.go`, which says it was produced from Michael
Kay's regex-syntax tests of the XSLT 4.0 test suite (https://github.com/qt4cg/xslt40-test), and the
four patterns its `regexp_validity_test.go` asserts of in tests of their own. The hub's `NOTICE`
attributes them. Each sample is one case, made as follows.

- **What is Quamina's.** Which patterns are refused, and which strings each accepted pattern
  matches and does not. Quamina writes the escape as `~` and takes a bare `\` for the character;
  the tool rewrites each `~` escape as a `\` escape, `~~` as the bare `~` an I-Regexp writes, and
  each bare `\` as `\\`. The patterns are as Quamina reads them, which at 17 samples is not as the
  XSLT test reads its own: at 16 Quamina's file writes XSD's escaped backslash as `~~`, its own
  escaped tilde, and at one, which Quamina marks invalid, it reads XSD's two tildes as one.
- **What is the project's.** The description, position and message of each of the 762 refusals:
  Quamina says only that a pattern is invalid, so these are the answer on which the Java, the
  TypeScript and the Python agree. The tool writes nothing if they do not agree, if a port accepts a
  pattern Quamina marks invalid or refuses one it marks valid, or if a port answers any string
  otherwise than the case states.
- **The corrections.** The 235 accepted cases hold 679 strings, and 61 of them are corrected.
  Where the XSLT test a sample is drawn from gives an empty list of strings, Quamina's file gives a
  list of the empty string, on the side the empty list was; of those 127, 61 are wrong. 41 say the
  empty string matches a pattern that needs a character, such as `[^-z]+`, and 20 that it does not
  match a pattern that needs none, such as `[0-9]*`. Each is carried on the side Python's `re` puts
  it, an answer independent of the ports, and listed in
  [`../tools/quamina-corrections.json`](../tools/quamina-corrections.json), which the tool reads
  and holds to that answer on every run. Corrections are kept in that file rather than here so that
  the tool can check each one; this paragraph gives their count and their cause.
- **What is dropped.** The tool drops a string of a sample whose pattern holds a category escape
  when the string holds a code point outside the stable set, the sample too when none of its
  strings is left, and a string that is no UTF-8, naming each. At this commit it drops nothing:
  the 81 accepted samples with a category escape hold 173 strings, all in the stable set.
- **Ids.** A case's id is `quamina.` and the name in the comment Quamina's file puts before the
  sample, such as `quamina.regex-syntax-0002`. That comment names the XSLT test that follows the
  sample's own in the XSLT suite's file, commented-out tests included, which is why the file calls
  its numbers off by one: `regex-syntax-0002` is the sample of XSLT's `regex-syntax-0001`, and
  `regex-syntax-0057` that of `regex-syntax-0056a`. The one sample with no such comment is
  `quamina.issue-558`, after the Quamina issue its comment cites, and the four patterns of
  `regexp_validity_test.go` are `quamina.validity.` and the name of the Go test that states each.
  A string a sample lists twice is listed twice.

## The tools

They are in [`../tools/`](../tools/), need Python 3.11 or later, and find the ports as the
differential harness does (`../differential/README.md`, "Running it").

```bash
python3 conformance/tools/check.py         # the suite's shape, ids, text values, stable set, counts
python3 conformance/tools/run_ports.py     # the whole suite against every port
python3 conformance/tools/write_cases.py   # writes the hand-made families; --check compares
python3 conformance/tools/freeze.py        # writes corpus.json; --check compares
python3 conformance/tools/quamina.py --fetch  # writes quamina.json; --check compares
python3 conformance/tools/stable.py --check --python python3 --jdk "$JAVA_HOME" --node node \
    --rustc rustc --go go
python3 conformance/tools/mutants.py       # the suite against the harness's mutants
```

- `check.py` needs no port. It checks the directory, every file and every case against this README:
  regular files and at least one case, the bytes, strict JSON, the layout with its key order and
  escapes, every key and value, each family against its file's name, each id's form, unique ids
  and none retired, the rule for text values, each message against the rule below, each case against
  "The length of a pattern", whether it states a refusal for a length or none, the stable set for
  every case without `categories`, that the hand-made files are as `write_cases.py` writes them, and
  that the table above gives each file's count and the total. With `--python`, `--jdk`, `--node`,
  `--rustc` or `--go` it also checks the stable set on those hosts. It exits 1 on any fault.
- `run_ports.py` turns each case into a line of the harness's corpus, its pattern, its matches then
  its rejects, the shared source or the port's default, and the options, runs the harness's runner
  for each port on all of them, and holds every answer to its case. `--ports` chooses the ports,
  `--also-python` and `--also-jdk` add interpreters and JDKs, and `--jobs 1` runs one process a
  port. A case that holds a lone surrogate is left out for the Rust and the Go, whose strings hold
  none, and counted; its other texts are judged. The Go is held to the default on the two cases that
  state a `max_length` of 0, with a pattern of 1,024 code points and one of 1,025. It exits 1 if any
  port fails any case, naming each. It proves the suite true of every port from outside, before and
  beside each port's own reader.
- `write_cases.py` and `freeze.py` write the families; each, given `--check`, writes nothing and
  exits 1 if a file differs from what it would write. `freeze.py` refuses to write a case on which
  the ports disagree.
- `quamina.py` writes `quamina.json` from Quamina's two files at the pinned commit, read from a
  checkout (`--source DIR`) or from GitHub (`--fetch`), each held to its SHA-256; it runs the Java,
  the TypeScript and the Python for the refusals' wording and refuses to write a case any port
  answers otherwise. Given `--check` and a source, it writes nothing and exits 1 if the file differs
  from what it would write. Given `--check` alone, it needs neither Quamina nor a port: it holds
  every verdict on the empty string in `quamina.json`, and every correction, to Python's `re`.
- `stable.py --write` derives the stable set from the hosts named; `--check` holds hosts to it.
- `mutants.py` runs the suite on each mutant of the Python port that
  `../differential/mutation_check.py` makes.

**A refusal holds nothing of the pattern**, in every port, so that it is safe to log whatever the
pattern holds (ltr8-io/ltr8-io-standards#64). No description, message, field, accessor or cause of a
refusal holds a character of the pattern or a value made from it, such as a quantifier's bounds or a
category's name. A syntax error's description names the kind of fault, and is one of these:
`unexpected closing parenthesis`, `expected a closing parenthesis`, `groups are nested too deeply`,
`unexpected character where an atom was expected`, `trailing backslash`, `invalid I-Regexp escape`,
`expected an opening brace`, `expected a closing brace`, `invalid I-Regexp Unicode category`,
`unterminated character class`, `empty character class`, `trailing backslash in character class`,
`invalid character inside a character class`, `character range is out of order`, `expected a
decimal quantity`, `quantifier is too large`, `quantifier bounds are out of order`, `pattern expands
to too many states to compile`, and, in a port whose strings may be no UTF-8, `pattern is not valid
UTF-8`. A syntax error's message is the description, then ` (at position `, the position in decimal,
and `)`, as in `invalid I-Regexp escape (at position 0)`. A constraint error's message is its
description, which states the limit passed. A caller that shows the pattern beside a refusal quotes
it itself, with ltr8-unicode-units' quotation. A reader compares messages and needs none of this;
the checker holds every case's description and message to it.

## The result

Every port has the limit on a pattern's length. The Java, the TypeScript and the Python are held to
all 16,515 cases. The Rust and the Go, whose strings hold no lone surrogate, are each held to 13,198
and skip 3,317.

`run_ports.py` passed every case each is held to on the Python port at commit `e00c3aa`, the
TypeScript port at commit `da04429`, built from `src/`, the Java port at commit `cb3df49`, compiled
from `src/main/java` for Java 21, the Rust port at commit `f8663b3`, compiled from `src/`, and the
Go port at commit `38c7631`. The Python port ran on Python 3.13.15, the TypeScript port on Node
24.23.0 and 26.14.0, the Java port on Java 21.0.12, 25.0.2 and 26, the Rust port was compiled by
rustc 1.85 and 1.100.1, and the Go port was built by Go 1.26.0 and 1.27.5. One process a port on
this hub's development machine, the whole suite took the Python port on Python 3.13 33.1 seconds,
the TypeScript port on Node 24.23.0 1.2 seconds, the Java port on Java 25.0.2 1.0 seconds and the
Rust port 0.8 seconds. Most of the Python's time is in the patterns accepted at the limit, each a
program of 200,000 instructions.

The differential harness's mutation check plants 22 defects in copies of the Python port. The suite
alone catches 18 of them, and so does each half of it alone, the hand-made families and the corpus.
The four it does not catch are outside it: `negclass-flip` is equivalent (the harness says why);
`closure-order` changes only the order of a source's questions within a step; `category-message` and
`category-cs` change what a bad source's answer raises. Where a defect was caught by only a case or
two, cases were added for it: crossings at each instruction of an alternation (`crossing-bar`) and
guarded copies of atoms that compile to nothing (`copy-skip-empty-guarded`).

## Changing the suite

A case is never changed to fit a port; a port that fails a case has a defect, or the case has, and
either is a hub issue. A new case goes at the end of its group in `write_cases.py`, so that no id
moves. A case that comes to ask another question, its pattern, its options or its source changed,
takes a new id, and its old one is retired: `RETIRED` in [`../tools/suite.py`](../tools/suite.py)
holds every retired id, and `check.py` refuses a case that takes one. `lengths.utf-8.1` to `.99` are
retired: they counted a length in bytes of UTF-8. The group `lengths.code-points` counts code points
in their place. A new family is a new file here, laid out as above and written by
`suite.dump_family`, with its row in the table; a reader needs no change to read it. Regenerating
`corpus.json` after a change to the generator gives other cases under the same ids, and is a change
of the suite like any other.
