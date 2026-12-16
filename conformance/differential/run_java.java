// The Java runner: reads a corpus, writes one result line per case (README.md, "The runner
// contract").
//
// usage: java -cp LIBRARY:RUNNER RunJava CORPUS.jsonl OUT.jsonl [SHARD COUNT]
//        java -cp LIBRARY:RUNNER RunJava --categories OUT.json
//
// LIBRARY is the Java port's classes, which run.py compiles fresh from its src/main/java into the
// output directory, and RUNNER this file's. With IREGEX_SMALL_STACK set, the cases run on a thread
// of 256 KB of stack, the size the port's own tests hold it to. --categories writes the category
// the port's default source gives each code point, for stable_categories.py.
//
// The JDK has no JSON library and the runner takes no dependency, so it reads and writes the JSON
// it needs itself. It writes a result line as Python's json.dumps(..., ensure_ascii=True) does, so
// that where the ports answer alike its lines are byte for byte the Python runner's.

import io.ltr8.iregex.IRegex;
import io.ltr8.iregex.IRegexSyntaxException;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.Writer;
import java.lang.reflect.InvocationTargetException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.IntUnaryOperator;

final class RunJava {

    private static final String[] CATS29 = {
        "Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Me", "Nd", "Nl", "No",
        "Pc", "Pd", "Ps", "Pe", "Pi", "Pf", "Po", "Zs", "Zl", "Zp",
        "Sm", "Sc", "Sk", "So", "Cc", "Cf", "Cn", "Co",
    };

    /** The port's vocabulary: {@code Character.getType}'s constant for each of {@link #CATS29}. */
    private static final int[] TYPES29 = {
        Character.UPPERCASE_LETTER, Character.LOWERCASE_LETTER, Character.TITLECASE_LETTER,
        Character.MODIFIER_LETTER, Character.OTHER_LETTER, Character.NON_SPACING_MARK,
        Character.COMBINING_SPACING_MARK, Character.ENCLOSING_MARK, Character.DECIMAL_DIGIT_NUMBER,
        Character.LETTER_NUMBER, Character.OTHER_NUMBER, Character.CONNECTOR_PUNCTUATION,
        Character.DASH_PUNCTUATION, Character.START_PUNCTUATION, Character.END_PUNCTUATION,
        Character.INITIAL_QUOTE_PUNCTUATION, Character.FINAL_QUOTE_PUNCTUATION,
        Character.OTHER_PUNCTUATION, Character.SPACE_SEPARATOR, Character.LINE_SEPARATOR,
        Character.PARAGRAPH_SEPARATOR, Character.MATH_SYMBOL, Character.CURRENCY_SYMBOL,
        Character.MODIFIER_SYMBOL, Character.OTHER_SYMBOL, Character.CONTROL, Character.FORMAT,
        Character.UNASSIGNED, Character.PRIVATE_USE,
    };

    /**
     * What a Java source answers where another port's source answers a string that is no category
     * or a value that is no string: an int that is no {@code Character.getType} constant. The
     * constants fill 0 to 30 but for 17, so these are its gap, either side of its range and the
     * extremes of an int.
     */
    private static final int[] NOT_A_TYPE = {17, -1, 31, Integer.MIN_VALUE, Integer.MAX_VALUE};

    private static final List<String> BAD_TYPES =
            List.of("number", "null", "object", "bool", "undefined", "array");

    /**
     * The refusal of a pattern's length, or null in a port that has no limit on one. The parser of options and this
     * are reached by reflection, so that the runner compiles against such a port.
     */
    private static final Class<?> CONSTRAINT = constraintException();

    /** The refusal of a pattern past a limit, or null in a port that has none, found by reflection. */
    private static final Class<?> LIMIT = limitException();

    /** The options of a corpus line, by the port's names. */
    private static final Map<String, String> OPTIONS = Map.of("min_length", "minLength", "max_length", "maxLength");

    /** The code points the logging and counting sources were asked about, for the current input. */
    private static final List<Integer> LOG = new ArrayList<>();

    /** What the throwing source throws: an exception of the caller's own. */
    static final class Boom extends RuntimeException {
        private static final long serialVersionUID = 1L;

        Boom(String message) {
            super(message);
        }
    }

    /** What a builder refuses: options no parser is made with. */
    static final class NoParser extends Exception {
        private static final long serialVersionUID = 1L;
    }

