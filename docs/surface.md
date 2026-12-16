# The public surface, and what each port calls it

A port is the same library in its language's idiom. This is the map: a row is a thing every port
has, or one port has, under the name its column gives. A name a port adds or changes is added or
changed here in the same change. Where the ports differ in more than a name,
[`differences.md`](differences.md) says how and why.

## What each port publishes

| Port | Import | Public names |
|---|---|---|
| Java | the module and package `io.ltr8.iregex` | `IRegex`, `IRegexParser` and its `Builder`, `IRegexParserException`, `IRegexSyntaxException`, `IRegexConstraintException` and its `Constraint`, `IRegexLimitException` and its `Limit` |
| TypeScript | `@ltr8/iregex`, ESM and CommonJS | `parseIRegex`, `iregexParser`, `IRegexSyntaxError`, `IRegexConstraintError`, `IRegexLimitError`, `isIRegexParserError`, and the types `IRegexParserError`, `IRegex`, `IRegexParser`, `IRegexParserOptions` and `GeneralCategorySource` |
| Python | `ltr8.iregex` | `__all__`: `GeneralCategorySource`, `IRegex`, `IRegexConstraintError`, `IRegexLimitError`, `IRegexParserError`, `IRegexSyntaxError`, `Limit`, `parse_iregex` |
| Rust | the crate `ltr8_iregex` | `IRegex`, `IRegexParser` and `IRegexParserBuilder`, `IRegexParserError` with `SyntaxError`, `ConstraintError` and `LimitError`, `Reason`, `Constraint`, `Limit`, `BuildError`, `GeneralCategory`, `UNICODE_VERSION` |
| Go | `ltr8.io/iregex`, named `iregex` | `Parse`, `Regexp`, `NewParser`, `Parser`, `ParserOptions`, `ParserError`, `SyntaxError`, `ConstraintError`, `LimitError`, `Constraint` with `ConstraintMinLength` and `ConstraintMaxLength`, `Limit` with `LimitExpansion`, `LimitNesting` and `LimitQuantity`, `GeneralCategorySource`, `Categories`, `CategoryError`, `DefaultMaxLength`, `MaxLengthLimit` |

The syntax tree and the compiled automaton are published by none. The vocabulary of categories is
published by the Rust, whose language has no type for one, and by the Go, whose `Categories()` lists
the 29 aliases. The Rust and the Go have released nothing.

## Parsing and matching

| What | Java | TypeScript | Python | Rust | Go |
|---|---|---|---|---|---|
| Parse a pattern, categories from the host | `IRegex.parse(pattern)` | `parseIRegex(pattern)` | `parse_iregex(pattern)` | `IRegex::parse(pattern)`, a `&str`; or `pattern.parse::<IRegex>()` | `iregex.Parse(pattern)`, a `string` |
| Parse, categories from a source | `IRegex.parse(pattern, generalCategory)` | `parseIRegex(pattern, generalCategory)` | `parse_iregex(pattern, general_category)` | `IRegex::parse_with(pattern, general_category)` | `NewParser(ParserOptions{GeneralCategory: source})`, then `parser.Parse(pattern)` |
| A parsed pattern | `IRegex`, a final class made only by `parse` | `IRegex`, an interface of a plain object | `IRegex`, a final class made only by `parse_iregex` | `IRegex`, a struct made only by parsing | `*Regexp`; the zero `Regexp` is the empty pattern |
| Whether a whole string matches | `regex.matches(input)`, a `CharSequence` | `regex.matches(input)`, a `string` | `regex.matches(text)`, a `str`, passed by position | `regex.matches(input)`, a `&str`; `regex.matches_bytes(input)`, a `&[u8]` | `re.Matches(s)`, a `string` |
| The pattern's text, exactly as passed | `regex.pattern()`, and `regex.toString()` | `regex.pattern` | `regex.pattern` | `regex.pattern()`, and `regex.to_string()` | `re.Pattern()`, and `re.String()` |
| Equality and hash | `equals`, `hashCode` | — | `==`, `hash()` | `==`, `Hash` | — : `==` on a `Regexp` does not compile |
| Its text as a value | `toString()`, the pattern | — | `repr()`, the call that parses its pattern, with no source shown: `parse_iregex('[a-z]+')` | `Display`, the pattern; `Debug`, the pattern and whether it has a source | `String()`, the pattern |
| Pickling and copying | — | — | `pickle`, which parses again; `copy.copy` and `copy.deepcopy` give the object itself | `clone()`, which shares what was parsed | — |

