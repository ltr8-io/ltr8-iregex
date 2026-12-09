# Differential conformance harness

This harness runs two ports of the library on the same large generated corpus and compares every
answer. Each port refuses a pattern at the same position, with the same description and message,
and matches each input alike. The ports' own test suites pin chosen cases; this harness looks where
they do not, with hundreds of thousands of patterns, most of them hostile.

It runs the Python port (`ltr8-iregex-python`) and the TypeScript port (`ltr8-iregex-typescript`).
A runner for another port reads the same corpus and writes the same result lines ("The runner
contract" below); the comparer needs nothing else.

## What it compares

For each pattern, the harness compares:

- whether the port accepts or refuses it;
- for a refusal, the description, the position, the full message, and whether the error's pattern
  is the pattern passed;
- for an accepted pattern, the verdict on each input;
- for an error a category source causes during a match, its class and its message;
- with the logging and counting sources, every code point the source is asked about, in order.

A crash (any other exception) on either side is reported, even when both sides crash alike, and so
is an error from a source that answers well.

These differences between ports are intended, and the comparer allows them:

- The exception a bad category answer raises has the port's own type: `ValueError` for a bad
  string and `TypeError` for a value that is no string in Python, `RangeError` for both in
  TypeScript. The comparer checks that both raise, and that Python raises the right one of its two.
- The message for a bad string answer is the same in every port. The message for a value that is
  no string names the value's type in the port's own language (`int`, `NoneType` in Python;
  `number`, `object` in TypeScript), so the comparer checks only that both raise.
- Each port's default category source answers from its host's Unicode data, whose version differs
  by host. The corpus uses an explicit, shared source almost everywhere. The host family uses the
  default sources, at code points whose category every host in the run agrees on.

## The corpus

The generator's seed is fixed, so the same arguments make the same corpus. Patterns and inputs are
arrays of code points, so lone surrogates and control characters reach every port unchanged.

Each family, with its size in the full corpus and what it aims at:

- **grammar** (150,000): valid patterns from RFC 9485's grammar. Every production, nesting, empty
  branches and groups, every quantifier form with leading zeros, classes with ranges, escapes,
  leading and trailing `-`, `^`, all 36 category names and their complements, astral literals.
  Inputs are drawn from each pattern, with near misses, `\n`, `\r`, astral characters and lone
  surrogates.
- **mutated** (170,000): valid patterns with characters deleted, inserted, duplicated, swapped,
  replaced or cut off. The inserts are the characters that matter: metacharacters, digits, `p`,
  `P`, lone surrogates, controls, U+2028, bidirectional controls, astral characters. Most are
  refused, so this family tests description, position and message.
- **truncated** (93,216): every prefix of 1,500 valid patterns.
- **prefix** (4,824): every prefix of 18 intricate patterns, each also followed by special
  characters: constructs cut short.
- **limits** (1,433): programs sized just under, at and over 200,000 instructions in many shapes.
  Crossings at a quantifier, an atom and a `|`; empty atoms with huge quantities; quantities at
  and over 2,147,483,647; long digit strings with leading zeros.
- **limits-optional** (1,428): repeats, min-0 ones included, around an atom sized at the limit,
  as `(a{199999})?`. The crossing falls in the atom or at the quantifier.
- **nesting** (659): groups nested 998 to 1,002 deep, with varied prefixes, unclosed and
  overclosed.
- **excerpt** (5,024): patterns longer than 64 code points refused at the start, middle and end,
  with astral characters, controls, lone surrogates and escapable characters near the cut.
- **bitset** (313): programs on both sides of the bit-set and thread-list boundaries. 31 to 33
  and 255 to 257 stopping instructions, 1,023 to 1,025 instructions, inputs up to 600 characters.
- **shortcut-parse** (9,590): pairs of characters in 13 templates, and hand-picked edge cases.
  They aim at a parser's fast paths for lone characters and class members.
- **shortcut-copy** (375): bounded repeats of atoms that hold repeats, alternations and empty
  atoms. They aim at the copying of a compiled atom.
- **shortcut-negclass** (66): negated classes at U+0000 and U+10FFFF.
- **shortcut-accept** (32): acceptance at the end of the input, on both matching paths.
- **category** (864): every category name, plain and complemented, inside and outside classes.
- **badsource** (394): sources that answer a bad string, a value that is no string, or throw, at
  a code point the match may or may not reach.
- **random** (60,000): strings from an alphabet heavy in metacharacters.
- **host** (216): the ports' default sources, at code points whose category the hosts agree on.

The full corpus is 498,434 patterns with 4,098,636 inputs. Three corpora are derived from it
(`derive.py`):

- **calllog**: the 317,445 cases whose pattern names a category, judged by a source that logs each
  question.
- **padded**: 107,102 cases rewritten `(p)(|){600}`, too long for a bit-set matcher, so that the
  thread-list path judges them, with the logging source.
- **padcount**: half of padded, judged by the counting source. Its answer depends on how many
  questions came before, which makes the order of the questions within a step observable. A pure
  source cannot see that order, so this asks more of a port than its contract does.

## Running it

The harness needs Python 3.11 or later and Node 24 or later. A port's location comes from an
environment variable, else from the hub's sibling directory:

| Variable | Default |
|---|---|
| `IREGEX_PYTHON_SRC` | `../ltr8-iregex-python/src`, from the hub root |
| `IREGEX_TYPESCRIPT` | `../ltr8-iregex-typescript`, from the hub root |
| `IREGEX_JAVA` | `../ltr8-iregex-java`, from the hub root (no runner yet) |

The TypeScript port is built fresh from its `src/` with its own esbuild, so it needs its
`node_modules` (`npm ci`). `--typescript-dist` uses its `dist/index.js` instead.

```bash
python3 conformance/differential/run.py            # small: about 7,000 patterns, seconds
python3 conformance/differential/run.py --full     # the full corpus and the derived corpora
python3 conformance/differential/run.py --full \
  --also-python python3.11 --also-python python3.14 --also-python python3.15
```

`run.py` generates the corpus, runs both ports in parallel shards, compares them, and exits 1 if
anything disagrees. `--full` also runs the derived corpora and runs the Python port again with the
recursion limit set about 100 frames above its caller. `--also-python` runs the Python port again
on another interpreter, which must answer exactly as the first does. `--python` and `--node` name
the interpreters (default `python3` and `node` from the PATH). `--out` names the output directory
(default `out/` here, which git ignores). Each comparison's whole report is in
`out/results/*.compare.txt`, with the first cases of each kind of disagreement shown whole.

Other entry points:

- `mutation_check.py` plants defects in a copy of the Python port and checks that the corpus
  catches each. It needs the output of `run.py --full`.
- `probe.py COUNT SEED` checks the Python port alone. Any `str`, lone surrogates and surrogate
  pairs held as two code points included, is either accepted or refused with `IRegexSyntaxError`.
  `matches` never raises on any `str`. The recursion limit is set about 100 frames above the
  caller.

## The runner contract

A runner reads a corpus and writes a result file. It is invoked as `RUNNER CORPUS OUT SHARD
COUNT`, after any arguments of its own, and handles only the lines whose zero-based index is
`SHARD` modulo `COUNT`. `harness.run_sharded` drives any runner so invoked.

### A corpus line

Each line is one JSON object:

- `id`: an integer, unique in the corpus.
- `f`: the family, a string.
- `p`: the pattern, an array of code points, integers from 0 to 0x10FFFF.
- `in`: the inputs, an array of arrays of code points.
- `src`: the category source. Absent, it is the shared source; `"default"`, the port's own
  default; otherwise an object with a `kind`, below.

A code point array may hold lone surrogates (0xD800 to 0xDFFF) and any control character. It never
holds a high surrogate directly followed by a low one, so a UTF-16 host holds the same sequence: a
runner turns each code point into a string on its own (`String.fromCodePoint` per code point,
`StringBuilder.appendCodePoint`, `chr`) and joins them. A runner may check that its string reads
back as the same code points and set `"encodingProblem": true` in its result if it does not.

### The category sources

A source answers a code point's General_Category as its two-letter alias. Python's sources take a
one-character `str`; TypeScript's take a code point number. The answer is the same.

The shared source answers `CATS29[(cp * 7919 + floor(cp / 13)) % 29]`, where `CATS29` is, in
order: `Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Zs Zl Zp Sm Sc Sk So Cc Cf Cn Co`.

The kinds of `src`:

- `log`: appends the code point to a log, then answers as the shared source.
- `count`: appends the code point to the log, then answers
  `CATS29[(cp * 7919 + floor(cp / 13) + n) % 29]`, where `n` is the log's length after
  appending: 1 for the input's first question.
- `badstr`, with `at` and `ans`: asked about `at`, answers the string whose code points are
  `ans`; otherwise the shared source.
- `badtype`, with `at` and `val`: asked about `at`, answers a value that is no string; otherwise
  the shared source. `number` is 7, `null` is null, `object` an empty object or map, `bool`
  true, `undefined` undefined (null in a language without it), `array` an empty array or list.
- `throw`, with `at`: asked about `at`, throws an exception of the runner's own whose message is
  `boom U+XXXX`, the code point in upper-case hexadecimal of at least four digits; otherwise the
  shared source.

The log is emptied before each input is matched.

### A result line

Each line is one JSON object with the case's `id` and `r`:

- `"ref"`: the pattern is refused. `d` is the description, `pos` the position (a code-point
  index), `msg` the whole message, and `po` whether the error's pattern equals the pattern
  passed.
- `"acc"`: the pattern is accepted. `m` holds one entry an input, in order.
- `"crash"`: parsing threw something else. `x` is its type and message, at most 500 characters.

An entry of `m` is the verdict, `true` or `false`. With a `log` or `count` source, it is
`[verdict, [code points asked, in order]]`. When the match throws, it is `["E", class, type,
message]`, where `type` is the exception's type name and `class` is:

- `"range"`: the port's exception for a bad category answer;
- `"boom"`: the source's own exception, propagated;
- `"crash"`: anything else.

## The mutation check

`mutation_check.py` makes 24 copies of the Python port, each with one deliberate defect, and runs
each on a subset of the corpora: every case of the fixed families, every tenth of the rest, every
tenth call-log case and every other counting-source case. A defect is caught when the copy
disagrees with the TypeScript port's answers. The defects aim at the Python port's shortcuts and
at the rules that are easy to get subtly wrong: the parser's fast paths, the category-name excerpt,
the quantity ceiling, the nesting limit, the copying of a compiled atom, sizing, the crossing, the
flipped bounds of a negated class, merging ranges, acceptance, the order of closures, the bit-set
path, the message excerpt and escapes, and the checks of a source's answer.

On the full corpora 23 of the 24 are caught. The survivor, `negclass-flip`, is equivalent: a 0 put
before bounds that begin with 0 flips their parity as removing that 0 does. Two defects show why
two of the families exist. `crossing-repeat-first` is caught only by limits-optional. The plain
corpus has no min-0 repeat around an atom sized exactly to the limit. `closure-order` is caught
only by padcount: it changes the order of the source's questions within a step, all about one code
point, which a pure source cannot observe.

Some defects are caught by few results, and the corpus is thin there. Counted over the three
subsets, each disagreeing field once: `category-cs` (a source answering `Cs`) 35,
`category-name-cut` (an unknown category name of 16 or 17 code points) 48, and `crossing-bar` (a
crossing at a `|`) 61. `range-merge` (adjacent class ranges) is caught 17 times in the main
corpus and 211 times in the derived ones. Every other defect is caught more than 100 times.

## What it does not cover

- Inputs are at most about 600 code points long.
- The Java port has no runner yet.
- A feature only one port has is not compared:
  - Python: pickling, equality and hashing, `repr`, the `TypeError` for an argument of the wrong
    type, matching from within a source.
  - Python: a `str` holding a surrogate pair as two code points. UTF-16 cannot hold that sequence;
    `probe.py` checks the Python port alone on it.
  - TypeScript: the default source's own layer, which asks the host one category at a time and
    keeps the answers. It is reached only through the host family.
- A source that is not pure is outside every port's contract. Only padcount uses one.

## The result

The full run (`run.py --full --also-python python3.11 --also-python python3.14 --also-python
python3.15`) found no disagreement. It ran the Python port at commit
`268df3a19532b64db0e0297342defcd85a6533e9` on Python 3.13.15, and the TypeScript port at commit
`2fb6944349c358da50b4d3de04149463608b5613`, built from `src/`, on Node 24.3.0. Neither port had
uncommitted changes under `src/`. The run compared:

| Corpus | Patterns | Accepted | Refused | Inputs | Source questions |
|---|---:|---:|---:|---:|---:|
| corpus | 498,434 | 245,181 | 253,253 | 4,098,636 | |
| calllog | 317,445 | 153,036 | 164,409 | 3,022,681 | 20,507,513 |
| padded | 107,102 | 69,418 | 37,684 | 1,270,122 | 6,564,840 |
| padcount | 53,551 | 34,664 | 18,887 | 633,544 | 1,902,280 |

The Python port answered the whole corpus identically on Python 3.11.18, 3.13.15, 3.14.10 and
3.15.2 (Unicode 14.0, 15.1, 16.0 and 17.0), and again on 3.13.15 with the recursion limit about
100 frames above its caller. The mutation check caught 23 of its 24 defects; the survivor is the
equivalent one.
