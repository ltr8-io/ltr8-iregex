# Differential conformance harness

This harness runs the ports of the library on the same large generated corpus and compares every
answer of each pair of ports. Each port refuses a pattern at the same position, with the same
description and message, and matches each input alike. The ports' own test suites pin chosen
cases; this harness looks where they do not, with hundreds of thousands of patterns, most of them
hostile.

It runs the Python port (`ltr8-iregex-python`), the TypeScript port (`ltr8-iregex-typescript`), the
Java port (`ltr8-iregex-java`), the Rust port (`ltr8-iregex-rust`) and the Go port
(`ltr8-iregex-go`), and compares each with each of the others. A runner for another port reads the
same corpus and writes the same result lines ("The runner contract" below); the comparer needs
nothing more than the port's name and its deliberate differences from the others.

## What it compares

For each pattern, the harness compares:

- whether the port accepts or refuses it;
- for a refusal, the description, the position, the full message, and whether the error's pattern
  is the pattern passed;
- for a refusal for the pattern's length, the constraint, the description, the full message, and the
  error's pattern likewise; and whether options make a parser;
- for an accepted pattern, the verdict on each input;
- for an error a category source causes during a match, its class and its message;
- with the logging and counting sources, every code point the source is asked about, in order.

A crash (any other exception) on either side is reported, even when both sides crash alike, and so
is an error from a source that answers well.

### Deliberate differences

The differences between ports that are deliberate are listed in
[`docs/differences.md`](../../docs/differences.md). Those that change an answer the harness compares
are allowed by the comparer, for the pairs of ports the entry names and no others: `match_key`,
`check_error` and `left_out` in `compare.py` judge them, and `compare.ALLOWANCES` names each by its
entry. Each comparison's report names the allowances for its pair, and counts the answers it judged
under those that compare only the code point a message names, and the patterns and inputs left out
for a lone surrogate the port cannot hold; the exception's type is left out of every comparison
between two ports, and is not counted. The one difference of hosts, the Unicode data
each port's default source answers from, is kept out rather than allowed: the corpus uses an
explicit, shared source almost everywhere, and the host family uses the default sources only at
code points whose category every host in the run agrees on.

The ports do not differ in positions or patterns. Each counts a position in code points, a lone
surrogate as one, and gives back the pattern refused exactly as passed.

## The corpus

The generator's seed is fixed, so the same arguments and the same hosts make the same corpus.
Patterns and inputs are arrays of code points, so lone surrogates and control characters reach
every port unchanged. The Rust and the Go are given no lone surrogate, since their strings hold
none.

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
- **excerpt** (5,024): patterns of 60 to 200 code points refused at the start, middle and end,
  with astral characters, controls, lone surrogates and invisible characters about the place
  refused, none of which a message holds.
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
  Which code points depends on the hosts in the run; nothing else in the corpus does.
- **lengths** (250): patterns at the maximum length, one either side of it and past it, by default
  and set, some wrong in another way too, and options that make no parser. Beyond ASCII,
  characters of two, three and four bytes of UTF-8 and lone surrogates at each edge in code points,
  where bytes and UTF-16 units are more.

A pattern of another family longer than 1,024 code points is read with a `max_length` of 8,192, so
that it asks what its family asks.

The full corpus is 498,684 patterns, and holds 6,025,760 inputs. Three corpora are derived from it
(`derive.py`):

- **calllog**: the 317,445 cases whose pattern names a category, judged by a source that logs each
  question.
- **padded**: 107,102 cases rewritten `(p)(|){600}`, too long for a bit-set matcher, so that the
  thread-list path judges them, with the logging source.
- **padcount**: half of padded, judged by the counting source. Its answer depends on how many
  questions came before, which makes the order of the questions within a step observable. A pure
  source cannot see that order, so this asks more of a port than its contract does.

## Running it

The harness needs Python 3.11 or later, Node 24 or later, a JDK 21 or later, Rust 1.85 or later and
Go 1.26 or later, each for the ports chosen. A port's location comes from an environment variable,
else from the hub's sibling directory:

| Variable | Default |
|---|---|
| `IREGEX_PYTHON_SRC` | `../ltr8-iregex-python/src`, from the hub root |
| `IREGEX_TYPESCRIPT` | `../ltr8-iregex-typescript`, from the hub root |
| `IREGEX_JAVA` | `../ltr8-iregex-java`, from the hub root |
| `IREGEX_RUST` | `../ltr8-iregex-rust`, from the hub root |
| `IREGEX_GO` | `../ltr8-iregex-go`, from the hub root |

The TypeScript port is built fresh from its `src/` with its own esbuild, so it needs its
`node_modules` (`npm ci`). `--typescript-dist` uses its `dist/index.js` instead. The Java port is
compiled fresh from its `src/main/java` with `javac --release 21`, on the class path and without its
`module-info.java`, into the output directory, and `run_java.java` with it; it needs no Gradle and
nothing from the port's own build. The Rust port is compiled fresh from its `src/` with `rustc`, and
`run_rust.rs` against it, with no Cargo build. It is optimized, and its arithmetic is checked as a
debug build's is, so that an overflow is a crash that the run reports. `run_go.go` is built against
the Go port in a module of its own in the output directory, with the ltr8 modules private, so that
nothing asks the proxy for one. Nothing is written into a port's directory.

A port's dependency on another ltr8 library is read from its own manifest, and is the one the run
uses. Named by git, it is fetched at the commit named, from a checkout beside the port or from
GitHub. Released, it comes from its registry: the Java's jar from Maven Central, held to the SHA-1
kept beside it; the Python's newest release that its specifier admits from PyPI, its wheel held to
the SHA-256 PyPI keeps and unpacked onto the path; the Rust's crate from crates.io at the version
and checksum its `Cargo.lock` names, or, where the lock names none, those of the lock cargo writes
for its version, the crate held to that checksum, which crates.io's index must keep for that version
too. A version locked must be a plain semver one and a checksum a SHA-256, before either names a
path, so that no lock names a tree outside `out/sources/`, and the version must be one the
`Cargo.toml`'s requirement admits, as cargo reads it. Each is kept in `out/sources/`. A
dependency named any other way stops the run.

```bash
python3 conformance/differential/run.py            # small: about 7,000 patterns, seconds
python3 conformance/differential/run.py --full     # the full corpus and the derived corpora
python3 conformance/differential/run.py --ports python,java      # two of the ports
python3 conformance/differential/run.py --full \
  --also-python python3.11 --also-python python3.14 --also-python python3.15 \
  --also-jdk ~/.sdkman/candidates/java/21.0.12.0-oracle \
  --also-jdk ~/.sdkman/candidates/java/26-oracle
```

`run.py` generates the corpus, runs each port in parallel shards, compares each pair of ports, and
exits 1 if anything disagrees. `--ports` chooses two or more of `python`, `typescript`, `java`,
`rust` and `go` (default all); only the ports chosen run, and only their hosts decide the host
family. `--full` also runs the derived corpora, runs the Python port again with the recursion limit
set about 100 frames above its caller, and runs the Java port and the Rust port again on a thread of
256 KB of stack, the size the Java's own tests use (`--low-recursion` and `--small-stack` ask for
those alone). `--also-python` runs the Python port again on another interpreter, and `--also-jdk`
the Java port on another JDK, given by its home directory; each must answer exactly as the first
does. `--python` and `--node` name the interpreters (default `python3` and `node` from the PATH).
`--jdk` names the home of the JDK that compiles the Java side and runs it first (default
`JAVA_HOME`, else `javac` and `java` from the PATH); the classes are compiled for Java 21, so every
JDK from 21 on runs the same ones. `--rustc` names the Rust compiler (default `rustc` from the
PATH), and `--go` the go command (default `go`); `GOTOOLCHAIN` in its environment chooses the Go.
`--out` names the output directory (default `out/` here, which git ignores).

