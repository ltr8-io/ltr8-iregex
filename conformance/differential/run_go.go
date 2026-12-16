// The Go runner: reads a corpus, writes one result line per case (README.md, "The runner
// contract").
//
// usage: run_go CORPUS.jsonl OUT.jsonl [SHARD COUNT]
//
//	run_go --categories OUT.json
//
// run.py builds it against the Go port's working tree, in a module of its own in the output
// directory. --categories writes the category the port's default source gives each code point, for
// stable_categories.py.
package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"runtime"
	"strconv"
	"unicode"

	iregex "ltr8.io/iregex"
)

// In the order the shared source indexes them, and not the port's own list, which it would test.
var cats29 = [29]string{"Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Me", "Nd", "Nl", "No", "Pc",
	"Pd", "Ps", "Pe", "Pi", "Pf", "Po", "Zs", "Zl", "Zp", "Sm", "Sc", "Sk", "So", "Cc", "Cf", "Cn",
	"Co"}

func hash(r rune, extra int) string {
	cp := int64(r)
	return cats29[(cp*7919+cp/13+int64(extra))%29]
}

// Boom is what the throwing source panics with.
type Boom struct{ message string }

// Unwritten is what a source panics with, asked about this code point, where the corpus has it
// answer what is no Go string: the answer cannot be written.
type Unwritten struct{ r rune }

type source struct {
	Kind string `json:"kind"`
	At   rune   `json:"at"`
	Ans  []rune `json:"ans"`
}

type testCase struct {
	ID      int             `json:"id"`
	Pattern []rune          `json:"p"`
	Inputs  [][]rune        `json:"in"`
	Source  json.RawMessage `json:"src"`
	Options map[string]int  `json:"o"`
}

// log is the code points the logging and counting sources were asked about, for the current input.
var log []rune

// text is the code points as a string, and false where one is a lone surrogate, which has no UTF-8.
func text(codePoints []rune) (string, bool) {
	for _, r := range codePoints {
		if unicode.Is(unicode.Cs, r) {
			return "", false
		}
	}
	return string(codePoints), true
}

// sourceOf makes the source a case names, nil for the port's default, and says whether it logs.
func sourceOf(raw json.RawMessage) (iregex.GeneralCategorySource, bool) {
	shared := func(r rune) string { return hash(r, 0) }
	if raw == nil {
		return shared, false
	}
	if string(raw) == `"default"` {
		return nil, false
	}
	var spec source
	if err := json.Unmarshal(raw, &spec); err != nil {
		fail(err)
	}
	at := func(answer func(r rune) string) iregex.GeneralCategorySource {
		return func(r rune) string {
			if r == spec.At {
				return answer(r)
			}
			return hash(r, 0)
		}
	}
	unwritten := func(r rune) string { panic(Unwritten{r}) }
	switch spec.Kind {
	case "log":
		return func(r rune) string { log = append(log, r); return hash(r, 0) }, true
	case "count":
		return func(r rune) string { log = append(log, r); return hash(r, len(log)) }, true
	case "badstr":
		if answer, ok := text(spec.Ans); ok {
			return at(func(rune) string { return answer }), false
		}
		return at(unwritten), false
	case "badtype":
		return at(unwritten), false
	case "throw":
		return at(func(r rune) string { panic(Boom{fmt.Sprintf("boom U+%04X", r)}) }), false
	}
	fail(fmt.Errorf("no source %q", spec.Kind))
	return nil, false
}

// read reads the pattern by the plain function where the case states no option and no source, and
// otherwise by a parser. made says whether its options make one.
func read(c testCase, pattern string, general iregex.GeneralCategorySource) (
	re *iregex.Regexp, made bool, err error,
) {
	if len(c.Options) == 0 && general == nil {
		re, err = iregex.Parse(pattern)
		return re, true, err
	}
	options := iregex.ParserOptions{GeneralCategory: general}
	for name, value := range c.Options {
		switch name {
		case "min_length":
			options.MinLength = value
		case "max_length":
			options.MaxLength = value
		default:
			fail(fmt.Errorf("no option %q", name))
		}
	}
	parser, err := iregex.NewParser(options)
	if err != nil {
		return nil, false, nil
	}
	re, err = parser.Parse(pattern)
	return re, true, err
}

func cut(value any) string {
	runes := []rune(fmt.Sprint(value))
	return string(runes[:min(len(runes), 500)])
}