## The refusal

Every refusal comes from parsing, never from a match. In the Rust it is the `Err` of the `Result`
that parsing returns, and in the Go the second value that it returns.

| What | Java | TypeScript | Python | Rust | Go |
|---|---|---|---|---|---|
| The error | `IRegexSyntaxException`, an `IllegalArgumentException` through the sealed base `IRegexParserException` | `IRegexSyntaxError`, an `Error` | `IRegexSyntaxError`, a `ValueError` | `SyntaxError`, held by the enum `IRegexParserError` as `IRegexParserError::Syntax` | `*SyntaxError`, an `error`, which `errors.As` finds |
| Its position, a code-point index into the pattern | `e.position()` | `error.position` | `error.position` | `error.position()` | `err.Position` |
| Its description, the reason alone | `e.description()` | `error.description` | `error.description` | `error.description()` | `err.Description` |
| Its message: the description and the position | `e.getMessage()` | `error.message` | `str(error)` | `error.to_string()`, and `error.message()` | `err.Error()` |

The description and the message are the same text in every port, and the conformance suite holds
each refusal to them (`conformance/cases/README.md`, Judging a case). Neither error holds anything
of the pattern, in its message or in any field (The tools, there). The Rust's error has a
`reason()` too, a `Reason` for each description, which no other port has.

## The length of a pattern

What the limit answers is in `conformance/cases/README.md`, The length of a pattern.

A pattern is at most 1,024 code points by default, and a caller may set that up to 8,192. The
count is the same in every port: a lone surrogate is one, and so is each maximal subpart of bytes
that are no UTF-8. Every read has the limit: the calls of Parsing and matching, above, take the
defaults.

