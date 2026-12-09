// The TypeScript runner: reads a corpus, writes one result line per case (README.md, "The runner
// contract").
// usage: node run_typescript.mjs LIBRARY.js CORPUS.jsonl OUT.jsonl [SHARD COUNT]
// LIBRARY.js is the port's ESM build: a fresh one run.sh makes from src/, or its dist/index.js.
import { createReadStream, createWriteStream } from 'node:fs';
import { createInterface } from 'node:readline';
import { pathToFileURL } from 'node:url';

const [libPath, corpus, outPath, shardArg, countArg] = process.argv.slice(2);
const { parseIRegex, IRegexSyntaxError } = await import(pathToFileURL(libPath).href);
const shard = Number(shardArg ?? 0);
const count = Number(countArg ?? 1);

const CATS29 = ['Lu', 'Ll', 'Lt', 'Lm', 'Lo', 'Mn', 'Mc', 'Me', 'Nd', 'Nl', 'No', 'Pc', 'Pd', 'Ps', 'Pe',
  'Pi', 'Pf', 'Po', 'Zs', 'Zl', 'Zp', 'Sm', 'Sc', 'Sk', 'So', 'Cc', 'Cf', 'Cn', 'Co'];
const hashCat = (cp) => CATS29[(cp * 7919 + Math.floor(cp / 13)) % 29];

// What the throwing source throws: an error of the caller's own.
class Boom extends Error {}
// The code points the logging and counting sources were asked about, for the current input.
const LOG = [];

function toStr(cps) {
  let s = '';
  for (const c of cps) s += String.fromCodePoint(c);
  return s;
}
function toCps(s) {
  return Array.from(s, (c) => c.codePointAt(0));
}

function makeSource(spec) {
  if (spec === undefined) return hashCat;
  if (spec === 'default') return undefined;
  if (spec.kind === 'log') {
    return (cp) => {
      LOG.push(cp);
      return hashCat(cp);
    };
  }
  if (spec.kind === 'count') {
    return (cp) => {
      LOG.push(cp);
      return CATS29[(cp * 7919 + Math.floor(cp / 13) + LOG.length) % 29];
    };
  }
  const at = spec.at;
  switch (spec.kind) {
    case 'badstr': {
      const ans = toStr(spec.ans);
      return (cp) => (cp === at ? ans : hashCat(cp));
    }
    case 'badtype': {
      const val = { number: 7, null: null, object: {}, bool: true, undefined: undefined, array: [] }[spec.val];
      return (cp) => (cp === at ? val : hashCat(cp));
    }
    case 'throw':
      return (cp) => {
        if (cp === at) throw new Boom(`boom U+${cp.toString(16).toUpperCase().padStart(4, '0')}`);
        return hashCat(cp);
      };
  }
  throw new Error(`no source ${spec.kind}`);
}

function same(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
  return true;
}

const out = createWriteStream(outPath);
const rl = createInterface({ input: createReadStream(corpus), crlfDelay: Infinity });
let i = -1;
for await (const line of rl) {
  i++;
  if (i % count !== shard) continue;
  const c = JSON.parse(line);
  const pattern = toStr(c.p);
  const r = { id: c.id };
  if (!same(toCps(pattern), c.p)) r.encodingProblem = true;
  let rx;
  try {
    const src = makeSource(c.src);
    rx = src === undefined ? parseIRegex(pattern) : parseIRegex(pattern, src);
  } catch (e) {
    if (e instanceof IRegexSyntaxError) {
      Object.assign(r, { r: 'ref', d: e.description, pos: e.position, msg: e.message, po: e.pattern === pattern });
    } else {
      Object.assign(r, { r: 'crash', x: `${e?.name}: ${e?.message}`.slice(0, 500) });
    }
    if (!out.write(JSON.stringify(r) + '\n')) await new Promise((res) => out.once('drain', res));
    continue;
  }
  r.r = 'acc';
  r.m = c.in.map((cps) => {
    const s = toStr(cps);
    if (!same(toCps(s), cps)) r.encodingProblem = true;
    try {
      LOG.length = 0;
      const verdict = rx.matches(s);
      return c.src !== undefined && c.src !== 'default' && (c.src.kind === 'log' || c.src.kind === 'count') ? [verdict, [...LOG]] : verdict;
    } catch (e) {
      if (e instanceof Boom) return ['E', 'boom', 'Boom', e.message];
      if (e instanceof RangeError) return ['E', 'range', 'RangeError', e.message];
      return ['E', 'crash', e?.name, String(e?.message).slice(0, 500)];
    }
  });
  if (!out.write(JSON.stringify(r) + '\n')) await new Promise((res) => out.once('drain', res));
}
out.end();