    private RunJava() {
    }

    private static Class<?> constraintException() {
        try {
            return Class.forName("io.ltr8.iregex.IRegexConstraintException");
        } catch (ClassNotFoundException e) {
            return null;
        }
    }

    private static Class<?> limitException() {
        try {
            return Class.forName("io.ltr8.iregex.IRegexLimitException");
        } catch (ClassNotFoundException e) {
            return null;
        }
    }

    /** Calls a public method, throwing what it throws. */
    private static Object call(Object target, Class<?> type, String name, Class<?>[] types, Object... arguments)
            throws Throwable {
        try {
            return type.getMethod(name, types).invoke(target, arguments);
        } catch (InvocationTargetException e) {
            throw e.getCause();
        }
    }

    private static IRegex parse(String pattern, IntUnaryOperator source, Map<?, ?> options) throws Throwable {
        if (CONSTRAINT == null || options == null || options.isEmpty()) {
            return source == null ? IRegex.parse(pattern) : IRegex.parse(pattern, source);
        }
        Object parser;
        try {
            Object builder = call(null, IRegex.class, "parser", new Class<?>[0]);
            Class<?> type = builder.getClass();
            if (source != null) {
                call(builder, type, "generalCategory", new Class<?>[] {IntUnaryOperator.class}, source);
            }
            for (Map.Entry<?, ?> option : options.entrySet()) {
                int length = Math.toIntExact((Long) option.getValue());
                call(builder, type, OPTIONS.get(option.getKey()), new Class<?>[] {int.class}, length);
            }
            parser = call(builder, type, "build", new Class<?>[0]);
        } catch (IllegalArgumentException e) {
            throw new NoParser();
        }
        return (IRegex) call(parser, parser.getClass(), "parse", new Class<?>[] {String.class}, pattern);
    }

    /** What a limit or a constraint refusal, of the given class, answers through one of its accessors. */
    private static String said(Class<?> type, Throwable refusal, String name) {
        try {
            return call(refusal, type, name, new Class<?>[0]).toString();
        } catch (Throwable e) {
            throw new IllegalStateException(e);
        }
    }

    // In a long: cp * 7919 overflows an int above U+4234D.
    static int hashIndex(int cp, long n) {
        return (int) (((long) cp * 7919 + cp / 13 + n) % 29);
    }

    /** A category alias in the port's vocabulary. */
    static int typeOf(String alias) {
        int i = Arrays.asList(CATS29).indexOf(alias);
        if (i >= 0) {
            return TYPES29[i];
        }
        if (alias.equals("Cs")) {
            return Character.SURROGATE;
        }
        long sum = alias.codePoints().asLongStream().sum();
        return NOT_A_TYPE[(int) (sum % NOT_A_TYPE.length)];
    }

    static IntUnaryOperator source(Object spec) {
        IntUnaryOperator shared = cp -> TYPES29[hashIndex(cp, 0)];
        if (spec == null) {
            return shared;
        }
        if ("default".equals(spec)) {
            return null;
        }
        Map<?, ?> s = (Map<?, ?>) spec;
        String kind = (String) s.get("kind");
        switch (kind) {
            case "log":
                return cp -> {
                    LOG.add(cp);
                    return shared.applyAsInt(cp);
                };
            case "count":
                return cp -> {
                    LOG.add(cp);
                    return TYPES29[hashIndex(cp, LOG.size())];
                };
            default:
                break;
        }
        int at = ((Number) s.get("at")).intValue();
        switch (kind) {
            case "badstr": {
                int answer = typeOf(toStr(codePoints(s.get("ans"))));
                return cp -> cp == at ? answer : shared.applyAsInt(cp);
            }
            case "badtype": {
                int k = BAD_TYPES.indexOf((String) s.get("val"));
                if (k < 0) {
                    throw new IllegalArgumentException("no badtype " + s.get("val"));
                }
                int answer = NOT_A_TYPE[k % NOT_A_TYPE.length];
                return cp -> cp == at ? answer : shared.applyAsInt(cp);
            }
            case "throw":
                return cp -> {
                    if (cp == at) {
                        throw new Boom(String.format("boom U+%04X", cp));
                    }
                    return shared.applyAsInt(cp);
                };
            default:
                throw new IllegalArgumentException("no source " + kind);
        }
    }

