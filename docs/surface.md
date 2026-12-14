# The public surface, and what each port calls it

A port is the same library in its language's idiom. This is the map: a row is a thing every port
has, or one port has, under the name its column gives. A name a port adds or changes is added or
changed here in the same change. Where the ports differ in more than a name,
[`differences.md`](differences.md) says how and why.

The names of The length of a pattern, below, are proposed: no port holds them yet. Every other name
here is held by the port its column names.

## What each port publishes

| Port | Import | Public names |
|---|---|---|
| Java | the module and package `io.ltr8.iregex` | `IRegex`, `IRegexSyntaxException` |
| TypeScript | `@ltr8/iregex`, ESM and CommonJS | `parseIRegex`, `IRegexSyntaxError`, and the types `IRegex` and `GeneralCategorySource` |
| Python | `ltr8.iregex` | `__all__`: `GeneralCategorySource`, `IRegex`, `IRegexSyntaxError`, `parse_iregex` |

The syntax tree, the compiled automaton and the category vocabulary are published by none.

## Parsing and matching

| What | Java | TypeScript | Python |
|---|---|---|---|
| Parse a pattern, categories from the host | `IRegex.parse(pattern)` | `parseIRegex(pattern)` | `parse_iregex(pattern)` |
| Parse, categories from a source | `IRegex.parse(pattern, generalCategory)` | `parseIRegex(pattern, generalCategory)` | `parse_iregex(pattern, general_category)` |
| A parsed pattern | `IRegex`, a final class made only by `parse` | `IRegex`, an interface of a plain object | `IRegex`, a final class made only by `parse_iregex` |
| Whether a whole string matches | `regex.matches(input)`, a `CharSequence` | `regex.matches(input)`, a `string` | `regex.matches(text)`, a `str`, passed by position |
| The pattern's text, exactly as passed | `regex.pattern()`, and `regex.toString()` | `regex.pattern` | `regex.pattern` |
| Equality and hash | `equals`, `hashCode` | — | `==`, `hash()` |
| Its text as a value | `toString()`, the pattern | — | `repr()`, the call that parses its pattern, with no source shown: `parse_iregex('[a-z]+')` |
| Pickling and copying | — | — | `pickle`, which parses again; `copy.copy` and `copy.deepcopy` give the object itself |

## The refusal

Every refusal comes from parsing, never from a match.

| What | Java | TypeScript | Python |
|---|---|---|---|
| The error | `IRegexSyntaxException`, a `RuntimeException` | `IRegexSyntaxError`, an `Error` | `IRegexSyntaxError`, a `ValueError` |
| Its position, a code-point index into the pattern | `e.position()` | `error.position` | `error.position` |
| Its description, the reason alone | `e.description()` | `error.description` | `error.description` |
| Its message: the description, the position and the pattern as shown | `e.getMessage()` | `error.message` | `str(error)` |
| The pattern refused, exactly as passed | `e.pattern()` | `error.pattern` | `error.pattern` |

The description and the message are the same text in every port, and the conformance suite holds
each refusal to them (`conformance/cases/README.md`, Judging a case).

## The length of a pattern

**Proposed, and held by no port yet.** A port takes these names in the change that gives it the
limit, or changes them here in the same change. What the limit answers is in
`conformance/cases/README.md`, The length of a pattern.

A pattern is at most 1,024 bytes of UTF-8 by default, and a caller may set that up to 8,192. The
count is the same in every port, and is of no unit a port's strings have. Every read has the limit:
the calls of Parsing and matching, above, take the defaults.

| What | Java | TypeScript | Python |
|---|---|---|---|
| Parse a pattern with options | `IRegex.parser()`, its options, `.build()`, then `parser.parse(pattern)`, a `String` | `iregexParser({ … })`, then `parser.parse(pattern)` | `parse_iregex(pattern, …)`, the options by keyword |
| A parser | `IRegexParser`, a final class, and its `IRegexParser.Builder` | `IRegexParser`, an interface of a plain object, and its options' type `IRegexParserOptions` | — |
| The least length in UTF-8 bytes, 0 by default | `.minLength(int)` | `minLength` | `min_length` |
| The greatest, 1,024 by default and 8,192 at most | `.maxLength(int)` | `maxLength` | `max_length` |
| The source of categories, as an option | `.generalCategory(source)` | `generalCategory` | `general_category`, the parameter it has |
| Options that make no parser | `IllegalArgumentException`, from `build()` | `RangeError`, from `iregexParser` | `ValueError`, from `parse_iregex` |
| The error of a refused length | `IRegexConstraintException`, an `IllegalArgumentException` | `IRegexConstraintError`, a `RangeError` | `IRegexConstraintError`, a `ValueError` |
| The option that refused it | `e.constraint()`, of the enum `IRegexConstraintException.Constraint`: `MIN_LENGTH`, `MAX_LENGTH` | `error.constraint`, `'MIN_LENGTH'` or `'MAX_LENGTH'` | `error.constraint`, `'MIN_LENGTH'` or `'MAX_LENGTH'` |
| Its description, the reason alone | `e.description()` | `error.description` | `error.description` |
| Its message: the description and the pattern as shown | `e.getMessage()` | `error.message` | `str(error)` |
| The pattern refused, exactly as passed | `e.pattern()` | `error.pattern` | `error.pattern` |

A parser is made once, is immutable, and reads any number of patterns. It has `parse` and nothing
else, which takes the pattern as the call beside it does, a `String` in the Java, and answers the
same `IRegex`. What it was made with is no part of what it answers: two `IRegex` of one pattern and
one source are equal whatever lengths they were read under.

The error of a refused length and the syntax error are two classes, neither a subclass of the other,
so that a caller tells a pattern the library declines from text that is no I-Regexp. Options that
make no parser raise neither. They raise the port's exception for a wrong value, of which the
constraint error is a subclass.

## The source of categories

A source answers the General_Category of a code point a `\p{..}` or `\P{..}` is tested against,
only while matching and never about a surrogate.

| What | Java | TypeScript | Python |
|---|---|---|---|
| Its type | `java.util.function.IntUnaryOperator` | `GeneralCategorySource`, `(codePoint: number) => string` | `GeneralCategorySource`, `Callable[[str], str]` |
| What it is asked | a code point, an `int` | a code point, a `number` | a character, a one-character `str` |
| What it answers | a `Character.getType` constant: `Character.UPPERCASE_LETTER` | the two-letter alias: `'Lu'` | the two-letter alias: `'Lu'` |
| The surrogate category, which no scalar value has and every port refuses | `Character.SURROGATE` | `'Cs'` | `'Cs'` |
| The source when none is passed | `Character::getType` | the host's `\p{gc=..}`, each answer kept, not exported | `unicodedata.category` |
| What a bad answer raises from `matches` | `IllegalArgumentException` | `RangeError` | `ValueError` for a `str`, `TypeError` for anything else |

The 29 two-letter categories, each with its Unicode name and its `Character` constant, are the
table of `conformance/cases/README.md`, The shared source.

## A caller's error

| What | Java | TypeScript | Python |
|---|---|---|---|
| An argument of the wrong type, or none | `NullPointerException`, naming the argument | not checked at run time | `TypeError` |

The options of The length of a pattern are checked in the TypeScript too: a length that is no number
is a `TypeError`, and one that is no integer a `RangeError`, since a limit that is `NaN` would admit
every pattern.