| What | Java | TypeScript | Python | Rust | Go |
|---|---|---|---|---|---|
| Parse a pattern with options | `IRegex.parser()`, its options, `.build()`, then `parser.parse(pattern)`, a `String` | `iregexParser({ … })`, then `parser.parse(pattern)` | `parse_iregex(pattern, …)`, the options by keyword | `IRegexParser::builder()`, its options, `.build()?`, then `parser.parse(pattern)` | `NewParser(ParserOptions{…})`, then `parser.Parse(pattern)` |
| A parser | `IRegexParser`, a final class, and its `IRegexParser.Builder` | `IRegexParser`, an interface of a plain object, and its options' type `IRegexParserOptions` | — | `IRegexParser`, a struct, and its `IRegexParserBuilder` | `Parser`, a struct, whose zero value reads under the defaults, and its options' type `ParserOptions` |
| The least length in code points, 0 by default | `.minLength(int)` | `minLength` | `min_length` | `.min_length(usize)` | `MinLength`, an `int` |
| The greatest, 1,024 by default and 8,192 at most | `.maxLength(int)` | `maxLength` | `max_length` | `.max_length(usize)` | `MaxLength`, an `int`, where 0 is not set |
| The source of categories, as an option | `.generalCategory(source)` | `generalCategory` | `general_category`, the parameter it has | `.general_category(source)` | `GeneralCategory` |
| Options that make no parser | `IllegalArgumentException`, from `build()` | `RangeError`, from `iregexParser` | `ValueError`, from `parse_iregex` | `BuildError`, an enum, from `build()` | an `error` of no type of its own, from `NewParser` |
| The error of a refused length | `IRegexConstraintException`, an `IllegalArgumentException` | `IRegexConstraintError`, a `RangeError` | `IRegexConstraintError`, a `ValueError` | `ConstraintError`, held by the enum `IRegexParserError` as `IRegexParserError::Constraint` | `*ConstraintError`, an `error` |
| The option that refused it | `e.constraint()`, of the enum `IRegexConstraintException.Constraint`: `MIN_LENGTH`, `MAX_LENGTH` | `error.constraint`, `'MIN_LENGTH'` or `'MAX_LENGTH'` | `error.constraint`, `'MIN_LENGTH'` or `'MAX_LENGTH'` | `error.constraint()`, of the enum `Constraint`: `MinLength`, `MaxLength` | `err.Constraint`, of the type `Constraint`: `ConstraintMinLength`, `ConstraintMaxLength`, whose text is `MIN_LENGTH`, `MAX_LENGTH` |
| Its description, the reason alone | `e.description()` | `error.description` | `error.description` | `error.description()` | `err.Description` |
| The figure the pattern's length was held to | `e.bound()`, the `minLength` or `maxLength` | `error.bound?`, a `number`, the `minLength` or `maxLength` | `error.bound`, an `int` | `error.bound()`, an `Option<usize>` | `err.Bound` |
| Its message: the description, which states the limit | `e.getMessage()` | `error.message` | `str(error)` | `error.to_string()`, and `error.message()` | `err.Error()` |
| Any refusal of a parse | `IRegexParserException`, sealed and abstract, an `IllegalArgumentException`: the syntax, constraint and limit kinds, and no other; a `switch` over it needs no default | `IRegexParserError`, the type `IRegexSyntaxError \| IRegexConstraintError \| IRegexLimitError`, and `isIRegexParserError(e)`, a guard that stands for catching the base: `instanceof` narrows over the union, and a later minor version may add a kind, so a caller keeps a default arm; `IRegexSyntaxError` stays a plain `Error`, and `IRegexConstraintError` a `RangeError` | `IRegexParserError`, a `ValueError`: an `IRegexSyntaxError`, an `IRegexConstraintError` or, from 1.1, an `IRegexLimitError`, and no other | `IRegexParserError`, the enum of `Syntax`, `Constraint` and, from 1.1, `Limit`, `#[non_exhaustive]`, so a `match` on it has an arm for the rest | `ParserError`, an interface that `*SyntaxError`, `*ConstraintError` and, from 1.1, `*LimitError` alone implement, the target of `errors.As`; a type switch over it has a `default` |
| The error of a limit passed | `IRegexLimitException`, an `IllegalArgumentException` through the base | `IRegexLimitError`, a `RangeError`, with `position` (in code points), `description` and `message` as the syntax error has them, from 1.1 | `IRegexLimitError`, an `IRegexParserError`, from 1.1 | `LimitError`, held as `IRegexParserError::Limit` | `*LimitError`, an `error` |
| Which limit | `e.limit()`, of the enum `IRegexLimitException.Limit`: `EXPANSION`, `NESTING`, `QUANTITY` | `error.limit`: `'EXPANSION'`, `'NESTING'` or `'QUANTITY'` | `error.limit`, `'EXPANSION'`, `'NESTING'` or `'QUANTITY'` | `error.limit()`, of the enum `Limit`: `Expansion`, `Nesting`, `Quantity`; no `Reason` names a limit | `err.Limit`, of the type `Limit`: `LimitExpansion`, `LimitNesting`, `LimitQuantity`, whose text is `EXPANSION`, `NESTING`, `QUANTITY` |
| The figure of the limit | `e.bound()`: 200,000, 1,000 or 2,147,483,647 | `error.bound`, a `number`: 200000, 1000 or 2**31 - 1 | `error.bound`, an `int` | `error.bound()`, an `i64` | `err.Bound`, an `int64` |
| Where the pattern passes it, a code-point index | `e.position()` | `error.position` | `error.position` | `error.position()` | `err.Position` |
| Its description, the reason alone | `e.description()` | `error.description` | `error.description` | `error.description()` | `err.Description` |
| Its message, in the shape of a syntax error's: the description and the position | `e.getMessage()` | `error.message` | `str(error)` | `error.to_string()`, and `error.message()` | `err.Error()` |

A parser is made once, is immutable, and reads any number of patterns. It has `parse` and nothing
else, which takes the pattern as the call beside it does, a `String` in the Java, and answers the
same `IRegex`. The Rust's is a value too: `IRegexParser::default()` has the defaults, and `clone()`
shares its source. The Go's zero `Parser` has the defaults. What it was made with is no part of what
it answers: two `IRegex` of one pattern and one source are equal whatever lengths they were read
under.