    static int[] codePoints(Object array) {
        List<?> list = (List<?>) array;
        int[] cps = new int[list.size()];
        for (int i = 0; i < cps.length; i++) {
            cps[i] = ((Number) list.get(i)).intValue();
        }
        return cps;
    }

    // One code point at a time, so that a lone surrogate stays one char and is never paired.
    static String toStr(int[] cps) {
        StringBuilder out = new StringBuilder(cps.length);
        for (int c : cps) {
            out.appendCodePoint(c);
        }
        return out.toString();
    }

    static boolean readsBack(String s, int[] cps) {
        return Arrays.equals(s.codePoints().toArray(), cps);
    }

    /** At most {@code n} code points of {@code s}, as Python's {@code s[:n]} keeps. */
    static String cut(String s, int n) {
        int length = s.codePointCount(0, s.length());
        return length <= n ? s : s.substring(0, s.offsetByCodePoints(0, n));
    }

    static String runCase(Map<?, ?> c) {
        int[] p = codePoints(c.get("p"));
        String pattern = toStr(p);
        Object src = c.get("src");
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("id", c.get("id"));
        if (c.containsKey("o") && CONSTRAINT == null) {
            out.put("lim", false);
        }
        boolean encodingProblem = !readsBack(pattern, p);
        IRegex rx;
        try {
            IntUnaryOperator source = source(src);
            rx = parse(pattern, source, (Map<?, ?>) c.get("o"));
        } catch (NoParser e) {
            out.put("r", "opt");
            return finish(out, encodingProblem);
        } catch (IRegexSyntaxException e) {
            out.put("r", "ref");
            out.put("d", e.description());
            out.put("pos", e.position());
            out.put("msg", e.getMessage());
            return finish(out, encodingProblem);
        } catch (Throwable e) {
            if (LIMIT != null && LIMIT.isInstance(e)) {
                out.put("r", "ref");
                out.put("d", said(LIMIT, e, "description"));
                out.put("pos", Integer.valueOf(said(LIMIT, e, "position")));
                out.put("msg", e.getMessage());
                return finish(out, encodingProblem);
            }
            if (CONSTRAINT != null && CONSTRAINT.isInstance(e)) {
                out.put("r", "con");
                out.put("c", said(CONSTRAINT, e, "constraint"));
                out.put("d", said(CONSTRAINT, e, "description"));
                out.put("msg", e.getMessage());
                return finish(out, encodingProblem);
            }
            out.put("r", "crash");
            out.put("x", cut(e.getClass().getSimpleName() + ": " + e.getMessage(), 500));
            return finish(out, encodingProblem);
        }
        boolean logged = src instanceof Map<?, ?> s
                && ("log".equals(s.get("kind")) || "count".equals(s.get("kind")));
        out.put("r", "acc");
        List<Object> results = new ArrayList<>();
        for (Object input : (List<?>) c.get("in")) {
            int[] cps = codePoints(input);
            String text = toStr(cps);
            encodingProblem |= !readsBack(text, cps);
            try {
                LOG.clear();
                boolean verdict = rx.matches(text);
                results.add(logged ? List.of(verdict, new ArrayList<>(LOG)) : verdict);
            } catch (Boom e) {
                results.add(List.of("E", "boom", "Boom", e.getMessage()));
            } catch (IllegalArgumentException e) {
                String type = e.getClass().getSimpleName();
                results.add(List.of("E", "range", type, String.valueOf(e.getMessage())));
            } catch (Throwable e) {
                String type = e.getClass().getSimpleName();
                results.add(List.of("E", "crash", type, cut(String.valueOf(e.getMessage()), 500)));
            }
        }
        out.put("m", results);
        return finish(out, encodingProblem);
    }

    static String finish(Map<String, Object> out, boolean encodingProblem) {
        if (encodingProblem) {
            Map<String, Object> flagged = new LinkedHashMap<>();
            flagged.put("id", out.remove("id"));
            flagged.put("encodingProblem", true);
            flagged.putAll(out);
            out = flagged;
        }
        StringBuilder line = new StringBuilder();
        Json.write(out, line);
        return line.append('\n').toString();
    }

