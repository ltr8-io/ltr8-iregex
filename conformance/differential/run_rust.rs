// The Rust runner: reads a corpus, writes one result line per case (README.md, "The runner
// contract").
//
// usage: run_rust CORPUS.jsonl OUT.jsonl [SHARD COUNT]
//        run_rust --categories OUT.json
//
// run.py compiles the Rust port fresh from its src/ with rustc, and this file against it, into the
// output directory. With IREGEX_SMALL_STACK set, the cases run on a thread of 256 KB of stack, as
// the Java runner's do. --categories writes the category the port's own table gives each code point,
// for stable_categories.py.
//
// The standard library reads no JSON and the runner takes no dependency, so it reads and writes the
// JSON it needs itself. It writes a result line as Python's json.dumps(..., ensure_ascii=True) does,
// so that where the ports answer alike its lines are byte for byte the Python runner's.

use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::error::Error;
use std::fmt::Write as _;
use std::fs::File;
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::panic::{self, AssertUnwindSafe};

use ltr8_iregex::GeneralCategory::{self, *};
use ltr8_iregex::{Constraint, IRegex, IRegexParser, IRegexParserError, UNICODE_VERSION};

type Source = Box<dyn Fn(char) -> GeneralCategory + Send + Sync>;

type Reading = Box<dyn FnOnce(&str) -> Result<IRegex, IRegexParserError>>;

const CATS29: [GeneralCategory; 29] = [
    Lu, Ll, Lt, Lm, Lo, Mn, Mc, Me, Nd, Nl, No, Pc, Pd, Ps, Pe, Pi, Pf, Po, Zs, Zl, Zp, Sm, Sc, Sk,
    So, Cc, Cf, Cn, Co,
];

/// What the throwing source panics with: a value of the caller's own.
struct Boom(String);

/// What a source panics with, asked about this code point, where the corpus has it answer what is
/// no category: no `GeneralCategory` is one, so the answer cannot be written.
struct Unwritten(u32);

thread_local! {
    /// The code points the logging and counting sources were asked about, for the current input.
    static LOG: RefCell<Vec<u32>> = const { RefCell::new(Vec::new()) };
    /// Whether the port is running, whose panics are answers and not the runner's failures.
    static IN_PORT: Cell<bool> = const { Cell::new(false) };
}

fn hash_category(c: char, extra: u64) -> GeneralCategory {
    let cp = u64::from(u32::from(c));
    CATS29[((cp * 7919 + cp / 13 + extra) % 29) as usize]
}

fn log(c: char) -> u64 {
    LOG.with_borrow_mut(|log| {
        log.push(u32::from(c));
        log.len() as u64
    })
}

/// The source a case names, or `None` for the port's own table.
fn source_of(case: &HashMap<String, Json>) -> Result<Option<Source>, String> {
    let spec = match case.get("src") {
        None => return Ok(Some(Box::new(|c| hash_category(c, 0)))),
        Some(Json::Str(name)) if name == "default" => return Ok(None),
        Some(Json::Object(spec)) => spec,
        Some(_) => return Err("a source that is no object".into()),
    };
    let kind = spec.get("kind").and_then(Json::str).unwrap_or_default();
    let at = spec
        .get("at")
        .and_then(Json::int)
        .and_then(|cp| u32::try_from(cp).ok());
    let asked = move |c: char| Some(u32::from(c)) == at;
    Ok(Some(match kind {
        "log" => Box::new(|c| {
            log(c);
            hash_category(c, 0)
        }),
        "count" => Box::new(|c| hash_category(c, log(c))),
        "badstr" | "badtype" => Box::new(move |c| {
            if asked(c) {
                panic::panic_any(Unwritten(u32::from(c)));
            }
            hash_category(c, 0)
        }),
        "throw" => Box::new(move |c| {
            if asked(c) {
                panic::panic_any(Boom(format!("boom U+{:04X}", u32::from(c))));
            }
            hash_category(c, 0)
        }),
        other => return Err(format!("no source {other:?}")),
    }))
}

/// The code points as a `String`, or `None` where one is a lone surrogate, which none holds.
fn text(code_points: &[u32]) -> Option<String> {
    code_points.iter().map(|&cp| char::from_u32(cp)).collect()
}