In the Java all three kinds extend the sealed base, none another. Elsewhere the error of a refused
length and the syntax error are two classes, neither a subclass of the other, so that a caller tells
a pattern the library declines from text that is no I-Regexp. In the Python both are an
`IRegexParserError`, a `ValueError`. In the Rust they are two types, and two variants of
`IRegexParserError`; in the Go two types that are each a `ParserError`. Options that make no parser
raise neither. They raise the port's exception for a wrong value, of which the constraint error is a
subclass, and in the Rust are a third type, `BuildError`: `MaxLengthBelowOne`,
`MaxLengthAboveUpperBound` or `MinLengthAboveMaxLength`. In the Go the two are types apart, as
pointers, and options that make no parser are an ordinary `error` that is neither. Its constants
`DefaultMaxLength` and `MaxLengthLimit` are 1,024 and 8,192.

The expansion past 200,000 instructions, groups nested more than 1,000 deep and a quantifier's count
past 2^31 - 1 are limits, by the owner's rule of 2026-12-16 (ltr8-io-standards `docs/limits.md`).
Each was a syntax error in 1.0. At 1.1, by the owner's ruling, they are a kind of refusal of their
own, a limit, a break he accepts in a minor version. All five ports have moved: each refuses the
three with its limit error, and has three kinds, syntax, constraint and limit. The cases keep their
description and position, and every port's limit error has both. A caller of 1.0 who catches the
syntax error no longer catches the three; one who catches the base, or the host's exception for a
wrong value, does. The TypeScript's syntax error is a plain `Error`, so there a caller tells the
three apart with `isIRegexParserError` or `instanceof`.

## The source of categories

A source answers the General_Category of a code point a `\p{..}` or `\P{..}` is tested against,
only while matching and never about a surrogate.

| What | Java | TypeScript | Python | Rust | Go |
|---|---|---|---|---|---|
| Its type | `java.util.function.IntUnaryOperator` | `GeneralCategorySource`, `(codePoint: number) => string` | `GeneralCategorySource`, `Callable[[str], str]` | any `Fn(char) -> GeneralCategory + Send + Sync + 'static` | `GeneralCategorySource`, `func(rune) string` |
| What it is asked | a code point, an `int` | a code point, a `number` | a character, a one-character `str` | a character, a `char` | a code point, a `rune` |
| What it answers | a `Character.getType` constant: `Character.UPPERCASE_LETTER` | the two-letter alias: `'Lu'` | the two-letter alias: `'Lu'` | the enum `GeneralCategory`, its variants the two-letter aliases: `GeneralCategory::Lu` | the two-letter alias: `"Lu"` |
| The surrogate category, which no scalar value has and every port refuses | `Character.SURROGATE` | `'Cs'` | `'Cs'` | — : `GeneralCategory` has none | `"Cs"` |
| The source when none is passed | `Character::getType` | the host's `\p{gc=..}`, each answer kept, not exported | `unicodedata.category` | the port's own table of Unicode 18.0, not exported; `UNICODE_VERSION` names its version | the tables of package `unicode` |
| What a bad answer raises from `matches` | `IllegalArgumentException` | `RangeError` | `ValueError` for a `str`, `TypeError` for anything else | — : none can be written | a panic with a `*CategoryError`, whose `Rune` and `Answer` say what was asked and answered |

The 29 two-letter categories, each with its Unicode name and its `Character` constant, are the
table of `conformance/cases/README.md`, The shared source.

## A caller's error

| What | Java | TypeScript | Python | Rust | Go |
|---|---|---|---|---|---|
| An argument of the wrong type, or none | `NullPointerException`, naming the argument | not checked at run time | `TypeError` | — : it does not compile | it does not compile; `Matches` on a nil `*Regexp` panics |

The options of The length of a pattern are checked in the TypeScript too: a length that is no number
is a `TypeError`, and one that is no integer a `RangeError`, since a limit that is `NaN` would admit
every pattern.