The output directory holds `versions.json` (each port's commit, the versions of the hosts, and each
port's ltr8 dependencies), the corpora, and in `results/` each port's answers, `CORPUS.PORT.jsonl`,
and each comparison's whole report, `CORPUS.A-B.compare.txt`, with the first cases of each kind of
disagreement shown whole and every case of each kind in `CORPUS.A-B.compare.diff.json`. A rerun of
one port is `corpus.TAG.jsonl` and `corpus.TAG.compare.txt`, as `corpus.java-1.compare.txt`. The run
prints `versions.json` before it runs a port, and writes it once every port is built, having removed
an earlier run's first, so that a run whose build fails leaves none. A dependency is named with its
version, its registry and the hash it was held to, or with its git commit, as `run_ports.py` names
it too:

```json
"java dependencies": ["ltr8-unicode-units 1.0.0 (Maven Central, sha1 ...)"],
"python dependencies": ["ltr8-unicode-units 1.0.0 (PyPI, sha256 ...)"],
"rust dependencies": ["ltr8-unicode-units 1.0.0 (crates.io, checksum ...)"]
```

A Rust port that names it by git reads `ltr8-unicode-units-rust (git, rev ...)`. The Python port's
runners all take the dependencies the run resolved and reports, and resolve no specifier again. So
do the copies of the port that `mutation_check.py` and `../tools/mutants.py` run, each resolved once
by the port in `IREGEX_PYTHON_SRC` and printed before the first mutant.

Other entry points:

- `compare.py CORPUS A B --ports A,B` compares two result files of the ports named, and
  `compare.py CORPUS A B --same` two of one port, exactly.
- `mutation_check.py` plants defects in a copy of the Python port and checks that the corpus
  catches each. It needs the output of `run.py --full` with the Python and TypeScript ports.
- `probe.py COUNT SEED` checks the Python port alone. Any `str`, lone surrogates and surrogate
  pairs held as two code points included, is either accepted or refused with `IRegexSyntaxError`.
  `matches` never raises on any `str`. The recursion limit is set about 100 frames above the
  caller.

## The runner contract

A runner reads a corpus and writes a result file. It is invoked as `RUNNER CORPUS OUT SHARD
COUNT`, after any arguments of its own, and handles only the lines whose zero-based index is
`SHARD` modulo `COUNT`. `harness.run_sharded` drives any runner so invoked: it starts `COUNT`
runners at once, each writing its own `OUT`, and joins their files. A runner writes its whole
`OUT`, creating it, and exits 0; any other exit stops the run. It may write diagnostics to its
standard error.

### A corpus line

The corpus is UTF-8 holding ASCII alone: every other character in it is a JSON escape. Each line,
ended by a line feed, is one JSON object, whose keys may come in any order:

- `id`: an integer, unique in the corpus.
- `f`: the family, a string.
- `p`: the pattern, an array of code points, integers from 0 to 0x10FFFF.
- `in`: the inputs, an array of arrays of code points.
- `src`: the category source. Absent, it is the shared source; `"default"`, the port's own
  default, which a runner gets by parsing without passing a source; otherwise an object with a
  `kind`, below.
- `o`: the options of the pattern's length (`conformance/cases/README.md`, The length of a pattern),
  an object of none, one or both of `min_length` and `max_length`, each an integer, perhaps
  negative. Absent or empty, the pattern is parsed stating no length. The generator writes it empty
  where the default maximum length is what the case asks.

Every number in a corpus is an integer, and every string is a key or one of the words this section
names. A reader of the corpus needs objects, arrays, integers and strings, and nothing else of
JSON.

A code point array may hold lone surrogates (0xD800 to 0xDFFF) and any control character. It never
holds a high surrogate directly followed by a low one, so a UTF-16 host holds the same sequence: a
runner turns each code point into a string on its own (`String.fromCodePoint` per code point,
`StringBuilder.appendCodePoint`, `chr`) and joins them. A runner may check that its string reads
back as the same code points and set `"encodingProblem": true` in its result if it does not; the
comparer reports that case.

Every family is put to every port, and a runner skips no line. A runner whose port's strings hold no
lone surrogate says which texts it could not hold: a pattern by the result `"unheld"`, and an input
by a `null` in place of its verdict ("A result line", below). It answers every other text of the
line.

Where an option is below zero and the port's type for it is unsigned, no caller can make a parser of
it, and the runner answers `"opt"`.

### The category sources

A source answers a code point's General_Category as its two-letter alias. Python's sources take a
one-character `str`, and Rust's a `char`; TypeScript's, Java's and Go's take a code point number.
The answer is the same.

The shared source answers `CATS29[(cp * 7919 + floor(cp / 13)) % 29]`, where `CATS29` is, in
order: `Lu Ll Lt Lm Lo Mn Mc Me Nd Nl No Pc Pd Ps Pe Pi Pf Po Zs Zl Zp Sm Sc Sk So Cc Cf Cn Co`.
`cp * 7919` passes 2^31 above U+4234D, so a runner computes it in 64 bits or more.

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
- `throw`, with `at`: asked about `at`, throws an exception of the runner's own, of a type named
  `Boom`, whose message is `boom U+XXXX`, the code point in upper-case hexadecimal of at least four
  digits; otherwise the shared source.

The log is emptied before each input is matched. No port asks a source anything while it parses.

### The Java's sources

The Java port's source answers a `Character.getType` constant, an `int`. Its runner gives every
answer above in that vocabulary:

| The answer above | The Java runner's answer |
|---|---|
| one of the 29 two-letter categories | its constant: `Lu` is `UPPERCASE_LETTER` (1), `Cn` is `UNASSIGNED` (0), and so on |
| the string `Cs` | `SURROGATE` (19), which no scalar value has and the Java refuses |
| any other string | `NOT_A_TYPE[s % 5]`, where `s` is the sum of the string's code points |
| `badtype` `number`, `null`, `object`, `bool`, `undefined`, `array` | `NOT_A_TYPE[k % 5]`, `k` the value's index in that list: 17, -1, 31, -2147483648, 2147483647, 17 |

`NOT_A_TYPE` is 17, -1, 31, -2147483648, 2147483647: ints that are no constant. The constants fill
0 to 30 but for 17, so these are its gap, either side of its range, and the extremes of an `int`.
`common.java_bad_answer` makes the same choice, so that the comparer can check the Java's message
whole. A runner for another port whose sources answer in another vocabulary follows the same rule:
the same category in its own terms, `Cs` as it spells it, and, for an answer its type cannot get
wrong as the others' can, a value outside its vocabulary.

### The Rust's sources

The Rust port's source answers a `GeneralCategory`, an enum of the 29 two-letter categories. No
value of it is a bad answer. Where `badstr` or `badtype` asks for one, the runner's source panics in
its place, and the runner gives the class `"unwritten"`, with a message that names the code point
asked about, as a bad answer's does. So the comparison still sees that the port asked its source
there, and asked nothing more. `throw` panics with the runner's own `Boom`.

### The Go's sources

The Go port's source answers a `string`. It gives every answer of `badstr` but one that holds a lone
surrogate, and none of `badtype`. For those its runner does as the Rust's. `common.cannot_answer`
says which answers are which port's to write, and the comparer takes `"unwritten"` for no other.

### A result line

The result file is UTF-8. Each line, ended by a line feed, is one JSON object with the case's `id`
and `r`. Its lines may come in any order, its keys too, and its strings may be escaped or not; a
lone surrogate in a string is written as its `\uXXXX` escape. The comparer reads each line with
Python's `json` and joins the two files by `id`. A case with no line, a second line of one case and
a line of no case are each a disagreement.

- `"ref"`: the pattern is refused with the port's syntax error or its limit error. `d` is its
  description, `pos` its position as the port reports it, `msg` its whole message as the port's
  message accessor gives it (`str(e)`, `e.message`, `getMessage()`, never with the exception's
  type before it). A refusal
  holds nothing of the pattern, so the runner reports nothing of it. Every port documents its
  position as a code-point index; a runner reports it as it is, and does not convert it.
- `"con"`: the pattern is refused with the port's constraint error. `c` is its constraint,
  `MIN_LENGTH` or `MAX_LENGTH`, and `d` and `msg` are as of `"ref"`.
- `"opt"`: the line's options make no parser.
- `"unheld"`: the pattern holds a lone surrogate, and the port's strings hold none.
- `"acc"`: the pattern is accepted. `m` holds one entry an input, in order.
- `"crash"`: parsing threw something else. `x` is its type name, `": "` and its message, cut to
  500 code points. A crash is reported whatever the other side did, so `x` is never compared.

A limit refusal, which no option moves, is reported as `"ref"`, as a syntax refusal is. A runner
finds the port's limit class by its public name, if the port has one, so that it runs both before
and after the port moves its limits out of the syntax error.

Every port has the bound on a pattern's length, a constraint. The runners of the Python, the
TypeScript and the Java still ask their port whether it has one, by its public names, so that a port
can be run as it was at 1.0.0, before it had the bound. Where it has none, the runner reads the
pattern stating no option, and puts `"lim": false` in the result of every line that holds `o`. The
comparer leaves out a line where one side says so and either answers `"con"` or `"opt"`, and its
report counts them; it compares every other line. No port needs this now, and `"lim"` is to go from
the runners, the comparer and `../tools/run_ports.py`.

An entry of `m` is the verdict, `true` or `false`, or `null` for an input that holds a lone
surrogate, where the port's strings hold none. The comparer takes `"unheld"` and `null` from a port
of `common.HOLDS_NO_SURROGATE` alone, and only where the text does hold one. With a `log` or `count`
source, it is `[verdict, [code points asked, in order]]`. When the match throws, it is `["E", class,
type, message]`, with no log, where `type` is the exception's type name without its package and
`class` is:

- `"range"`: the port's exception for a bad category answer;
- `"unwritten"`: no exception of the port's, but the runner's, where the port's source cannot
  answer what the line asks (`common.cannot_answer`);
- `"boom"`: the source's own exception, propagated;
- `"crash"`: anything else.

The message of a `"crash"` entry is cut to 500 code points; the others are whole. The comparer
compares `class` and `message` between ports, under the allowances (Deliberate differences, above),
and `type` only between two runs of one port, where everything is compared.

The Python, the Java and the Rust runner write a line as Python's `json.dumps(...,
ensure_ascii=True)` does, so where those ports answer alike their lines are the same bytes. The
TypeScript runner writes `JSON.stringify`'s form, and the Go runner `encoding/json`'s.

### Adding a port to the harness

A new port's runner goes beside the others, and the harness learns it in these places:

- `common.py`: its location, its name in `PORTS`, its place in the sets of ports that share a
  difference, where it belongs in any, and the answers its source cannot give, in `cannot_answer`;
- `harness.py`: a function that returns its command;
- `run.py`: its build, its versions, its runner and its reruns;
- `stable_categories.py`: its host's Unicode data, either every code point's category from its
  default source, as the Python, the Java, the Rust and the Go give it, or a confirmation of the
  candidates, as Node gives it;
- `../tools/run_ports.py` and `../tools/stable.py`: the same build and runner.

Where it differs from another port in an answer the harness compares, each difference, an entry of
`docs/differences.md`, is judged in `match_key`, `check_error` or `left_out`, and the pair is added
to its allowance in `compare.ALLOWANCES`, which only names it in the report.

The questions a source is asked are compared whole, in order, between the ports here, which ask
alike, but for the Go, which asks fewer times (`docs/differences.md`, `source-asked-once-a-place`).
Between a pair with the Go, the logs of calllog and padded are compared with each run of one code
point cut to one, no run of the Go's being longer than the other port's, and the matches of padcount
are compared in neither verdict nor questions, since its source answers by how many questions came
before.

## The mutation check

`mutation_check.py` makes 22 copies of the Python port, each with one deliberate defect, and runs
each on a subset of the corpora: every case of the fixed families, every tenth of the rest, every
tenth call-log case and every other counting-source case. A defect is caught when the copy disagrees
with the TypeScript port's answers. The defects aim at the Python port's shortcuts and at the rules
that are easy to get subtly wrong: the parser's fast paths, the cut of a long category name, the
quantity ceiling, the nesting limit, the copying of a compiled atom, sizing, the crossing, the
flipped bounds of a negated class, merging ranges, acceptance, the order of closures, the bit-set
path, and the checks of a source's answer and the escaping of a bad one in its message. It plants no
defect in another port.

On the corpora of a full run of the Python port at commit `26ab18e` and the TypeScript port at
commit `b2384fc`, 21 of the 22 are caught. The survivor, `negclass-flip`, is equivalent: a 0 put
before bounds that begin with 0 flips their parity as removing that 0 does. Two defects show why two
of the families exist. `crossing-repeat-first` is caught only by limits-optional. The plain corpus
has no min-0 repeat around an atom sized exactly to the limit. `closure-order` is caught only by
padcount: it changes the order of the source's questions within a step, all about one code point,
which a pure source cannot observe.

Some defects are caught by few results, and the corpus is thin there. Counted over the three
subsets, each disagreeing field once: `category-cs` (a source answering `Cs`) 35 and `crossing-bar`
(a crossing at a `|`) 61. `range-merge` (adjacent class ranges) is caught 17 times in the main
corpus and 211 times in the derived ones. Every other defect is caught more than 100 times.

## What it does not cover

- Inputs are at most about 600 code points long.
- The small run, which is CI's, compares no questions a source is asked. Only the corpora that
  `--full` derives log them.
- A feature only one port has is not compared:
  - Python: pickling, equality and hashing, `repr`, the `TypeError` for an argument of the wrong
    type, matching from within a source.
  - Python: a `str` holding a surrogate pair as two code points. UTF-16 cannot hold that sequence;
    `probe.py` checks the Python port alone on it.
  - TypeScript: the default source's own layer, which asks the host one category at a time and
    keeps the answers. It is reached only through the host family.
  - Java: equality and hashing, `pattern()` and `toString()`, the `NullPointerException` for a
    null argument, matching from within a source, and an input that is a `CharSequence` other
    than a `String`. The runner passes a `String`.
  - Rust: equality and hashing, `Display`, `reason()`, `bound()`, what a `BuildError` says, and
    `matches_bytes`, whose input may be no UTF-8, which a corpus cannot hold.
  - Go: a pattern and an input that are no UTF-8, the zero `Regexp` and `Parser`, a nil `*Regexp`,
    `Categories()`, the fields of a `CategoryError`.
- The ports as published are not what runs: the TypeScript, the Java and the Rust are built from
  their sources, the Java on the class path rather than as the module `io.ltr8.iregex`.
- A source that is not pure is outside every port's contract. Only padcount uses one.

## The result

The full run, `python3 conformance/differential/run.py --full`, found no disagreement between any
two ports. It ran the Python port at commit `e00c3aa21b67db906f585b00198934e7fa29bda9` on Python
3.13.15, the TypeScript port at commit `da044299c6df2ee36054e55af65dcc386415c292`, built from
`src/`, on Node 24.23.0, the Java port at commit `cb3df4900cc35494ae75ec32cccde130f57f93d9`,
compiled from `src/main/java` for Java 21, on Oracle JDK 25.0.2, the Rust port at commit
`f8663b3cd05083f612964b87c47ca92e5efee8c6`, compiled from `src/` by rustc 1.100.1, and the Go port
at commit `38c76318c35fb72f6809ef27416569ac4f908510`, built by Go 1.27.5. No port had uncommitted
changes. Each two of the Python, the TypeScript and the Java compared:

| Corpus | Patterns | Accepted | Refused | Inputs | Source questions |
|---|---:|---:|---:|---:|---:|
| corpus | 498,696 | 245,268 | 253,421 | 4,098,730 | |
| calllog | 317,445 | 153,036 | 164,409 | 3,022,681 | 20,507,513 |
| padded | 107,102 | 69,418 | 37,684 | 1,270,122 | 6,564,840 |
| padcount | 53,551 | 34,664 | 18,887 | 633,544 | 1,902,280 |

In the corpus, 113 of the refusals are of a length, and the options of 7 patterns more make no
parser. The Rust and the Go hold no lone surrogate. Each was compared with the three on what its
strings can hold, and with the other:

| Corpus | Patterns | Accepted | Refused | Inputs | Source questions | Left out |
|---|---:|---:|---:|---:|---:|---:|
| corpus | 472,168 | 245,268 | 226,893 | 3,476,176 | | 26,528 patterns, 622,554 inputs |
| calllog | 310,532 | 153,036 | 157,496 | 2,527,191 | 17,470,258 | 6,913 patterns, 495,490 inputs |
| padded | 104,476 | 69,418 | 35,058 | 1,067,076 | 5,644,479 | 2,626 patterns, 203,046 inputs |
| padcount | 52,236 | 34,664 | 17,572 | 532,379 | 1,610,664 | 1,315 patterns, 101,165 inputs |

For the pairs with the Go, the questions are with repeats cut to one; the 532,379 inputs of padcount
are left out too, so that its patterns alone are compared; and one pattern of the corpus states a
`max_length` of 0.

Under the allowances, the comparer judged by the code point each message names 210 match errors
between the Python and the TypeScript (a value that is no string), 848 between the Java and each of
those two (every bad answer the badsource family reaches), and 844 between the Rust and each other
port (the same, but the four at an input the Rust cannot hold). Between the Go and the Python, or
the TypeScript, it judged 245 so, which the Go's source cannot give, and 35 with the long answer
cut. Between the Go and the Java, 844: those 245, and 599 where the Java names an `int`. The Python
port answered the corpus identically with the recursion limit about 100 frames above its caller, and
the Java port and the Rust port on a thread of 256 KB of stack.

### On other hosts

An earlier full run was on more hosts. It was of the corpus before the lengths family joined it, and
of the ports before they had the limit on a pattern's length, and the Rust and the Go were not in
it:

```bash
python3 conformance/differential/run.py --full \
  --also-python python3.11 --also-python python3.14 --also-python python3.15 \
  --also-jdk ~/.sdkman/candidates/java/21.0.12.0-oracle \
  --also-jdk ~/.sdkman/candidates/java/26-oracle \
  --also-jdk ~/.sdkman/candidates/java/28.0.0.0+ea.27-open