func runCase(c testCase) (result map[string]any) {
	result = map[string]any{"id": c.ID}
	pattern, ok := text(c.Pattern)
	if !ok {
		result["r"] = "unheld"
		return result
	}
	general, logged := sourceOf(c.Source)
	defer func() {
		if value := recover(); value != nil {
			result = map[string]any{"id": c.ID, "r": "crash", "x": "panic: " + cut(value)}
		}
	}()
	re, made, err := read(c, pattern, general)
	if !made {
		result["r"] = "opt"
		return result
	}
	var syntax *iregex.SyntaxError
	var constraint *iregex.ConstraintError
	var limit *iregex.LimitError
	switch {
	case err == nil:
	case errors.As(err, &syntax):
		result["r"], result["d"], result["pos"] = "ref", syntax.Description, syntax.Position
		result["msg"] = syntax.Error()
		return result
	case errors.As(err, &limit):
		// A limit is reported as the syntax error is: the cases state the refusal as a syntax error.
		result["r"], result["d"], result["pos"] = "ref", limit.Description, limit.Position
		result["msg"] = limit.Error()
		return result
	case errors.As(err, &constraint):
		result["r"], result["c"], result["d"] = "con", constraint.Constraint, constraint.Description
		result["msg"] = constraint.Error()
		return result
	default:
		result["r"], result["x"] = "crash", fmt.Sprintf("%T: %s", err, cut(err))
		return result
	}
	answers := make([]any, len(c.Inputs))
	for i, input := range c.Inputs {
		if s, ok := text(input); ok {
			answers[i] = match(re, s, logged)
		}
	}
	result["r"], result["m"] = "acc", answers
	return result
}

func match(re *iregex.Regexp, s string, logged bool) (answer any) {
	log = []rune{}
	defer func() {
		switch value := recover().(type) {
		case nil:
		case *iregex.CategoryError:
			answer = []any{"E", "range", "CategoryError", value.Error()}
		case Boom:
			answer = []any{"E", "boom", "Boom", value.message}
		case Unwritten:
			answer = []any{"E", "unwritten", "Unwritten",
				fmt.Sprintf("no answer for U+%04X, which is not a string of Go's", value.r)}
		default:
			answer = []any{"E", "crash", "panic", cut(value)}
		}
	}()
	verdict := re.Matches(s)
	if logged {
		return []any{verdict, log}
	}
	return verdict
}

// writeCategories writes the category the port's default source gives each code point, found by the
// patterns \p{..} of the 29, since the port publishes no function that answers it.
func writeCategories(path string) {
	tests := make([]*iregex.Regexp, len(cats29))
	for i, name := range cats29 {
		re, err := iregex.Parse(`\p{` + name + `}`)
		if err != nil {
			fail(err)
		}
		tests[i] = re
	}
	categories := make([]any, 0, unicode.MaxRune+1)
	last := 0
	for r := rune(0); r <= unicode.MaxRune; r++ {
		s, ok := text([]rune{r})
		if !ok {
			categories = append(categories, nil)
			continue
		}
		// Neighbours are most often of one category, so the last that answered is asked first.
		for tried := 0; !tests[last].Matches(s); tried++ {
			if tried == len(tests) {
				fail(fmt.Errorf("U+%04X is of no category", r))
			}
			last = (last + 1) % len(tests)
		}
		categories = append(categories, cats29[last])
	}
	data, err := json.Marshal(categories)
	if err == nil {
		err = os.WriteFile(path, data, 0o644)
	}
	if err != nil {
		fail(err)
	}
	fmt.Fprintf(os.Stderr, "%s (unicode %s)\n", runtime.Version(), unicode.Version)
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, "run_go:", err)
	os.Exit(1)
}

func main() {
	args := os.Args[1:]
	if len(args) == 2 && args[0] == "--categories" {
		writeCategories(args[1])
		return
	}
	if len(args) != 2 && len(args) != 4 {
		fail(errors.New("usage: run_go CORPUS.jsonl OUT.jsonl [SHARD COUNT]"))
	}
	shard, count := 0, 1
	if len(args) == 4 {
		var errShard, errCount error
		shard, errShard = strconv.Atoi(args[2])
		count, errCount = strconv.Atoi(args[3])
		if err := errors.Join(errShard, errCount); err != nil {
			fail(err)
		}
	}
	corpus, err := os.Open(args[0])
	if err != nil {
		fail(err)
	}
	out, err := os.Create(args[1])
	if err != nil {
		fail(err)
	}
	writer := bufio.NewWriter(out)
	lines := bufio.NewScanner(corpus)
	lines.Buffer(nil, 1<<28) // Past the longest line, which Scanner's own limit is not.
	for i := 0; lines.Scan(); i++ {
		if i%count != shard {
			continue
		}
		var c testCase
		if err := json.Unmarshal(lines.Bytes(), &c); err != nil {
			fail(fmt.Errorf("line %d: %w", i+1, err))
		}
		if c.Pattern == nil || c.Inputs == nil {
			fail(fmt.Errorf("line %d: a case of no pattern or of no inputs", i+1))
		}
		line, err := json.Marshal(runCase(c))
		if err != nil {
			fail(err)
		}
		writer.Write(append(line, '\n'))
	}
	if err := errors.Join(lines.Err(), writer.Flush(), out.Close()); err != nil {
		fail(err)
	}
}