    static void run(Path corpus, Path outPath, int shard, int count) throws IOException {
        try (BufferedReader in = Files.newBufferedReader(corpus, StandardCharsets.UTF_8);
             Writer out = Files.newBufferedWriter(outPath, StandardCharsets.UTF_8)) {
            int i = 0;
            for (String line = in.readLine(); line != null; line = in.readLine(), i++) {
                if (i % count == shard) {
                    out.write(runCase((Map<?, ?>) Json.read(line)));
                }
            }
        }
    }

    /**
     * Each code point's category by the port's default source, asked through the public API:
     * which one of the 29 {@code \p{..}} matches it alone, every one of them asked so that a code
     * point in two is caught. A surrogate is null, since an input holding one matches no pattern.
     */
    static void categories(Path outPath) throws IOException {
        IRegex[] patterns = Arrays.stream(CATS29)
                .map(cat -> IRegex.parse("\\p{" + cat + "}"))
                .toArray(IRegex[]::new);
        List<Object> cats = new ArrayList<>(Character.MAX_CODE_POINT + 1);
        for (int cp = 0; cp <= Character.MAX_CODE_POINT; cp++) {
            if (cp >= Character.MIN_SURROGATE && cp <= Character.MAX_SURROGATE) {
                cats.add(null);
                continue;
            }
            String text = Character.toString(cp);
            String found = null;
            for (int k = 0; k < patterns.length; k++) {
                if (patterns[k].matches(text)) {
                    if (found != null) {
                        throw new IllegalStateException(
                                String.format("U+%04X is in %s and %s", cp, found, CATS29[k]));
                    }
                    found = CATS29[k];
                }
            }
            if (found == null) {
                throw new IllegalStateException(String.format("U+%04X is in no category", cp));
            }
            cats.add(found);
        }
        StringBuilder text = new StringBuilder();
        Json.write(cats, text);
        Files.writeString(outPath, text.append('\n'), StandardCharsets.UTF_8);
        String vendor = System.getProperty("java.vendor");
        System.err.println("java " + Runtime.version() + " (" + vendor + ")");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && args[0].equals("--categories")) {
            categories(Path.of(args[1]));
            return;
        }
        Path corpus = Path.of(args[0]);
        Path out = Path.of(args[1]);
        int shard = args.length > 3 ? Integer.parseInt(args[2]) : 0;
        int count = args.length > 3 ? Integer.parseInt(args[3]) : 1;
        if (System.getenv("IREGEX_SMALL_STACK") == null) {
            run(corpus, out, shard, count);
            return;
        }
        Throwable[] failure = new Throwable[1];
        Thread thread = new Thread(null, () -> {
            try {
                run(corpus, out, shard, count);
            } catch (Throwable e) {
                failure[0] = e;
            }
        }, "small-stack", 256 * 1024);
        thread.start();
        thread.join();
        if (failure[0] != null) {
            throw new IllegalStateException("the run on a small stack failed", failure[0]);
        }
    }

    /** JSON as the corpus and the result lines use it. */
    static final class Json {

        private final String text;
        private int at;

        private Json(String text) {
            this.text = text;
        }

        /**
         * One JSON value: an object is a {@code Map}, an array a {@code List}, an integer a
         * {@code Long}, a string a {@code String}, and the literals Boolean or null.
         */
        static Object read(String text) {
            Json json = new Json(text);
            Object value = json.value();
            json.space();
            if (json.at != text.length()) {
                throw json.error("text after the value");
            }
            return value;
        }

        private Object value() {
            space();
            if (at >= text.length()) {
                throw error("end of text");
            }
            char c = text.charAt(at);
            switch (c) {
                case '{':
                    return object();
                case '[':
                    return array();
                case '"':
                    return string();
                case 't':
                    return literal("true", Boolean.TRUE);
                case 'f':
                    return literal("false", Boolean.FALSE);
                case 'n':
                    return literal("null", null);
                default:
                    if (c == '-' || (c >= '0' && c <= '9')) {
                        return number();
                    }
                    throw error("unexpected character");
            }
        }

        private Map<String, Object> object() {
            Map<String, Object> map = new LinkedHashMap<>();
            at++;
            space();
            if (peek('}')) {
                return map;
            }
            do {
                space();
                if (at >= text.length() || text.charAt(at) != '"') {
                    throw error("expected a key");
                }
                String key = string();
                space();
                expect(':');
                map.put(key, value());
                space();
            } while (take(','));
            expect('}');
            return map;
        }

        private List<Object> array() {
            List<Object> list = new ArrayList<>();
            at++;
            space();
            if (peek(']')) {
                return list;
            }
            do {
                list.add(value());
                space();
            } while (take(','));
            expect(']');
            return list;
        }

        private String string() {
            at++;
            StringBuilder out = new StringBuilder();
            while (true) {
                if (at >= text.length()) {
                    throw error("unterminated string");
                }
                char c = text.charAt(at++);
                if (c == '"') {
                    return out.toString();
                }
                if (c != '\\') {
                    out.append(c);
                    continue;
                }
                if (at >= text.length()) {
                    throw error("unterminated escape");
                }
                char e = text.charAt(at++);
                switch (e) {
                    case '"', '\\', '/' -> out.append(e);
                    case 'b' -> out.append('\b');
                    case 'f' -> out.append('\f');
                    case 'n' -> out.append('\n');
                    case 'r' -> out.append('\r');
                    case 't' -> out.append('\t');
                    case 'u' -> {
                        if (at + 4 > text.length()) {
                            throw error("short \\u escape");
                        }
                        out.append((char) Integer.parseInt(text.substring(at, at + 4), 16));
                        at += 4;
                    }
                    default -> throw error("unknown escape");
                }
            }
        }

        private Long number() {
            int start = at;
            if (text.charAt(at) == '-') {
                at++;
            }
            while (at < text.length() && text.charAt(at) >= '0' && text.charAt(at) <= '9') {
                at++;
            }
            if (at < text.length() && ".eE".indexOf(text.charAt(at)) >= 0) {
                throw error("the corpus holds integers only");
            }
            return Long.parseLong(text.substring(start, at));
        }

        private Object literal(String word, Object value) {
            if (!text.startsWith(word, at)) {
                throw error("unexpected literal");
            }
            at += word.length();
            return value;
        }

        private void space() {
            while (at < text.length() && " \t\r\n".indexOf(text.charAt(at)) >= 0) {
                at++;
            }
        }

        private boolean peek(char c) {
            if (at < text.length() && text.charAt(at) == c) {
                at++;
                return true;
            }
            return false;
        }

        private boolean take(char c) {
            space();
            return peek(c);
        }

        private void expect(char c) {
            space();
            if (!peek(c)) {
                throw error("expected '" + c + "'");
            }
        }

        private IllegalArgumentException error(String what) {
            return new IllegalArgumentException("JSON: " + what + " at " + at);
        }

        /**
         * {@code value} as Python's {@code json.dumps(value, ensure_ascii=True)} writes it: ", "
         * and ": " between items, and every character outside space to '~' escaped, in UTF-16.
         */
        static void write(Object value, StringBuilder out) {
            if (value == null) {
                out.append("null");
            } else if (value instanceof Boolean || value instanceof Number) {
                out.append(value);
            } else if (value instanceof String s) {
                writeString(s, out);
            } else if (value instanceof Map<?, ?> map) {
                out.append('{');
                String between = "";
                for (Map.Entry<?, ?> entry : map.entrySet()) {
                    out.append(between);
                    writeString((String) entry.getKey(), out);
                    out.append(": ");
                    write(entry.getValue(), out);
                    between = ", ";
                }
                out.append('}');
            } else if (value instanceof List<?> list) {
                out.append('[');
                String between = "";
                for (Object item : list) {
                    out.append(between);
                    write(item, out);
                    between = ", ";
                }
                out.append(']');
            } else {
                throw new IllegalArgumentException("JSON: cannot write " + value.getClass());
            }
        }

        private static void writeString(String s, StringBuilder out) {
            out.append('"');
            for (int i = 0; i < s.length(); i++) {
                char c = s.charAt(i);
                switch (c) {
                    case '"' -> out.append("\\\"");
                    case '\\' -> out.append("\\\\");
                    case '\n' -> out.append("\\n");
                    case '\r' -> out.append("\\r");
                    case '\t' -> out.append("\\t");
                    case '\b' -> out.append("\\b");
                    case '\f' -> out.append("\\f");
                    default -> {
                        if (c >= ' ' && c <= '~') {
                            out.append(c);
                        } else {
                            out.append(String.format("\\u%04x", (int) c));
                        }
                    }
                }
            }
            out.append('"');
        }
    }
}