```

It ran the Python port at commit `361c8e58fac09d5300d5fee83bff8eedeefdf8df` on Python 3.13.15,
the TypeScript port at commit `fedbc933e7373bf71eb26909acea1c573ee404b4`, built from `src/`, on
Node 24.3.0, and the Java port at commit `d261f982a0542e11bae45c35af86a9ed160f947f`, compiled from
`src/main/java` for Java 21, on Oracle JDK 25.0.2 from the PATH. No port had uncommitted changes.
Each two of the three agreed on 498,434 patterns and 4,098,636 inputs, and on the three corpora
derived from them.

The Python port answered the whole corpus identically on Python 3.11.18, 3.13.15, 3.14.10 and
3.15.2 (Unicode 14.0, 15.1, 16.0 and 17.0), and again on 3.13.15 with the recursion limit about
100 frames above its caller. The Java port answered it identically on Oracle JDK 21.0.12, 25.0.2
and 26 (Unicode 15.0, 16.0 and 17.0) and on the early-access OpenJDK 28-ea+27, and again on 25.0.2
on a thread of 256 KB of stack. The host family drew its code points from the 1,083,951 on which
the four Pythons and the four JDKs agree, and Node, with Unicode 16.0, confirmed every one of the
2,780 sampled. The mutation check of that run planted 24 defects, two more than it plants now (The
mutation check), and caught 23; the survivor was the equivalent one.