/// Runs the port, and gives what it panicked with if it did.
fn in_port<T>(run: impl FnOnce() -> T) -> std::thread::Result<T> {
    IN_PORT.set(true);
    let done = panic::catch_unwind(AssertUnwindSafe(run));
    IN_PORT.set(false);
    done
}

fn panic_message(payload: &(dyn std::any::Any + Send)) -> String {
    let message = payload
        .downcast_ref::<String>()
        .map(String::as_str)
        .or_else(|| payload.downcast_ref::<&str>().copied())
        .unwrap_or("a panic of no message");
    message.chars().take(500).collect()
}

/// How a case's pattern is read: by the plain call where it states no option, and otherwise by the
/// parser its options make, or `None` where they make none. An option below zero is one the port's
/// `usize` cannot hold, so no caller can make a parser of it.
fn reading_of(case: &HashMap<String, Json>) -> Result<Option<Reading>, String> {
    let source = source_of(case)?;
    let options = match case.get("o") {
        Some(Json::Object(options)) if !options.is_empty() => options,
        None | Some(Json::Object(_)) => {
            return Ok(Some(match source {
                None => Box::new(|pattern| IRegex::parse(pattern)),
                Some(source) => Box::new(move |pattern| IRegex::parse_with(pattern, source)),
            }));
        }
        Some(_) => return Err("options that are no object".into()),
    };
    let mut builder = IRegexParser::builder();
    for (name, value) in options {
        let Ok(value) = usize::try_from(value.int().ok_or("an option that is no integer")?) else {
            return Ok(None);
        };
        builder = match name.as_str() {
            "min_length" => builder.min_length(value),
            "max_length" => builder.max_length(value),
            other => return Err(format!("no option {other:?}")),
        };
    }
    if let Some(source) = source {
        builder = builder.general_category(source);
    }
    Ok(match builder.build() {
        Ok(parser) => Some(Box::new(move |pattern| parser.parse(pattern))),
        Err(_) => None,
    })
}

fn run_case(line: &str) -> Result<String, String> {
    let Json::Object(case) = Reader::read(line)? else {
        return Err("a case that is no object".into());
    };
    let id = case
        .get("id")
        .and_then(Json::int)
        .ok_or("a case of no id")?;
    let code_points = case
        .get("p")
        .and_then(Json::code_points)
        .ok_or("a case of no pattern")?;
    let mut out = format!("{{\"id\": {id}, \"r\": ");
    let Some(pattern) = text(&code_points) else {
        return Ok(out + "\"unheld\"}");
    };
    let Some(read) = reading_of(&case)? else {
        return Ok(out + "\"opt\"}");
    };
    let regex = match in_port(|| read(&pattern)) {
        Ok(Ok(regex)) => regex,
        Ok(Err(IRegexParserError::Syntax(e))) => {
            out += "\"ref\", \"d\": ";
            quote(&mut out, e.description());
            let _ = write!(out, ", \"pos\": {}, \"msg\": ", e.position());
            quote(&mut out, &e.to_string());
            out += "}";
            return Ok(out);
        }
        // A limit is reported as the syntax error it replaces is: the case states its description
        // and position, and the reader of the results tells the kind from the description.
        Ok(Err(IRegexParserError::Limit(e))) => {
            out += "\"ref\", \"d\": ";
            quote(&mut out, e.description());
            let _ = write!(out, ", \"pos\": {}, \"msg\": ", e.position());
            quote(&mut out, &e.to_string());
            out += "}";
            return Ok(out);
        }
        Ok(Err(IRegexParserError::Constraint(e))) => {
            let constraint = match e.constraint() {
                Constraint::MinLength => "MIN_LENGTH",
                Constraint::MaxLength => "MAX_LENGTH",
                other => return Err(format!("no constraint {other:?} in the runner")),
            };
            let _ = write!(out, "\"con\", \"c\": \"{constraint}\", \"d\": ");
            quote(&mut out, &e.description());
            out += ", \"msg\": ";
            quote(&mut out, &e.to_string());
            out += "}";
            return Ok(out);
        }
        Ok(Err(other)) => return Err(format!("no refusal {other:?} in the runner")),
        Err(payload) => {
            out += "\"crash\", \"x\": ";
            quote(&mut out, &format!("panic: {}", panic_message(&*payload)));
            return Ok(out + "}");
        }
    };
    let logged = matches!(case.get("src"), Some(Json::Object(spec))
        if matches!(spec.get("kind").and_then(Json::str), Some("log" | "count")));
    let Some(Json::Array(inputs)) = case.get("in") else {
        return Err("a case of no inputs".into());
    };
    out += "\"acc\", \"m\": [";
    for (i, input) in inputs.iter().enumerate() {
        if i > 0 {
            out += ", ";
        }
        match text(&input.code_points().ok_or("an input that is no text")?) {
            Some(input) => run_input(&mut out, &regex, &input, logged),
            None => out += "null",
        }
    }
    Ok(out + "]}")
}

