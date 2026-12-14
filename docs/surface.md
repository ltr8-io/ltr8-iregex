# The public surface, and what each port calls it

A port is the same library in its language's idiom. This is the map: a row is a thing every port
has, or one port has, under the name its column gives. A name a port adds or changes is added or
changed here in the same change. Where the ports differ in more than a name,
[`differences.md`](differences.md) says how and why.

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
| Parse a pattern, categories from the host | `IRegex.parse(pattern)`, a `CharSequence` | `parseIRegex(pattern)` | `parse_iregex(pattern)` |
| Parse, categories from a source | `IRegex.parse(pattern, generalCategory)` | `parseIRegex(pattern, generalCategory)` | `parse_iregex(pattern, general_category)` |
| A parsed pattern | `IRegex`, a final class made only by `parse` | `IRegex`, an interface of a plain object | `IRegex`, a final class made only by `parse_iregex` |
| Whether a whole string matches | `regex.matches(input)`, a `CharSequence` | `regex.matches(input)`, a `string` | `regex.matches(text)`, a `str`, passed by position |
| Whether a range of a larger text matches | `regex.matches(input, from, to)`, read in place | — | — |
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