fn run_input(out: &mut String, regex: &IRegex, input: &str, logged: bool) {
    LOG.with_borrow_mut(Vec::clear);
    let payload = match in_port(|| regex.matches(input)) {
        Ok(verdict) if logged => {
            let asked = LOG.with_borrow(|log| format!("{log:?}"));
            let _ = write!(out, "[{verdict}, {asked}]");
            return;
        }
        Ok(verdict) => {
            let _ = write!(out, "{verdict}");
            return;
        }
        Err(payload) => payload,
    };
    let (class, kind, message) = if let Some(Boom(message)) = payload.downcast_ref() {
        ("boom", "Boom", message.clone())
    } else if let Some(Unwritten(cp)) = payload.downcast_ref() {
        let message = format!("no answer for U+{cp:04X}, which is not a GeneralCategory");
        ("unwritten", "Unwritten", message)
    } else {
        ("crash", "panic", panic_message(&*payload))
    };
    let _ = write!(out, "[\"E\", \"{class}\", \"{kind}\", ");
    quote(out, &message);
    out.push(']');
}

/// Appends `s` as Python's `json.dumps` writes it in ASCII alone.
fn quote(out: &mut String, s: &str) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => *out += "\\\"",
            '\\' => *out += "\\\\",
            '\n' => *out += "\\n",
            '\r' => *out += "\\r",
            '\t' => *out += "\\t",
            '\u{8}' => *out += "\\b",
            '\u{C}' => *out += "\\f",
            ' '..='~' => out.push(c),
            _ => {
                for unit in c.encode_utf16(&mut [0; 2]) {
                    let _ = write!(out, "\\u{unit:04x}");
                }
            }
        }
    }
    out.push('"');
}

/// The JSON a corpus holds: objects, arrays, integers and strings, and nothing else.
enum Json {
    Int(i64),
    Str(String),
    Array(Vec<Json>),
    Object(HashMap<String, Json>),
}

impl Json {
    fn int(&self) -> Option<i64> {
        if let Self::Int(n) = self {
            Some(*n)
        } else {
            None
        }
    }

    fn str(&self) -> Option<&str> {
        if let Self::Str(s) = self {
            Some(s)
        } else {
            None
        }
    }

    fn code_points(&self) -> Option<Vec<u32>> {
        let Self::Array(items) = self else {
            return None;
        };
        items
            .iter()
            .map(|item| u32::try_from(item.int()?).ok())
            .collect()
    }
}

struct Reader<'a> {
    bytes: &'a [u8],
    at: usize,
}

impl Reader<'_> {
    fn read(line: &str) -> Result<Json, String> {
        let mut reader = Reader {
            bytes: line.as_bytes(),
            at: 0,
        };
        let value = reader.value()?;
        if reader.peek().is_some() {
            return Err(format!("text after the value, at byte {}", reader.at));
        }
        Ok(value)
    }

    /// The next byte that is no white space.
    fn peek(&mut self) -> Option<u8> {
        while self.bytes.get(self.at).is_some_and(u8::is_ascii_whitespace) {
            self.at += 1;
        }
        self.bytes.get(self.at).copied()
    }

    fn take(&mut self, byte: u8) -> Result<(), String> {
        if self.peek() != Some(byte) {
            return Err(format!("no {:?} at byte {}", char::from(byte), self.at));
        }
        self.at += 1;
        Ok(())
    }

    /// Whether another item follows, its comma taken, or the end of the list, taken too.
    fn more(&mut self, first: bool, close: u8) -> Result<bool, String> {
        if self.peek() == Some(close) {
            self.at += 1;
            return Ok(false);
        }
        if !first {
            self.take(b',')?;
        }
        Ok(true)
    }

    fn value(&mut self) -> Result<Json, String> {
        match self.peek() {
            Some(b'{') => {
                self.at += 1;
                let mut object = HashMap::new();
                while self.more(object.is_empty(), b'}')? {
                    let key = self.string()?;
                    self.take(b':')?;
                    object.insert(key, self.value()?);
                }
                Ok(Json::Object(object))
            }
            Some(b'[') => {
                self.at += 1;
                let mut array = Vec::new();
                while self.more(array.is_empty(), b']')? {
                    array.push(self.value()?);
                }
                Ok(Json::Array(array))
            }
            Some(b'"') => Ok(Json::Str(self.string()?)),
            _ => {
                let start = self.at;
                while matches!(self.bytes.get(self.at), Some(b'-' | b'0'..=b'9')) {
                    self.at += 1;
                }
                let digits = std::str::from_utf8(&self.bytes[start..self.at]).unwrap_or_default();
                let number = digits
                    .parse()
                    .map_err(|_| format!("no value at byte {start}"))?;
                Ok(Json::Int(number))
            }
        }
    }

    /// A string, which in a corpus is a word of the contract and holds no escape.
    fn string(&mut self) -> Result<String, String> {
        self.take(b'"')?;
        let start = self.at;
        while !matches!(self.bytes.get(self.at), None | Some(b'"' | b'\\')) {
            self.at += 1;
        }
        let word = String::from_utf8_lossy(&self.bytes[start..self.at]).into_owned();
        self.take(b'"')?;
        Ok(word)
    }
}

/// The category the port's own table gives each code point, found by the patterns `\p{..}` of the
/// 29, since the table is private.
fn write_categories(path: &str) -> Result<(), Box<dyn Error>> {
    let tests: Vec<(&str, IRegex)> = CATS29
        .iter()
        .map(|c| Ok((c.as_str(), IRegex::parse(&format!("\\p{{{c}}}"))?)))
        .collect::<Result<_, IRegexParserError>>()?;
    let mut out = BufWriter::new(File::create(path)?);
    let mut last = 0;
    for cp in 0..0x11_0000 {
        out.write_all(if cp == 0 { b"[" } else { b", " })?;
        let Some(c) = char::from_u32(cp) else {
            out.write_all(b"null")?;
            continue;
        };
        let mut buffer = [0; 4];
        let input: &str = c.encode_utf8(&mut buffer);
        // Neighbours are most often of one category, so the last that answered is asked first.
        if !tests[last].1.matches(input) {
            last = tests
                .iter()
                .position(|(_, regex)| regex.matches(input))
                .ok_or_else(|| format!("U+{cp:04X} is of no category"))?;
        }
        write!(out, "\"{}\"", tests[last].0)?;
    }
    out.write_all(b"]")?;
    out.flush()?;
    eprintln!("rust port's table (unicode {UNICODE_VERSION})");
    Ok(())
}

fn run(args: &[String]) -> Result<(), Box<dyn Error>> {
    let (corpus, path, shard, count) = match args {
        [flag, path] if flag == "--categories" => return write_categories(path),
        [corpus, path] => (corpus, path, 0, 1),
        [corpus, path, shard, count] => (corpus, path, shard.parse()?, count.parse::<usize>()?),
        _ => return Err("usage: run_rust CORPUS.jsonl OUT.jsonl [SHARD COUNT]".into()),
    };
    let mut out = BufWriter::new(File::create(path)?);
    for (i, line) in BufReader::new(File::open(corpus)?).lines().enumerate() {
        let line = line?;
        if i % count == shard {
            let result = run_case(&line).map_err(|e| format!("line {}: {e}", i + 1))?;
            writeln!(out, "{result}")?;
        }
    }
    out.flush()?;
    Ok(())
}

fn main() {
    let report = panic::take_hook();
    panic::set_hook(Box::new(move |info| {
        if !IN_PORT.get() {
            report(info);
        }
    }));
    let args: Vec<String> = std::env::args().skip(1).collect();
    let work = move || run(&args).map_err(|e| e.to_string());
    let done = if std::env::var_os("IREGEX_SMALL_STACK").is_some() {
        let thread = std::thread::Builder::new()
            .stack_size(256 * 1024)
            .spawn(work);
        thread
            .expect("a thread")
            .join()
            .expect("the runner ran to its end")
    } else {
        work()
    };
    if let Err(e) = done {
        eprintln!("run_rust: {e}");
        std::process::exit(1);
    }
}
